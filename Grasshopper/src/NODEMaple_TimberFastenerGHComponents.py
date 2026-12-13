# ============================================================================
# Timber Fastener Design - Grasshopper component skeletons (spec Rev 4)
# ============================================================================
# One GHPython script per component. Each input component VALIDATES its
# inputs and emits plain dicts/lists on its output - no XML, no units.
# The runner writes these values as a NODEMaple XML file (the same format
# the Maple sheet exports) and runs it headless through
# NODEBridge:-RunXML in a fresh cmaple (backlog #11c) - the same,
# validated path as the XML runner. Units are attached in the XML text.
#
# Component layout on canvas:
#
#   [TimberConnectionDefinition] --+
#   [Environment (reused ULS)]  ---+  service class / load-duration class
#   [TimberMemberData]          ---+
#   [TimberFastenerDefinition]  ---+--> [TimberFastenerDesign runner]
#   [TimberFastenerWasher] (opt)-+
#   [TimberShearConnector] (opt)-+
#   [TimberFastenerPattern]     ---+
#   [TimberConnectionLoads]     ---+
#   [TimberNetSectionCheck] (opt)+
#
# Convention: unconnected optional addons arrive as None -> the Maple
# wrapper writes the format defaults ('false' / ShearConnector='-').
# ============================================================================


def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


# ----------------------------------------------------------------------------
# 1. TimberConnectionDefinition  (block: Connection)
# GH inputs : Material1Outside (str: Timber|Steel), Material2Inside,
#             InsideLayers (int), LayerTolerance (float, mm),
#             OuterLamellaThickness (float, mm, OPTIONAL -> None if unset)
# GH output : conn (dict)
# ----------------------------------------------------------------------------
def TimberConnectionDefinition(Material1Outside, Material2Inside,
                               InsideLayers, LayerTolerance,
                               OuterLamellaThickness=None):
    if Material1Outside not in ("Timber", "Steel"):
        _fail("Material1Outside must be Timber or Steel, got %r" % Material1Outside)
    if Material2Inside not in ("Timber", "Steel"):
        _fail("Material2Inside must be Timber or Steel, got %r" % Material2Inside)
    if int(InsideLayers) < 1:
        _fail("InsideLayers must be >= 1 (C4 uses 13 for slotted-in plates)")
    # bout1: outermost lamella thickness in multi-part connections.
    # None => 'false' (uniform outer members, as in C1/C2/C3/C5).
    return {
        "_type": "connection",
        "material1": Material1Outside,
        "material2": Material2Inside,
        "inside_layers": int(InsideLayers),
        "layer_tolerance_mm": float(LayerTolerance),
        "bout1_mm": float(OuterLamellaThickness) if OuterLamellaThickness is not None else None,
    }


# ----------------------------------------------------------------------------
# 2. Environment  -> reuse the existing ULS component unchanged.
#    Emits: {"service_class": 1|2|3, "load_duration_class": "Short-term", ...}


# ----------------------------------------------------------------------------
# 3. TimberMemberData  (block: Material and section data)
#    EXACTLY two members (timber/timber; steel members are not yet supported
#    by the Grasshopper path - no validated steel example yet).
# GH inputs : MaterialStandard (list of 2), Grade (list of 2),
#             SubClass (list, steel only), GrainDirection_deg (list of 2),
#             Width_mm (list of 2), Height_mm (list of 2),
#             LengthLeft_mm, LengthRight_mm (list of 2) - member length left /
#               right of the connection centre; they define the member
#               outline and so the end distances (calculation input!)
#             CutLeft, CutRight (list of 2, default "cut rect.")
#             AngleLeft_deg, AngleRight_deg (list of 2, default 90)
# GH output : members (list of 2 dicts)
# ----------------------------------------------------------------------------
def TimberMemberData(MaterialStandard, Grade, SubClass,
                     GrainDirection_deg, Width_mm, Height_mm,
                     LengthLeft_mm, LengthRight_mm,
                     CutLeft=None, CutRight=None,
                     AngleLeft_deg=None, AngleRight_deg=None):
    def two(v, name, default=None):
        v = list(v) if v else []
        if not v and default is not None:
            v = [default, default]
        if len(v) != 2:
            _fail("TimberMemberData: %s needs exactly 2 values (one per member)" % name)
        return v
    std, grd = two(MaterialStandard, "MaterialStandard"), two(Grade, "Grade")
    gd, w, h = two(GrainDirection_deg, "GrainDirection_deg"), two(Width_mm, "Width_mm"), two(Height_mm, "Height_mm")
    ll, lr = two(LengthLeft_mm, "LengthLeft_mm"), two(LengthRight_mm, "LengthRight_mm")
    cl, cr = two(CutLeft, "CutLeft", "cut rect."), two(CutRight, "CutRight", "cut rect.")
    al, ar = two(AngleLeft_deg, "AngleLeft_deg", 90.0), two(AngleRight_deg, "AngleRight_deg", 90.0)
    subs = list(SubClass or []) + [None, None]     # pad: steel subclass optional
    members = []
    for i in range(2):
        members.append({
            "_type": "member",
            "index": i + 1,                        # 1 = outside, 2 = inside
            "standard": str(std[i]),               # 'Solid timber' | 'Glulam' ...
            "grade": str(grd[i]),                  # 'C24' | 'GL 32c'
            "subclass": subs[i],
            "grain_direction_deg": float(gd[i]),
            "width_mm": float(w[i]),
            "height_mm": float(h[i]),
            "length_left_mm": float(ll[i]),
            "length_right_mm": float(lr[i]),
            "cut_left": str(cl[i]),
            "cut_right": str(cr[i]),
            "angle_left_deg": float(al[i]),
            "angle_right_deg": float(ar[i]),
        })
    return members


