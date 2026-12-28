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
# NODEMaple_TimberFastenerDesign - Grasshopper timber fastener design
# ============================================================================
# One GHPython component per file. Each input component VALIDATES its
# inputs and emits its values as JSON text - no XML, no units.
# This runner writes these values as a NODEMaple XML file (the same format
# the Maple sheet exports) and runs it headless through
# NODEBridge:-RunXML in a fresh cmaple (backlog #11c) - the same,
# validated path as the XML runner. Units are attached in the XML text.
#
# Component layout on canvas (file names NODEMaple_<component>.py):
#
#   [TimberConnectionDefinition] --+
#   [TimberConnectionMember]    ---+
#   [TimberFastenerInput]       ---+--> [TimberFastenerDesign runner]
#   [TimberFastenerWasher] (opt)-+
#   [TimberShearConnector] (opt)-+
#   [TimberFastenerPattern]     ---+
#   [TimberConnectionLoads]     ---+
#   [TimberNetSectionCheck] (opt)+
#
#   service class and load duration: value lists from
#   NODEMaple_TimberClasses, straight into the runner (as for
#   NODEMaple_TimberMemberData in the Timber Design Check)
#
# Convention: unconnected optional addons arrive as None -> the Maple
# wrapper writes the format defaults ('false' / ShearConnector='-').
#
# Paste a whole file into one GHPython component. Each file carries its own
# copy of _fail, because components cannot see each other's code, and ends
# with the call that sets the outputs. Name the component inputs and outputs
# exactly as listed in the file; inputs marked "list" need List Access.
# ============================================================================

