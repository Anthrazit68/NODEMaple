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
# NODEMaple_TimberBeamOpeningDesign - timber beam with opening
# ============================================================================
# Checks a beam at an opening (DIN EN 1995-1-1/NA, Limtreboka; verified with
# Limtreboka example 18.1). The values of the input components are written as
# a NODEMaple XML file, as the Maple sheet "Timber beam with opening" exports
# it, and run headless by NODEBridge:-RunXML in a fresh cmaple.
#
# Component layout on canvas (file names NODEMaple_<component>.py):
#
#   [TimberBeamOpening]         ---+
#   [TimberMemberData]          ---+
#   [TimberConnectionLoads]     ---+--> [TimberBeamOpeningDesign runner]
#     or [LoadDefinition]
#   [TimberFastenerInput] (opt) ---+    (the screw, for interior reinforcement)
#   [ProjectParameters]   (opt) ---+
#
# Loads are the SECTION FORCES of the beam at an edge of the opening (F_vd and
# M_yd of TimberConnectionLoads, or V_zd and M_yd of LoadDefinition):
# normally two loadcases, one per edge. Their signs do not matter. Put "left"
# in the name of a loadcase at the left edge; all others are drawn at the
# right edge.
#
# Paste the whole file into one GHPython component. Name the component inputs
# and outputs exactly as listed; inputs marked "list" need List Access.
# ============================================================================

# ============================================================================
# RUNNER: TimberBeamOpeningDesign
# ----------------------------------------------------------------------------
# Inputs:
#   xml_input           : optional: existing NODEMaple .xml file (beam with
#                         opening, one position) to calculate instead of the
#                         connected design inputs. The other design inputs
#                         (opening ... fastener) are then ignored with a
#                         warning. The file is only read; write_file is ignored.
#                         A relative path starts at the folder of the saved
#                         Grasshopper file. Empty = use the design inputs
#   opening             : opening, from TimberBeamOpening
#   member              : material and section, from TimberMemberData
#                         (rectangular section)
#   loadcases           : loadcases, from TimberConnectionLoads (F_vd, M_yd) or
#                         LoadDefinition (V_zd, M_yd) (list); other forces
#                         are ignored with a warning
#   project             : JSON from NODEMaple_ProjectParameters; optional,
#                         empty = none
#   fastener            : screw, from TimberFastenerInput; required for
#                         interior reinforcement, ignored without; optional,
#                         empty = none
#   xml_path            : target .xml file (mandatory when run=True and
#                         write_file=True); optional, empty = none
#   write_file          : True = keep the calculated input as a NODEMaple
#                         .xml file at xml_path, overwriting an existing file;
#                         an existing file is deleted BEFORE the run, so a
#                         failed run cannot leave a stale file behind;
#                         optional, default False
#   run                 : True = calculate (spawn cmaple); False = dry run:
#                         check the inputs and show the XML in debug;
#                         optional, default False
#   maple_version       : Maple year, e.g. "2026"; optional, empty =
#                         NODEMaple settings file (%APPDATA%\NODEMaple\
#                         settings.json), else the newest installed Maple
# Outputs (same as the Timber Design Check):
#   eta_max             : maximum utilization over all loadcases
#   governing_loadcase  : name of the governing loadcase
#   governing_code      : code of the governing check
#   loadcase_list       : loadcase names in input order (index key for the trees)
#   etamax_tree         : max eta per loadcase (-1 if none)
#   code_tree           : governing check per loadcase
#   eta_tree            : eta per executed check, sorted ascending
#                         (branch i = loadcase i; governing check = last item)
#   check_tree          : check code per eta:
#                         Ft90       tension perpendicular to grain (no
#                                    reinforcement)
#                         tau_corner shear at the opening (no reinforcement)
#                         FaxR       F_t,90,d on the screws (interior)
#                         tau_max    shear peak at the opening (interior)
#                         tau_efd    glue line of glued-in rods, 0 for screws
#   error               : first error message of the run, or None
#   warnings            : warnings of the calculation, e.g. "ERROR: Reinforcement
#                         necessary, type: both" (list); also shown on the
#                         component. An ERROR means the opening is not allowed
#                         as it is, even if every eta is below 1
#   saved               : True if the XML file was written to xml_path
#   versions            : Maple version and installation, Eurocode
#                         generation and national annex, then one line
#                         per NODEMaple library
#   debug               : versions, header, the raw Maple output; in a dry run
#                         the XML text
# ============================================================================

