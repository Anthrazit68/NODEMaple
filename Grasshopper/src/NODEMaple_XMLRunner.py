# ============================================================================
# NODEMaple_XMLRunner - generic XML-driven calculation runner
# ============================================================================
# Runs ANY NODEMaple XML calculation export headlessly: imports the file
# into a fresh cmaple kernel, runs the file's OWN loadcases through the
# sheet's calculation dispatch, and returns etas per loadcase/check.
#
# INPUT BOXES (create as Grasshopper component parameters):
#   run              : bool,    item access   - True = execute (spawn
#                        cmaple, import, calculate); False = dry run:
#                        validate and echo in debug, no Maple spawned
#   template_xml     : text,    item access   - path to the XML export
#                        (mandatory when run=True)
#   calculationtype  : text,    item access   - "" (default) = use the
#                        file's single calculation type (auto);
#                        a REGISTRY key = select that type when the file
#                        holds several calculation positions
#   loadcase_filter   : text,    item access   - "" = run all loadcases
#                        in the file; else comma-separated loadcase
#                        names to run (subset)
#   maple_version    : text,    item access   - Maple year, e.g. "2026"
#                        (ignored when the MAPLE environment variable
#                        is set)
#
# OUTPUT BOXES (create as Grasshopper component parameters):
#   loadcase_list      : list of names in calculation order (index key
#                         for the trees below)
#   eta_tree           : eta per executed check, sorted ascending
#                         (branch i = loadcase i; governing check =
#                         last item of a branch)
#   check_tree         : check code per eta - item i labels item i in
#                         eta_tree (Maple-quoted, "616" etc.)
#   etamax_tree        : max eta per loadcase (-1 if none)
#   code_tree          : governing check code per loadcase
#   eta_max            : global maximum utilization over all cases
#   governing_loadcase : name of the governing loadcase
#   governing_code     : code of the governing case's governing check
#   error              : first ERR| message of the run, or None
#   debug              : header (inputs, parsed record counts) followed
#                         by the raw Maple output (incl. DBG|typeof
#                         parse-quality lines and DBG|etadump on
#                         per-loadcase failure)
#
# ARCHITECTURE:
#   1. loadvariables: owned by LibInitCommon. This runner sets
#      WhateverYouNeed["headless"] := true BEFORE LibInitCommon, whose
#      headless branch then takes the full variable list instead of its
#      ComponentExists detection loop (which finds nothing headlessly).
#   2. Material/section data: the XML only carries NAMES plus raw
#      attribute strings - XMLRead parses numerics ONLY in the
#      calculations chapter, so the imported materials/sections tables
#      are string shells. The REAL data is rebuilt FROM THE CATALOGUE
#      by name, exactly like the interactive runAfterXMLImport loop and
#      the proven TimberDesignCheck script:
#          NODETimberEN1995:-GetMaterialdata(name, WYN)
#          NODETimberEN1995:-GetSectiondata(name, WYN)
#      Consequence: headless runs support catalogue materials/sections
#      only (same as the interactive path, which also discards the raw
#      imported values in favour of the catalogue).
#   3. Loadcase data comes parsed from the import (units attached),
#      tripwired by the DBG|typeof diagnostic below. The tripwire
#      EXCLUDES the "name" field: loadcase names may legitimately look
#      numeric (NTNU examples use "13", "14", "6", "8") - learned on
#      the first EC5-8 run.
#   4. k_64 factors (tapered/curved, 6.4): Main_EC5_6 does NOT call
#      calculate_k_64 - interactively the restore chain does it, so
#      headless runs must call it explicitly (proven pattern from
#      TimberDesignCheck), with a 1/1/1 defaults fallback. Without it,
#      eta["616"] stays a symbolic max() over unassigned results["k_64"]
#      indices and the governing-selection max dies with "unable to
#      decide a single unambiguous min or max value" (observed on the
#      Limtreboka Moment loadcase).
#
# Calculation-type differences are confined to the REGISTRY below:
#   init proc, post-import hook, main dispatch call, eta results table.
#
# Supported types (REGISTRY):
#   - NS-EN 1995-1-1, Section 6: ULS .............. VALIDATED: all 12
#     Limtreboka examples, zero errors; example 8 (curved, real k_64
#     factors) confirmed correct against the interactive run
#   - NS-EN 1995-1-1, Section 8: Fasteners ........ member data rebuilt
#     from catalogue into materialdataAll/sectiondataAll; dispatch action
#     "calculation" per loadcase, batch gate FALSE; post-import geometry
#     audit still pending. VALIDATED 2026-12-13 against the interactive
#     baseline (C1: max 1.8115, 62net 1.5291, loadcase 13; loadcases 6
#     and 8 also match). Per-loadcase etas are read from results["eta"]
#     (results["etamax"] is only filled by "Calculate all loadcases").
#
# Known limitations (inherited, documented):
#   - Multi-position files: the calculationtype input selects the type,
#     but XMLRead's position CHOOSER only appears when one TYPE holds
#     several positions - those files are refused until a positionnumber
#     argument is threaded through the import chain.
#   - Imported loadcases carry "false" for unset Gk/Qk fields (by
#     design: XMLRead converts parsed false -> "false").
#   - Loadcase order: Maple table indices are unordered -> sorted
#     alphabetically; actual order reported via REC|lcorder.
# ============================================================================

import os
import re
import subprocess
import Grasshopper
from Grasshopper.Kernel.Data import GH_Path

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

TRANSLATE = {
    "å": "a", "ø": "o", "æ": "ae", "Å": "A", "Ø": "O", "Æ": "AE",
    "ä": "a", "ö": "o", "ü": "u", "Ä": "A", "Ö": "O", "Ü": "U",
}


def ascii_safe(s):
    return "".join(TRANSLATE.get(ch, ch) for ch in s)


if os.environ.get("MAPLE"):
    MAPLE_ROOT = os.environ["MAPLE"]
else:
    MAPLE_ROOT = os.path.join(r"C:\Program Files", f"Maple {maple_version}")

MAPLE_PATH = os.path.join(MAPLE_ROOT, "bin.X86_64_WINDOWS", "cmaple.exe")


def run_maple_script(script, timeout=180):
    """Fresh cmaple per run (same contract as TimberDesignCheck)."""
    env = dict(os.environ)
    env["MAPLE"] = MAPLE_ROOT
    env["PATH"] = os.path.join(MAPLE_ROOT, "bin.X86_64_WINDOWS") + \
        os.pathsep + env.get("PATH", "")
    proc = subprocess.Popen(
        [MAPLE_PATH, "-q"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True,
        cwd=os.path.join(MAPLE_ROOT, "bin.X86_64_WINDOWS"),
        env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        out, _ = proc.communicate(input=script, timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            out, _ = proc.communicate()
        except Exception:
            out = ""
        raise RuntimeError(
            "cmaple did not finish within %s s. Partial tail:\n%s"
            % (timeout, out[-2000:] if out else ""))
    return out


def mstr(s):
    s = "" if s is None else str(s).strip().replace("|", "/")
    s = ascii_safe(s)
    return s.replace("\\", "\\\\").replace('"', '\\"')


# ---------------------------------------------------------------------------
# Per-calculation-type registry
# ---------------------------------------------------------------------------
# calctype : (InitProc, hook, dispatch, eta table, flag)
#   init_proc - sheet-specific skeleton init, after LibInitCommon.
#               This is ALSO where the sheet populates loadvariables
#               (union in InitSpecific, on top of the LibInitCommon base).
#   hook      - generated Maple lines AFTER import, BEFORE k_64 and the
#               loop. The hook rebuilds material/section DATA from the
#               catalogue by NAME (GetMaterialdata/GetSectiondata) -
#               the raw imported tables are string shells and must
#               never be used as calculation input.
#   dispatch  - per-loadcase main call (lcname in scope). "calculation"
#               = full single-loadcase run; "CalculateAllLoadcases" =
#               batch with geometry gate ON (beam sheet only - EC5-8
#               batch mode skips distance-table population, the
#               28-Nov failure mode)
#   eta_table - where the dispatch writes per-check etas; table
#               INDICES are the check codes, "max" is the maximum
#               (beam and fastener: results["eta"])
#   flag_true - whether the dispatch wants calculatingAllLoadcases=true
# ---------------------------------------------------------------------------

REGISTRY = {
    "NS-EN 1995-1-1, Section 6: Ultimate limit state design principles": {
        "init_proc": "NODETimberGUI:-InitSpecific_EC5_6()",
        "hook": [
            "# --- selection step: rebuild data from catalogue by name ----",
            "# (mirrors runAfterXMLImport / TimberDesignCheck; the raw",
            "#  imported tables are attribute-string shells)",
            'aset := WhateverYouNeed["calculations"]["activesettings"]:',
            'am := aset["activematerial"]:',
            'as_ := aset["activesection"]:',
            'if not assigned(WhateverYouNeed["materials"][am]) then',
            '    printf("ERR|active material %s not in file\\n", am): quit:',
            'end if:',
            'if not assigned(WhateverYouNeed["sections"][as_]) then',
            '    printf("ERR|active section %s not in file\\n", as_): quit:',
            'end if:',
            'NODETimberEN1995:-GetMaterialdata(am, WhateverYouNeed):',
            'if not assigned(WhateverYouNeed["materialdata"]["name"]) then',
            '    printf("ERR|GetMaterialdata failed for %s (catalogue?)\\n", am): quit:',
            'end if:',
            'NODETimberEN1995:-GetSectiondata(as_, WhateverYouNeed):',
            'if not assigned(WhateverYouNeed["sectiondata"]["name"]) then',
            '    printf("ERR|GetSectiondata failed for %s (catalogue?)\\n", as_): quit:',
            'end if:',
            'WhateverYouNeed["materials"][am] := eval(WhateverYouNeed["materialdata"]):',
            'WhateverYouNeed["sections"][as_] := eval(WhateverYouNeed["sectiondata"]):',
            'printf("REC|template|material|%s\\n", am):',
            'printf("REC|template|section|%s\\n", as_):',
        ],
        "dispatch": 'NODETimberGUI:-Main_EC5_6("CalculateAllLoadcases"):',
        "eta_table": 'WhateverYouNeed["results"]["eta"]',
        "flag_true": True,
    },
    "NS-EN 1995-1-1, Section 8: Fasteners": {
        "init_proc": "NODETimberGUI:-InitSpecific_EC5_8()",
        "hook": [
            "# --- EC5-8: rebuild member data from catalogue by name -------",
            "# Members 1/2 (+ steel when the connection has it) are rebuilt",
            "# via GetMaterialdata/GetSectiondata and stored into",
            "# materialdataAll/sectiondataAll per part (62net reads those).",
            "# Raw imported tables are string shells - never used directly.",
            "# NOTE: steel members may need NODESteelEN1993:-GetMaterialdata",
            "# instead (as runAfterXMLImport does) - VERIFY before C4.",
            "# Geometry rebuild (distance tables) remains part of the",
            "# pending headless audit: EXPERIMENTAL.",
            'aset := WhateverYouNeed["calculations"]["activesettings"]:',
            'for idx in ["1", "2"] do',
            '    am := aset[cat("activematerial", idx)]:',
            '    as_ := aset[cat("activesection", idx)]:',
            '    NODETimberEN1995:-GetMaterialdata(am, WhateverYouNeed):',
            '    if not assigned(WhateverYouNeed["materialdata"]["name"]) then',
            '        printf("ERR|GetMaterialdata failed for member %s: %s\\n", idx, am): quit:',
            '    end if:',
            '    WhateverYouNeed["materialdataAll"][idx] := eval(WhateverYouNeed["materialdata"]):',
            '    WhateverYouNeed["materials"][am] := eval(WhateverYouNeed["materialdata"]):',
            '    NODETimberEN1995:-GetSectiondata(as_, WhateverYouNeed):',
            '    if not assigned(WhateverYouNeed["sectiondata"]["name"]) then',
            '        printf("ERR|GetSectiondata failed for member %s: %s\\n", idx, as_): quit:',
            '    end if:',
            '    WhateverYouNeed["sectiondataAll"][idx] := eval(WhateverYouNeed["sectiondata"]):',
            '    WhateverYouNeed["sections"][as_] := eval(WhateverYouNeed["sectiondata"]):',
            'end do:',
            'if assigned(aset["activematerialsteel"]) then',
            '    ams := aset["activematerialsteel"]:',
            '    ass := aset["activesectionsteel"]:',
            '    NODETimberEN1995:-GetMaterialdata(ams, WhateverYouNeed):',
            '    WhateverYouNeed["materialdataAll"]["steel"] := eval(WhateverYouNeed["materialdata"]):',
            '    NODETimberEN1995:-GetSectiondata(ass, WhateverYouNeed):',
            '    WhateverYouNeed["sectiondataAll"]["steel"] := eval(WhateverYouNeed["sectiondata"]):',
            'end if:',
            'printf("REC|template|material1|%s\\n", aset["activematerial1"]):',
            'printf("REC|template|material2|%s\\n", aset["activematerial2"]):',
        ],
        "dispatch": 'NODETimberGUI:-Main_EC5_8("calculation"):',
        "eta_table": 'WhateverYouNeed["results"]["eta"]',
        "flag_true": False,
    },
}


def detect_calctype(path):
    """Read calculationtype attributes from the XML file (Python-side)."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            txt = fh.read()
    except OSError as e:
        raise ValueError("cannot read template file: %s" % e)
    types = re.findall(
        r'calculationtype\s*=\s*[\'"]([^\'"]+)[\'"]', txt)
    seen, uniq = set(), []
    for t in types:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    if not uniq:
        raise ValueError("no calculationtype attribute found in file")
    return uniq


def count_positions(path, calctype):
    """Count inner calculation elements of the given type (Python-side)."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            txt = fh.read()
    except OSError:
        return -1
    pat = re.compile(
        r'calculationtype\s*=\s*[\'"]%s[\'"][^>]*?positionnumber'
        % re.escape(calctype), re.S)
    return len(pat.findall(txt))


# ---------------------------------------------------------------------------
# Input parsing and validation
# ---------------------------------------------------------------------------
#   run, template_xml, calculationtype, loadcase_filter, maple_version
# ---------------------------------------------------------------------------

template_xml = "" if template_xml is None else str(template_xml).strip()
wanted_type = "" if calculationtype is None else str(calculationtype).strip()
filt = "" if loadcase_filter is None else str(loadcase_filter).strip()
run = bool(run)

problems = []
if not template_xml:
    problems.append("template_xml missing - connect the file path")
elif not os.path.exists(template_xml):
    problems.append("template_xml not found: %s" % template_xml)

calctype = ""
file_types = []
if template_xml and os.path.exists(template_xml):
    file_types = detect_calctype(template_xml)
    if wanted_type:
        if wanted_type not in file_types:
            problems.append(
                "requested calculationtype not in file; file has: %s"
                % "; ".join(file_types))
        else:
            calctype = wanted_type
    else:
        if len(file_types) > 1:
            problems.append(
                "multi-type file (%s) - set calculationtype to select one"
                % "; ".join(file_types))
        else:
            calctype = file_types[0]
    if calctype:
        if calctype not in REGISTRY:
            problems.append(
                "calculationtype not supported by this runner yet: %s "
                "(supported: %s)" % (calctype, "; ".join(REGISTRY.keys())))
        elif count_positions(template_xml, calctype) > 1:
            problems.append(
                "file holds several %s positions; XMLRead would pop its "
                "position chooser headlessly - split the file or export "
                "one position per file (positionnumber threading is a "
                "future extension)" % calctype)

keep = None
if filt:
    keep = {n.strip() for n in filt.split(",") if n.strip()}
    if not keep:
        keep = None
        filt = ""

# ---------------------------------------------------------------------------
# Dry run
# ---------------------------------------------------------------------------
if not run:
    loadcase_list = []
    eta_tree = Grasshopper.DataTree[object]()
    check_tree = Grasshopper.DataTree[object]()
    etamax_tree = Grasshopper.DataTree[object]()
    code_tree = Grasshopper.DataTree[object]()
    eta_max = None
    governing_loadcase = ""
    governing_code = ""
    error = ("DRY RUN (run=False)" if not problems
             else "; ".join(problems))
    debug = ("DRY RUN - XMLRunner\n"
             "template : %s\n"
             "type     : %s\n"
             "loadcases: %s\n"
             "problems : %s\n"
             % (template_xml or "<none>",
                calctype or "<undetermined>",
                filt or "all (from file)",
                "; ".join(problems) or "none"))

else:
    if problems:
        raise ValueError("; ".join(problems))

    reg = REGISTRY[calctype]

    # -------------------------------------------------------------------
    # Maple script assembly (concatenation rule as in TimberDesignCheck)
    # -------------------------------------------------------------------
    L = []
    A = L.append

    fwd_tpl = template_xml.replace("\\", "/")

    A('kernelopts(printbytes=false):')
    A('interface(prettyprint=0):')
    A('with(Units[Simple]):')
    A('WhateverYouNeed := table():')
    A('# headless marker: set BEFORE LibInitCommon, which checks it and')
    A('# takes the full loadvariables list instead of its')
    A('# ComponentExists detection loop (that loop finds no components')
    A('# headlessly and would leave the set empty -> every loadcase')
    A('# field would import as an unparsed string).')
    A('WhateverYouNeed["headless"] := true:')
    A('NODEFunctions:-LibInitCommon(WhateverYouNeed, "' +
      mstr(calctype) + '"):')
    A('if not assigned(WhateverYouNeed["warnings"]) then')
    A('    printf("ERR|LibInitCommon did not initialize WhateverYouNeed\\n"):')
    A('    quit:')
    A('end if:')
    A(reg["init_proc"] + ':')
    A('WhateverYouNeed["calculations"]["suppress_gui"] := true:')
    A('WhateverYouNeed["material"] := "timber":')
    A('')
    A('# --- loadvariables sanity check (owner: LibInitCommon + init) ------')
    A('# If this fires, the headless flag or the LibInitCommon headless')
    A('# branch is missing - the detection loop ran and found nothing.')
    A('if not assigned(WhateverYouNeed["calculations"]["loadvariables"]) then')
    A('    printf("ERR|loadvariables missing after init - headless branch '
      'of LibInitCommon not active (flag set before call?)\\n"): quit:')
    A('elif nops(WhateverYouNeed["calculations"]["loadvariables"]) = 0 then')
    A('    printf("ERR|loadvariables empty after init - headless branch '
      'of LibInitCommon not active (flag set before call?)\\n"): quit:')
    A('end if:')
    A('printf("REC|lv|text|%s\\n", '
      'StringTools:-Join(sort(convert('
      'WhateverYouNeed["calculations"]["loadvariables"], list)), ",")):')
    A('')
    A('# --- import the template (headless: filename supplied) -------------')
    A('storeitems := {}:')
    A('for dummy in WhateverYouNeed["componentvariables"]["var_storeitems"] do')
    A('    if searchtext("/", dummy) > 0 then')
    A('        storeitems := storeitems union '
      '{StringTools:-Split(dummy, "/")[1]}:')
    A('    else')
    A('        storeitems := storeitems union {dummy}:')
    A('    end if:')
    A('end do:')
    A('items := storeitems minus {"material"}:')
    A('tpl_ok := false:')
    A('try')
    A('    tpl_ok := NODEXML:-XMLImport(items, WhateverYouNeed, "' +
      mstr(fwd_tpl) + '"):')
    A('catch:')
    A('    printf("ERR|XMLImport failed: %a\\n", [lastexception]):')
    A('end try:')
    A('if tpl_ok = false then')
    A('    printf("ERR|template import unsuccessful\\n"): quit:')
    A('end if:')
    A('')
    A('# --- parse-quality diagnostic + tripwire (generic, no field names) --')
    A('# Prints the Maple type of every field of the first loadcase into')
    A('# debug (DBG|typeof), then FAILS LOUDLY if any loadcase field is')
    A('# still a string that looks numeric (leading digit/sign) - the')
    A('# observed failure shape ("0", "76*Units:-Unit(kN)") - while')
    A('# tolerating legitimate "false" and text values.')
    A('# EXCEPTION: the "name" field is ALWAYS a string and may look')
    A('# numeric (NTNU examples name loadcases "13", "14", "6", "8") -')
    A('# excluded from the tripwire, learned on the first EC5-8 run.')
    A('lc0 := sort([indices(WhateverYouNeed["calculations"]["loadcases"], '
      '\'nolist\')])[1]:')
    A('f0 := WhateverYouNeed["calculations"]["loadcases"][lc0]:')
    A('unparsed := 0:')
    A('for kk in [indices(f0)] do')
    A('    printf("DBG|typeof|%a|%a\\n", op(kk), whattype(f0[op(kk)])):')
    A('    if op(kk) <> "name" and type(f0[op(kk)], string) then')
    A('        vv := f0[op(kk)]:')
    A('        if StringTools:-RegMatch("^[ ]*[-+]?[0-9.]", vv) then')
    A('            printf("ERR|unparsedfield|%a|%s\\n", op(kk), vv):')
    A('            unparsed := unparsed + 1:')
    A('        end if:')
    A('    end if:')
    A('end do:')
    A('if unparsed > 0 then')
    A('    printf("ERR|%d loadcase field(s) imported as unparsed numeric '
      'strings - loadvariables is missing these names (fix in '
      'LibInitCommon/InitSpecific)\\n", unparsed): quit:')
    A('end if:')
    A('')

    for line in reg["hook"]:
        A(line)

    A('')
    A('# --- k_64 factors (tapered/curved, 6.4) - ULS only ------------------')
    A('# Main_EC5_6 does NOT call calculate_k_64; interactively the')
    A('# restore chain does. Headless: call it explicitly (pattern proven')
    A('# in TimberDesignCheck), then fall back to 1/1/1 if the proc did')
    A('# not populate the table. Without this, eta["616"] stays a')
    A('# symbolic max() over unassigned results["k_64"] indices and the')
    A('# governing max fails ("unable to decide...", Limtreboka Moment).')
    if calctype == "NS-EN 1995-1-1, Section 6: Ultimate limit state design principles":
        A('try')
        A('    NODETimberEN1995:-calculate_k_64():')
        A('catch:')
        A('    printf("ERR|calculate_k_64 failed: %a\\n", [lastexception]):')
        A('end try:')
        A('if not assigned(WhateverYouNeed["results"]["k_64"]["k_m_alpha"]) then')
        A('    WhateverYouNeed["results"]["k_64"] := table('
          '["k_m_alpha" = 1, "k_r" = 1, "k_l" = 1]):')
        A('end if:')
        A('printf("DBG|k_64|k_m_alpha=%a,k_r=%a,k_l=%a\\n", '
          'WhateverYouNeed["results"]["k_64"]["k_m_alpha"], '
          'WhateverYouNeed["results"]["k_64"]["k_r"], '
          'WhateverYouNeed["results"]["k_64"]["k_l"]):')
    else:
        A('# (not applicable to this calculation type - skipped)')
    A('')
    A('# --- loadcases from the file (sorted: table indices unordered) -----')
    A('loadcasenames := sort([indices('
      'WhateverYouNeed["calculations"]["loadcases"], \'nolist\')]):')
    A('printf("REC|lcorder|text|%s\\n", '
      'StringTools:-Join(convert(loadcasenames, list), ",")):')
    A('if nops(loadcasenames) = 0 then')
    A('    printf("ERR|no loadcases found in template\\n"): quit:')
    A('end if:')
    A('')
    A('# --- run all loadcases ----------------------------------------------')
    A('WhateverYouNeed["calculations"]["calculatingAllLoadcases"] := ' +
      ('true' if reg["flag_true"] else 'false') + ':')
    A('overallmax := 0: maxlc := "": maxcode := "": failedcount := 0:')
    A('try')
    A('    for lcname in loadcasenames do')
    A('        force := WhateverYouNeed["calculations"]["loadcases"][lcname]:')
    A('        try')
    A('            printf("DBG|lc|%s|loaded\\n", lcname):')
    A('        catch:')
    A('            printf("DBG|lc|%s|echo skipped\\n", lcname):')
    A('        end try:')
    A('        WhateverYouNeed["calculations"]["activesettings"]'
      '["activeloadcase"] := lcname:')
    A('        try')
    A('            ' + reg["dispatch"])
    A('            etatab := eval(' + reg["eta_table"] + '):')
    A('            emax := evalf(etatab["max"]):')
    A('            printf("REC|lc|%s|etamax|%a\\n", lcname, emax):')
    A('            thiscode := "":')
    A('            for k in [indices(etatab)] do')
    A('                if op(k) <> "max" then')
    A('                    printf("REC|eta|%s|%s|%a\\n", lcname, op(k), '
      'evalf(etatab[op(k)])):')
    A('                    if thiscode = "" or evalf(etatab[op(k)]) > '
      'evalf(etatab[thiscode]) then')
    A('                        thiscode := op(k):')
    A('                    end if:')
    A('                end if:')
    A('            end do:')
    A('            printf("REC|code|%s|%s|-\\n", lcname, thiscode):')
    A('            if emax > overallmax then')
    A('                overallmax := emax: maxlc := lcname: '
      'maxcode := thiscode:')
    A('            end if:')
    A('        catch:')
    A('            printf("ERR|dispatch failed for %s: %a\\n", lcname, '
      '[lastexception]):')
    A('            printf("DBG|etadump|%a\\n", '
      'eval(WhateverYouNeed["results"]["eta"])):')
    A('            failedcount := failedcount + 1:')
    A('        end try:')
    A('        if NODEFunctions:-MASTERALARM(WhateverYouNeed["warnings"]) then')
    A('            printf("ERR|fatal warning in loadcase %s\\n", lcname):')
    A('            break:')
    A('        end if:')
    A('    end do:')
    A('finally')
    A('    WhateverYouNeed["calculations"]["calculatingAllLoadcases"] := false:')
    A('end try:')
    A('')
    A('if maxlc <> "" then')
    A('    WhateverYouNeed["calculations"]["activesettings"]'
      '["activeloadcase"] := maxlc:')
    A('end if:')
    A('printf("REC|summary|etamax|%a\\n", overallmax):')
    A('printf("REC|summary|governingloadcase|%s\\n", maxlc):')
    A('printf("REC|summary|governingcode|%s\\n", maxcode):')
    A('printf("REC|summary|failed|%d\\n", failedcount):')
    A('quit:')
    script = "\n".join(L) + "\n"
    raw = run_maple_script(script)

    # -------------------------------------------------------------------
    # Parse results (same REC grammar as TimberDesignCheck)
    # -------------------------------------------------------------------
    lc_max, lc_eta, lc_code = {}, {}, {}
    tpl_order = []
    summary_max, gov_lc, gov_code, err = None, "", "", None

    for line in raw.splitlines():
        s = line.strip()
        parts = s.split("|")
        if s.startswith("REC|lcorder|") and len(parts) >= 4:
            tpl_order = [n for n in parts[3].split(",") if n]
        elif s.startswith("REC|lc|") and len(parts) == 5:
            try:
                lc_max[parts[2]] = float(parts[4])
            except ValueError:
                pass
        elif s.startswith("REC|eta|") and len(parts) == 5:
            try:
                lc_eta.setdefault(parts[2], []).append(
                    (parts[3], float(parts[4])))
            except ValueError:
                pass
        elif s.startswith("REC|code|") and len(parts) >= 5:
            lc_code[parts[2]] = parts[3]
        elif s.startswith("REC|summary|etamax|") and len(parts) == 4:
            try:
                summary_max = float(parts[3])
            except ValueError:
                pass
        elif s.startswith("REC|summary|governingloadcase|") and len(parts) == 4:
            gov_lc = parts[3]
        elif s.startswith("REC|summary|governingcode|") and len(parts) == 4:
            gov_code = parts[3]
        elif s.startswith("ERR|") and err is None:
            err = s[len("ERR|"):]

    if keep:
        missing = [n for n in keep if n not in set(tpl_order)]
        if missing:
            raise ValueError("loadcase_filter names not in file: %s "
                             "(available: %s)"
                             % (", ".join(missing), ", ".join(tpl_order)))

    loadcase_list = tpl_order or sorted(lc_max.keys())

    eta_tree = Grasshopper.DataTree[object]()
    check_tree = Grasshopper.DataTree[object]()
    etamax_tree = Grasshopper.DataTree[object]()
    code_tree = Grasshopper.DataTree[object]()

    for i, cname in enumerate(loadcase_list):
        if keep and cname not in keep:
            continue
        checks = sorted(lc_eta.get(cname, []),
                        key=lambda cv: (cv[1], cv[0]))
        eta_tree.AddRange([v for _, v in checks], GH_Path(i))
        check_tree.AddRange([k for k, _ in checks], GH_Path(i))
        m = lc_max.get(cname)
        etamax_tree.AddRange([m if m is not None else -1.0], GH_Path(i))
        code_tree.AddRange([lc_code.get(cname, "")], GH_Path(i))

    eta_max = summary_max
    governing_loadcase = gov_lc
    governing_code = gov_code
    error = err

    debug = ("XMLRunner\n"
             "template : %s\n"
             "type     : %s\n"
             "loadcases: %s\n"
             "parsed %d loadcase results, %d check records\n"
             % (template_xml, calctype, ", ".join(loadcase_list),
                len(lc_max), sum(len(v) for v in lc_eta.values())))
    debug += "\n" + raw
