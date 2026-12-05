# ============================================================================
# Timber Fastener Design - Maple-side bridge (Revision 11)
# ============================================================================
# Architecture: the bridge NEVER calls sheet internals directly and NEVER
# registers its own handlers. It operates on the already-open EC5-8 sheet,
# whose startup code has registered:
#   initProc    = NODETimberGUI:-InitSpecific_EC5_8
#   mainProc    = NODETimberGUI:-Main_EC5_8
#   resetProc   = NODETimberGUI:-ResetSpecific_EC5_8
#   xmlProc     = NODETimberGUI:-runAfterXMLImportLocal
#   readProc    = NODETimberGUI:-ReadComponentsSpecific_EC5_8
#   restoreProc = NODETimberGUI:-RunAfterRestoresettings_EC5_8
#
# Placement (build file NODELibrary.Timber.maple, appended last):
#   $include "Timber/NODEFastenerBridge.mm":
#   savelib('NODEFastenerBridge', "this://"):
#
# SCOPING RULES (Rev 5):
#   - Every procedure that touches session state declares its globals
#     explicitly: WhateverYouNeed and suppress_gui. Free names inside a
#     module otherwise resolve to LOCALS; writing into an unassigned
#     local's subscript silently auto-creates a private table.
#
# NET-SECTION VALUE SPELLING (Rev 7 - CONFIRMED against the live sheet):
#   The ComboBox stores the DISPLAY form, spaced, exactly as EC5_62net
#   compares it:
#     "f t,0,d"  (tension, grain)      "f c,0,d"  (compression, grain)
#   (distinct from the materialdata KEYS "f_t0d" / "f_c0d", which are a
#    different thing and unrelated to the combo value).
#   GH sends the compact form "ft,0,d" / "fc,0,d"; the bridge translates.
#
# INIT GUARD + HOOK GUARD (Rev 8/9):
#   - File check uses FileTools[Exists].
#   - UNWIRED HOOKS FAIL LOUDLY (an unassigned proc name called in Maple
#     returns UNEVALUATED - a silent no-op, the failure mode found during
#     the first import tests).
#
# IMPORT WIRING (Rev 10, CORRECTED in Rev 11):
#   The sheet's import is  NODEXML:-XMLFileInOut("import", WhateverYouNeed)
#   with the headless filename as a THIRD argument. Rev 11 corrections
#   after reading XMLFileInOut's source:
#   1. XMLFileInOut itself runs the WHOLE post-import chain:
#        NODEDocumentCommon:-Reset()              (fires resetProc)
#        XMLImport(items, WhateverYouNeed)        (dialog lives here!)
#        runAfterXMLImport(...)                   (xmlProc + restoreProc +
#                                                MainCommon("all"))
#      => the bridge must NOT call runAfterXMLImportLocal /
#         RunAfterRestoresettings_EC5_8 explicitly (Rev 10 did - that
#         would run the restore path twice).
#   2. XMLFileInOut's import branch does NOT pass `filename` to XMLImport
#      yet - REQUIRED PATCH in NODEXML.mm:
#        elif action = "import" then
#            NODEDocumentCommon:-Reset();
#            successful := XMLImport(items, WhateverYouNeed, filename);
#            runAfterXMLImport(successful, WhateverYouNeed);
#      plus the matching guard inside XMLImport: use `filename` instead of
#      DocumentTools:-FileDialog when it is non-empty. (The export branch
#      already passes filename to XMLWrite - that is why November's
#      headless EXPORT worked while import popped a dialog.)
#   3. GUI ENABLED DURING IMPORT: suppress_gui = false while
#      XMLFileInOut runs (the sheet is open; the registered handlers must
#      populate activesettings through the sheet's own machinery).
#      Calculation suppression starts only afterwards.
#
# Preconditions:
#   - the EC5-8 sheet is open in the session (its startup code has run and
#     RegisterHandlers has fired) BEFORE GH_FastenerInit is called
#   - NODEDocumentCommon:-startupcheck() has returned true once (normally
#     done by the sheet itself at startup)
# ============================================================================

