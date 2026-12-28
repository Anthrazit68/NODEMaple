# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details: https://www.gnu.org/licenses/gpl-3.0.txt

# ============================================================================
# NODEBridge - headless entry points for Grasshopper and scripts (backlog #11)
# ============================================================================
# One fresh cmaple process per run. The Python side (Grasshopper components,
# XML runner) only passes values in and parses the output lines; everything
# Maple-side lives here, so it is rebuilt with the libraries instead of being
# copied into every Grasshopper component.
#
#   Session(calculationtype)          headless start of a calculation type
#                                     (prints the environment first)
#   Environment()                     Maple version and library builds
#   ImportXML(file)                   XML import + parse check + member data
#   RunLoadcases(names)               loadcase loop, prints the REC lines
#   SetMember(material, section)      EC5-6: active member from the catalogue
#   ExportXML(file)                   save the session to XML
#   RunXML(file, calculationtype)     Session + ImportXML + RunLoadcases
#
# Output grammar (one line each, parsed by the Python side):
#   REC|env|maple|<Maple version>     running Maple, e.g. Maple 2027.0
#   REC|env|library|<lib>|<built>|<built with Maple>|<commit>|<workbook>
#                                     build stamp of each library
#                                     (build/BuildStamp.mpl); "no build
#                                     stamp" in <built> for older builds
#   REC|env|code|<generation>|<annex> settings the loadcases are calculated
#                                     with, e.g. 1|NO
#   REC|lv|text|<loadvariables>       REC|template|<key>|<value>
#   REC|lcorder|text|<n1>|<n2>|...        REC|lc|<lc>|etamax|<eta>
#   REC|eta|<lc>|<code>|<eta>         REC|code|<lc>|<code>|-
#   REC|usedcode|<lc>|<ref>|<text>    (equation reference and description
#                                      of the governing check, if the
#                                      calculation provides them)
#   REC|summary|governingusedcode|<ref>
#   REC|summary|governingdescription|<text>
#   REC|summary|etamax|<eta>          REC|summary|governingloadcase|<lc>
#   REC|summary|governingcode|<code>  REC|summary|failed|<n>
#   REC|dist|<lc>|<member>|<name>|<actual>|<min>|<min any angle>|<status>
#                                     Section 8 fastener distances [mm] per
#                                     member ("1", "2", "steel"): a1, a2,
#                                     a3t, a3c, a4t, a4c (steel a1..a4);
#                                     actual = smallest distance in the
#                                     pattern (a3/a4 for both t and c), min
#                                     = for the load angles of the loadcase,
#                                     min any angle = force independent;
#                                     status as the sheet colours it: ok |
#                                     below min any angle | too small |
#                                     not governing (a3c/a4c above
#                                     a3t/a4t) | - (no actual value)
#   REC|info|<key>|<text>             information of the last calculated
#                                     loadcase, e.g. buildup (layer
#                                     build-up and total thickness of a
#                                     Section 8 connection)
#   ERR|<message>                     DBG|<anything>
#
# Governing check of a loadcase: highest eta; on equal etas the
# alphabetically first check code (fixed rule - the order of Maple table
# indices is not stable, so without it the reported code could change
# between runs). Governing loadcase: highest eta_max; on equal values the
# first loadcase in sorted order.
#
# Calculation-type procedures live in other libraries (Timber, ...), which
# are built after Utils: they are called by name through Call(), resolved
# only when the bridge runs.
# ============================================================================

NODEBridge := module()

	description "Headless entry points for Grasshopper and scripts";
	option package;

	export Session, Environment, ImportXML, SetMember, RunLoadcases, ExportXML, RunXML, Registry;

	local Call, PrepareEC5_6, PrepareEC5_8, PrepareOpening, ParseCheck, RequireCodeContext, GoverningCheck, PrintDistances;

	# --------------------------------------------------------------------------
	# Per calculation type:
	#   init      - sheet-specific init after LibInitCommon (also fills the
	#               loadvariables)
	#   prepare   - after import: rebuild material/section data from the
	#               catalogue by name (imported tables are string shells)
	#   main      - per-loadcase calculation
	#   action    - argument for main
	#   batch     - value of calculatingAllLoadcases during the loop
	#               (EC5-8: false, so the geometry of a single run is built)
	#   material  - WhateverYouNeed["material"]
	# --------------------------------------------------------------------------
	Registry := table([
		"NS-EN 1995-1-1, Section 6: Ultimate limit state design principles" = table([
			"init" = "NODETimberGUI:-InitSpecific_EC5_6",
			"prepare" = 'PrepareEC5_6',
			"main" = "NODETimberGUI:-Main_EC5_6",
			"action" = "CalculateAllLoadcases",
			"batch" = true,
			"material" = "timber"
		]),
		"NS-EN 1995-1-1, Section 8: Fasteners" = table([
			"init" = "NODETimberGUI:-InitSpecific_EC5_8",
			"prepare" = 'PrepareEC5_8',
			"main" = "NODETimberGUI:-Main_EC5_8",
			"action" = "calculation",
			"batch" = false,
			"material" = "timber"
		]),
		# backlog #26: beam with opening, optional interior screw reinforcement
		"Timber beam with opening" = table([
			"init" = "NODETimberGUI:-InitSpecific_Opening",
			"prepare" = 'PrepareOpening',
			"main" = "NODETimberGUI:-Main_Opening",
			"action" = "calculation",
			"batch" = false,
			"material" = "timber"
		])
	]);

	# --------------------------------------------------------------------------
	# Stop if Eurocode generation and national annex are not supported
	# (backlog #12, #13).
	# --------------------------------------------------------------------------
	RequireCodeContext := proc()
		global WhateverYouNeed;
		if not NODEFunctions:-CheckCodeContext(WhateverYouNeed["calculations"]["activesettings"], WhateverYouNeed["warnings"]) then
			error "%1", StringTools:-Join(map(convert, [entries(WhateverYouNeed["warnings"], 'nolist')], string), "; ");
		end if;
		return NULL;
	end proc;


	# call a procedure of another library by its full name
	Call := proc(pname::string)
		local p;
		p := parse(pname);
		if not type(eval(p), procedure) then
			error "procedure %1 not available - is its library loaded?", pname;
		end if;
		return eval(p)(_rest);
	end proc;


	# --------------------------------------------------------------------------
	# Running Maple version and the build stamp of every NODEMaple library,
	# with the workbook it was loaded from.
	# --------------------------------------------------------------------------
	Environment := proc()
		local lib, nm, info, path;
		printf("REC|env|maple|%s\n", StringTools:-Split(kernelopts(version), ",")[1]);
		for lib in ["Utils", "Structure", "Timber", "Steel", "Concrete"] do
			nm := cat('NODEBuildInfo_', lib);
			path := [LibraryTools:-FindLibrary(nm)];
			path := `if`(nops(path) > 0, path[1], "");
			if type(eval(nm), table) then
				info := eval(nm);
				printf("REC|env|library|%s|%s|%s|%s|%s\n", lib, info["built"], info["maple"], info["commit"], path);
			else
				printf("REC|env|library|%s|no build stamp|||\n", lib);
			end if;
		end do;
		return NULL;
	end proc;


	# Headless start of one calculation type in a fresh session.
	# --------------------------------------------------------------------------
	Session := proc(calculationtype::string)
		global WhateverYouNeed;
		local reg;

		Environment();
		if not assigned(Registry[calculationtype]) then
			error "calculation type not supported by NODEBridge: %1 (supported: %2)",
			      calculationtype, map(op, [indices(Registry)]);
		end if;
		reg := Registry[calculationtype];

		WhateverYouNeed := table();
		# headless marker: set BEFORE LibInitCommon, which then takes the full
		# loadvariables list instead of detecting sheet components
		WhateverYouNeed["headless"] := true;
		NODEFunctions:-LibInitCommon(WhateverYouNeed, calculationtype);
		if not assigned(WhateverYouNeed["warnings"]) then
			error "LibInitCommon did not initialize WhateverYouNeed";
		end if;
		Call(reg["init"]);
		WhateverYouNeed["calculations"]["suppress_gui"] := true;
		WhateverYouNeed["material"] := reg["material"];
		WhateverYouNeed["bridge"] := calculationtype;

		if not assigned(WhateverYouNeed["calculations"]["loadvariables"])
		   or nops(WhateverYouNeed["calculations"]["loadvariables"]) = 0 then
			error "loadvariables empty after init - headless branch of LibInitCommon not active";
		end if;
		printf("REC|lv|text|%s\n",
		       StringTools:-Join(sort(convert(WhateverYouNeed["calculations"]["loadvariables"], list)), ","));
		return true;
	end proc;


	# --------------------------------------------------------------------------
	# XML import (filename given -> no dialog), parse check, member data.
	# --------------------------------------------------------------------------
	ImportXML := proc(filename::string)
		global WhateverYouNeed;
		local storeitems, dummy, ok;

		if not FileTools:-Exists(filename) then
			error "XML file not found: %1", filename;
		end if;
		if not assigned(WhateverYouNeed["bridge"]) then
			error "no session - call NODEBridge:-Session first";
		end if;

		storeitems := {};
		for dummy in WhateverYouNeed["componentvariables"]["var_storeitems"] do
			if searchtext("/", dummy) > 0 then
				storeitems := storeitems union {StringTools:-Split(dummy, "/")[1]};
			else
				storeitems := storeitems union {dummy};
			end if;
		end do;

		ok := NODEXML:-XMLImport(storeitems minus {"material"}, WhateverYouNeed, filename);
		if ok = false then
			error "XML import unsuccessful: %1. %2", filename,
			      StringTools:-Join(map(convert, [entries(WhateverYouNeed["warnings"], 'nolist')], string), "; ");
		end if;

		ParseCheck();
		Registry[WhateverYouNeed["bridge"]]["prepare"]();
		return true;
	end proc;


	# --------------------------------------------------------------------------
	# Fail loudly if an imported loadcase field is still a numeric-looking
	# string (missing loadvariable). "name" is always a string and may look
	# numeric (NTNU loadcases are named "13", "14", ...).
	# --------------------------------------------------------------------------
	ParseCheck := proc()
		global WhateverYouNeed;
		local lc, f, k, v, unparsed;
		unparsed := 0;
		for lc in [indices(WhateverYouNeed["calculations"]["loadcases"], 'nolist')] do
			f := WhateverYouNeed["calculations"]["loadcases"][lc];
			for k in [indices(f, 'nolist')] do
				v := f[k];
				if k <> "name" and type(v, string) and StringTools:-RegMatch("^[ ]*[-+]?[0-9.]", v) then
					printf("ERR|unparsedfield|%s|%a|%s\n", lc, k, v);
					unparsed := unparsed + 1;
				end if;
			end do;
		end do;
		if unparsed > 0 then
			error "%1 loadcase field(s) imported as unparsed numeric strings - loadvariables incomplete", unparsed;
		end if;
	end proc;


	# --------------------------------------------------------------------------
	# EC5-6 after an XML import: the active member must be one of the file's.
	# --------------------------------------------------------------------------
	PrepareEC5_6 := proc()
		global WhateverYouNeed;
		local aset;
		aset := WhateverYouNeed["calculations"]["activesettings"];
		if not assigned(WhateverYouNeed["materials"][aset["activematerial"]]) then
			error "active material %1 not in file", aset["activematerial"];
		end if;
		if not assigned(WhateverYouNeed["sections"][aset["activesection"]]) then
			error "active section %1 not in file", aset["activesection"];
		end if;
		SetMember(aset["activematerial"], aset["activesection"]);
	end proc;


	# --------------------------------------------------------------------------
	# EC5-6: active material and section from the catalogue, by name, e.g.
	#   SetMember("GL 30c / Service class 1 / Medium-term", "Rectangular / 140x585")
	# --------------------------------------------------------------------------
	SetMember := proc(material::string, section::string)
		global WhateverYouNeed;
		if not assigned(WhateverYouNeed["bridge"]) then
			error "no session - call NODEBridge:-Session first";
		end if;
		RequireCodeContext();		# before the annex values are looked up
		try
			Call("NODETimberEN1995:-GetMaterialdata", material, WhateverYouNeed);
		catch:
			error "material %1 not found in the catalogue (%2)", material,
			      StringTools:-FormatMessage(lastexception[2..-1]);
		end try;
		if not assigned(WhateverYouNeed["materialdata"]["name"]) then
			error "material %1 not found in the catalogue", material;
		end if;
		try
			Call("NODETimberEN1995:-GetSectiondata", section, WhateverYouNeed);
		catch:
			error "section %1 not found in the catalogue (%2)", section,
			      StringTools:-FormatMessage(lastexception[2..-1]);
		end try;
		if not assigned(WhateverYouNeed["sectiondata"]["name"]) then
			error "section %1 not found in the catalogue", section;
		end if;
		if not assigned(WhateverYouNeed["sectiondata"]["sectiontype"]) then
			WhateverYouNeed["sectiondata"]["sectiontype"] := "Rectangular";
		end if;
		WhateverYouNeed["materials"][material] := eval(WhateverYouNeed["materialdata"]);
		WhateverYouNeed["sections"][section] := eval(WhateverYouNeed["sectiondata"]);
		WhateverYouNeed["calculations"]["activesettings"]["activematerial"] := material;
		WhateverYouNeed["calculations"]["activesettings"]["activesection"] := section;
		printf("REC|template|material|%s\n", material);
		printf("REC|template|section|%s\n", section);
		return true;
	end proc;


	# --------------------------------------------------------------------------
	# EC5-8: rebuild members 1/2 (and the steel part) from the catalogue into
	# materialdataAll/sectiondataAll per part.
	# --------------------------------------------------------------------------
	PrepareEC5_8 := proc()
		global WhateverYouNeed;
		local aset, idx, am, as_;
		aset := WhateverYouNeed["calculations"]["activesettings"];
		for idx in ["1", "2"] do
			# a member without timber material is the steel plate (e.g. NTNU C4,
			# Limtreboka 19): skipped here, loaded below, as in the sheet
			# (RunAfterRestoresettings_EC5_8)
			if not assigned(aset[cat("activematerial", idx)]) then
				next;
			end if;
			am := aset[cat("activematerial", idx)];
			as_ := aset[cat("activesection", idx)];
			Call("NODETimberEN1995:-GetMaterialdata", am, WhateverYouNeed);
			if not assigned(WhateverYouNeed["materialdata"]["name"]) then
				error "GetMaterialdata failed for member %1: %2", idx, am;
			end if;
			WhateverYouNeed["materialdataAll"][idx] := eval(WhateverYouNeed["materialdata"]);
			WhateverYouNeed["materials"][am] := eval(WhateverYouNeed["materialdata"]);
			Call("NODETimberEN1995:-GetSectiondata", as_, WhateverYouNeed);
			if not assigned(WhateverYouNeed["sectiondata"]["name"]) then
				error "GetSectiondata failed for member %1: %2", idx, as_;
			end if;
			WhateverYouNeed["sectiondataAll"][idx] := eval(WhateverYouNeed["sectiondata"]);
			WhateverYouNeed["sections"][as_] := eval(WhateverYouNeed["sectiondata"]);
			printf("REC|template|material%s|%s\n", idx, am);
		end do;
		# steel part: steel catalogue (NODESteelEN1993), as in the sheet
		if assigned(aset["activematerialsteel"]) then
			Call("NODESteelEN1993:-GetMaterialdata", aset["activematerialsteel"], WhateverYouNeed);
			if not assigned(WhateverYouNeed["materialdata"]["name"]) then
				error "GetMaterialdata failed for the steel part: %1", aset["activematerialsteel"];
			end if;
			WhateverYouNeed["materialdataAll"]["steel"] := eval(WhateverYouNeed["materialdata"]);
			Call("NODESteelEN1993:-GetSectiondata", aset["activesectionsteel"], WhateverYouNeed);
			if not assigned(WhateverYouNeed["sectiondata"]["name"]) then
				error "GetSectiondata failed for the steel part: %1", aset["activesectionsteel"];
			end if;
			WhateverYouNeed["sectiondataAll"]["steel"] := eval(WhateverYouNeed["sectiondata"]);
			printf("REC|template|materialsteel|%s\n", aset["activematerialsteel"]);
		end if;
	end proc;


	# --------------------------------------------------------------------------
	# Beam with opening after an XML import: one member (activematerial /
	# activesection), loaded into materialdata/sectiondata as the sheet does;
	# Main_Opening copies them to member 1 and 2 (backlog #26).
	# --------------------------------------------------------------------------
	PrepareOpening := proc()
		global WhateverYouNeed;
		local aset, am, as_;
		aset := WhateverYouNeed["calculations"]["activesettings"];
		if not assigned(aset["activematerial"]) or not assigned(aset["activesection"]) then
			error "activematerial / activesection missing in the file";
		end if;
		am := aset["activematerial"];
		as_ := aset["activesection"];
		Call("NODETimberEN1995:-GetMaterialdata", am, WhateverYouNeed);
		if not assigned(WhateverYouNeed["materialdata"]["name"]) then
			error "GetMaterialdata failed: %1", am;
		end if;
		WhateverYouNeed["materials"][am] := eval(WhateverYouNeed["materialdata"]);
		Call("NODETimberEN1995:-GetSectiondata", as_, WhateverYouNeed);
		if not assigned(WhateverYouNeed["sectiondata"]["name"]) then
			error "GetSectiondata failed: %1", as_;
		end if;
		WhateverYouNeed["sections"][as_] := eval(WhateverYouNeed["sectiondata"]);
		printf("REC|template|material|%s\n", am);
		printf("REC|template|section|%s\n", as_);
	end proc;

	# highest eta; equal etas -> alphabetically first code
	GoverningCheck := proc(etatab::table)
		local codes, best, k;
		codes := sort(map(convert, remove(`=`, [indices(etatab, 'nolist')], "max"), string));
		best := "";
		for k in codes do
			if best = "" or evalf(etatab[k]) > evalf(etatab[best]) then
				best := k;
			end if;
		end do;
		return best;
	end proc;


	# Section 8 fastener distances of the calculated loadcase (REC|dist),
	# checked as PrintMinimumdistance (EC5_8_minimumdistance) colours them
	PrintDistances := proc(lcname)
		local d, part, vars, j, var, vmin, vmax, mm, a, lo, hi, st, x;
		if not type(WhateverYouNeed["calculatedvalues"], table)
		   or not assigned(WhateverYouNeed["calculatedvalues"]["distance"]) then
			return;
		end if;
		d := WhateverYouNeed["calculatedvalues"]["distance"];
		mm := k -> `if`(assigned(d[k]), evalf(convert(d[k], 'unit_free')), undefined);
		for part in ["1", "2", "steel"] do
			vars := `if`(part = "steel", ["a1", "a2", "a3", "a4"], ["a1", "a2", "a3t", "a3c", "a4t", "a4c"]);
			for j in vars do
				var := cat(j[1..2], part);			# actual: a11, a31, a1steel
				vmin := cat(j, "_min", part);			# a3t_min1, a1_minsteel
				vmax := cat(j, "_min_max", part);		# a3t_min_max1
				if not assigned(d[vmin]) and not assigned(d[vmax]) then
					next;
				end if;
				a := mm(var); lo := mm(vmin); hi := mm(vmax);
				if a = undefined or lo = undefined then
					st := "-";
				elif member(j, {"a3c", "a4c"}) and hi <> undefined
				     and mm(cat(j[1..2], "t_min_max", part)) <> undefined
				     and hi > mm(cat(j[1..2], "t_min_max", part)) then
					st := "not governing";
				elif part <> "steel" and hi <> undefined and round(a) >= round(hi) then
					st := "ok";
				elif (part = "steel" or hi = undefined) and round(a) >= round(lo) then
					st := "ok";
				elif round(a) >= round(lo) then
					st := "below min any angle";
				else
					st := "too small";
				end if;
				printf("REC|dist|%s|%s|%s|%s|%s|%s|%s\n", lcname, part, j,
					seq(`if`(x = undefined, "-", sprintf("%.1f", x)), x = [a, lo, hi]), st);
			end do;
		end do;
	end proc;


	# --------------------------------------------------------------------------
	# Loadcase loop. names: the loadcases to run, [] = all (sorted).
	# Returns the number of failed loadcases.
	# --------------------------------------------------------------------------
	RunLoadcases := proc(names::list := [])
		global WhateverYouNeed;
		local reg, lcnames, lcname, etatab, emax, code, k, lc, comments, uc, ud,
		      overallmax, maxlc, maxcode, maxuc, maxud, failed, shown, msg;

		if not assigned(WhateverYouNeed["bridge"]) then
			error "no session - call NODEBridge:-Session first";
		end if;
		reg := Registry[WhateverYouNeed["bridge"]];

		RequireCodeContext();
		printf("REC|env|code|%s|%s\n", WhateverYouNeed["calculations"]["activesettings"]["generation"],
		       WhateverYouNeed["calculations"]["activesettings"]["national_annex"]);

		if names = [] then
			lcnames := sort([indices(WhateverYouNeed["calculations"]["loadcases"], 'nolist')]);
		else
			lcnames := names;
		end if;
		printf("REC|lcorder|text|%s\n", StringTools:-Join(map(convert, lcnames, string), "|"));	# "|": names may contain commas (NTNU C4 "Fv,ef,Rd")
		if nops(lcnames) = 0 then
			error "no loadcases to run";
		end if;

		overallmax := 0; maxlc := ""; maxcode := ""; maxuc := ""; maxud := ""; failed := 0; shown := {};
		WhateverYouNeed["calculations"]["calculatingAllLoadcases"] := reg["batch"];
		try
			for lcname in lcnames do
				if not assigned(WhateverYouNeed["calculations"]["loadcases"][lcname]) then
					printf("ERR|loadcase %s not defined\n", lcname);
					failed := failed + 1;
					next;
				end if;
				# force echo: every field set in the loadcase
				lc := WhateverYouNeed["calculations"]["loadcases"][lcname];
				printf("DBG|lc|%s|%s\n", lcname, StringTools:-Join(
					[seq(cat(k, "=", convert(evalf(lc[k]), string)),
					     k = sort(remove(x -> x = "name" or lc[x] = "false" or lc[x] = false,
					                     map(convert, [indices(lc, 'nolist')], string))))], ","));
				WhateverYouNeed["calculations"]["activesettings"]["activeloadcase"] := lcname;
				try
					Call(reg["main"], reg["action"]);
					etatab := eval(WhateverYouNeed["results"]["eta"]);
					if not type(etatab, table) or not assigned(etatab["max"]) then
						# the calculation stopped itself: report its warnings
						error "no result - %1", `if`(nops([entries(WhateverYouNeed["warnings"], 'nolist')]) > 0,
							StringTools:-Join(map(convert, [entries(WhateverYouNeed["warnings"], 'nolist')], string), "; "),
							"no warning recorded");
					end if;
					emax := evalf(etatab["max"]);
					printf("REC|lc|%s|etamax|%a\n", lcname, emax);
					for k in [indices(etatab, 'nolist')] do
						if k <> "max" then
							printf("REC|eta|%s|%s|%a\n", lcname, k, evalf(etatab[k]));
						end if;
					end do;
					code := GoverningCheck(etatab);
					printf("REC|code|%s|%s|-\n", lcname, code);
					uc := ""; ud := "";
					comments := WhateverYouNeed["results"]["comments"];
					if type(comments, table) and assigned(comments["usedcode"]) then
						uc := convert(comments["usedcode"], string);
						if assigned(comments["usedcodeDescription"]) then
							ud := convert(comments["usedcodeDescription"], string);
						end if;
						printf("REC|usedcode|%s|%s|%s\n", lcname, uc, ud);
					end if;
					PrintDistances(lcname);
					if emax > overallmax then
						overallmax := emax; maxlc := lcname; maxcode := code; maxuc := uc; maxud := ud;
					end if;
				catch:
					printf("ERR|calculation failed for %s: %s\n", lcname, StringTools:-FormatMessage(lastexception[2..-1]));
					printf("DBG|etadump|%a\n", eval(WhateverYouNeed["results"]["eta"]));
					failed := failed + 1;
				end try;
				# warnings of the calculation (Alert level 2..5): without a sheet nobody sees them
				# otherwise. The table grows over the loadcases: print each text once, where it first came up
				for msg in sort(convert({entries(WhateverYouNeed["warnings"], 'nolist')} minus shown, list)) do
					shown := shown union {msg};
					printf("REC|warn|%s|%s\n", lcname, StringTools:-SubstituteAll(convert(msg, string), "\n", " "));
				end do;
				if NODEFunctions:-MASTERALARM(WhateverYouNeed["warnings"]) then
					printf("ERR|fatal warning in loadcase %s\n", lcname);
					break;
				end if;
				# batch value again: the main procedure may reset the flag
				WhateverYouNeed["calculations"]["calculatingAllLoadcases"] := reg["batch"];
			end do;
		finally
			WhateverYouNeed["calculations"]["calculatingAllLoadcases"] := false;
		end try;

		if maxlc <> "" then
			WhateverYouNeed["calculations"]["activesettings"]["activeloadcase"] := maxlc;
		end if;
		# loadcase-independent information the calculation stored
		if type(WhateverYouNeed["calculatedvalues"], table)
		   and assigned(WhateverYouNeed["calculatedvalues"]["connectionBuildup"]) then
			printf("REC|info|buildup|%s\n", WhateverYouNeed["calculatedvalues"]["connectionBuildup"]);
		end if;
		printf("REC|summary|etamax|%a\n", overallmax);
		printf("REC|summary|governingloadcase|%s\n", maxlc);
		printf("REC|summary|governingcode|%s\n", maxcode);
		printf("REC|summary|governingusedcode|%s\n", maxuc);
		printf("REC|summary|governingdescription|%s\n", maxud);
		printf("REC|summary|failed|%d\n", failed);
		return failed;
	end proc;


	ExportXML := proc(filename::string)
		global WhateverYouNeed;
		NODEXML:-XMLFileInOut("export", WhateverYouNeed, filename);
		printf("REC|saved|text|%s\n", filename);
		return true;
	end proc;


	# --------------------------------------------------------------------------
	# Whole XML run; every error ends as one ERR line instead of a Maple error.
	# --------------------------------------------------------------------------
	RunXML := proc(filename::string, calculationtype::string)
		global WhateverYouNeed;
		local msg, schema;
		try
			Session(calculationtype);
			ImportXML(filename);
			RunLoadcases();
		catch:
			msg := StringTools:-FormatMessage(lastexception[2..-1]);
			# the import can stop on a value the schema check has pointed out: show both
			if type(WhateverYouNeed, table) and type(WhateverYouNeed["logs"], table) then
				schema := WhateverYouNeed["logs"]["XMLSchema"];
				if type(schema, string) and schema <> "" and searchtext(schema, msg) = 0 then
					msg := cat(msg, " - ", schema)
				end if;
			end if;
			printf("ERR|%s\n", msg);
			return false;
		end try;
		return true;
	end proc;

end module:
