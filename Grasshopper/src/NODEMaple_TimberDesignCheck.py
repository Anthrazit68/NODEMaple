# SPDX-License-Identifier: LGPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.  For more details:
# https://www.gnu.org/licenses/lgpl-3.0.txt

"""
NODEMaple_TimberDesignCheck (block components edition)

Executes the NS-EN 1995-1-1 section 6 ULS check for timber members:
The EC5_6 dispatch covers tension, compression, bending, shear, torsion 
and special construction types (6.4).

Consumes one JSON per worksheet input block (see
"NODEMaple Timber ULS.pdf" for the block definitions); each block
component has its own source file, Grasshopper/src/NODEMaple_<name>.py:

  project           <- NODEMaple_ProjectParameters   (MANDATORY)
  member            <- NODEMaple_TimberMemberData     (MANDATORY)
  loadcases         <- NODEMaple_LoadDefinition xN    (MANDATORY)
  buckling          <- NODEMaple_BeamBuckling        (OPTIONAL*)
  support_check     <- NODEMaple_SupportCheck         (OPTIONAL*)
  h_load_area       : [mm] number, direct input       (OPTIONAL*, 6.2.2;
                      replaces the former
                      NODEMaple_AngleCompression JSON component)
  tapered_curved    <- NODEMaple_TaperedCurved        (OPTIONAL)
  end_notch         <- NODEMaple_EndNotch             (OPTIONAL)

  * Optional in general, but REFUSED at run time when a loadcase
    actually triggers the corresponding check (6.1.5, 6.2.2, 6.3):
    no block/value, no calculation on default values.  A post-run
    tripwire re-verifies this against the returned results and
    raises if a check ran although its input was unconnected
    (dispatch-mirror drift guard).

Unconnected OPTIONAL blocks fall back to the defaults below; the
debug output lists "structure block defaults in use" so a result
computed on defaults is always identifiable.  The defaults exist
ONLY for loadcases that do not trigger the respective check.

FLATTEN all Item-access group inputs so this component runs ONCE.

Outputs per loadcase (branch i = loadcase i, order = input order):
  eta_tree    : eta per executed check, sorted by value ascending
                (governing check = last item in a branch)
  check_tree   : check code for each eta ("616" etc.)
  etamax_tree  : max eta of that loadcase
  code_tree    : governing check "<code> <description>" of that case

Defaults for optional blocks (matching the Limtreboka examples):
  buckling:          all lengths 0 m (-> dispatch may flag warnings)
  support_check:     type b, a=0, l=225 mm, l1=7500 mm
  h_load_area:       0 -> section height is used
  tapered_curved:    prismatic ("-"), all values 0
  end_notch:         not notched, h_ef=80, l_incl=100 mm, x=0

Input:
  xml_input         : optional: existing NODEMaple .xml file (section 6,
                      one position) to calculate instead of the connected
                      design inputs.  The other design inputs (project ...
                      end_notch) are then ignored with a warning; all
                      blocks come from the file.  The file is only read;
                      write_file is ignored.  A relative path starts at
                      the folder of the saved Grasshopper file.
                      Empty = use the design inputs
  project           : JSON from NODEMaple_ProjectParameters (mandatory)
  member            : JSON from NODEMaple_TimberMemberData (mandatory)
  loadcases         : JSON strings from NODEMaple_LoadDefinition
                      xN (mandatory; flattened list)
  buckling          : JSON from NODEMaple_BeamBuckling (optional,
                      refused when a loadcase needs buckling lengths)
  support_check     : JSON from NODEMaple_SupportCheck (optional,
                      refused when a loadcase computes 6.1.5)
  h_load_area       : [mm] load-area height h_alpha (= h / cos(alpha))
                      for 6.2.2, plain number (optional; refused when
                      a loadcase computes 6.2.2; 0/unconnected ->
                      section height, only valid for non-triggering
                      loadcases)
  tapered_curved    : JSON from NODEMaple_TaperedCurved (optional, 6.4)
  end_notch         : JSON from NODEMaple_EndNotch (optional, 6.5.2)
  xml_path          : target .xml file for the NODEMaple export
                      (mandatory when run=True and write_file=True;
                      ignored when write_file=False)
  write_file        : True -> export the .xml file to xml_path at the
                      end of a successful run, overwriting an
                      existing file with the same name.  An existing
                      file is deleted BEFORE the run starts, so a
                      failed run cannot leave a stale file behind.
                      False -> no XML export at all (the calculation
                      and its outputs run as usual).
  run               : True -> execute (spawn cmaple, calculate, export);
                      False -> dry run: validate and echo inputs in
                      debug without spawning Maple
  maple_version     : Maple year, e.g. "2026"; optional - empty =
                      NODEMaple settings file (%APPDATA%\\NODEMaple\\
                      settings.json), else the newest installed Maple

Output:
  eta_max            : global maximum utilization over all cases
  governing_loadcase : name of the governing loadcase
  governing_code     : code of the governing case's governing check
  loadcase_list      : names in calculation order (index key for
                       the trees below)
  etamax_tree        : max eta per loadcase (-1 if none)
  code_tree          : governing check "<code> <description>"
                       per loadcase
  eta_tree           : eta per executed check, sorted by value
                       ascending (branch i = loadcase i; governing
                       check = last item of a branch)
  check_tree         : check code per eta - item i labels item i
                       in eta_tree (616, 6.1.7, ... - no quotes)
  error              : first ERR| message of the run, else the first
                       warning that is an ERROR, or None
  warnings           : warnings of the calculation (list); also shown
                       on the component. An ERROR means the result
                       must not be used as it is
  saved              : True if the XML file was written
                       (always False when write_file=False)
  versions           : Maple version and installation, then one line
                       per NODEMaple library: build time, Maple used
                       to build, Git commit, workbook loaded
  debug              : versions, header (inputs, blocks in use/on defaults,
                       parsed record counts, force echoes) followed
                       by the raw Maple output

CONSTRUCTION RULE (supersedes the old percent rule):
  Script lines are built with STRING CONCATENATION only. Python
  %-formatting is BANNED inside the A(...) script assembly, because
  mixing Python format specifiers with Maple printf specifiers on
  one line caused three separate bugs. Concatenation needs no
  doubling: every % sign written in a concatenated line reaches
  Maple exactly as written, single.
  Exception: lines with NO % sign at all may use % formatting.
  (The REC|saved line also switched to concatenation.)
Protocol is ASCII-only; mstr() transliterates as a safety net.
"""