# ============================================================================
# RUNNER: TimberFastenerDesign
# ----------------------------------------------------------------------------
# Inputs (same names as the Timber Design Check where they mean the same).
# List Access only for members, patterns and loads - all other inputs are
# Item Access; the runner stops with a message if one is set wrongly.
#   xml_input           : optional: existing NODEMaple .xml file (section 8, one
#                         position) to calculate instead of the connected design
#                         inputs, with all outputs of a normal run. The other
#                         design inputs (project ... calculate_814_NA_DE) are
#                         then ignored with a warning. The file is only read;
#                         write_file is ignored. A relative path starts at the
#                         folder of the saved Grasshopper file.
#                         Empty = use the design inputs
#   project             : JSON from NODEMaple_ProjectParameters; project and
#                         position data written into the XML (empty = none)
#   conn                : connection, from TimberConnectionDefinition
#   members             : list of 2 members, from TimberConnectionMember (list)
#   service_class       : service class "1" | "2" | "3", for both members
#                         (value list from NODEMaple_TimberClasses)
#   load_duration       : load duration class "Permanent" ... "Instantaneous",
#                         for both members (value list from NODEMaple_TimberClasses)
#   fastener            : fastener, from TimberFastenerInput
#   washer              : washer, from TimberFastenerWasher; required for
#                         bolts (their axial capacity comes from the washer,
#                         as in the sheet), optional for screws; ignored
#                         with a warning for dowels and nails
#   shearconn           : shear connector, from TimberShearConnector; optional
#   patterns            : patterns, from TimberFastenerPattern (list)
#   loads               : loadcases, from TimberConnectionLoads (list)
#   netsection          : net section settings, from TimberNetSectionCheck; optional
#   active_pattern      : pattern to calculate: its name, or its position in
#                         the patterns list (1-based); default 1
#   calculate_814_NA_DE : also calculate 8.1.4 NA DE (bool), default True
#   xml_path            : target .xml file (mandatory when run=True and
#                         write_file=True; ignored when write_file=False)
#   write_file          : True = keep the calculated input as a NODEMaple
#                         .xml file at xml_path, overwriting an existing file;
#                         an existing file is deleted BEFORE the run, so a
#                         failed run cannot leave a stale file behind.
#                         False = no file is kept (a temporary file is used)
#   run                 : True = calculate (spawn cmaple); False = dry run:
#                         check the inputs and show the XML in debug
#   maple_version       : Maple year, e.g. "2026"; optional - empty =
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
#   check_tree          : check code per eta (812, 62net, ...)
#   buildup             : shear planes, layer build-up and total thickness of
#                         the connection, as in the sheet, e.g. "14 shearplanes:
#                         2*40mm timber + ... = 569.0mm" (None in a dry run)
#   distance_tree       : fastener distances per member, as in the sheet
#                         (branch i = loadcase i), one line per distance:
#                         actual (smallest in the pattern), minimum for the
#                         load angles of the loadcase, minimum for any angle
#                         [mm] and the sheet's check: ok | below min any
#                         angle (orange in the sheet) | too small (red) |
#                         not governing (a3c/a4c above a3t/a4t); members
#                         "member 1" (outside), "member 2" (inside), "steel"
#   distance_names      : distance names per member: branch {0} = member 1
#                         (outside), {1} = member 2 (inside), also when the
#                         member is a steel plate; timber a1, a2, a3t, a3c,
#                         a4t, a4c, steel a1..a4. Index key for the five
#                         trees below (plain numbers in mm, None if missing)
#   distance_actual     : actual distance (smallest in the pattern)
#   distance_min        : minimum over all loadcases: the largest minimum for
#                         the load angles of any loadcase
#   distance_min_any    : minimum for any angle (force independent)
#   distance_margin     : distance_actual - distance_min (negative = too small
#                         for the loadcases)
#   distance_margin_any : distance_actual - distance_min_any (negative = too
#                         small for some force direction)
#   error               : first error message of the run, else the first
#                         warning that is an ERROR, or None
#   warnings            : warnings of the calculation, e.g. "Fastener too long"
#                         (list); also shown on the component. An ERROR means the
#                         result must not be used as it is
#   saved               : True if the XML file was written to xml_path
#                         (always False when write_file=False)
#   versions            : Maple version and installation, Eurocode
#                         generation and national annex, then one line
#                         per NODEMaple library: build time, Maple used
#                         to build, Git commit, workbook loaded
#   debug               : versions, header (XML file, loadcases), the raw
#                         Maple output; in a dry run the XML text
#
# The plain values are written as a NODEMaple XML file (fastener_xml) and
# run by NODEBridge:-RunXML - exactly the path of the XML runner, validated
# against the NTNU C1 baseline. One fresh cmaple per run: no session state,
# so no geometry/loads phases are needed.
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


# steel thickness classes of the steel catalogue (NODESteelEN1993), plate
# thickness range in mm (lower bound exclusive, upper bound inclusive)
STEEL_THICKNESS = {"0 - 40 mm": (0.0, 40.0), "40 - 80 mm": (40.0, 80.0)}


def _steel_material(m):
    """Steel plate member -> "standard / grade / thickness class"; the class
    follows from the plate thickness (width) when sub_class is empty."""
    t = float(m["width"])
    sub = (m.get("subclass") or "").strip()
    if not sub:
        sub = next((k for k, (lo, hi) in STEEL_THICKNESS.items() if lo < t <= hi), None)
        if sub is None:
            _fail("Steel plate thickness %s mm is outside the steel thickness "
                  "classes (0 - 80 mm)." % _num(t))
    elif sub not in STEEL_THICKNESS:
        _fail("sub_class %r of the steel member is not a steel thickness class (%s)."
              % (sub, ", ".join(STEEL_THICKNESS)))
    else:
        lo, hi = STEEL_THICKNESS[sub]
        if not lo < t <= hi:
            _fail("sub_class %r does not match the steel plate thickness %s mm."
                  % (sub, _num(t)))
    return "%s / %s / %s" % (m["standard"], m["grade"], sub)