# ----------------------------------------------------------------------------
# 4. TimberFastenerDefinition  (block: Fasteners - core fastener only)
# GH inputs : FastenerType (str), CalculateAsNail (bool), Shape, Surface,
#             BoltGrade (str), Producer, Product,
#             Diameter_mm, PointsideLength_mm, HeadSideHole_mm,
#             Predrilled (bool), IgnorePredrillRequirement (bool),
#             Staggered1 (bool), Staggered2 (bool), AlphaScrew_deg (float)
# GH output : fastener (dict)
# ----------------------------------------------------------------------------
def TimberFastenerDefinition(FastenerType, CalculateAsNail, Shape, Surface,
                             BoltGrade, Producer, Product,
                             Diameter_mm, PointsideLength_mm, HeadSideHole_mm,
                             Predrilled, IgnorePredrillRequirement,
                             Staggered1, Staggered2, AlphaScrew_deg):
    if FastenerType not in ("Bolt", "Dowel", "Nail", "Screw"):
        _fail("FastenerType must be Bolt/Dowel/Nail/Screw, got %r" % FastenerType)
    return {
        "_type": "fastener",
        "type": FastenerType,
        "calculate_as_nail": bool(CalculateAsNail),
        "shape": str(Shape),
        "surface": str(Surface),
        "bolt_grade": str(BoltGrade),
        "producer": str(Producer),
        "product": str(Product),
        "d_mm": float(Diameter_mm),
        "ls_mm": float(PointsideLength_mm),
        "dh_mm": float(HeadSideHole_mm),
        "predrilled": bool(Predrilled),
        "ignore_predrill_req": bool(IgnorePredrillRequirement),
        "staggered1": bool(Staggered1),
        "staggered2": bool(Staggered2),
        "alpha_screw_deg": float(AlphaScrew_deg),
    }


# ----------------------------------------------------------------------------
# 4a. TimberFastenerWasher  (OPTIONAL addon - do not wire if unused)
# GH inputs : WasherProducer, WasherProduct, ScrewWithWasher (bool)
# GH output : washer (dict)   [runner treats unconnected input as None]
# ----------------------------------------------------------------------------
def TimberFastenerWasher(WasherProducer, WasherProduct, ScrewWithWasher):
    return {
        "_type": "washer",
        "producer": str(WasherProducer),   # e.g. 'ROTHOBLAAS'
        "product": str(WasherProduct),     # 'ULS DIN 1052' | 'HUS' | 'HBS'
        "screw_with_washer": bool(ScrewWithWasher),
    }


# ----------------------------------------------------------------------------
# 4b. TimberShearConnector  (OPTIONAL addon - do not wire if unused)
# GH inputs : ConnectorType (Sharp Metal|Split ring|Toothed-plate) +
#             the parameter set of the chosen type (unwired = None)
# GH output : shearconn (dict) [runner treats unconnected input as None]
# ----------------------------------------------------------------------------
def TimberShearConnector(ConnectorType,
                         SharpMetalType=None, SharpMetalProducer=None,
                         SharpMetalStripes=None, SharpMetalLength_mm=None,
                         SplitRingType=None, SplitRing_dc_mm=None,
                         ToothedPlateSides=None, ToothedPlateType=None,
                         ToothedPlate_dc_mm=None):
    tc = {
        "_type": "shearconnector",
        "connector_type": ConnectorType,
    }
    if ConnectorType == "Sharp Metal":
        tc.update({"product": SharpMetalType, "producer": SharpMetalProducer,
                   "stripes": SharpMetalStripes, "length_mm": SharpMetalLength_mm})
    elif ConnectorType == "Split ring":
        tc.update({"ring_type": SplitRingType, "dc_mm": SplitRing_dc_mm})
    elif ConnectorType == "Toothed-plate":
        tc.update({"sides": ToothedPlateSides, "plate_type": ToothedPlateType,
                   "dc_mm": ToothedPlate_dc_mm})
    else:
        _fail("ConnectorType must be Sharp Metal / Split ring / Toothed-plate")
    return tc


# ----------------------------------------------------------------------------
# 5. TimberFastenerPattern  (block: Geometry)  - UNLIMITED list of patterns
#    Each pattern = grid group(s) OR an explicit coordinate list (never both).
#    GridDefinition uses Tekla notation strings ('2*60', '4*100 3*100') -
#    passed through unmodified; parsing happens on the Maple side.
# GH inputs : PatternType (grid|circular),
#             CenterX_mm, CenterY_mm   (lists, one per group)
#             GridDefX, GridDefY       (lists of Tekla strings, one per group)
#             Alpha1_deg, Alpha2_deg   (lists, one per group)
#             OR Coordinates (string '0, 0, 0-100, 0-200' / list of pairs)
#             ReactionForces (bool), Units (default 'mm')
# GH output : pattern (dict) - one per component instance; the runner
#             consumes a LIST of these.
# ----------------------------------------------------------------------------
def TimberFastenerPattern(PatternType, CenterX_mm, CenterY_mm,
                          GridDefX, GridDefY, Alpha1_deg, Alpha2_deg,
                          Coordinates=None, ReactionForces=False, Units="mm"):
    if PatternType not in ("grid", "circular"):
        _fail("PatternType must be grid or circular, got %r" % PatternType)
    p = {"_type": "pattern", "pattern_type": PatternType,
         "reactionforces": bool(ReactionForces), "units": Units,
         "groups": [], "coordinates": None}
    if Coordinates is not None:
        if GridDefX or GridDefY:
            _fail("A pattern takes EITHER grid groups OR a coordinate list")
        p["coordinates"] = Coordinates          # passthrough, Maple parses
    else:
        n = len(CenterX_mm)
        if not (len(CenterY_mm) == len(GridDefX) == len(GridDefY)
                == len(Alpha1_deg) == len(Alpha2_deg) == n):
            _fail("Pattern group lists must have equal length (one per group)")
        for i in range(n):
            p["groups"].append({
                "center_x_mm": float(CenterX_mm[i]),
                "center_y_mm": float(CenterY_mm[i]),
                "grid_x": str(GridDefX[i]),      # Tekla notation, unparsed
                "grid_y": str(GridDefY[i]),
                "alpha1_deg": float(Alpha1_deg[i]),
                "alpha2_deg": float(Alpha2_deg[i]),
            })
    return p


# ----------------------------------------------------------------------------
# 6. TimberConnectionLoads  (block: Loads) - DESIGN VALUES ONLY (Rev 4/Q3)
#    One object per loadcase; the runner consumes a LIST of these.
# GH inputs : LoadcaseName (str, free text - C4 uses 'Anet','Fbs,Rd',...),
#             F_axd_kN, F_hd_kN, F_vd_kN, M_yd_kNm, RedFactor_f814 (0.5-1.0),
#             LoadCenterX_mm, LoadCenterY_mm
# GH output : load (dict)
# ----------------------------------------------------------------------------
def TimberConnectionLoads(LoadcaseName, F_axd_kN, F_hd_kN, F_vd_kN,
                          M_yd_kNm, RedFactor_f814,
                          LoadCenterX_mm=0.0, LoadCenterY_mm=0.0):
    f814 = float(RedFactor_f814)
    if not 0.5 <= f814 <= 1.0:
        _fail("f_814 (red.factor shear) must be within 0.5 - 1.0")
    return {
        "_type": "load",
        "name": str(LoadcaseName),           # free-text, NOT an integer
        "F_axd_kN": float(F_axd_kN),
        "F_hd_kN": float(F_hd_kN),
        "F_vd_kN": float(F_vd_kN),
        "M_yd_kNm": float(M_yd_kNm),
        "f_814": f814,
        "center_x_mm": float(LoadCenterX_mm),
        "center_y_mm": float(LoadCenterY_mm),
    }