import os
import json
import shutil
import subprocess
import tempfile
import Grasshopper
from Grasshopper.Kernel.Data import GH_Path

# ---------------------------------------------------------------------------
# ASCII transliteration (safety net; group components also apply it)
# ---------------------------------------------------------------------------

TRANSLATE = {
    "å": "a", "ø": "o", "æ": "ae", "Å": "A", "Ø": "O", "Æ": "AE",
    "ä": "a", "ö": "o", "ü": "u", "Ä": "A", "Ö": "O", "Ü": "U",
    "é": "e", "è": "e", "ê": "e", "É": "E",
    "ñ": "n", "Ñ": "N", "ç": "c", "Ç": "C",
}


def ascii_safe(s):
    return "".join(TRANSLATE.get(ch, ch) for ch in s)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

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

CALCULATIONTYPE = "NS-EN 1995-1-1, Section 6: Ultimate limit state design principles"
CALCULATIONTYPE_SHORT = "Eurocode 5 part 1-1 ULS"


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
    """Run a Maple script in a fresh cmaple process and return its output.

    Each run gets a fresh process: if the batch dies, its state (including
    the calculatingAllLoadcases flag) dies with it.  What must NOT survive
    is the process itself - on timeout the child is killed and reaped, and
    the partial output tail is surfaced in the error message.
    """
    env = dict(os.environ)
    env["MAPLE"] = MAPLE_ROOT
    env["PATH"] = os.path.join(MAPLE_ROOT, "bin.X86_64_WINDOWS") + \
        os.pathsep + env.get("PATH", "")

    proc = subprocess.Popen(
        [MAPLE_PATH, "-q"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True,
        cwd=os.path.join(MAPLE_ROOT, "bin.X86_64_WINDOWS"),
        env=env,
        creationflags=subprocess.CREATE_NO_WINDOW)

    try:
        out, _ = proc.communicate(input=script, timeout=timeout)
    except subprocess.TimeoutExpired:
        # never leave an orphaned cmaple running: kill, reap, report
        proc.kill()
        try:
            out, _ = proc.communicate()
        except Exception:
            out = ""
        tail = out[-2000:] if out else ""
        raise RuntimeError(
            "cmaple did not finish within %s s (batch aborted). "
            "Partial output tail:\n%s" % (timeout, tail))
    return out


def mstr(s):
    """Python string -> safe Maple string literal (ASCII-safe)."""
    s = "" if s is None else str(s).strip().replace("|", "/")
    s = ascii_safe(s)
    return s.replace("\\", "\\\\").replace('"', '\\"')


def mnum(v, unit=None):
    """Python number -> Maple literal, with unit attached when given."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = 0.0
    if v == 0.0:
        return "0"
    if unit:
        return "%.10g*Unit(%s)" % (v, unit)
    return "%.10g" % v


def _flatten(v):
    """Item/List-access input: unwrap tree/list into a flat list."""
    if v is None:
        return []
    if hasattr(v, "Branches"):
        out = []
        for br in v.Branches:
            out.extend(x for x in br)
        return out
    if isinstance(v, (list, tuple)):
        out = []
        for x in v:
            if isinstance(x, (list, tuple)):
                out.extend(x)
            else:
                out.append(x)
        return out
    return [v]


def _parse_json(value, label):
    """Parse one group-component JSON; empty/None -> {} (block absent)."""
    if value is None:
        return {}
    txt = str(value).strip()
    if not txt:
        return {}
    try:
        return json.loads(txt)
    except (ValueError, TypeError):
        raise ValueError("%s input is not valid JSON" % label)


def _fail(msg):
    raise ValueError(msg)


def from_canvas_folder(path):
    """Relative path -> full path, seen from the folder of the Grasshopper file."""
    import os
    if os.path.isabs(path):
        return path
    doc = ghenv.Component.OnPingDocument()
    gh_file = doc.FilePath if doc is not None else None
    if not gh_file:
        _fail("xml_input: save the Grasshopper file first - the relative path %s "
              "starts at its folder" % path)
    return os.path.normpath(os.path.join(os.path.dirname(str(gh_file)), path))


def read_xml_input(path):
    """Check an existing NODEMaple XML file -> (text, loadcase names in file
    order). Stops with a message if this runner cannot calculate the file."""
    import os
    import xml.etree.ElementTree as ET
    if not os.path.isfile(path):
        _fail("xml_input: file not found: %s" % path)
    try:
        with open(path, "rb") as fh:
            data = fh.read()
        root = ET.fromstring(data)
    except (OSError, ET.ParseError) as e:
        _fail("xml_input: cannot read %s: %s" % (path, e))
    # a position is a calculation element with loadcases (the outer
    # calculation element only groups the positions of one type)
    pos = [c for c in root.iter("calculation") if c.find("loadcases") is not None]
    mine = [c for c in pos if c.get("calculationtype") == CALCULATIONTYPE]
    if not mine:
        found = sorted(set(c.get("calculationtype") or "?" for c in pos))
        _fail("xml_input: this runner calculates \"%s\"; the file has: %s"
              % (CALCULATIONTYPE, "; ".join(found) or "no calculation"))
    if len(mine) > 1:
        _fail("xml_input: the file has %d positions (%s) - export one "
              "position per file" % (len(mine), ", ".join(c.get("positionnumber") or "?" for c in mine)))
    names = [lc.get("name") for lc in mine[0].find("loadcases").findall("loadcase")]
    if not names:
        _fail("xml_input: the file has no loadcases")
    return data.decode("utf-8", "replace"), names


# ---------------------------------------------------------------------------
# xml_input: calculate an existing XML file instead of the design inputs
# ---------------------------------------------------------------------------

# globals(): a component without this input still works
xml_input = globals().get("xml_input")
xml_input = "" if xml_input is None else str(xml_input).strip().strip('"')
xml_names = []
if xml_input:
    ignored = [n for n, v in (("project", project), ("member", member),
               ("loadcases", loadcases), ("buckling", buckling),
               ("support_check", support_check), ("h_load_area", h_load_area),
               ("tapered_curved", tapered_curved), ("end_notch", end_notch))
               if any(x is not None and str(x).strip() for x in _flatten(v))]
    if ignored:
        _warn("xml_input is connected: the file is calculated, these inputs "
              "are ignored: " + ", ".join(ignored))
    if write_file:       # never delete or overwrite: xml_path may be the input
        _warn("write_file ignored: xml_input is already an XML file")
    write_file = False
    xml_input = from_canvas_folder(xml_input)
    xml_text, xml_names = read_xml_input(xml_input)
    project = member = loadcases = buckling = support_check = None
    h_load_area = tapered_curved = end_notch = None

# ---------------------------------------------------------------------------
# Parse group inputs (JSON) - clear errors instead of silent zeros
# ---------------------------------------------------------------------------

P = _parse_json(project, "project")
for k in ("project_number", "project_title", "client",
          "position_number", "position_text"):
    P.setdefault(k, "")
P["generation"] = str(P.get("generation") or "1")
P["national_annex"] = str(P.get("national_annex") or "NO")

M = _parse_json(member, "member")
material_name = str(M.get("material_name", "")).strip()
section_name = str(M.get("section_name", "")).strip()

BK = _parse_json(buckling, "buckling")
def _bk(k):
    try:
        return float(BK.get(k, 0.0))
    except (TypeError, ValueError):
        return 0.0

SC = _parse_json(support_check, "support_check")
def _sc(k, d):
    v = SC.get(k, d)
    try:
        return float(v)
    except (TypeError, ValueError):
        return d
sc_type = str(SC.get("type", "b")).strip() or "b"

# 6.2.2 load-area height: direct scalar input (formerly the
# NODEMaple_AngleCompression JSON component, which was pure plumbing)
try:
    ac_h = float(h_load_area) if h_load_area is not None else 0.0
except (TypeError, ValueError):
    ac_h = 0.0

TC = _parse_json(tapered_curved, "tapered_curved")
tc_ct = str(TC.get("construction_type", "-")).strip() or "-"
tc_N = str(TC.get("tapered_N", "false")).strip() or "false"
def _tc(k):
    try:
        return float(TC.get(k, 0.0))
    except (TypeError, ValueError):
        return 0.0

EN = _parse_json(end_notch, "end_notch")
en_notched = str(EN.get("endnotched", "false")).strip() or "false"
en_type = str(EN.get("notch_type", "6.11(b)")).strip() or "6.11(b)"
def _en(k, d):
    try:
        return float(EN.get(k, d))
    except (TypeError, ValueError):
        return d

# block sources for the DBG|block| echoes
src_buckling = "buckling" if BK else "default"
src_615 = "support_check" if SC else "default"
src_622 = "h_load_area" if ac_h > 0 else "default_section_h"
src_64 = "tapered_curved" if TC else "default_prismatic"
src_652 = "end_notch" if EN else "default"

blocks_defaults = []
if not BK:
    blocks_defaults.append("buckling (lengths -> 0)")
if not SC:
    blocks_defaults.append("support_check (type b, 0/225/7500)")
if ac_h <= 0:
    blocks_defaults.append("h_load_area (h -> section h)")
if not TC:
    blocks_defaults.append("tapered_curved (prismatic)")
if not EN:
    blocks_defaults.append("end_notch (not notched)")

# loadcases
cases = []
for item in _flatten(loadcases):
    try:
        r = json.loads(item) if not isinstance(item, dict) else item
    except (ValueError, TypeError):
        raise ValueError("loadcases input contains invalid JSON: %r" % item)
    vals = []
    for k in ("alpha", "F_xd", "M_yd", "M_zd", "V_yd", "V_zd", "M_td"):
        try:
            vals.append(float(r.get(k, 0.0)))
        except (TypeError, ValueError):
            vals.append(0.0)
    cases.append((str(r.get("name", "LC")).strip() or "LC", vals))

if xml_input:
    cases = [(n, [0.0] * 7) for n in xml_names]     # names only, forces are in the file

xml_path = "" if xml_path is None else str(xml_path).strip()
write_file = bool(write_file)
run = bool(run)

# ---------------------------------------------------------------------------
# Validation & dry-run mode
# ---------------------------------------------------------------------------

# Dispatch-exact trigger conditions, mirrored from Main_EC5_6:
#   6.1.5 compression perpendicular to the grain:
#       alpha = 90 deg and F_xd <= 0
#   6.2.2 compression at an angle to the grain:
#       0 < alpha < 90 deg and F_xd <= 0 and M_yd = 0 and M_zd = 0
# (v = (alpha_deg, F_xd, M_yd, M_zd, V_yd, V_zd, M_td))
def _triggers_615(v):
    return v[0] == 90.0 and v[1] <= 0.0

def _triggers_622(v):
    return 0.0 < v[0] < 90.0 and v[1] <= 0.0 and v[2] == 0.0 and v[3] == 0.0


def _validate():
    msgs = []
    if not material_name:
        msgs.append("member: material_name missing - connect "
                    "NODEMaple_TimberMemberData")
    if not section_name:
        msgs.append("member: section_name missing - connect "
                    "NODEMaple_TimberMemberData")
    if not cases:
        msgs.append("loadcases: none - connect at least one "
                    "NODEMaple_LoadDefinition")
    if write_file and not xml_path:
        msgs.append("xml_path missing (required because write_file=True)")
    # 6.1.5 support check needs real bearing geometry: refuse to run
    # it on the Limtreboka placeholder defaults. Trigger condition is
    # the library's own dispatch condition (alpha = 90 deg, F_xd <= 0),
    # not a heuristic proxy.
    if not SC and cases and any(_triggers_615(v) for _, v in cases):
        msgs.append("support_check: MISSING - a loadcase computes 6.1.5 "
                    "(compression perpendicular to the grain: alpha = 90 "
                    "deg, F_xd <= 0). Connect NODEMaple_SupportCheck with "
                    "the bearing geometry (type a/b, a, l, l1). Calculating "
                    "6.1.5 on Limtreboka example values is refused.")
    # 6.2.2 angled compression needs the user-defined load-area height:
    # h -> section height would silently change the result (confirmed
    # on example 8: eta 0.91 worksheet vs 0.36 headless on defaults).
    # Trigger condition is the library's own dispatch condition
    # (0 < alpha < 90 deg, F_xd <= 0, no moments).
    if ac_h <= 0 and cases and any(_triggers_622(v) for _, v in cases):
        msgs.append("h_load_area: MISSING - a loadcase computes 6.2.2 "
                    "(compression at an angle to the grain: 0 < alpha < 90 "
                    "deg, F_xd <= 0, no moments). Connect the h_load_area "
                    "input (load-area height h_alpha = h / cos(alpha), mm). "
                    "Calculating 6.2.2 on the section-height default is "
                    "refused.")
    # 6.3 buckling/slenderness needs real buckling lengths: zero
    # lengths silently yield k_crit = 1 / k_c = 1 - the only
    # result-changing default that is UNCONSERVATIVE. Refuse when
    # any loadcase dispatches into 6.3 territory (any moment, or
    # compressive axial force) without the buckling block.
    def _needs_buckling(v):
        # F_xd <= 0, not < 0: with F_xd = 0 the library's dispatch
        # routes through EC5_63 (combined checks) as well - confirmed
        # empirically 2026-11-26, pure-shear loadcase died at
        # "EC5_63, division by zero" with lengths 0. Pure tension
        # (F_xd > 0, no moments) bypasses EC5_63 and needs no block.
        return v[1] <= 0.0 or v[2] != 0.0 or v[3] != 0.0
    if not BK and cases and any(_needs_buckling(v) for _, v in cases):
        msgs.append("buckling: MISSING - a loadcase has bending or "
                    "compressive axial force which triggers the 6.3 "
                    "checks. Without buckling lengths the library "
                    "computes k_crit = 1 / k_c = 1 (no lateral-"
                    "torsional buckling, no slenderness reduction) - "
                    "an unconservative default. Connect "
                    "NODEMaple_BeamBuckling (l_ky, l_kz, l_efy, l_efz).")
    # 6.5.2: notched beams need the notch geometry - the library's own
    # check (h_ef > 0, l_incl >= 0) must not surface as a headless
    # popup. Refuse here so the error names the component and the
    # missing wire. Mirror of EC5_652's validation.
    if en_notched == "true" and _en("h_ef", 0.0) <= 0.0:
        msgs.append("end_notch: endnotched=true but h_ef <= 0 - connect "
                    "the h_ef input of NODEMaple_EndNotch (remaining "
                    "height at the notch, mm). The library refuses "
                    "h_ef > 0 validation otherwise.")
    if en_notched == "true" and _en("l_incl", 0.0) < 0.0:
        msgs.append("end_notch: endnotched=true but l_incl < 0 - "
                    "invalid notch geometry (l_incl, mm)")
    return msgs

problems = [] if xml_input else _validate()     # the file holds all blocks

if not run:
    loadcase_list = [n for n, _ in cases]
    eta_tree = Grasshopper.DataTree[object]()
    check_tree = Grasshopper.DataTree[object]()
    etamax_tree = Grasshopper.DataTree[object]()
    code_tree = Grasshopper.DataTree[object]()
    eta_max = None
    governing_loadcase = ""
    governing_code = ""
    saved_flag = False
    error = "DRY RUN (run=False)" if not problems else "; ".join(problems)
    warnings = []
    versions = version_lines(None, MAPLE_ROOT)
    debug = "\n".join(versions) + "\n\n" + ("DRY RUN - inputs parsed:\n"
             "material : %s\nsection  : %s\n"
             "loadcases: %s\nxml_path : %s (write_file=%s)\n"
             "h_load_area: %s\n"
             "blocks in use     : %s\n"
             "blocks on defaults: %s\nproblems : %s\n"
             % (material_name, section_name,
                ", ".join("%s %s" % (n, v) for n, v in cases),
                xml_path or "<none>", write_file,
                ac_h if ac_h > 0 else "default (section h)",
                ", ".join([s for s in (src_buckling, src_615,
                                       "h_load_area" if ac_h > 0 else "",
                                       src_64, src_652)
                           if s and not s.startswith("default")]) or "none",
                "; ".join(blocks_defaults) or "none",
                "; ".join(problems) or "none"))
    if xml_input:
        debug = "\n".join(versions) + "\n\nDRY RUN - xml_input: " + xml_input + \
            "\nloadcases: " + ", ".join(loadcase_list) + "\n\n" + xml_text
else:
    if problems:
        raise ValueError("; ".join(problems))

    # write_file=True: delete an existing target BEFORE the run, so a
    # failed run cannot leave a stale file behind that looks current.
    if write_file and xml_path and os.path.exists(xml_path):
        try:
            os.remove(xml_path)
        except OSError:
            pass

    # -----------------------------------------------------------------------
    # Maple script assembly - CONCATENATION ONLY inside A(...) lines
    # (see docstring CONSTRUCTION RULE). No Python % formatting on
    # lines that contain Maple printf specifiers.
    # -----------------------------------------------------------------------

    L = []
    A = L.append

    A('kernelopts(printbytes=false):')
    A('interface(prettyprint=0):')
    A('with(Units[Simple]):')
    A('if not type(NODEBridge, `module`) then')
    A('    printf("ERR|NODEBridge not found - rebuild NODELibrary.Utils.maple\\n"):')
    A('    quit:')
    A('end if:')
    A('')
    A('# --- headless session (NODEBridge, Utils library) ----------------------')
    A('try')
    A('    NODEBridge:-Session("' + mstr(CALCULATIONTYPE) + '"):')
    A('catch:')
    A('    printf("ERR|%s\\n", StringTools:-FormatMessage(lastexception[2..-1])):')
    A('    quit:')
    A('end try:')
    A('WhateverYouNeed["calculations"]["calculationtype_short"] := "' +
      mstr(CALCULATIONTYPE_SHORT) + '":')
    A('WhateverYouNeed["calculations"]["activesettings"]["generation"] := "' +
      mstr(P["generation"]) + '":')
    A('WhateverYouNeed["calculations"]["activesettings"]["national_annex"] := "' +
      mstr(P["national_annex"]) + '":')
    A('')
    A('# --- project and position metadata ------------------------------------')
    A('WhateverYouNeed["projectdata"] := table([')
    A('    "projectnumber" = "' + mstr(P["project_number"]) + '",')
    A('    "projecttitle"  = "' + mstr(P["project_title"]) + '",')
    A('    "client"        = "' + mstr(P["client"]) + '"')
    A(']):')
    A('WhateverYouNeed["calculations"]["positionnumber"] := "' +
      mstr(P["position_number"]) + '":')
    A('WhateverYouNeed["calculations"]["positiontitle"] := "' +
      mstr(P["position_text"]) + '":')
    A('WhateverYouNeed["calculations"]["loadvariables"] := {"alpha", '
      '"F_xGk", "F_xQk", "F_xd", "V_yGk", "V_yQk", "V_yd", "V_zGk", "V_zQk", '
      '"V_zd", "M_yGk", "M_yQk", "M_yd", "M_zGk", "M_zQk", "M_zd", "M_tGk", '
      '"M_tQk", "M_td"}:')
    A('')
    A('# --- active material and section --------------------------------------')
    A('try')
    A('    NODEBridge:-SetMember("' + mstr(material_name) + '", "' +
      mstr(section_name) + '"):')
    A('catch:')
    A('    printf("ERR|%s\\n", StringTools:-FormatMessage(lastexception[2..-1])):')
    A('    quit:')
    A('end try:')
    A('')
    A('# --- structure blocks --------------------------------------------------')
    A('structure := WhateverYouNeed["calculations"]["structure"]:')

    # 6.4 tapered / curved (prismatic defaults when block absent)
    a_64 = mnum(_tc("alpha_ap"), "degrees") if _tc("alpha_ap") else "0"
    r_64 = mnum(_tc("r_in"), "'m'") if _tc("r_in") else "0"
    l_64 = mnum(_tc("l_curve"), "'m'") if _tc("l_curve") else "0"
    t_64 = mnum(_tc("t_lam"), "mm") if _tc("t_lam") else "0"
    A('structure["code_64"] := table(')
    A('    ["ConstructionType" = "' + mstr(tc_ct) + '", '
      '"alpha_ap" = ' + a_64 + ', "tapered_N" = "' + tc_N + '", '
      '"r_in" = ' + r_64 + ', "l_curve" = ' + l_64 + ', '
      '"t_lam" = ' + t_64 + ']):')
    A('printf("DBG|block|code_64|' + src_64 + '\\n"):')

    # buckling lengths
    A('structure["buckling"] := table([')
    A('    "l_ky"  = ' + mnum(_bk("l_ky"), "'m'") + ',')
    A('    "l_kz"  = ' + mnum(_bk("l_kz"), "'m'") + ',')
    A('    "l_efy" = ' + mnum(_bk("l_efy"), "'m'") + ',')
    A('    "l_efz" = ' + mnum(_bk("l_efz"), "'m'"))
    A(']):')
    A('printf("DBG|block|buckling|' + src_buckling + '\\n"):')

    # 6.1.5 support check
    a_615 = mnum(_sc("a", 0.0), "mm") if _sc("a", 0.0) else "0"
    l_615 = mnum(_sc("l", 225.0), "mm") if _sc("l", 225.0) else "0"
    l1_615 = mnum(_sc("l1", 7500.0), "mm") if _sc("l1", 7500.0) else "0"
    A('structure["code_615"] := table(["type_615" = "' + mstr(sc_type) +
      '", "a_615" = ' + a_615 + ', "l_615" = ' + l_615 +
      ', "l1_615" = ' + l1_615 + ']):')
    A('printf("DBG|block|code_615|' + src_615 + '\\n"):')

    # 6.2.2 compression at an angle: h from direct input, else section
    # height (h_load_area replaces the former JSON wrapper component)
    h_622 = mnum(ac_h) if ac_h else "0"
    A('structure["code_622"] := table(["h_622" = if %g > 0 then %s*Unit(mm) '
      'else eval(WhateverYouNeed["sectiondata"]["h"]) end if]):'
      % (ac_h, h_622))
    A('printf("DBG|block|code_622|' + src_622 + '\\n"):')

    # 6.5.2 end notch
    hef_652 = mnum(_en("h_ef", 80.0), "mm") if _en("h_ef", 80.0) else "0"
    lincl_652 = mnum(_en("l_incl", 100.0), "mm") if _en("l_incl", 100.0) else "0"
    x_652 = mnum(_en("x", 0.0), "mm") if _en("x", 0.0) else "0"
    A('structure["code_652"] := table(["endnotched" = "' + en_notched +
      '", "endnotchedType" = "' + mstr(en_type) + '", "h_ef" = ' + hef_652 +
      ', "l_incl" = ' + lincl_652 + ', "x_652" = ' + x_652 + ']):')
    A('printf("DBG|block|code_652|' + src_652 + '\\n"):')
    A('')
    # k_64 factors (6.4): computed by Main_EC5_6 itself (backlog #10)
    A('# --- loadcases --------------------------------------------------------')

    for cname, vals in cases:
        alpha, fxd, myd, mzd, vyd, vzd, mtd = vals
        a_s = "0" if alpha == 0 else "%.10g*Unit(degrees)" % alpha
        A('lc := table([')
        A('    "name"   = "' + mstr(cname) + '",')
        A('    "alpha"  = ' + a_s + ',')
        A('    "F_xGk"  = "false", "F_xQk" = "false", "F_xd"  = ' +
          mnum(fxd, "kN") + ',')
        A('    "M_yGk"  = "false", "M_yQk" = "false", "M_yd"  = ' +
          mnum(myd, "'kN*m'") + ',')
        A('    "M_zGk"  = "false", "M_zQk" = "false", "M_zd"  = ' +
          mnum(mzd, "'kN*m'") + ',')
        A('    "V_yGk"  = "false", "V_yQk" = "false", "V_yd"  = ' +
          mnum(vyd, "kN") + ',')
        A('    "V_zGk"  = "false", "V_zQk" = "false", "V_zd"  = ' +
          mnum(vzd, "kN") + ',')
        A('    "M_tGk"  = "false", "M_tQk" = "false", "M_td"  = ' +
          mnum(mtd, "'kN*m'"))
        A(']):')
        A('WhateverYouNeed["calculations"]["loadcases"]["' + mstr(cname) +
          '"] := eval(lc):')
        A('')

    names_str = ", ".join('"' + mstr(c) + '"' for c, _ in cases)
    A('loadcasenames := [' + names_str + ']:')
    A('')
    A('# --- run all loadcases (NODEBridge: loop, REC lines, governing) ------')
    A('failedcount := nops(loadcasenames):')
    A('try')
    A('    failedcount := NODEBridge:-RunLoadcases(loadcasenames):')
    A('catch:')
    A('    printf("ERR|%s\\n", StringTools:-FormatMessage(lastexception[2..-1])):')
    A('end try:')
    A('')

    if write_file:
        fwd_xml_path = xml_path.replace("\\", "/")
        A('# --- save to XML (write_file=True) ------------------------------------')
        A('if failedcount < nops(loadcasenames) then')
        A('    try')
        A('        NODEBridge:-ExportXML("' + mstr(fwd_xml_path) + '"):')
        A('    catch:')
        A('        printf("ERR|XML export failed: %a\\n", [lastexception]):')
        A('    end try:')
        A('end if:')
    else:
        A('# --- XML export suppressed (write_file=False) --------------------------')

    A('quit:')
    script = "\n".join(L) + "\n"
    if xml_input:
        # the file replaces the script of the design inputs. Run on a copy:
        # the import writes a .log file beside the file
        fd, tmp = tempfile.mkstemp(prefix="NODEMaple_design_", suffix=".xml")
        os.close(fd)
        try:
            shutil.copyfile(xml_input, tmp)
            raw = run_maple_script("\n".join([
                'kernelopts(printbytes=false):', 'interface(prettyprint=0):',
                'with(Units[Simple]):',
                'if not type(NODEBridge, `module`) then',
                '    printf("ERR|NODEBridge not found - rebuild NODELibrary.Utils.maple\\n"):',
                'else',
                '    NODEBridge:-RunXML("' + mstr(tmp.replace("\\", "/")) + '", "' +
                mstr(CALCULATIONTYPE) + '"):',
                'end if:', 'quit:', '']))
        finally:
            for f in (tmp, tmp[:-4] + ".log"):
                try:
                    os.remove(f)
                except OSError:
                    pass
    else:
        raw = run_maple_script(script)

    # -----------------------------------------------------------------------
    # Parse results
    # -----------------------------------------------------------------------

    lc_max = {}
    lc_eta = {}      # {name: [(check, value), ...]}
    lc_code = {}
    lc_echo = {}
    blk_echo = {}
    summary_max = None
    gov_lc = ""
    gov_code = ""
    saved = False
    err = None

    for line in raw.splitlines():
        s = line.strip()
        parts = s.split("|")
        if s.startswith("DBG|block|") and len(parts) >= 4:
            blk_echo[parts[2]] = "|".join(parts[3:])
        elif s.startswith("DBG|lc|") and len(parts) >= 4:
            lc_echo[parts[2]] = parts[3]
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
        elif s.startswith("REC|usedcode|") and len(parts) >= 5:
            lc_code[parts[2]] = (parts[3], parts[4])
        elif s.startswith("REC|summary|etamax|") and len(parts) == 4:
            try:
                summary_max = float(parts[3])
            except ValueError:
                pass
        elif s.startswith("REC|summary|governingloadcase|") and len(parts) == 4:
            gov_lc = parts[3]
        elif s.startswith("REC|summary|governingusedcode|") and len(parts) == 4:
            gov_code = parts[3]
        elif s.startswith("REC|saved|"):
            saved = True
        elif s.startswith("ERR|") and err is None:
            err = s[len("ERR|"):]
    warnings, err = show_warnings(raw, err)

    # -----------------------------------------------------------------------
    # Post-run tripwire: a check may only appear in the results if its
    # input was connected. This is the second line of defence behind
    # the dispatch-exact validation above: if the library's dispatch
    # ever drifts from the mirrored trigger conditions, a check could
    # silently run on Limtreboka/default values. The tripwire turns
    # that silent result change into a hard error.
    # -----------------------------------------------------------------------
    forbidden = []
    if not SC:
        forbidden.append(("615", "support_check (NODEMaple_SupportCheck)"))
    if ac_h <= 0:
        forbidden.append(("622", "h_load_area input"))
    if not BK:
        # every check routed through EC5_63 / buckling territory
        # (6.1.4 via EC5_63, 6.1.6 via EC5_63, and the 6.3 checks)
        for code in ("614", "616", "619", "623", "624", "633"):
            forbidden.append((code, "buckling (NODEMaple_BeamBuckling)"))

    offenders = []
    for cname, checks in lc_eta.items():
        for code, _val in checks:
            for fcode, block in forbidden:
                if code == fcode:
                    offenders.append("%s: check %s ran although %s was "
                                     "not connected" % (cname, code, block))
    if offenders and not xml_input:      # an XML file holds all blocks
        raise ValueError(
            "Dispatch mirror drift - results computed on defaults "
            "(connect the named input or update the trigger "
            "conditions in _validate): "
            + "; ".join(sorted(set(offenders))))

    loadcase_list = [n for n, _ in cases]

    eta_tree = Grasshopper.DataTree[object]()
    check_tree = Grasshopper.DataTree[object]()
    etamax_tree = Grasshopper.DataTree[object]()
    code_tree = Grasshopper.DataTree[object]()

    for i, cname in enumerate(loadcase_list):
        checks = sorted(lc_eta.get(cname, []),
                        key=lambda cv: (cv[1], cv[0]))
        eta_tree.AddRange([v for _, v in checks], GH_Path(i))
        check_tree.AddRange([k for k, _ in checks], GH_Path(i))
        m = lc_max.get(cname)
        etamax_tree.AddRange([m if m is not None else -1.0], GH_Path(i))
        c = lc_code.get(cname, ("", ""))
        code_tree.AddRange(["%s %s" % c], GH_Path(i))

    eta_max = summary_max if summary_max is not None else \
        (max(lc_max.values()) if lc_max else None)
    governing_loadcase = gov_lc
    governing_code = gov_code
    saved_flag = saved
    error = err

    versions = version_lines(raw, MAPLE_ROOT)
    debug = "\n".join(versions) + "\n\n" + ("material : %s\nsection  : %s\n"
             "loadcases: %s\nxml_path : %s (write_file=%s)\n"
             "h_load_area: %s\n"
             "structure blocks in use     : %s\n"
             "structure blocks on defaults: %s\n"
             "parsed %d loadcase results, %d check records\n"
             % (material_name, section_name, ", ".join(loadcase_list),
                xml_path or "<none>", write_file,
                ac_h if ac_h > 0 else "default (section h)",
                ", ".join(blk_echo.get(k, "?")
                          for k in ("code_64", "buckling", "code_615",
                                    "code_622", "code_652")),
                "; ".join(blocks_defaults) or "none",
                len(lc_max), sum(len(v) for v in lc_eta.values())))
    if xml_input:
        debug = "\n".join(versions) + "\n\nxml_input: " + xml_input + \
            "\nloadcases: " + ", ".join(loadcase_list) + "\n"
    for cname in loadcase_list:
        debug += "forces %-12s: %s\n" % (cname,
                                         lc_echo.get(cname, "<no echo>"))
    debug += "\n" + raw

saved = saved_flag if run else False
