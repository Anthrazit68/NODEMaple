# ============================================================================
# Timber Fastener Design - Grasshopper component skeletons (spec Rev 4)
# ============================================================================
# One GHPython script per component. Each input component VALIDATES its
# inputs and emits plain dicts/lists on its output - no XML, no units.
# The runner forwards the plain values to Maple (GH_Fastener* wrapper),
# where units are attached and assignments into WhateverYouNeed happen.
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
#    EXACTLY two members (timber/timber, steel/timber or timber/steel).
# GH inputs : MaterialStandard (list of 2), Grade (list of 2),
#             SubClass (list, steel only), GrainDirection_deg (list of 2),
#             Width_mm (list of 2), Height_mm (list of 2)
# GH output : members (list of 2 dicts)
# ----------------------------------------------------------------------------
def TimberMemberData(MaterialStandard, Grade, SubClass,
                     GrainDirection_deg, Width_mm, Height_mm):
    if len(MaterialStandard) != 2 or len(Grade) != 2 or len(Width_mm) != 2 \
            or len(Height_mm) != 2 or len(GrainDirection_deg) != 2:
        _fail("TimberMemberData needs exactly 2 members "
              "(timber/timber, steel/timber or timber/steel)")
    subs = list(SubClass) + [None, None]          # pad: steel subclass optional
    members = []
    for i in range(2):
        members.append({
            "_type": "member",
            "index": i + 1,                        # 1 = outside, 2 = inside
            "standard": str(MaterialStandard[i]),  # 'Solid timber' | 'NS-EN 10025-2' ...
            "grade": str(Grade[i]),                # 'C24' | 'GL 32c' | 'S 355'
            "subclass": subs[i],                   # steel: '0 - 40 mm'
            "grain_direction_deg": float(GrainDirection_deg[i]),
            "width_mm": float(Width_mm[i]),
            "height_mm": float(Height_mm[i]),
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
# GH inputs : run (bool), xmlPath (str),
#             conn (dict), env (dict), members (list of 2),
#             fastener (dict), washer (dict|None), shearconn (dict|None),
#             patterns (list), loads (list), netsection (dict|None)
# GH outputs: eta_tree, check_tree, etamax_tree, code_tree, info
#
# Two-phase protocol (geometry-before-loadcases). The geometry hash makes
# the empty distance-table errors from 28 Nov impossible: any change to a
# phase-1 input invalidates the result state and forces SetGeometry first.
# ============================================================================
def TimberFastenerDesign(run, xmlPath, conn, env, members, fastener,
                         washer, shearconn, patterns, loads, netsection):
    import json, hashlib
    import Grasshopper
    from Grasshopper import DataTree
    from Grasshopper.Kernel.Types import GH_ObjectWrapper

    out = lambda name: globals()[name]           # GH output access

    eta_tree, check_tree = DataTree[object](), DataTree[object]()
    etamax_tree, code_tree = DataTree[object](), DataTree[object]()

    def info(msg):
        print(msg)

    # ---- dry run: validate only, emit empty trees (ULS-runner pattern) ----
    if not run:
        info("Dry run: inputs accepted, nothing sent to Maple.")
        return eta_tree, check_tree, etamax_tree, code_tree, "dry run"

    # ---- basic validation -------------------------------------------------
    if members is None or len(members) != 2:
        _fail("Runner needs exactly 2 member objects.")
    combo = (conn["material1"], conn["material2"])
    for i, m in enumerate(members):
        is_steel = m["standard"] == "NS-EN 10025-2"   # or a dedicated flag
        if combo[i] == "Steel" and not is_steel:
            _fail("Connection defines part %d as Steel but member %d is timber."
                  % (i + 1, i + 1))
        if combo[i] == "Timber" and is_steel:
            _fail("Connection defines part %d as Timber but member %d is steel."
                  % (i + 1, i + 1))
    if washer is not None and fastener["type"] not in ("Bolt", "Screw"):
        _fail("Washer addon requires a bolt or screw fastener.")
    if netsection is None:
        netsection = TimberNetSectionCheck()          # defaults: ft,0,d both

    # ---- geometry hash: invalidate on any phase-1 change -------------------
    geo_payload = json.dumps([conn, env, members, fastener,
                              washer, shearconn, patterns, netsection],
                             sort_keys=True, default=str)
    geo_hash = hashlib.md5(geo_payload.encode("utf-8")).hexdigest()
    key = str(ghenv.Component.InstanceGuid)
    state = scriptcontext.sticky.setdefault(key, {})
    geometry_stale = state.get("geo_hash") != geo_hash

    # ---- bridge hook -------------------------------------------------------
    # TODO: replace with the SAME transport TimberDesignCheck uses (direct
    # headless call). Values travel WITHOUT units; the Maple wrapper does
    #   x := x * Unit('mm')  etc.
    def maple_call(func, *args):
        return NODEBridge.Call(func, args)        # <-- hook

    # ---- phase 1: geometry (only when stale) --------------------------------
    if geometry_stale:
        info("Geometry changed -> running SetGeometry ...")
        maple_call("GH_FastenerInit", str(xmlPath))
        maple_call("GH_FastenerSetGeometry",
                   conn, env, members, fastener, washer, shearconn,
                   patterns, netsection)
        state["geo_hash"] = geo_hash
    else:
        info("Geometry unchanged -> skipping SetGeometry.")

    # ---- phase 2: loadcases (always safe after phase 1) ---------------------
    results = maple_call("GH_FastenerRunAllLoadcases", list(loads))

    # results: [[ [eta, code], ... ], ...] one inner list per loadcase,
    # each already sorted by (eta desc, code asc) on the Maple side.
    for li, branch in enumerate(results):
        path = Grasshopper.Kernel.Data.GH_Path(li)
        etas = [cv[0] for cv in branch]
        codes = [cv[1] for cv in branch]
        for eta, code in zip(etas, codes):
            eta_tree.Add(eta, path)
            check_tree.Add(code.strip('"'), path)
        etamax_tree.Add(max(etas), path)          # last code = governing
        code_tree.Add(codes[etas.index(max(etas))].strip('"'), path)

    return eta_tree, check_tree, etamax_tree, code_tree, \
        "%d loadcase(s) calculated" % len(results)