# ----------------------------------------------------------------------------
# 7. TimberNetSectionCheck  (block 6.2) - SETTINGS ONLY.
#    Anet/Inet/ratios/F_xEd/eta are RESULTS from EC5_62net, not inputs.
# GH inputs : CheckValuePart1 (ft,0,d|fc,0,d), CheckValuePart2 (ditto)
# GH output : netsection (dict)   [optional component; default ft,0,d both]
# ----------------------------------------------------------------------------
def TimberNetSectionCheck(CheckValuePart1="ft,0,d", CheckValuePart2="ft,0,d"):
    for v in (CheckValuePart1, CheckValuePart2):
        if v not in ("ft,0,d", "fc,0,d"):
            _fail("Check value must be 'ft,0,d' or 'fc,0,d', got %r" % v)
    return {"_type": "netsection",
            "check_part1": CheckValuePart1,
            "check_part2": CheckValuePart2}


# ============================================================================
# RUNNER: TimberFastenerDesign
# ----------------------------------------------------------------------------
# GH inputs : run (bool), xmlPath (str, optional: where to keep the written
#               XML file; empty = temporary file),
#             conn (dict), env (dict), members (list of 2),
#             fastener (dict), washer (dict|None), shearconn (dict|None),
#             patterns (list), loads (list), netsection (dict|None),
#             activePattern (int, 1-based, default 1),
#             calculate814NADE (bool, default True),
#             maple_version (str, e.g. "2026")
# GH outputs: eta_tree, check_tree, etamax_tree, code_tree, eta_max,
#             governing_loadcase, governing_code, error, info, debug
#
# The plain values are written as a NODEMaple XML file (fastener_xml) and
# run by NODEBridge:-RunXML - exactly the path of the XML runner, validated
# against the NTNU C1 baseline. One fresh cmaple per run: no session state,
# so no geometry/loads phases are needed.
# ============================================================================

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