def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def _warn(msg):
    """Orange runtime message; the calculation goes on."""
    if "ghenv" in globals():
        import Grasshopper as gh
        ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Warning, msg)


def _xa(v):
    """XML attribute value (single-quoted)."""
    s = "false" if v is None else str(v)
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace("'", "&apos;"))


def _num(v):
    return "%.10g" % float(v)


def _unit(v, unit):
    """Maple value with unit as the sheet writes it; 0 stays a plain 0."""
    v = float(v)
    return "0" if v == 0.0 else "%s*Units:-Unit(%s)" % (_num(v), unit)


def _attrs(d):
    return " ".join("%s = '%s'" % (k, _xa(v)) for k, v in d.items())


CALCTYPE = "Timber beam with opening"


def opening_xml(opening, member, loads, fastener=None,
                position=("GH", "Grasshopper beam with opening"),
                project=("", "", ""), code=("1", "NO")):
    """Plain Grasshopper values -> NODEMaple XML text."""
    act = {"generation": code[0], "national_annex": code[1],
           "activeloadcase": loads[0]["name"], "activematerial": member["material_name"],
           "activesection": member["section_name"]}
    lcs = []
    for lc in loads:
        # load centre at the edge of the opening, side from the loadcase name,
        # as SetLoadExcentricity does in the sheet
        side = -1.0 if "left" in lc["name"].lower() else 1.0
        lcs.append({"name": lc["name"],
                    "F_axGk": "0", "F_axQk": "0", "F_axd": "0",
                    "F_hGk": "0", "F_hQk": "0", "F_hd": "0",
                    "F_vGk": "false", "F_vQk": "false", "F_vd": _unit(lc["V"], "kN"),
                    "M_yGk": "false", "M_yQk": "false", "M_yd": _unit(lc["M_yd"], "kN*m"),
                    "loadcenter_x": _unit(side * opening["a"] / 2, "mm"), "loadcenter_y": "0"})
    o = {"openingtype": opening["openingtype"], "reinforcement": opening["reinforcement"],
         "screwposition": opening["screwposition"]}
    for k in ("a", "hd", "e", "lv", "lA", "lz", "r"):
        o["opening_" + k] = _unit(opening[k], "mm")
    f = None
    if opening["reinforcement"] == "interior":
        f = {"chosenFastener": fastener["type"], "calculateAsNail": "false",
             "nailForm": "false", "nailSurface": "false",
             "fastenerProducer": fastener["producer"], "fastenerProduct": fastener["product"],
             # float diameter: the fastener catalogue is indexed by float diameters
             "fastener_d": "%r*Units:-Unit(mm)" % float(fastener["d"]),
             "fastener_ls": _unit(fastener["ls"], "mm"), "fastener_dh": _unit(fastener["dh"], "mm"),
             "predrilled": "true" if fastener["predrilled"] else "false",
             "ignoreReqPredrilled": "true" if fastener["ignore_predrill_req"] else "false",
             "alphaScrew": _unit(fastener["alpha_screw"], "arcdeg"),
             "washerProducer": "false", "washerProduct": "false", "screwWithWasher": "false",
             "numberOfFasteners": str(opening["number_of_screws"])}

    import time
    off = -(time.altzone if time.localtime().tm_isdst > 0 else time.timezone) // 60
    created = time.strftime("%Y-%m-%dT%H:%M:%S") + "%s%02d:%02d" % ("+" if off >= 0 else "-", abs(off) // 60, abs(off) % 60)
    X = ['<?xml version="1.0" encoding="UTF-8"?>',
         "<database %s>" % _attrs({"version": "2025-01", "source_software": "https://github.com/Anthrazit68/NODEMaple",
                                  "created": created, "created_with": "Grasshopper"}),
         "  <projectdata %s/>" % _attrs({"client": project[2], "projectnumber": project[0], "projecttitle": project[1]}),
         "  <materials>", "    <timber/>", "  </materials>",
         "  <sections>", "    <timber/>", "  </sections>",
         "  <calculations>",
         "    <calculation calculationtype = '%s'>" % CALCTYPE,
         "      <calculation %s>" % _attrs({"calculationtype": CALCTYPE, "positionnumber": position[0], "positiontitle": position[1]}),
         "        <activesettings %s/>" % _attrs(act),
         "        <loadcases>"]
    X += ["          <loadcase %s/>" % _attrs(lc) for lc in lcs]
    X += ["        </loadcases>", "        <structure>",
          "          <opening %s/>" % _attrs(o)]
    if f:
        X.append("          <fastener %s/>" % _attrs(f))
    X += ["        </structure>",
          "      </calculation>", "    </calculation>", "  </calculations>", "</database>", ""]
    return "\n".join(X)


def parse_bridge_output(raw):
    """REC/ERR lines of NODEBridge:-RunLoadcases -> plain Python values."""
    lc_max, lc_eta, lc_code, order, lc_dist = {}, {}, {}, [], {}
    summary = {"etamax": None, "governingloadcase": "", "governingcode": "",
               "buildup": None}
    err = None
    for line in raw.splitlines():
        s = line.strip(); parts = s.split("|")
        if s.startswith("REC|lcorder|") and len(parts) >= 4:
            order = [n for n in parts[3:] if n]   # names separated by "|" (they may contain commas)
        elif s.startswith("REC|lc|") and len(parts) == 5:
            try:
                lc_max[parts[2]] = float(parts[4])
            except ValueError:
                pass
        elif s.startswith("REC|eta|") and len(parts) == 5:
            try:
                lc_eta.setdefault(parts[2], []).append((parts[3], float(parts[4])))
            except ValueError:
                pass
        elif s.startswith("REC|code|") and len(parts) >= 5:
            lc_code[parts[2]] = parts[3]
        elif s.startswith("REC|summary|") and len(parts) == 4 and parts[2] in summary:
            try:
                summary[parts[2]] = float(parts[3]) if parts[2] == "etamax" else parts[3]
            except ValueError:
                pass
        elif s.startswith("REC|dist|") and len(parts) >= 9:
            # lc|member|name|actual|min|min any angle|status: the last six
            # fields are fixed, the rest is the loadcase name
            lc_dist.setdefault("|".join(parts[2:-6]), []).append(tuple(parts[-6:]))
        elif s.startswith("REC|info|buildup|") and len(parts) >= 4:
            summary["buildup"] = "|".join(parts[3:])
        elif s.startswith("ERR|") and err is None:
            err = s[4:]
    if err is None and summary["etamax"] is None:
        err = "no result from Maple (no summary line) - see debug"
    return order, lc_max, lc_eta, lc_code, summary, err, lc_dist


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
    mine = [c for c in pos if c.get("calculationtype") == CALCTYPE]
    if not mine:
        found = sorted(set(c.get("calculationtype") or "?" for c in pos))
        _fail("xml_input: this runner calculates \"%s\"; the file has: %s"
              % (CALCTYPE, "; ".join(found) or "no calculation"))
    if len(mine) > 1:
        _fail("xml_input: the file has %d positions (%s) - export one "
              "position per file" % (len(mine), ", ".join(c.get("positionnumber") or "?" for c in mine)))
    names = [lc.get("name") for lc in mine[0].find("loadcases").findall("loadcase")]
    if not names:
        _fail("xml_input: the file has no loadcases")
    return data.decode("utf-8", "replace"), names


def _maple_root(maple_version):
    """Maple installation to start (backlog #17): the maple_version input if
    connected, else "maple_version" in the NODEMaple settings file
    %APPDATA%\\NODEMaple\\settings.json, else the newest installed Maple.
    The MAPLE environment variable is not used: set to another version it
    mixes Maple versions. The started cmaple gets a matching MAPLE."""
    import os, glob, json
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
            _fail("Maple %s (from %s) is not installed: %s" % (v, src, root))
        return root
    found = sorted(glob.glob(r"C:\Program Files\Maple *\bin.X86_64_WINDOWS\cmaple.exe"))
    if not found:
        _fail("No Maple installation found under C:\\Program Files")
    return os.path.dirname(os.path.dirname(found[-1]))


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


def run_maple_script(script, maple_version=None, timeout=300):
    """Fresh cmaple per run (same contract as the other runners)."""
    import os, subprocess
    root = _maple_root(maple_version)
    bindir = os.path.join(root, "bin.X86_64_WINDOWS")
    env = dict(os.environ); env["MAPLE"] = root
    env["PATH"] = bindir + os.pathsep + env.get("PATH", "")
    proc = subprocess.Popen([os.path.join(bindir, "cmaple.exe"), "-q"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, cwd=bindir, env=env,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        out, _ = proc.communicate(input=script, timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, _ = proc.communicate()
        raise RuntimeError("cmaple did not finish within %s s" % timeout)
    return out


def TimberBeamOpeningDesign(opening, member, loadcases, project=None, fastener=None,
                            xml_path="", write_file=False, run=False,
                            maple_version=None, xml_input=None):
    import os, json, shutil, tempfile
    from Grasshopper import DataTree
    from Grasshopper.Kernel.Data import GH_Path

    # Access check: a wrongly set List/Item Access does not fail by itself
    # (a list [False] counts as "true" in Python), so stop with a message.
    def _is_list(v):
        return v is not None and not isinstance(v, (str, bytes, dict)) and hasattr(v, "__iter__")
    wrong = [n for n, v in (("opening", opening), ("member", member), ("project", project),
                            ("fastener", fastener), ("xml_path", xml_path),
                            ("write_file", write_file), ("run", run),
                            ("maple_version", maple_version),
                            ("xml_input", xml_input)) if _is_list(v)]
    if wrong:
        _fail("Set these inputs to Item Access: " + ", ".join(wrong))
    if loadcases is not None and not _is_list(loadcases):
        _fail("Set these inputs to List Access: loadcases")

    xml_path = "" if xml_path is None else str(xml_path).strip()
    write_file, run = bool(write_file), bool(run)
    maple_version = str(maple_version).strip() if maple_version else None
    xml_input = "" if xml_input is None else str(xml_input).strip().strip('"')
    if xml_input:
        ignored = [n for n, v in (("opening", opening), ("member", member), ("loadcases", loadcases),
                                  ("project", project), ("fastener", fastener))
                   if v is not None and v != "" and not (_is_list(v) and all(x is None for x in v))]
        if ignored:
            _warn("xml_input is connected: the file is calculated, these inputs are ignored: "
                  + ", ".join(ignored))
        if write_file:                                 # never delete or overwrite: xml_path may be the input
            _warn("write_file ignored: xml_input is already an XML file")
            write_file = False
        xml_input = from_canvas_folder(xml_input)
        xml, names = read_xml_input(xml_input)
    else:
        def _load(v, name):
            if v is None or not str(v).strip():
                return None
            try:
                return json.loads(str(v))
            except ValueError:
                _fail("%s input is not valid JSON - connect it to the component named "
                      "in the header" % name)
        opening, member = _load(opening, "opening"), _load(member, "member")
        fastener, P = _load(fastener, "fastener"), _load(project, "project") or {}
        if opening is None:
            _fail("opening missing - connect TimberBeamOpening")
        if member is None:
            _fail("member missing - connect TimberMemberData")
        if str(member.get("material_name", "")).count(" / ") != 2:
            _fail("member: grade, service_class and load_duration are all needed, got %r"
                  % member.get("material_name"))
        if not str(member.get("section_name", "")).startswith("Rectangular"):
            _fail("member: a rectangular section is needed, got %r" % member.get("section_name"))

        loads = [x for x in (_load(v, "loadcases") for v in (loadcases or [])) if x]
        if not loads:
            _fail("loadcases missing - connect TimberConnectionLoads or LoadDefinition")
        seen, unused = set(), set()
        for lc in loads:
            # shear force: V_zd (LoadDefinition) or F_vd (TimberConnectionLoads)
            lc["V"] = lc.get("V_zd", lc.get("F_vd"))
            if "name" not in lc or lc["V"] is None or lc.get("M_yd") is None:
                _fail("loadcases: connect TimberConnectionLoads or LoadDefinition")
            if lc["name"] in seen:                 # would overwrite the other one in Maple
                _fail("Loadcase name %r is used more than once" % lc["name"])
            seen.add(lc["name"])
            unused |= set(k for k in ("F_xd", "M_zd", "V_yd", "M_td", "F_axd", "F_hd") if float(lc.get(k) or 0))
        if unused:
            _warn("Not part of this check and ignored: %s (only the shear force and M_yd are used)."
                  % ", ".join(sorted(unused)))

        if opening["reinforcement"] == "interior":
            if fastener is None:
                _fail("Interior reinforcement needs a screw - connect TimberFastenerInput")
            if fastener["type"] != "Screw":
                _fail("Interior reinforcement is implemented for screws only, got a %s"
                      % fastener["type"].lower())
        elif fastener is not None:
            _warn("Screw ignored: the opening has no reinforcement (reinforcement = \"-\").")
            fastener = None

        if run and write_file and not xml_path:
            _fail("xml_path missing (required because write_file=True)")
        code = (str(P.get("generation") or "1"), str(P.get("national_annex") or "NO"))
        P = dict((k, str(P.get(k, "") or "")) for k in
                 ("project_number", "project_title", "client", "position_number", "position_text"))
        xml = opening_xml(opening, member, loads, fastener,
                          position=(P["position_number"], P["position_text"]),
                          project=(P["project_number"], P["project_title"], P["client"]),
                          code=code)
        names = [lc["name"] for lc in loads]               # input order
    trees = [DataTree[object]() for _ in range(4)]     # eta, check, etamax, code
    if not run:
        try:
            versions = version_lines(None, _maple_root(maple_version))
        except Exception as e:
            versions = ["Maple: %s" % e]
        return [names] + trees + [None, "", "", False, None, [], versions,
                                  "\n".join(versions) + "\n\n"
                                  "DRY RUN (run=False): inputs accepted, nothing sent to Maple\n\n" + xml]

    # write_file=True: delete an existing target BEFORE the run, so a
    # failed run cannot leave a stale file behind that looks current.
    if write_file and os.path.exists(xml_path):
        try:
            os.remove(xml_path)
        except OSError as e:
            _fail("Cannot replace %s: %s" % (xml_path, e))
    fd, tmp = tempfile.mkstemp(prefix="NODEMaple_opening_", suffix=".xml")
    os.close(fd)
    saved = False
    try:
        if xml_input:                                  # a copy: the import writes a .log file beside it
            shutil.copyfile(xml_input, tmp)
        else:
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(xml)
        fwd = tmp.replace("\\", "/").replace('"', '\\"')
        raw = run_maple_script("\n".join([
            "kernelopts(printbytes=false):", "interface(prettyprint=0):", "with(Units[Simple]):",
            "if not type(NODEBridge, `module`) then",
            '    printf("ERR|NODEBridge not found - rebuild NODELibrary.Utils.maple\\n"):',
            "else",
            '    NODEBridge:-RunXML("%s", "%s"):' % (fwd, CALCTYPE),
            "end if:", "quit:", ""]), maple_version)
        order, lc_max, lc_eta, lc_code, summary, err, _ = parse_bridge_output(raw)
        # REC|warn|<loadcase>|<level>: <text>
        warnings = [s.strip().split("|", 3)[3] for s in raw.splitlines()
                    if s.strip().startswith("REC|warn|") and s.count("|") >= 3]
        for w in warnings:
            _warn(w)
        if err is None:
            err = next((w for w in warnings if w.startswith("ERROR")), None)
        if write_file and summary["etamax"] is not None and lc_max:
            shutil.copyfile(tmp, xml_path)
            saved = True
    finally:
        for f in (tmp, tmp[:-4] + ".log"):             # .log: import log of the temporary file
            try:
                os.remove(f)
            except OSError:
                pass

    for i, name in enumerate(names):
        checks = sorted(lc_eta.get(name, []), key=lambda cv: (cv[1], cv[0]))
        trees[0].AddRange([v for _, v in checks], GH_Path(i))
        trees[1].AddRange([k for k, _ in checks], GH_Path(i))
        trees[2].AddRange([lc_max.get(name, -1.0)], GH_Path(i))
        trees[3].AddRange([lc_code.get(name, "")], GH_Path(i))
    versions = version_lines(raw, _maple_root(maple_version))
    debug = "\n".join(versions) + "\n\n" + (
        "xml_input: %s\nloadcases: %s\nxml_path : %s (write_file=%s, saved=%s)\n%d loadcase(s) calculated\n\n"
        % (xml_input or "<none>", ", ".join(names), xml_path or "<none>", write_file, saved, len(lc_max))) + raw
    return [names] + trees + [summary["etamax"], summary["governingloadcase"],
                              summary["governingcode"], saved, err, warnings, versions, debug]


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    (loadcase_list, eta_tree, check_tree, etamax_tree, code_tree, eta_max,
     governing_loadcase, governing_code, saved, error, warnings, versions,
     debug) = TimberBeamOpeningDesign(
        opening, member, loadcases, project, fastener, xml_path, write_file, run,
        maple_version, globals().get("xml_input"))     # a component without this input still works