def fastener_xml(conn, env, members, fastener, washer, shearconn,
                 patterns, loads, netsection, active_pattern=1,
                 na_de_814=True, position=("GH", "Grasshopper fastener design"),
                 project=("", "", ""), code=("1", "NO")):
    """Plain Grasshopper values -> NODEMaple XML text (Section 8)."""
    # steel member: the one whose connection material is "Steel" (1 = outside,
    # 2 = inside); it goes to the sheet's "steel" fields, as in the sheet
    steel = [k for k in ("1", "2") if conn["material" + k] == "Steel"]
    if len(steel) == 2:
        _fail("Steel - steel connections are not covered by EN 1995 Section 8: "
              "at least one member must be timber.")
    steel = steel[0] if steel else None
    for m in members:
        k = str(m["index"])
        is_steel_std = str(m["standard"]).startswith("NS-EN 10")
        if k == steel and not is_steel_std:
            _fail("Member %s is steel (connection material %s), but its "
                  "material_standard %r is not a steel standard such as "
                  "\"NS-EN 10025-2\"." % (k, k, m["standard"]))
        if k != steel and is_steel_std:
            _fail("Member %s has the steel standard %r, but connection material "
                  "%s is \"Timber\"." % (k, m["standard"], k))
    if not loads:
        _fail("No loadcases connected.")
    if not patterns:
        _fail("No fastener pattern connected.")
    names = [pt.get("name") or str(i) for i, pt in enumerate(patterns, 1)]
    dup = sorted(set(n for n in names if names.count(n) > 1))
    if dup:
        _fail("Pattern names must be unique, repeated: %s" % ", ".join(dup))
    key = str(active_pattern).strip()
    if key.endswith(".0"):
        key = key[:-2]                          # 1.0 from a number slider
    if key in names:                            # by name first
        active_name = key
    elif key.isdigit() and 1 <= int(key) <= len(names):
        active_name = names[int(key) - 1]       # then by position
    else:
        _fail("active_pattern %r is neither a pattern name (%s) nor a position 1..%d"
              % (active_pattern, ", ".join(names), len(names)))
    netsection = netsection or {"check_part1": "ft,0,d", "check_part2": "ft,0,d"}
    sheet = {"ft,0,d": "f t,0,d", "fc,0,d": "f c,0,d"}

    sc, ldc = env["service_class"], env["load_duration_class"]
    act = {"generation": code[0], "national_annex": code[1],
           "activeloadcase": loads[0]["name"], "activematerial": "",
           "activesection": "", "activeFastenerPattern": active_name,
           "calculate_814_NA_DE": "true" if na_de_814 else "false"}
    bout1 = conn.get("bout1")
    for m in members:
        k = str(m["index"])
        if k == steel:                          # steel plate: steel catalogue
            act["activematerialsteel"] = _steel_material(m)
            act["activesectionsteel"] = "Rectangular / %sx%s" % (_num(m["width"]),
                                                                 _num(m["height"]))
            continue
        act["activematerial" + k] = "%s / Service class %s / %s" % (m["grade"], sc, ldc)
        wtxt = _num(m["width"])
        if k == "1" and bout1:
            wtxt += "(%s)" % _num(bout1)
        act["activesection" + k] = "Rectangular / %sx%s" % (wtxt, _num(m["height"]))

    lcs = []
    for lc in loads:
        lcs.append({"name": lc["name"],
                    "F_axGk": "false", "F_axQk": "false", "F_axd": _unit(lc["F_axd"], "kN"),
                    "F_hGk": "false", "F_hQk": "false", "F_hd": _unit(lc["F_hd"], "kN"),
                    "F_vGk": "false", "F_vQk": "false", "F_vd": _unit(lc["F_vd"], "kN"),
                    "M_yGk": "false", "M_yQk": "false", "M_yd": _unit(lc["M_yd"], "kN*m"),
                    "f_814": _num(lc["f_814"]),
                    # with unit, as the sheet writes it: Maple adds the load
                    # centre to coordinates in mm (a plain -610 fails)
                    "loadcenter_x": _unit(lc["center_x"], "mm"),
                    "loadcenter_y": _unit(lc["center_y"], "mm")})

    c = {"bout1": _unit(bout1, "mm") if bout1 else "false",
         "Anet_pargrain1": sheet[netsection["check_part1"]],
         "Anet_pargrain2": sheet[netsection["check_part2"]],
         "connection1": conn["material1"], "connection2": conn["material2"],
         "connectionInsideLayers": str(int(conn["inside_layers"])),
         "connectionInsideTolerance": _unit(conn.get("layer_tolerance") or 0, "mm")}
    for k in ("angleleft", "angleright", "cutleft", "cutright", "lengthleft",
              "lengthright", "graindirection"):
        c[k + "steel"] = "false"
    for m in members:
        k = str(m["index"])
        if k == steel:                          # the member's own fields stay undefined
            for f_ in ("angleleft", "angleright", "cutleft", "cutright", "lengthleft",
                       "lengthright", "graindirection"):
                c[f_ + k] = "false"
            k = "steel"
        c["cutleft" + k], c["cutright" + k] = m["cut_left"], m["cut_right"]
        # a "cut profile" end has no angle: written as undefined, as the sheet does
        c["angleleft" + k] = "false" if m["cut_left"] == "cut profile" else _unit(m["angle_left"], "arcdeg")
        c["angleright" + k] = "false" if m["cut_right"] == "cut profile" else _unit(m["angle_right"], "arcdeg")
        c["lengthleft" + k] = _unit(m["length_left"], "mm")
        c["lengthright" + k] = _unit(m["length_right"], "mm")
        # grain direction in degrees WITH unit: a plain number is read as radians
        c["graindirection" + k] = _unit(m["grain_direction"], "arcdeg")

    f = {"chosenFastener": fastener["type"],
         "calculateAsNail": "true" if fastener["calculate_as_nail"] else "false",
         "nailForm": fastener["shape"] or "false", "nailSurface": fastener["surface"] or "false",
         "fastenerProducer": fastener["producer"], "fastenerProduct": fastener["product"],
         # diameter as a float (12.0): the fastener catalogue is indexed by
         # float diameters, and 12 and 12.0 are different Maple table keys
         "fastener_d": "%r*Units:-Unit(mm)" % float(fastener["d"]),
         "fastener_ls": _unit(fastener["ls"], "mm"),
         # no head diameter (dowel): written as undefined, as the sheet does
         "fastener_dh": _unit(fastener["dh"], "mm") if fastener.get("dh") is not None else "false",
         "predrilled": "true" if fastener["predrilled"] else "false",
         "ignoreReqPredrilled": "true" if fastener["ignore_predrill_req"] else "false",
         "staggered1": "true" if fastener["staggered1"] else "false",
         "staggered2": "true" if fastener["staggered2"] else "false",
         "alphaScrew": _unit(fastener["alpha_screw"], "arcdeg"),
         "washerProducer": "false", "washerProduct": "false", "screwWithWasher": "false",
         "ShearConnector": "-", "SharpMetalProduct": "false", "SharpMetalProducer": "false",
         "SharpMetalStripes": "false", "SharpMetalLength": "0", "SplitRingtype": "false",
         "SplitRingdc": "false", "ToothedPlatesides": "false", "ToothedPlatetype": "false",
         "ToothedPlatedc": "false"}
    # as the sheet: the bolt grade box is enabled for ISO 4014 bolts only
    if fastener["type"] == "Bolt" and fastener["producer"] == "ISO 4014":
        f["boltgrade"] = fastener["bolt_grade"]
    if washer:
        f.update({"washerProducer": washer["producer"], "washerProduct": washer["product"],
                  "screwWithWasher": "true" if washer["screw_with_washer"] else "false"})
    if shearconn:
        t = shearconn["connector_type"]
        f["ShearConnector"] = t
        if t == "Sharp Metal":
            f.update({"SharpMetalProduct": shearconn["product"], "SharpMetalProducer": shearconn["producer"],
                      "SharpMetalStripes": shearconn["stripes"],
                      "SharpMetalLength": _unit(shearconn["length"], "mm")})
        elif t == "Split ring":
            f.update({"SplitRingtype": shearconn["ring_type"], "SplitRingdc": _unit(shearconn["dc"], "mm")})
        elif t == "Toothed-plate":
            f.update({"ToothedPlatesides": shearconn["sides"], "ToothedPlatetype": shearconn["plate_type"],
                      "ToothedPlatedc": _unit(shearconn["dc"], "mm")})

    pats = []
    for i, pt in enumerate(patterns, 1):
        a = {"name": names[i - 1], "reactionforces": "true" if pt["reactionforces"] else "false",
             "FastenerPatternUnits": pt.get("units") or "mm",
             "FastenerPatternCoordinates": pt["coordinates"] if pt.get("coordinates") else "false"}
        groups = pt.get("groups") or []
        if len(groups) > 3:
            _fail("Pattern %d: at most 3 groups, got %d" % (i, len(groups)))
        for j in range(1, 4):
            if j <= len(groups):
                g = groups[j - 1]
                a.update({"grid_x%d" % j: g["grid_x"], "grid_y%d" % j: g["grid_y"],
                          "center_x%d" % j: _num(g["center_x"]), "center_y%d" % j: _num(g["center_y"]),
                          "grid_alpha_1%d" % j: _num(g["alpha1"]), "grid_alpha_2%d" % j: _num(g["alpha2"]),
                          "FastenerPatternType%d" % j: pt["pattern_type"]})
            else:
                a["FastenerPatternType%d" % j] = "-"
        pats.append(a)

    ct = "NS-EN 1995-1-1, Section 8: Fasteners"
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
         "    <calculation calculationtype = '%s'>" % ct,
         "      <calculation %s>" % _attrs({"calculationtype": ct, "positionnumber": position[0], "positiontitle": position[1]}),
         "        <activesettings %s/>" % _attrs(act),
         "        <loadcases>"]
    X += ["          <loadcase %s/>" % _attrs(lc) for lc in lcs]
    X += ["        </loadcases>", "        <structure>",
          "          <connection %s/>" % _attrs(c),
          "          <fastener %s/>" % _attrs(f),
          "          <FastenerPatterns>"]
    X += ["            <FastenerPattern %s/>" % _attrs(a) for a in pats]
    X += ["          </FastenerPatterns>", "        </structure>",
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


def distance_summary(names, lc_dist, steel_member=None):
    """REC|dist rows of all loadcases -> {member index: [(distance, actual,
    min over all loadcases, min any angle, actual - min, actual - min any
    angle)]}; the steel plate counts as its
    member (steel_member "1" or "2"); numbers in mm, None where Maple gave
    none."""
    def num(s):
        try:
            return float(s)
        except ValueError:
            return None
    keys, act, mn, many = [], {}, {}, {}
    for name in names:
        for m, n, a, lo, hi, st in lc_dist.get(name, []):
            if m == "steel":
                m = steel_member or "steel"
            k = (m, n)
            if k not in act:
                keys.append(k)
                act[k], mn[k], many[k] = num(a), None, None
            for d, v in ((mn, num(lo)), (many, num(hi))):
                if v is not None and (d[k] is None or v > d[k]):
                    d[k] = v
    def diff(a, b):
        return None if a is None or b is None else round(a - b, 6)
    out = {}
    for k in keys:
        out.setdefault(k[0], []).append((k[1], act[k], mn[k], many[k],
                                         diff(act[k], mn[k]), diff(act[k], many[k])))
    return out


def distance_lines(rows):
    """REC|dist rows of one loadcase -> panel lines."""
    label = {"1": "member 1", "2": "member 2", "steel": "steel"}
    return ["%-8s %-3s: actual %6s, min %6s, min any angle %6s mm - %s"
            % (label.get(m, m), n, a, lo, hi, st) for m, n, a, lo, hi, st in rows]


CALCTYPE = "NS-EN 1995-1-1, Section 8: Fasteners"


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
    order, steel member "1" | "2" | None). Stops with a message if this runner
    cannot calculate the file."""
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
        _fail("xml_input: the file has %d fastener positions (%s) - export one "
              "position per file" % (len(mine), ", ".join(c.get("positionnumber") or "?" for c in mine)))
    names = [lc.get("name") for lc in mine[0].find("loadcases").findall("loadcase")]
    if not names:
        _fail("xml_input: the file has no loadcases")
    con = mine[0].find("structure/connection")
    steel = [k for k in ("1", "2") if con is not None and con.get("connection" + k) == "Steel"]
    return data.decode("utf-8", "replace"), names, steel[0] if steel else None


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


def TimberFastenerDesign(project, conn, members, service_class, load_duration, fastener,
                         washer, shearconn, patterns, loads, netsection,
                         active_pattern=1, calculate_814_NA_DE=True,
                         xml_path="", write_file=False, run=False,
                         maple_version=None, xml_input=None):
    import os, json, shutil, tempfile
    from Grasshopper import DataTree
    from Grasshopper.Kernel.Data import GH_Path

    # Access check: a wrongly set List/Item Access does not fail by itself
    # (a list [False] counts as "true" in Python), so stop with a message.
    def _is_list(v):
        return v is not None and not isinstance(v, (str, bytes, dict)) and hasattr(v, "__iter__")
    item_inputs = (("project", project), ("conn", conn), ("service_class", service_class),
                   ("load_duration", load_duration), ("fastener", fastener), ("washer", washer),
                   ("shearconn", shearconn), ("netsection", netsection),
                   ("active_pattern", active_pattern), ("calculate_814_NA_DE", calculate_814_NA_DE),
                   ("xml_path", xml_path), ("write_file", write_file), ("run", run),
                   ("maple_version", maple_version), ("xml_input", xml_input))
    wrong = [n for n, v in item_inputs if _is_list(v)]
    if wrong:
        _fail("Set these inputs to Item Access: " + ", ".join(wrong))
    wrong = [n for n, v in (("members", members), ("patterns", patterns), ("loads", loads))
             if v is not None and not _is_list(v)]
    if wrong:
        _fail("Set these inputs to List Access: " + ", ".join(wrong))

    xml_path = "" if xml_path is None else str(xml_path).strip()
    write_file, run = bool(write_file), bool(run)
    maple_version = str(maple_version).strip() if maple_version else None
    trees = [DataTree[object]() for _ in range(4)]   # eta, check, etamax, code
    distance_tree = DataTree[object]()
    dist_trees = [DataTree[object]() for _ in range(6)]   # names, actual, min, min any, margins
    xml_input = "" if xml_input is None else str(xml_input).strip().strip('"')
    if xml_input:
        ignored = [n for n, v in (("project", project), ("conn", conn), ("members", members),
                   ("service_class", service_class), ("load_duration", load_duration),
                   ("fastener", fastener), ("washer", washer), ("shearconn", shearconn),
                   ("patterns", patterns), ("loads", loads), ("netsection", netsection),
                   ("active_pattern", active_pattern), ("calculate_814_NA_DE", calculate_814_NA_DE))
                   if v is not None and v != "" and not (_is_list(v) and all(x is None for x in v))]
        if ignored:
            _warn("xml_input is connected: the file is calculated, these inputs are ignored: "
                  + ", ".join(ignored))
        if write_file:                                 # never delete or overwrite: xml_path may be the input
            _warn("write_file ignored: xml_input is already an XML file")
            write_file = False
        xml_input = from_canvas_folder(xml_input)
        xml, names, steel = read_xml_input(xml_input)
    else:
        # The input components pass JSON text (Grasshopper shows a Python dict
        # as its keys only); read it back. Unconnected optional blocks stay None.
        def _load(v, name):
            if v is None or isinstance(v, dict):
                return v
            txt = str(v).strip()
            if not txt:
                return None
            try:
                return json.loads(txt)
            except ValueError:
                _fail("%s input is not valid JSON - connect it to the %s output" % (name, name))
        conn, fastener = _load(conn, "conn"), _load(fastener, "fastener")
        washer, shearconn = _load(washer, "washer"), _load(shearconn, "shearconn")
        netsection = _load(netsection, "netsection")
        members = [_load(m, "members") for m in (members or [])]
        patterns = [_load(x, "pattern") for x in (patterns or [])]
        loads = [_load(x, "load") for x in (loads or [])]
        if conn is None:
            _fail("conn missing - connect TimberConnectionDefinition")
        if fastener is None:
            _fail("fastener missing - connect TimberFastenerInput")

        # unconnected inputs arrive as None
        active_pattern = active_pattern or 1
        calculate_814_NA_DE = True if calculate_814_NA_DE is None else bool(calculate_814_NA_DE)

        P = {}
        if project is not None and str(project).strip():
            try:
                P = json.loads(str(project))
            except ValueError:
                _fail("project input is not valid JSON")
        code = (str(P.get("generation") or "1"), str(P.get("national_annex") or "NO"))
        P = dict((k, str(P.get(k, "") or "")) for k in
                 ("project_number", "project_title", "client", "position_number", "position_text"))

        service_class = "" if service_class is None else str(service_class).strip()
        load_duration = "" if load_duration is None else str(load_duration).strip()
        if service_class not in ("1", "2", "3"):
            _fail("service_class must be 1, 2 or 3, got %r" % service_class)
        if not load_duration:
            _fail("load_duration missing (e.g. Short-term)")
        env = {"service_class": service_class, "load_duration_class": load_duration}

        if members is None or len(list(members)) != 2:
            _fail("Runner needs exactly 2 member objects.")
        if washer is not None and fastener["type"] not in ("Bolt", "Screw"):
            # as in the sheet, where the washer fields are disabled for these
            _warn("Washer ignored: a %s takes no washer (bolts and screws only)."
                  % fastener["type"].lower())
            washer = None
        if washer is None and fastener["type"] == "Bolt":
            _fail("A bolt needs a washer - connect TimberFastenerWasher (the bolt's "
                  "axial capacity comes from the washer, as in the Maple sheet).")
        if (fastener["type"] == "Bolt" and fastener["producer"] == "ISO 4014"
                and not fastener.get("bolt_grade")):
            _fail("An ISO 4014 bolt needs a bolt grade - connect bolt_grade of "
                  "TimberFastenerInput, e.g. \"8.8\" (list: BoltGradeDefinitions). "
                  "The fastener database holds no strength for these bolts.")
        if run and write_file and not xml_path:
            _fail("xml_path missing (required because write_file=True)")
        loads = list(loads)
        members = list(members)
        seen = set()
        for lc in loads:                                   # a repeated name would overwrite
            if lc["name"] in seen:                         # the other loadcase in Maple
                _fail("Loadcase name %r is used more than once - give each "
                      "TimberConnectionLoads its own loadcase_name." % lc["name"])
            seen.add(lc["name"])
        xml = fastener_xml(conn, env, members, fastener, washer, shearconn,
                           list(patterns), loads, netsection,
                           active_pattern, calculate_814_NA_DE,
                           position=(P["position_number"], P["position_text"]),
                           project=(P["project_number"], P["project_title"], P["client"]),
                           code=code)
        names = [lc["name"] for lc in loads]               # input order
        steel = [k for k in ("1", "2") if conn["material" + k] == "Steel"]
        steel = steel[0] if steel else None
    if not run:
        try:
            versions = version_lines(None, _maple_root(maple_version))
        except Exception as e:
            versions = ["Maple: %s" % e]
        return [names] + trees + [None, "", "", False, None, [], None, distance_tree] + \
               dist_trees + [versions,
                                  "\n".join(versions) + "\n\n"
                                  "DRY RUN (run=False): inputs accepted, nothing sent to Maple\n\n" + xml]

    # write_file=True: delete an existing target BEFORE the run, so a
    # failed run cannot leave a stale file behind that looks current.
    if write_file and os.path.exists(xml_path):
        try:
            os.remove(xml_path)
        except OSError:
            pass
    fd, tmp = tempfile.mkstemp(prefix="NODEMaple_fastener_", suffix=".xml")
    os.close(fd)
    if xml_input:                                      # a copy: the import writes a .log file beside it
        shutil.copyfile(xml_input, tmp)
    else:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(xml)
    fwd = tmp.replace("\\", "/").replace('"', '\\"')
    script = "\n".join([
        "kernelopts(printbytes=false):", "interface(prettyprint=0):", "with(Units[Simple]):",
        "if not type(NODEBridge, `module`) then",
        '    printf("ERR|NODEBridge not found - rebuild NODELibrary.Utils.maple\\n"):',
        "else",
        '    NODEBridge:-RunXML("%s", "%s"):' % (fwd, CALCTYPE),
        "end if:", "quit:", ""])
    try:
        raw = run_maple_script(script, maple_version)
    finally:
        try:
            if os.path.exists(tmp[:-4] + ".log"):      # import log of the temporary file
                os.remove(tmp[:-4] + ".log")
            if not write_file:
                os.remove(tmp)
        except OSError:
            pass
    order, lc_max, lc_eta, lc_code, summary, err, lc_dist = parse_bridge_output(raw)

    saved = False
    if write_file:
        if err is None:
            shutil.copyfile(tmp, xml_path)
            saved = True
        try:
            os.remove(tmp)
        except OSError:
            pass

    warnings, err = show_warnings(raw, err)      # after saving: a warning does not stop the file
    for i, name in enumerate(names):
        checks = sorted(lc_eta.get(name, []), key=lambda cv: (cv[1], cv[0]))
        trees[0].AddRange([v for _, v in checks], GH_Path(i))
        trees[1].AddRange([k for k, _ in checks], GH_Path(i))
        trees[2].AddRange([lc_max.get(name, -1.0)], GH_Path(i))
        trees[3].AddRange([lc_code.get(name, "")], GH_Path(i))
        distance_tree.AddRange(distance_lines(lc_dist.get(name, [])), GH_Path(i))
    summ = distance_summary(names, lc_dist, steel)
    for m in ("1", "2"):
        rows = summ.get(m, [])
        for j, tr in enumerate(dist_trees):
            tr.AddRange([r[j] for r in rows], GH_Path(int(m) - 1))
    versions = version_lines(raw, _maple_root(maple_version))
    debug = "\n".join(versions) + "\n\n" + ("xml_input: %s\nloadcases: %s\nxml_path : %s (write_file=%s, saved=%s)\n"
             "%d loadcase(s) calculated\nbuildup  : %s\n\n"
             % (xml_input or "<none>", ", ".join(names), xml_path or "<none>", write_file, saved,
                len(lc_max), summary["buildup"] or "-")) + raw
    return [names] + trees + [summary["etamax"], summary["governingloadcase"],
                              summary["governingcode"], saved, err, warnings, summary["buildup"],
                              distance_tree] + dist_trees + [versions, debug]


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    (loadcase_list, eta_tree, check_tree, etamax_tree, code_tree, eta_max,
     governing_loadcase, governing_code, saved, error, warnings, buildup, distance_tree,
     distance_names, distance_actual, distance_min, distance_min_any,
     distance_margin, distance_margin_any, versions, debug) = TimberFastenerDesign(
        project, conn, members, service_class, load_duration, fastener, washer, shearconn, patterns, loads,
        netsection, active_pattern, calculate_814_NA_DE, xml_path, write_file, run,
        maple_version, globals().get("xml_input"))     # a component without this input still works