def fastener_xml(conn, env, members, fastener, washer, shearconn,
                 patterns, loads, netsection, active_pattern=1,
                 na_de_814=True, position=("GH", "Grasshopper fastener design"),
                 project=("", "", "")):
    """Plain Grasshopper values -> NODEMaple XML text (Section 8)."""
    if any(m["standard"] == "NS-EN 10025-2" for m in members) or \
            "Steel" in (conn["material1"], conn["material2"]):
        _fail("Steel members are not supported by the Grasshopper fastener "
              "path yet (no validated steel example) - use the Maple sheet "
              "or an XML export with the XML runner.")
    if not loads:
        _fail("No loadcases connected.")
    if not patterns:
        _fail("No fastener pattern connected.")
    if not 1 <= int(active_pattern) <= len(patterns):
        _fail("activePattern %s outside 1..%d" % (active_pattern, len(patterns)))
    netsection = netsection or {"check_part1": "ft,0,d", "check_part2": "ft,0,d"}
    sheet = {"ft,0,d": "f t,0,d", "fc,0,d": "f c,0,d"}

    sc, ldc = env["service_class"], env["load_duration_class"]
    act = {"activeloadcase": loads[0]["name"], "activematerial": "",
           "activesection": "", "activeFastenerPattern": str(int(active_pattern)),
           "calculate_814_NA_DE": "true" if na_de_814 else "false"}
    bout1 = conn.get("bout1_mm")
    for m in members:
        k = str(m["index"])
        act["activematerial" + k] = "%s / Service class %s / %s" % (m["grade"], sc, ldc)
        wtxt = _num(m["width_mm"])
        if k == "1" and bout1:
            wtxt += "(%s)" % _num(bout1)
        act["activesection" + k] = "Rectangular / %sx%s" % (wtxt, _num(m["height_mm"]))

    lcs = []
    for lc in loads:
        lcs.append({"name": lc["name"],
                    "F_axGk": "false", "F_axQk": "false", "F_axd": _unit(lc["F_axd_kN"], "kN"),
                    "F_hGk": "false", "F_hQk": "false", "F_hd": _unit(lc["F_hd_kN"], "kN"),
                    "F_vGk": "false", "F_vQk": "false", "F_vd": _unit(lc["F_vd_kN"], "kN"),
                    "M_yGk": "false", "M_yQk": "false", "M_yd": _unit(lc["M_yd_kNm"], "kN*m"),
                    "f_814": _num(lc["f_814"]),
                    "loadcenter_x": _num(lc["center_x_mm"]),
                    "loadcenter_y": _num(lc["center_y_mm"])})

    c = {"bout1": _unit(bout1, "mm") if bout1 else "false",
         "Anet_pargrain1": sheet[netsection["check_part1"]],
         "Anet_pargrain2": sheet[netsection["check_part2"]],
         "connection1": conn["material1"], "connection2": conn["material2"],
         "connectionInsideLayers": str(int(conn["inside_layers"])),
         "connectionInsideTolerance": _unit(conn.get("layer_tolerance_mm") or 0, "mm")}
    for m in members:
        k = str(m["index"])
        c["angleleft" + k] = _unit(m["angle_left_deg"], "arcdeg")
        c["angleright" + k] = _unit(m["angle_right_deg"], "arcdeg")
        c["cutleft" + k], c["cutright" + k] = m["cut_left"], m["cut_right"]
        c["lengthleft" + k] = _unit(m["length_left_mm"], "mm")
        c["lengthright" + k] = _unit(m["length_right_mm"], "mm")
        c["graindirection" + k] = _num(m["grain_direction_deg"])
    for k in ("angleleft", "angleright", "cutleft", "cutright", "lengthleft",
              "lengthright", "graindirection"):
        c[k + "steel"] = "false"

    f = {"chosenFastener": fastener["type"],
         "calculateAsNail": "true" if fastener["calculate_as_nail"] else "false",
         "nailForm": fastener["shape"] or "false", "nailSurface": fastener["surface"] or "false",
         "fastenerProducer": fastener["producer"], "fastenerProduct": fastener["product"],
         # diameter as a float (12.0): the fastener catalogue is indexed by
         # float diameters, and 12 and 12.0 are different Maple table keys
         "fastener_d": "%r*Units:-Unit(mm)" % float(fastener["d_mm"]),
         "fastener_ls": _unit(fastener["ls_mm"], "mm"),
         "fastener_dh": _unit(fastener["dh_mm"], "mm"),
         "predrilled": "true" if fastener["predrilled"] else "false",
         "ignoreReqPredrilled": "true" if fastener["ignore_predrill_req"] else "false",
         "staggered1": "true" if fastener["staggered1"] else "false",
         "staggered2": "true" if fastener["staggered2"] else "false",
         "alphaScrew": _unit(fastener["alpha_screw_deg"], "arcdeg"),
         "washerProducer": "false", "washerProduct": "false", "screwWithWasher": "false",
         "ShearConnector": "-", "SharpMetalProduct": "false", "SharpMetalProducer": "false",
         "SharpMetalStripes": "false", "SharpMetalLength": "0", "SplitRingtype": "false",
         "SplitRingdc": "false", "ToothedPlatesides": "false", "ToothedPlatetype": "false",
         "ToothedPlatedc": "false"}
    if fastener.get("bolt_grade") and fastener["type"] == "Bolt":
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
                      "SharpMetalLength": _unit(shearconn["length_mm"], "mm")})
        elif t == "Split ring":
            f.update({"SplitRingtype": shearconn["ring_type"], "SplitRingdc": _unit(shearconn["dc_mm"], "mm")})
        elif t == "Toothed-plate":
            f.update({"ToothedPlatesides": shearconn["sides"], "ToothedPlatetype": shearconn["plate_type"],
                      "ToothedPlatedc": _unit(shearconn["dc_mm"], "mm")})

    pats = []
    for i, pt in enumerate(patterns, 1):
        a = {"name": str(i), "reactionforces": "true" if pt["reactionforces"] else "false",
             "FastenerPatternUnits": pt.get("units") or "mm",
             "FastenerPatternCoordinates": pt["coordinates"] if pt.get("coordinates") else "false"}
        groups = pt.get("groups") or []
        if len(groups) > 3:
            _fail("Pattern %d: at most 3 groups, got %d" % (i, len(groups)))
        for j in range(1, 4):
            if j <= len(groups):
                g = groups[j - 1]
                a.update({"grid_x%d" % j: g["grid_x"], "grid_y%d" % j: g["grid_y"],
                          "center_x%d" % j: _num(g["center_x_mm"]), "center_y%d" % j: _num(g["center_y_mm"]),
                          "grid_alpha_1%d" % j: _num(g["alpha1_deg"]), "grid_alpha_2%d" % j: _num(g["alpha2_deg"]),
                          "FastenerPatternType%d" % j: pt["pattern_type"]})
            else:
                a["FastenerPatternType%d" % j] = "-"
        pats.append(a)

    ct = "NS-EN 1995-1-1, Section 8: Fasteners"
    X = ['<?xml version="1.0" encoding="UTF-8"?>',
         "<database version = '2025-01' source_software = 'https://github.com/Anthrazit68/NODEMaple'>",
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
    lc_max, lc_eta, lc_code, order = {}, {}, {}, []
    summary = {"etamax": None, "governingloadcase": "", "governingcode": ""}
    err = None
    for line in raw.splitlines():
        s = line.strip(); parts = s.split("|")
        if s.startswith("REC|lcorder|") and len(parts) >= 4:
            order = [n for n in parts[3].split(",") if n]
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
        elif s.startswith("ERR|") and err is None:
            err = s[4:]
    if err is None and summary["etamax"] is None:
        err = "no result from Maple (no summary line) - see debug"
    return order, lc_max, lc_eta, lc_code, summary, err


def run_maple_script(script, maple_version="2026", timeout=300):
    """Fresh cmaple per run (same contract as the other runners)."""
    import os, subprocess
    root = os.environ.get("MAPLE") or os.path.join(r"C:\Program Files", "Maple %s" % maple_version)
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


def TimberFastenerDesign(run, xmlPath, conn, env, members, fastener,
                         washer, shearconn, patterns, loads, netsection,
                         activePattern=1, calculate814NADE=True,
                         maple_version="2026"):
    import os, tempfile
    import Grasshopper
    from Grasshopper import DataTree
    from Grasshopper.Kernel.Data import GH_Path

    trees = [DataTree[object]() for _ in range(4)]   # eta, check, etamax, code
    if members is None or len(members) != 2:
        _fail("Runner needs exactly 2 member objects.")
    if washer is not None and fastener["type"] not in ("Bolt", "Screw"):
        _fail("Washer addon requires a bolt or screw fastener.")
    xml = fastener_xml(conn, env, members, fastener, washer, shearconn,
                       list(patterns), list(loads), netsection,
                       activePattern or 1, bool(calculate814NADE))
    if not run:
        return trees + [None, "", "", "DRY RUN (run=False)",
                        "dry run: inputs accepted, nothing sent to Maple", xml]

    path = str(xmlPath).strip() if xmlPath else ""
    if not path:
        fd, path = tempfile.mkstemp(prefix="NODEMaple_fastener_", suffix=".xml")
        os.close(fd)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(xml)
    fwd = path.replace("\\", "/").replace('"', '\\"')
    script = "\n".join([
        "kernelopts(printbytes=false):", "interface(prettyprint=0):", "with(Units[Simple]):",
        "if not type(NODEBridge, `module`) then",
        '    printf("ERR|NODEBridge not found - rebuild NODELibrary.Utils.maple\\n"):',
        "else",
        '    NODEBridge:-RunXML("%s", "NS-EN 1995-1-1, Section 8: Fasteners"):' % fwd,
        "end if:", "quit:", ""])
    raw = run_maple_script(script, maple_version)
    order, lc_max, lc_eta, lc_code, summary, err = parse_bridge_output(raw)

    names = [lc["name"] for lc in loads]               # input order
    for i, name in enumerate(names):
        checks = sorted(lc_eta.get(name, []), key=lambda cv: (cv[1], cv[0]))
        trees[0].AddRange([v for _, v in checks], GH_Path(i))
        trees[1].AddRange([k for k, _ in checks], GH_Path(i))
        trees[2].AddRange([lc_max.get(name, -1.0)], GH_Path(i))
        trees[3].AddRange([lc_code.get(name, "")], GH_Path(i))
    info = "%d loadcase(s) calculated, XML: %s" % (len(lc_max), path)
    return trees + [summary["etamax"], summary["governingloadcase"],
                    summary["governingcode"], err, info, raw]