NODEFastenerBridge := module()

	description "Headless Grasshopper bridge for the EC5 Section 8 fastener sheet";
	option package;

	export GH_FastenerInit, GH_FastenerSetGeometry, GH_FastenerRunAllLoadcases;

	local AssignPlainConnection, AssignPlainMembers, AssignPlainFastener,
	      AssignPlainAddons, AssignPlainPatterns, SetNeutralGraphicsAttributes,
	      SetNetSectionCombos, CheckValueToSheetString, RequireAssigned;

	# --------------------------------------------------------------------------
	# GH sends "ft,0,d" / "fc,0,d" (compact form). The sheet's ComboBox
	# stores the spaced display form - CONFIRMED in the live sheet, and it
	# matches EC5_62net's comparison string exactly.
	# --------------------------------------------------------------------------
	CheckValueToSheetString := proc(v::string)
		if v = "ft,0,d" then return "f t,0,d"; end if;
		if v = "fc,0,d" then return "f c,0,d"; end if;
		error "unknown net-section check value %1 (expected ft,0,d or fc,0,d)", v;
	end proc:

	# --------------------------------------------------------------------------
	# HOOK GUARD: an unassigned procedure name called in Maple returns
	# UNEVALUATED - a silent no-op, the failure mode found during the
	# first C1 import test (import "succeeded", state stayed unchanged).
	# --------------------------------------------------------------------------
	RequireAssigned := proc(hookname::string)
		if not assigned(parse(hookname)) then
			error "HOOK %1 is not wired yet: the call would return unevaluated "
			      "(silent no-op). Wire the real sheet procedure first.",
			      hookname;
		end if;
	end proc:

	# --------------------------------------------------------------------------
	# Phase 0: load the calculation template INTO the open sheet.
	# IMPORT ONLY - recalculation is phase 2's job.
	#
	# XMLFileInOut runs the whole chain itself (Reset -> XMLImport ->
	# runAfterXMLImport incl. xmlProc/restoreProc/MainCommon("all")), so the
	# bridge adds NOTHING beyond the call. Requires the NODEXML import-branch
	# patch (see header note 2) so the filename reaches XMLImport instead of
	# the dialog.
	# --------------------------------------------------------------------------
	GH_FastenerInit := proc(xmlPath::string)
		global suppress_gui;

		# --- FAIL LOUDLY on a missing template ------------------------------
		if not FileTools[Exists](xmlPath) then
			error "XML template not found: %1 - check the path (and note: "
			      "templates are Maple sheet EXPORTS via XMLFileInOut"
			      "(\"export\",...), not hand-written files)", xmlPath;
		end if;

		# GUI path ENABLED for import: the sheet is open; the registered
		# handlers must run through the sheet's own machinery.
		suppress_gui := false;

		# The sheet's import, headless (filename supplied -> no dialog):
		# Reset + XMLImport + runAfterXMLImport all fire inside, exactly
		# as in the interactive open-file flow.
		use DocumentTools in
			NODEXML:-XMLFileInOut("import", WhateverYouNeed, xmlPath);
		end use;

		# calculation suppression starts only now
		suppress_gui := true;

		return true;
	end proc:

	# --------------------------------------------------------------------------
	# Phase 1: geometry.
	# Writes the plain (unit-free) GH values into WhateverYouNeed with units
	# attached HERE, then drives the sheet's readProc -
	# ReadComponentsSpecific_EC5_8 - with the batch gate FALSE, so the
	# geometry-dependent routines (calculateMinimumdistances, calculate_n_ef,
	# CalculateForcesInConnection, pattern build) populate the distance table.
	#
	# The known distance-table wipe inside ReadComponentsSpecific_EC5_8 is
	# safe in this ordering BY CONSTRUCTION: the wipe is immediately followed
	# by the recalculation pass (the 28-Nov failure mode was a wipe WITHOUT
	# a subsequent recalculation, which the two-phase protocol excludes).
	# --------------------------------------------------------------------------
	GH_FastenerSetGeometry := proc(conn::table, env::table,
		                       members::list(table),
		                       fastener::table,
		                       washer::{table, truefalse},
		                       shearconn::{table, truefalse},
		                       patterns::list(table),
		                       netsection::table)
		global WhateverYouNeed;                 # <- session table, NOT a local
		local struct::table;
		uses Units;

		# --- field-level validation (types are shallow; check the guts) ----
		if not member(conn["material1"], {"Timber", "Steel"}) or
		   not member(conn["material2"], {"Timber", "Steel"}) then
			error "connection materials must be \"Timber\" or \"Steel\", got %1 / %2",
			      conn["material1"], conn["material2"];
		end if;
		if not type(conn["inside_layers"], posint) then
			error "inside_layers must be a positive integer, got %1",
			      conn["inside_layers"];
		end if;
		if nops(members) <> 2 then
			error "exactly 2 members expected (timber/timber, steel/timber or timber/steel), got %1",
			      nops(members);
		end if;
		if washer <> false and not member(fastener["type"], {"Bolt", "Screw"}) then
			error "washer addon requires a Bolt or Screw fastener, got %1",
			      fastener["type"];
		end if;
		if not member(netsection["check_part1"], {"ft,0,d", "fc,0,d"}) or
		   not member(netsection["check_part2"], {"ft,0,d", "fc,0,d"}) then
			error "net-section check values must be \"ft,0,d\" or \"fc,0,d\"";
		end if;

		# batch gate OFF during phase 1 - geometry routines must run
		WhateverYouNeed["calculations"]["calculatingAllLoadcases"] := false;

		struct := WhateverYouNeed["calculations"]["structure"];

		AssignPlainConnection(struct, conn);
		AssignPlainMembers(members, env);
		AssignPlainFastener(struct, fastener);
		AssignPlainAddons(struct, washer, shearconn);
		AssignPlainPatterns(patterns);
		SetNeutralGraphicsAttributes(struct);

		# 6.2 net-section settings: set the sheet's REAL combo components
		# (EC5_62net reads them via GetProperty - a global with a look-alike
		# name would be silently ignored).
		SetNetSectionCombos(netsection);

		# Drive the sheet's registered readProc: reads the component values
		# (with our plain assignments in place), resets + rebuilds the
		# calculatedvalues, and runs the geometry-dependent routines because
		# the batch gate is false. Includes:
		#   NODEFastenerPattern:-ModifyFastenerPattern("AddFastenerPattern", ...)
		NODETimberGUI:-ReadComponentsSpecific_EC5_8();

		return true;
	end proc:

	# --------------------------------------------------------------------------
	# Phase 2: loadcases - batch run through the sheet's own main machinery.
	# The complete load set is written first (no autosave concept: GH owns
	# the loads). Geometry is untouched; the batch gate now stays TRUE so the
	# sheet's own gate skips the geometry-dependent routines per loadcase.
	# --------------------------------------------------------------------------
	GH_FastenerRunAllLoadcases := proc(loads::list(table))
		global WhateverYouNeed, suppress_gui;  # <- both session state
		local lc::table, name::string, f::string,
		      results::list := [], etas::list;
		uses Units;

		# --- field-level validation -----------------------------------------
		for lc in loads do
			if not type(lc["name"], string) then
				error "loadcase name must be a string (free text), got %1",
				      lc["name"];
			end if;
			if not member(type(lc["f_814"]), {float, rational, integer})
			   or not (lc["f_814"] >= 0.5 and lc["f_814"] <= 1.0) then
				error "f_814 (red.factor shear) must be within 0.5 - 1.0, got %1",
				      lc["f_814"];
			end if;
			for f in ["F_axd_kN", "F_hd_kN", "F_vd_kN", "M_yd_kNm",
			          "center_x_mm", "center_y_mm"] do
				if not type(lc[f], numeric) then
					error "loadcase %1: field %2 must be numeric, got %3",
					      lc["name"], f, lc[f];
				end if;
			end do;
		end do;

		WhateverYouNeed["calculations"]["calculatingAllLoadcases"] := true;

		# --- write the COMPLETE load set on every run ----------------------
		WhateverYouNeed["calculations"]["loadcases"] := table();
		for lc in loads do
			name := lc["name"];
			WhateverYouNeed["calculations"]["loadcases"][name] := table([
				"F_axGk" = false, "F_axQk" = false,     # design values only
				"F_hGk"  = false, "F_hQk"  = false,     # (characteristic mode
				"F_vGk"  = false, "F_vQk"  = false,     #  deferred, Rev 4)
				"M_yGk"  = false, "M_yQk"  = false,
				"F_axd"  = lc["F_axd_kN"]  * Unit('kN'),
				"F_hd"   = lc["F_hd_kN"]   * Unit('kN'),
				"F_vd"   = lc["F_vd_kN"]   * Unit('kN'),
				"M_yd"   = lc["M_yd_kNm"]  * Unit('kN*m'),
				"f_814"  = lc["f_814"],
				"loadcenter_x" = lc["center_x_mm"],
				"loadcenter_y" = lc["center_y_mm"]
			]);
		end do;

		results := [];
		for lc in loads do

			WhateverYouNeed["calculations"]["activesettings"]["activeloadcase"]
				:= lc["name"];

			# Run through the registered mainProc pathway, so every per-
			# loadcase setup the sheet does (including EC5_814 with
			# calculate_F_90R, EC5_62net, Write_eta with suppress_gui) happens
			# exactly as in the interactive "calculate all loadcases" flow.
			#
			# HOOK A (preferred): the module-boundary entry, batch argument:
			#   NODEDocumentCommon:-MainCommon("all");
			# HOOK B (alternative, direct mainProc):
			#   NODETimberGUI:-Main_EC5_8();
			NODEDocumentCommon:-MainCommon("all");

			# HOOK: collect the etas/codes of THIS loadcase from the Write_eta
			# destination (results table / eta store), sorted by
			# (eta desc, code asc) - the same deterministic ordering the ULS
			# runner relies on. Strip Maple quoting on codes.
			RequireAssigned("CollectEtaAndCodes");
			etas := CollectEtaAndCodes();

			results := [op(results), etas];
		end do;

		# leave the sheet in interactive-clean state
		WhateverYouNeed["calculations"]["calculatingAllLoadcases"] := false;
		suppress_gui := false;

		return results;   # [ per loadcase: sorted [[eta, code], ...] ]
	end proc:

	# ==========================================================================
	# Plain-value assignment helpers (units attached ONLY here)
	# ==========================================================================

	AssignPlainConnection := proc(struct::table, conn::table)
		uses Units;
		struct["connection"]["connection1"] := conn["material1"];
		struct["connection"]["connection2"] := conn["material2"];
		struct["connection"]["connectionInsideLayers"] := conn["inside_layers"];
		struct["connection"]["connectionInsideTolerance"]
			:= conn["layer_tolerance_mm"] * Unit('mm');
		# bout1: outermost lamella thickness; absent => false (C1/C2/C3/C5).
		# GH sends `false` when unset (never NULL).
		if conn["bout1_mm"] = false then
			struct["connection"]["bout1"] := false;
		else
			struct["connection"]["bout1"] := conn["bout1_mm"] * Unit('mm');
		end if;
	end proc:

	AssignPlainMembers := proc(members::list(table), env::table)
		global WhateverYouNeed;                 # <- passed into the HOOK
		# HOOK: registers grades/sections in the material/section catalogues
		# and composes the active-setting strings, e.g.
		#   activematerial1 := cat(grade, " / Service class ", sc, " / ", ldc)
		#   activesection1  := cat("Rectangular / ", w,
		#       `if`(bout1 set, cat("(", bout1, ")"), ""), "x", h)
		# (steel side: activematerialsteel / activesectionsteel, cf. C4)
		# Reuse whatever the ULS check already uses for string composition,
		# extended with the bout1 "(t)" infix and the steel attributes.
		RequireAssigned("RegisterMembers_EC5_8");
		RegisterMembers_EC5_8(members, env, WhateverYouNeed);
	end proc:

	AssignPlainFastener := proc(struct::table, fastener::table)
		uses Units;
		struct["fastener"]["chosenFastener"]   := fastener["type"];
		struct["fastener"]["calculateAsNail"]  := fastener["calculate_as_nail"];
		struct["fastener"]["nailForm"]         := fastener["shape"];
		struct["fastener"]["nailSurface"]      := fastener["surface"];
		struct["fastener"]["boltgrade"]        := fastener["bolt_grade"];
		struct["fastener"]["fastenerProducer"] := fastener["producer"];
		struct["fastener"]["fastenerProduct"]  := fastener["product"];
		struct["fastener"]["fastener_d"]  := fastener["d_mm"]  * Unit('mm');
		struct["fastener"]["fastener_ls"] := fastener["ls_mm"] * Unit('mm');
		struct["fastener"]["fastener_dh"] := fastener["dh_mm"] * Unit('mm');
		struct["fastener"]["predrilled"]          := fastener["predrilled"];
		struct["fastener"]["ignoreReqPredrilled"] := fastener["ignore_predrill_req"];
		struct["fastener"]["staggered1"]          := fastener["staggered1"];
		struct["fastener"]["staggered2"]          := fastener["staggered2"];
		struct["fastener"]["alphaScrew"] := fastener["alpha_screw_deg"] * Unit('arcdeg');
	end proc:

	AssignPlainAddons := proc(struct::table, washer::{table, truefalse},
	                          shearconn::{table, truefalse})
		uses Units;
		# washer: absent => format defaults (GH sends `false`, never NULL)
		if washer = false then
			struct["fastener"]["washerProducer"]  := false;
			struct["fastener"]["washerProduct"]   := false;
			struct["fastener"]["screwWithWasher"] := false;
		else
			struct["fastener"]["washerProducer"]  := washer["producer"];
			struct["fastener"]["washerProduct"]   := washer["product"];
			struct["fastener"]["screwWithWasher"] := washer["screw_with_washer"];
		end if;

		# shear connector: absent => "-" + false defaults (C1-C4 style).
		# NOTE: "-" is a STRING here. The XML file serialises it as '-',
		# but in Maple code the single-quoted '-' is the delayed minus
		# OPERATOR, not the string - use "-" only.
		if shearconn = false then
			struct["fastener"]["ShearConnector"] := "-";
		else
			if not member(shearconn["connector_type"],
			       {"Sharp Metal", "Split ring", "Toothed-plate"}) then
				error "unknown connector type %1", shearconn["connector_type"];
			end if;
			struct["fastener"]["ShearConnector"] := shearconn["connector_type"];
			if shearconn["connector_type"] = "Sharp Metal" then
				struct["fastener"]["SharpMetalProduct"]  := shearconn["product"];
				struct["fastener"]["SharpMetalProducer"] := shearconn["producer"];
				struct["fastener"]["SharpMetalStripes"]  := shearconn["stripes"];
				struct["fastener"]["SharpMetalLength"]
					:= shearconn["length_mm"] * Unit('mm');
			elif shearconn["connector_type"] = "Split ring" then
				struct["fastener"]["SplitRingtype"] := shearconn["ring_type"];
				struct["fastener"]["SplitRingdc"]
					:= shearconn["dc_mm"] * Unit('mm');
				# h_e is looked up from fastenervalues["SplitRinghc"] (catalogue)
			elif shearconn["connector_type"] = "Toothed-plate" then
				struct["fastener"]["ToothedPlatesides"] := shearconn["sides"];
				struct["fastener"]["ToothedPlatetype"]  := shearconn["plate_type"];
				struct["fastener"]["ToothedPlatedc"]
					:= shearconn["dc_mm"] * Unit('mm');
			end if;
		end if;
	end proc:

	AssignPlainPatterns := proc(patterns::list(table))
		global WhateverYouNeed;                 # <- passed into the HOOK
		# HOOK: serialise the UNLIMITED pattern/group list into the indexed
		# attribute scheme (grid_x(i), center_x(i), grid_alpha_1(i), ...) or
		# FastenerPatternCoordinates for the coordinate-list variant;
		# Tekla-notation strings pass through unparsed (sheet-side parser).
		# Node rebuild happens in ReadComponentsSpecific_EC5_8 via
		# NODEFastenerPattern:-ModifyFastenerPattern.
		RequireAssigned("BuildFastenerPatterns_EC5_8");
		BuildFastenerPatterns_EC5_8(patterns, WhateverYouNeed);
	end proc:

	# GH omits graphics data (decision 5.3) -> neutral defaults, so the
	# format's cut/angle/length attributes stay valid for re-export.
	SetNeutralGraphicsAttributes := proc(struct::table)
		uses Units;
		local side::string, kind::string;
		for side in ["left", "right"] do
			for kind in ["1", "2", "steel"] do
				struct["connection"][cat("cut", side, kind)] := "cut rect.";
				struct["connection"][cat("angle", side, kind)] := 90 * Unit('arcdeg');
				if struct["connection"][cat("length", side, kind)] <> false then
					struct["connection"][cat("length", side, kind)]
						:= 0 * Unit('mm');
				end if;
			end do;
		end do;
	end proc:

	# --------------------------------------------------------------------------
	# 6.2 net-section settings: set the SHEET'S REAL ComboBox components,
	# because EC5_62net reads them via GetProperty(cat("ComboBox_Anet_...",
	# part), value). If a component does not exist (fully headless mode),
	# record the intent in WhateverYouNeed["settings"] and warn - the
	# current EC5_62net cannot read the setting without its GUI component.
	# --------------------------------------------------------------------------
	SetNetSectionCombos := proc(netsection::table)
		global WhateverYouNeed;
		local part::string, cname::string, sheetval::string, v::string;
		for part in ["1", "2"] do
			v := netsection[cat("check_part", part)];
			sheetval := CheckValueToSheetString(v);   # "ft,0,d" -> "f t,0,d"
			cname := cat("ComboBox_Anet_pargrain", part);
			if ComponentExists(cname) then
				SetProperty(cname, value, sheetval);
			else
				WARNING("component %1 not found; net-section check value %2 recorded in settings only",
				        cname, sheetval);
				WhateverYouNeed["settings"][cname] := sheetval;
			end if;
		end do;
	end proc:

end module:
