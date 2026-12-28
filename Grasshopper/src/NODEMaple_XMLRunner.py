# SPDX-License-Identifier: LGPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details: https://www.gnu.org/licenses/lgpl-3.0.txt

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
#   template_xml     : text,    item access   - path to the XML export; a
#                        relative path starts at the folder of the
#                        saved Grasshopper file
#                        (mandatory when run=True)
#   calculationtype  : text,    item access   - "" (default) = use the
#                        file's single calculation type (auto);
#                        a SUPPORTED type = select that type when the file
#                        holds several calculation positions
#   loadcase_filter   : text,    item access   - "" = run all loadcases
#                        in the file; else comma-separated loadcase
#                        names to run (subset)
#   maple_version    : text,    item access   - Maple year, e.g. "2026";
#                        optional - empty = NODEMaple settings file
#                        (%APPDATA%\NODEMaple\settings.json), else the
#                        newest installed Maple
#
# OUTPUT BOXES (create as Grasshopper component parameters):
#   eta_max            : global maximum utilization over all cases
#   governing_loadcase : name of the governing loadcase
#   governing_code     : code of the governing case's governing check
#   loadcase_list      : list of names in calculation order (index key
#                         for the trees below)
#   etamax_tree        : max eta per loadcase (-1 if none)
#   code_tree          : governing check code per loadcase
#   eta_tree           : eta per executed check, sorted ascending
#                         (branch i = loadcase i; governing check =
#                         last item of a branch)
#   check_tree         : check code per eta - item i labels item i in
#                         eta_tree (616, 6.1.7, ... - no quotes)
#   error              : first ERR| message of the run, else the first
#                         warning that is an ERROR, or None
#   warnings           : warnings of the calculation, e.g. "Fastener too long"
#                         (list); also shown on the component. An ERROR means the
#                         result must not be used as it is
#   versions           : Maple version and installation, Eurocode
#                         generation and national annex, then one line
#                         per NODEMaple library: build time, Maple used
#                         to build, Git commit, workbook loaded
#   debug              : versions, header (inputs, parsed record counts) followed
#                         by the raw Maple output (incl. DBG|typeof
#                         parse-quality lines and DBG|etadump on
#                         per-loadcase failure)
#
# ARCHITECTURE (backlog #11a):
#   The Maple side is one call, NODEBridge:-RunXML(file, calculationtype),
#   in the Utils library (Tools/NODEBridge.mm). It starts the headless
#   session, imports the file, rebuilds the member data from the catalogue,
#   runs the loadcases and prints the REC|/ERR|/DBG| lines parsed below.
#   This script only validates the inputs, starts cmaple and parses the
#   output - so it rarely needs updating when the libraries change.
#
# Supported types: SUPPORTED below, mirroring NODEBridge:-Registry.
#   - NS-EN 1995-1-1, Section 6: ULS .... VALIDATED: Limtreboka examples
#   - NS-EN 1995-1-1, Section 8: Fasteners .. VALIDATED: NTNU C1 baseline
#     (max 1.8115, 62net 1.4927, loadcase 13)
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


def _maple_root(maple_version):
    """Maple installation to start (backlog #17): the maple_version input if
    connected, else "maple_version" in the NODEMaple settings file
    %APPDATA%\\NODEMaple\\settings.json, else the newest installed Maple.
    The MAPLE environment variable is not used: set to another version it
    mixes Maple versions. The started cmaple gets a matching MAPLE."""
    import glob, json
    v = "" if maple_version is None else str(maple_version).strip()
    src = "maple_version input"
    if not v:
        path = os.path.join(os.environ.get("APPDATA", ""), "NODEMaple", "settings.json")
        try:
            with open(path, encoding="utf-8-sig") as fh:
                v = str(json.load(fh).get("maple_version", "")).strip()
            src = "settings file " + path
        except (OSError, ValueError, AttributeError):
            v = ""
    if v:
        root = os.path.join(r"C:\Program Files", "Maple %s" % v)
        if not os.path.isfile(os.path.join(root, "bin.X86_64_WINDOWS", "cmaple.exe")):
            raise RuntimeError("Maple %s (from %s) is not installed: %s" % (v, src, root))
        return root
    found = sorted(glob.glob(r"C:\Program Files\Maple *\bin.X86_64_WINDOWS\cmaple.exe"))
    if not found:
        raise RuntimeError("No Maple installation found under C:\\Program Files")
    return os.path.dirname(os.path.dirname(found[-1]))


MAPLE_ROOT = _maple_root(maple_version)

MAPLE_PATH = os.path.join(MAPLE_ROOT, "bin.X86_64_WINDOWS", "cmaple.exe")


def version_lines(raw, maple_root):
    """Maple and NODEMaple library versions for the 'versions' output.

    Reads the REC|env lines NODEBridge:-Session prints first:
      REC|env|maple|<running Maple>
      REC|env|library|<lib>|<built>|<built with Maple>|<commit>|<workbook>
    and the settings of the calculation from NODEBridge:-RunLoadcases:
      REC|env|code|<Eurocode generation>|<national annex>
    raw=None (dry run) gives the Maple installation only."""
    maple, code, libs = None, [], []
    for s in (raw or "").splitlines():
        p = s.strip().split("|")
        if p[:3] == ["REC", "env", "maple"] and len(p) >= 4:
            maple = p[3]
        elif p[:3] == ["REC", "env", "code"] and len(p) >= 5:
            code = ["Design code: Eurocode generation %s, national annex %s"
                    % (p[3], p[4])]
        elif p[:3] == ["REC", "env", "library"] and len(p) >= 8:
            if p[4] == "no build stamp":
                libs.append("%s: no build stamp (rebuild the library)" % p[3])
            else:
                libs.append("%s: built %s with %s, commit %s, %s" % tuple(p[3:8]))
    if raw is None:
        return ["Maple: %s (not started - dry run)" % maple_root]
    out = ["Maple: %s (%s)" % (maple or "version not reported", maple_root)]
    if not libs:
        libs = ["libraries: no version information - NODELibrary.Utils.maple "
                "was built before the version stamp, rebuild it"]
    return out + code + libs


def _warn(msg):
    """Orange runtime message; the calculation goes on."""
    if "ghenv" in globals():
        ghenv.Component.AddRuntimeMessage(
            Grasshopper.Kernel.GH_RuntimeMessageLevel.Warning, msg)


def show_warnings(raw, err):
    """Warnings of the calculation -> (list of texts, error); each one is also
    shown as an orange runtime message. NODEBridge:-RunLoadcases prints
      REC|warn|<loadcase>|<level>: <text>   (each text once per run)
    An "ERROR: ..." also becomes the error if the run itself reported none."""
    found = [s.strip().split("|", 3)[3] for s in raw.splitlines()
             if s.strip().startswith("REC|warn|") and s.count("|") >= 3]
    for w in found:
        _warn(w)
    if err is None:
        err = next((w for w in found if w.startswith("ERROR")), None)
    return found, err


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
# Calculation types NODEBridge:-RunXML supports (NODEBridge:-Registry)
# ---------------------------------------------------------------------------

SUPPORTED = (
    "NS-EN 1995-1-1, Section 6: Ultimate limit state design principles",
    "NS-EN 1995-1-1, Section 8: Fasteners",
    "Timber beam with opening",
)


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


def from_canvas_folder(path):
    """Relative path -> full path, seen from the folder of the Grasshopper
    file; None if the Grasshopper file is not saved yet."""
    if os.path.isabs(path):
        return path
    doc = ghenv.Component.OnPingDocument()
    gh_file = doc.FilePath if doc is not None else None
    if not gh_file:
        return None
    return os.path.normpath(os.path.join(os.path.dirname(str(gh_file)), path))


# ---------------------------------------------------------------------------
# Input parsing and validation
# ---------------------------------------------------------------------------
#   run, template_xml, calculationtype, loadcase_filter, maple_version
# ---------------------------------------------------------------------------

template_xml = "" if template_xml is None else str(template_xml).strip().strip('"')
wanted_type = "" if calculationtype is None else str(calculationtype).strip()
filt = "" if loadcase_filter is None else str(loadcase_filter).strip()
run = bool(run)

problems = []
if not template_xml:
    problems.append("template_xml missing - connect the file path")
elif from_canvas_folder(template_xml) is None:
    problems.append("template_xml: save the Grasshopper file first - the "
                    "relative path %s starts at its folder" % template_xml)
    template_xml = ""
else:
    template_xml = from_canvas_folder(template_xml)
if template_xml and not os.path.exists(template_xml):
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
        if calctype not in SUPPORTED:
            problems.append(
                "calculationtype not supported by this runner yet: %s "
                "(supported: %s)" % (calctype, "; ".join(SUPPORTED)))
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
    warnings = []
    versions = version_lines(None, MAPLE_ROOT)
    debug = "\n".join(versions) + "\n\n" + ("DRY RUN - XMLRunner\n"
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

    # -------------------------------------------------------------------
    # Maple script: everything Maple-side lives in NODEBridge (Utils)
    # -------------------------------------------------------------------
    L = []
    A = L.append
    fwd_tpl = template_xml.replace("\\", "/")
    A('kernelopts(printbytes=false):')
    A('interface(prettyprint=0):')
    A('with(Units[Simple]):')
    A('if not type(NODEBridge, `module`) then')
    A('    printf("ERR|NODEBridge not found - rebuild NODELibrary.Utils.maple\\n"):')
    A('else')
    A('    NODEBridge:-RunXML("' + mstr(fwd_tpl) + '", "' + mstr(calctype) + '"):')
    A('end if:')
    A('quit:')
    script = "\n".join(L) + "\n"
    raw = run_maple_script(script)

    # -------------------------------------------------------------------
    # Parse results (same REC grammar as TimberDesignCheck)
    # -------------------------------------------------------------------
    lc_max, lc_eta, lc_code = {}, {}, {}
    tpl_order = []
    summary_max, gov_lc, gov_code, err = None, "", "", None
    buildup = None

    for line in raw.splitlines():
        s = line.strip()
        parts = s.split("|")
        if s.startswith("REC|lcorder|") and len(parts) >= 4:
            tpl_order = [n for n in parts[3:] if n]   # names separated by "|" (they may contain commas)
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
        elif s.startswith("REC|info|buildup|") and len(parts) >= 4:
            buildup = "|".join(parts[3:])
        elif s.startswith("ERR|") and err is None:
            err = s[len("ERR|"):]
    warnings, err = show_warnings(raw, err)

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
    if err is None and summary_max is None:
        err = "no result from Maple (no summary line) - see debug"
    error = err

    versions = version_lines(raw, MAPLE_ROOT)
    debug = "\n".join(versions) + "\n\n" + ("XMLRunner\n"
             "template : %s\n"
             "type     : %s\n"
             "loadcases: %s\n"
             "parsed %d loadcase results, %d check records\n"
             % (template_xml, calctype, ", ".join(loadcase_list),
                len(lc_max), sum(len(v) for v in lc_eta.values())))
    if buildup:                                  # Section 8: layers and total thickness
        debug += "buildup  : %s\n" % buildup
    debug += "\n" + raw
