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

# NODEFastenerPattern.mm : calculation of geometry and forces in fasteners
# Copyright (C) 2024  Andreas Zieritz

# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# any later version.

# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.

# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

# https://mechanicalc.com/calculators/bolt-pattern-force-distribution/

NODEFastenerPattern := module()
	description "Functions for calculation of fastener connections":
	option package;
	uses NODEFunctions, DocumentTools, Units[Simple];
	
	export CalculateConnectionGeometry, CalculateForcesInConnection, SetComponentsCriticalLoadcase, SetVisibilityFastenerPattern, ModifyFastenerPattern, PlotResults, BeamsideForceDirection;

	local BuildConnectionGeometry, GetPointlist, PointlistByGrid, PointlistByCircle, PointlistByText, PointlistRotate, PointlistGetCenter, EccentricMoment, ForcesInPoint, PointlistGeta12, 
			GetNumberOfFastenerDefinitions, maxFIndexFastener, PointlistRemoveDuplicates, calculate_a_compute, calculate_a_render, calculate_a_writecomponents, BlockShearPath, CheckPointInPolygon;

	# Calculation of forces in fasteners in layout
	# ============================================
	# https://mechanicalc.com/calculators/bolt-pattern-force-distribution/

	BeamsideForceDirection := proc(beamindex::string, WhateverYouNeed::table)::string;
		description "returns beamside, in which direction force is pointing to";
		local calculations, activesettings, warnings, beamside, loadcase, force, alphaForce, Fx, Fy, alphaBeam, alphaDelta, Fx_, Fy_, activeFastenerPattern;

		calculations := WhateverYouNeed["calculations"];	
		activesettings := calculations["activesettings"];	
		warnings := WhateverYouNeed["warnings"];
		loadcase := activesettings["activeloadcase"];
		activeFastenerPattern := activesettings["activeFastenerPattern"];
		force := eval(calculations["loadcases"][loadcase]);

		if WhateverYouNeed["calculations"]["structure"]["FastenerPatterns"][activeFastenerPattern]["reactionforces"] = "true" then
			Fx := -force["F_hd"];
			Fy := -force["F_vd"];			
		else
			Fx := force["F_hd"];
			Fy := force["F_vd"];	
		end if;	

		# Fx_ := convert(Fx, 'unit_free');
		# Fy_ := convert(Fy, 'unit_free');
		Fx_ := ConvertUnitfree("F_", Fx, WhateverYouNeed);
		Fy_ := ConvertUnitfree("F_", Fy, WhateverYouNeed);

		if Fx = 0 and Fy = 0 then
			alphaForce := 0
		else
	# Bug appears here, support case 00156673
			# alphaForce := convert(arctan(Fy, Fx) * Unit('rad'), 'units', 'degree')
			alphaForce := convert(arctan(Fy_, Fx_) * Unit('rad'), 'units', 'degree')
		end if;		

		alphaBeam := evalf(WhateverYouNeed["calculations"]["structure"]["connection"][cat("graindirection", beamindex)]);

		alphaDelta := alphaForce - alphaBeam;
		
		if alphaDelta < 0 then
			alphaDelta := alphaDelta + 360 * Unit('degree')
		end if;

		if alphaDelta = 0 then
			beamside := "E"
		elif alphaDelta > 0 and alphaDelta < 180 * Unit('degree') then
			beamside := "L"
		elif alphaDelta = 180 * Unit('degree') then			
			beamside := "S"
		elif alphaDelta > 180 * Unit('degree') and alphaDelta < 360 * Unit('degree') then
			beamside := "R"
		else
			Alert(cat("BeamsideForceDirection: wrong angle: ", alphaDelta), warnings, 4);
			beamside := "Unknown"
		end if;

		return beamside
	end proc:


	BlockShearPath := proc(WhateverYouNeed::table)::list;
		uses NODEFunctions, DocumentTools, Units[Simple];
		description "Block Shear and Plug Shear failure at multiple dowel-type steel-to-timber connections";
		local structure, fasteners, fastenerPointlist, beamBoundarylines, FastenersInColumn, i, beamBoundaryline, dummy, beamindex, beamside, dist, segments, 
				lvmax, llmin, lrmin, lvmaxPoints, llminPoints, lrminPoints, BlockShear, a3side, distance, dummy1, j, d_,
				lparline, rparline, vperpline, Ptvl, Ptvr, Pl, Pr, geometryList, lvl, lvr, lt;

		structure := WhateverYouNeed["calculations"]["structure"]; 
		fasteners := WhateverYouNeed["results"]["FastenerGroup"]["Fasteners"];     					# matrix with fastener point coordinates	
		fastenerPointlist := WhateverYouNeed["calculatedvalues"]["graphicsElements"]["fastenerPointlist"];
		beamBoundarylines := WhateverYouNeed["calculatedvalues"]["graphicsElements"]["beamBoundarylines"];	# BLL1: boundary line beam 1, Left (Right, Start, End)
		FastenersInColumn := WhateverYouNeed["calculatedvalues"]["distance"]["FastenersInColumn"];
		distance := WhateverYouNeed["calculatedvalues"]["distance"];	
		d_ := ConvertUnitfree("fastener_d", structure["fastener"]["fastener_d"], WhateverYouNeed);	# could d_ be false?

		dist := distance["dist"]; 		# calculated in NODEFastenerPattern:-calculate_a_compute
		segments := distance["segments"];
		lvmax := 0;
		llmin := 0;
		lrmin := 0;
		lvmaxPoints := {};
		llminPoints := {};
		lrminPoints := {};
		geometryList := [];

		BlockShear := table();

		if structure["connection"]["connection1"] = "Steel" or structure["connection"]["connection2"] = "Steel" then
					
			for i from 1 to numelems(fastenerPointlist) do				# F1, F2,...
				
				for beamBoundaryline from 1 to numelems(beamBoundarylines) do	# BLL1: boundary line beam 1, Left (Right, Start, End)
					
					if searchtext("steel", beamBoundarylines[beamBoundaryline]) = 0 then
						beamindex := substring(convert(beamBoundarylines[beamBoundaryline], string), -1..-1);
						beamside := substring(convert(beamBoundarylines[beamBoundaryline], string), -2..-2);
					else
						next
					end if;

					dummy := cat("a_", convert(fastenerPointlist[i], string), convert(beamBoundarylines[beamBoundaryline], string));	# a_F1BLL1

					a3side := WhateverYouNeed["calculatedvalues"]["distance"][cat("a3", beamindex, "side")];		# beam end side for a3 distance
					
					if beamside = a3side then		# S or E, find point furthers away from edge end
										
						if dist[dummy] > lvmax then
							lvmax := dist[dummy];
							lvmaxPoints := {i};
							geometry:-PerpendicularLine(vperpline, fastenerPointlist[i], parse(cat("BLL", beamindex)));
						
						elif dist[dummy] < lvmax + d_ then
							lvmaxPoints := lvmaxPoints union {i}
						
						end if;

						# check if existing points in list is outside new lvmax - d
						for j in lvmaxPoints do

							dummy1 := cat("a_", convert(fastenerPointlist[j], string), convert(beamBoundarylines[beamBoundaryline], string));	# a_F1BLL1							
							if dist[dummy1] < lvmax - d_ then
								lvmaxPoints := lvmaxPoints minus {j};
							end if;
								
						end do;					
						
					elif beamside = "L" or beamside = "R" then

						if beamside = "L" then

							if dist[dummy] < llmin or llmin = 0 then							
								
								llmin := dist[dummy];
								llminPoints := llminPoints union {i};
								geometry:-ParallelLine(lparline, fastenerPointlist[i], parse(cat("BLL", beamindex)));
								geometry:-intersection(Pl, lparline, parse(cat("BL", a3side, beamindex)));	# intersection point with beam start/end
								
							elif dist[dummy] < llmin + d_ then							
								llminPoints := llminPoints union {i}						
							end if;

							# check if existing points in list is outside new llmin + d
							for j in llminPoints do

								dummy1 := cat("a_", convert(fastenerPointlist[j], string), convert(beamBoundarylines[beamBoundaryline], string));	# a_F1BLL1							
								if dist[dummy1] > llmin + d_ then					
									llminPoints := llminPoints minus {j};						
								end if;
								
							end do;					
						
						elif beamside = "R" then

							if dist[dummy] < lrmin or lrmin = 0 then
								lrmin := dist[dummy];
								lrminPoints := lrminPoints union {i};
								geometry:-ParallelLine(rparline, fastenerPointlist[i], parse(cat("BLL", beamindex)));
								geometry:-intersection(Pr, rparline, parse(cat("BL", a3side, beamindex)));	# intersection point with beam start/end
								
							elif dist[dummy] < lrmin + d_ then
								lrminPoints := lrminPoints union {i}
							end if;

							# check if existing points in list is outside new lrmin + d
							for j in lrminPoints do

								dummy1 := cat("a_", convert(fastenerPointlist[j], string), convert(beamBoundarylines[beamBoundaryline], string));	# a_F1BLL1							
								if dist[dummy1] > lrmin + d_ then
									lrminPoints := lrminPoints minus {j};							
								end if;
								
							end do;
							
						end if;														
						
					end if;
					
				end do;
				
			end do;

			# find intersection points between parallel line and perpline
			geometry:-intersection(Ptvl, lparline, vperpline);				# intersection point between v-line and t-line left side
			geometry:-intersection(Ptvr, rparline, vperpline);				# intersection point between v-line and t-line right side

			# calculate distances	
			dist["a_lvl"] := evalf(geometry:-distance(Pl, Ptvl)) - d_ * (numelems(llminPoints) - 0.5);	# assume fastener in edge point
			dist["a_lvr"] := evalf(geometry:-distance(Pr, Ptvr)) - d_ * (numelems(lrminPoints) - 0.5);
			dist["a_lt"] := evalf(geometry:-distance(Ptvl, Ptvr))  - d_ * (numelems(lvmaxPoints) - 1);		# assuming fasteners in both edge points

			BlockShear["lvmax"]:= lvmax;
			BlockShear["llmin"]:= llmin;
			BlockShear["lrmin"]:= lrmin;
			BlockShear["lvmaxPoints"] := lvmaxPoints;
			BlockShear["llminPoints"] := llminPoints;
			BlockShear["lrminPoints"] := lrminPoints;
			WhateverYouNeed["calculatedvalues"]["BlockShear"] := BlockShear;

			# segments
			geometry:-segment(lvl, Pl, Ptvl);
			geometry:-segment(lvr, Pr, Ptvr);
			geometry:-segment(lt, Ptvl, Ptvr);

			# send back Block Shear path
			geometryList := [op(geometryList), lvl('color' = "coral", 'linestyle' = dashdot), 
										lvr('color' = "coral", 'linestyle' = dashdot),
										lt('color' = "coral", 'linestyle' = dashdot)];	

		else
			# no check necessary
			
		end if;	

		return geometryList

	end proc:


	# calculate_a_compute / calculate_a_render
	# Architecture Contract section 2.3, migration backlog item #1.
	# calculate_a_compute is CORE: it only calculates and stores into
	# WhateverYouNeed["calculatedvalues"]["distance"]. It never draws and never
	# touches GUI components. For the drawing it stores plain data in
	# distance["render"][<key>] = [startpoint coords, endpoint coords, label text, rotation (rad)],
	# with <key> = "a1<beamindex>" ... "a4<beamindex>".
	# calculate_a_render (PRESENTATION) turns that data into plot annotations,
	# and calculate_a_writecomponents (PRESENTATION) writes the a-values to the sheet.
	calculate_a_compute := proc(WhateverYouNeed::table)			# calculate a-values according to EC5
		description "Calculate a-values for timber constructions (CORE, headless-safe)";
		local i, j, fastenerPointlist, beamBoundarylines, beamBoundaryline, k, dist, dummy, dummy1, beamside, beamindex, warnings, distance, intPointL, intPointR, intPointS, intPointE, a1min, a2min,
			segments, a1distance, a2distance, alpha_, parline, renderData,
			a1_FastenersInRow, a1_row, a1_nFastenersInRow, a2_FastenersInColumn, a2_column, a2_nFastenersInColumn, distanceOfInterest;

		warnings := WhateverYouNeed["warnings"];
		beamBoundarylines := WhateverYouNeed["calculatedvalues"]["graphicsElements"]["beamBoundarylines"];
		fastenerPointlist := WhateverYouNeed["calculatedvalues"]["graphicsElements"]["fastenerPointlist"];

		dist := table();
		segments := table();
		renderData := table();		# drawing data for calculate_a_render
		a1_FastenersInRow := table();		# indexed table of a1_row elements
		a1_nFastenersInRow := table();		# number of fasteners in row
		a2_FastenersInColumn := table();	# indexed table of a2_column elements
		a2_nFastenersInColumn := table();	# number of fasteners in column

		# distance stores both minimumdistance and calculated distance values
		# reset of values is done in ReadComponentsSpecific
		distance := WhateverYouNeed["calculatedvalues"]["distance"];
		
		# store calculated distance and segment
		distance["dist"] := dist;
		distance["segments"] := segments;
		distance["render"] := renderData;

		# a1_row := {};	
		# all fasteners in a specific row

		# calculate distances between fastener and intersection point
		for i from 1 to numelems(fastenerPointlist) do				# F1, F2,...
			
			for beamBoundaryline from 1 to numelems(beamBoundarylines) do	# BLL1: boundary line beam 1, Left (Right, Start, End)

				# find beam index ("1", "2", "steel") and side (Left, Right, Start, End)
				if searchtext("steel", beamBoundarylines[beamBoundaryline]) = 0 then
					beamindex := substring(convert(beamBoundarylines[beamBoundaryline], string), -1..-1);
					beamside := substring(convert(beamBoundarylines[beamBoundaryline], string), -2..-2);
				else
					beamindex := "steel";
					beamside := substring(convert(beamBoundarylines[beamBoundaryline], string), -6..-6);
				end if;

				# a_F1BLL1, a_F1BLLsteel
				dummy := cat("a_", convert(fastenerPointlist[i], string), convert(beamBoundarylines[beamBoundaryline], string));	
				
				if beamside = "L" or beamside = "R" then
					# projection point from fastener on left or right boundary line (normal to grain direction)
					geometry:-projection(parse(dummy), fastenerPointlist[i], beamBoundarylines[beamBoundaryline]);	
					
				elif beamside = "S" or beamside = "E" then
					# intersection point of line through fastener point with start or end of beam
					geometry:-ParallelLine(parline, fastenerPointlist[i], parse(cat("BLL", beamindex)));
					geometry:-intersection(parse(dummy), parline, beamBoundarylines[beamBoundaryline])

				else
					Alert(cat("Unknown beamside ",beamside) , warnings, 1);						
				end if;

				# distance between fastener and projection / intersection point
				dist[dummy] := evalf(geometry:-distance(fastenerPointlist[i], parse(dummy)));	
				segments[dummy] := [fastenerPointlist[i], parse(dummy)]				# storing points
			end do;
			
		end do;

		# calculate a4
		for beamBoundaryline from 1 to numelems(beamBoundarylines) do		# we do have left and right sides
			
			# if searchtext("steel", beamBoundarylines[beamBoundaryline]) > 0 then
			# 	break			# no a values for steel
			# end if;
			if searchtext("steel", beamBoundarylines[beamBoundaryline]) = 0 then
				beamindex := substring(convert(beamBoundarylines[beamBoundaryline], string), -1..-1);
				beamside := substring(convert(beamBoundarylines[beamBoundaryline], string), -2..-2);
			else
				beamindex := "steel";
				beamside := substring(convert(beamBoundarylines[beamBoundaryline], string), -6..-6);
			end if;
			
			# do not use ConvertUnitfree, as alpha_ is assumed to be arcdeg. We need to convert value to radians, and drop the unit.
			# textplot rotation = r where r must evaluate to a real number that is assumed to be in radians
			alpha_ := convert(WhateverYouNeed["calculations"]["structure"]["connection"][cat("graindirection", beamindex)], 'units', 'rad');
			alpha_ := convert(evalf(alpha_), 'unit_free');

			# a4: checking left and right sides
			if beamside = "L" then			
			
				for i from 1 to numelems(fastenerPointlist) do				# F1, F2,...	

					intPointL := cat("a_", convert(fastenerPointlist[i], string), "BLL", beamindex);	# a_F1BLL1
					intPointR := cat("a_", convert(fastenerPointlist[i], string), "BLR", beamindex);				

	#				We do not check inside / outside beam anymore, as this is done in CheckPointInPolygon

	#				if round(dist[intPointL] + dist[intPointR]) > round(evalf(geometry:-distance(parse(intPointL), parse(intPointR)))) then
	#					Alert(cat("Fastener Point ",convert(fastenerPointlist[i], string), " outside of beam ", beamindex) , warnings, 5);
	#					distance[cat("a4", beamindex)] := 0;
	#					return;
						
	#				else
						# need to store a4 values for each fastener point for calculation of splitting capacity

					distance[intPointL] := evalf(dist[intPointL]);
					distance[intPointR] := evalf(dist[intPointR]);

					# check if new a4 value
					# a-values in proc do not need to be checked for correct unit
					if assigned(distance[cat("a4", beamindex)]) = false or convert(distance[cat("a4", beamindex)], 'unit_free') > min(evalf(dist[intPointL]), evalf(dist[intPointR])) then						
						distance[cat("a4", beamindex)] := min(evalf(dist[intPointL]), evalf(dist[intPointR])) * Unit('mm');
						if evalf(dist[intPointL]) < evalf(dist[intPointR]) then
							dummy := segments[intPointL]
						else
							dummy := segments[intPointR]
						end if;
						dummy1 := cat("a4", beamindex, "=", convert(round(convert(distance[cat("a4", beamindex)], 'unit_free')), string), "mm");
						renderData[cat("a4", beamindex)] := [geometry:-coordinates(dummy[1]), geometry:-coordinates(dummy[2]), dummy1, alpha_];
					end if;
	#				end if;
				end do;

			# a3: checking start and end sides
			elif beamside = "S" then		

				for i from 1 to numelems(fastenerPointlist) do				# F1, F2,...	
				
					intPointS := cat("a_", convert(fastenerPointlist[i], string), "BLS", beamindex);	# a_F1BLS1
					intPointE := cat("a_", convert(fastenerPointlist[i], string), "BLE", beamindex);				
				
	#				We do not check inside / outside beam anymore, as this is done in CheckPointInPolygon			
	#				if round(dist[intPointS] + dist[intPointE]) > round(evalf(geometry:-distance(parse(intPointS), parse(intPointE)))) then
	#					Alert(cat("Fastener Point ",convert(fastenerPointlist[i], string), " outside of beam ", beamindex) , warnings, 5);	
	#					distance[cat("a3", beamindex)] := 0;
	#					return;
	#				else

					if assigned(distance[cat("a3", beamindex)]) = false or convert(distance[cat("a3", beamindex)], 'unit_free') > min(evalf(dist[intPointS]), evalf(dist[intPointE])) then						
						distance[cat("a3", beamindex)] := min(evalf(dist[intPointS]), evalf(dist[intPointE])) * Unit('mm');
						if evalf(dist[intPointS]) < evalf(dist[intPointE]) then
							dummy := segments[intPointS];
							distance[cat("a3", beamindex, "side")] := "S"		# need to store which side has shortest distance for calculation of block shear

						else
							dummy := segments[intPointE];
							distance[cat("a3", beamindex, "side")] := "E"		# need to store which side has shortest distance for calculation of block shear
						end if;
						dummy1 := cat("a3", beamindex, "=", convert(round(convert(distance[cat("a3", beamindex)], 'unit_free')), string), "mm");
						renderData[cat("a3", beamindex)] := [geometry:-coordinates(dummy[1]), geometry:-coordinates(dummy[2]), dummy1, alpha_];
					end if;

	#				end if;

				end do;
								
			end if;
			
		end do;		

		# a1
		# - create lines parallel to grain direction through each fastener point (line_F1B1)
		# - create projection point from checked point to parallel line (a1_211, -> a1_F2F1B1)
		# - if length from F2 to projection point is lower than a2min / 2, check
		# - find minimum distance between points F1 and projection point
		# - find number of fasteners in a row

		# a2
		# create line normal to grain direction
		# 

		distance["a1_numberOfFasteners"] := 0;
		distance["a2_numberOfFasteners"] := 0;

		for beamBoundaryline from 1 to numelems(beamBoundarylines) do
			
	#			if searchtext("steel", beamBoundarylines[beamBoundaryline]) > 0 then
	#				next			# no a values for steel
	#			end if;	

			if searchtext("steel", beamBoundarylines[beamBoundaryline]) = 0 then

				beamindex := substring(convert(beamBoundarylines[beamBoundaryline], string), -1..-1);
				beamside := substring(convert(beamBoundarylines[beamBoundaryline], string), -2..-2);
			else
				beamindex := "steel";
				beamside := substring(convert(beamBoundarylines[beamBoundaryline], string), -6..-6);
			end if;
			
			# do not use ConvertUnitfree, as alpha_ is assumed to be arcdeg. We need to convert value to radians, and drop the unit.
			# textplot rotation = r where r must evaluate to a real number that is assumed to be in radians
			alpha_ := convert(WhateverYouNeed["calculations"]["structure"]["connection"][cat("graindirection", beamindex)], 'units', 'rad');
			alpha_ := convert(evalf(alpha_), 'unit_free');			
			
			if beamside = "L" then			# run each beam just once				

				for i from 1 to numelems(fastenerPointlist) do
						
					dummy := cat("line_", convert(fastenerPointlist[i], string), "B", beamindex);	# line_F1B1, parallel to grain direction
					geometry:-ParallelLine(parse(dummy), fastenerPointlist[i], beamBoundarylines[beamBoundaryline]);	# line through fastener point, parallel with grain direction of beam
					a1_row := {i};
					a2_column := {i};

					for k from i+1 to numelems(fastenerPointlist) do		# check distance between fastener points i and k

						geometry:-projection(parse(cat("a1_", beamBoundaryline, i, k)), fastenerPointlist[k], parse(dummy));		# a1_BLL112, projection point on line through fastenerPoint k
						a1distance := geometry:-distance(fastenerPointlist[i], parse(cat("a1_", beamBoundaryline, i, k)));			# check distance for points to be considered on same a2 column
						a2distance := geometry:-distance(fastenerPointlist[k], parse(cat("a1_", beamBoundaryline, i, k)));			# check distance for points to be considered on same a1 row						
							
						if assigned(distance[cat("a1_min_max", beamindex)]) then
							a1min := convert(distance[cat("a1_min_max", beamindex)], 'unit_free');		# minimum a1, no need to check for correct unit						
						else
							a1min := 0
						end if;

						if assigned(distance[cat("a2_min_max", beamindex)]) then
							a2min := convert(distance[cat("a2_min_max", beamindex)], 'unit_free');		# minimum a2, no need to check for correct unit						
						else
							a2min := 0
						end if;

						# get a1 value
						# if a2distance <= a2min / 2 then		# calculate distance in grain direction between fastenerpoints, 5.2(4)

						if beamindex = "steel" then
							distanceOfInterest := convert(distance["a2_minsteel"], 'unit_free')			# 2,4 * d0
						else
							distanceOfInterest := convert(distance[cat("a2_min_max", beamindex)] / 2, 'unit_free')	# calculate distance in grain direction between fastenerpoints, 5.2(4), using max value
						end if;
						
						if a2distance <= distanceOfInterest then	
							a1_row := a1_row union {k};
								
							if assigned(distance[cat("a1", beamindex)]) = false or convert(distance[cat("a1", beamindex)], 'unit_free') > a1distance then		# new value for a1 found
								
								distance[cat("a1", beamindex, "_fastener")] := {};		# stores fastener points that are within minimum distance
									
								distance[cat("a1", beamindex)] := a1distance * Unit('mm');
								distance[cat("a1", beamindex, "_fastener")] := {i, k};
								dummy1 := cat("a1", beamindex, "=", convert(round(convert(distance[cat("a1", beamindex)], 'unit_free')), string), "mm");
								renderData[cat("a1", beamindex)] := [geometry:-coordinates(fastenerPointlist[i]), geometry:-coordinates(parse(cat("a1_", beamBoundaryline, i, k))), dummy1, alpha_];

							# add point to list of points which have minimum distance to another point
							elif convert(distance[cat("a1", beamindex)], 'unit_free') = a1distance then
								distance[cat("a1", beamindex, "_fastener")] := distance[cat("a1", beamindex, "_fastener")] union {i, k};
									
							end if;
								
						end if;

						# get a2 value
						# if a1distance <= a1min / 2 then # 5.2(4)
						if beamindex = "steel" then
							distanceOfInterest := convert(distance["a1_minsteel"], 'unit_free')			# 2,4 * d0
						else
							distanceOfInterest := convert(distance[cat("a1_min_max", beamindex)] / 2, 'unit_free')	# calculate distance in grain direction between fastenerpoints, 5.2(4), using max value
						end if;
						
						if a1distance <= distanceOfInterest then
								
							a2_column := a2_column union {k};
							
							if assigned(distance[cat("a2", beamindex)]) = false or convert(distance[cat("a2", beamindex)], 'unit_free') > a2distance then

								distance[cat("a2", beamindex, "_fastener")] := {};		# stores fastener points that are within minimum distance
									
								distance[cat("a2", beamindex)] := a2distance * Unit('mm');
								distance[cat("a2", beamindex, "_fastener")] := {i, k};
								dummy1 := cat("a2", beamindex, "=", convert(round(convert(distance[cat("a2", beamindex)], 'unit_free')), string), "mm");
								renderData[cat("a2", beamindex)] := [geometry:-coordinates(fastenerPointlist[k]), geometry:-coordinates(parse(cat("a1_", beamBoundaryline, i, k))), dummy1, alpha_];

							# add point to list of points which have minimum distance to another point
							elif convert(distance[cat("a2", beamindex)], 'unit_free') = a2distance then
								distance[cat("a2", beamindex, "_fastener")] := distance[cat("a2", beamindex, "_fastener")] union {i, k};
								
							end if;
								
						end if;																				
						
					end do;
					a1_FastenersInRow[cat(beamindex, i)] := a1_row;
					a2_FastenersInColumn[cat(beamindex, i)] := a2_column;
									
				end do;	# fastenerpointlist
			end if;		
			
		end do; # beamboundaryline


		# calculate maximum number of points in a row with minimum distance	
		# a1	
		for i in indices(a1_FastenersInRow, 'indexorder', 'nolist') do
			if numelems(a1_FastenersInRow[i]) = 1 or searchtext("steel", i) > 0 then
				next;		# point does only has itself in the list
			end if;			
			beamindex := substring(i, 1..1);
			if assigned(a1_nFastenersInRow[beamindex]) = false or a1_nFastenersInRow[beamindex] < numelems(a1_FastenersInRow[i]) then
				# check if fastener points are in list of points that are minimum distance points
				if a1_FastenersInRow[i] subset distance[cat("a1", beamindex, "_fastener")] then
					a1_nFastenersInRow[beamindex] := numelems(a1_FastenersInRow[i])
				end if;
			end if;
		end do;
		
		distance["a1_FastenersInRow"] := a1_FastenersInRow;
		distance["a1_nFastenersInRow"] := eval(a1_nFastenersInRow);

		# a2
		for i in indices(a2_FastenersInColumn, 'indexorder', 'nolist') do
			
	#			if searchtext("steel", i) > 0 then
	#				next							
	#			end if;

			if searchtext("steel", i) > 0 then
				beamindex := "steel"
			else
				beamindex := substring(i, 1..1)
			end if;
			
			if assigned(a2_nFastenersInColumn[beamindex]) = false or a2_nFastenersInColumn[beamindex] < numelems(a2_FastenersInColumn[i]) then
				
				if assigned(a2_nFastenersInColumn[beamindex]) = false then
					a2_nFastenersInColumn[beamindex] := numelems(a2_FastenersInColumn[i])
						
				# check if fastener points are in list of points that are minimum distance points
				elif a2_FastenersInColumn[i] subset distance[cat("a2", beamindex, "_fastener")] then
					a2_nFastenersInColumn[beamindex] := numelems(a2_FastenersInColumn[i])
					
				end if;
			end if;
		end do;
		
		distance["a2_FastenersInColumn"] := a2_FastenersInColumn;
		distance["a2_nFastenersInColumn"] := eval(a2_nFastenersInColumn);		

		# end of calculation a1, a2, a3, a4

		# calculating values for splitting capacity according to german NA, as shown in Limtreboka page 250
		local FastenersInRowTotal, FastenersInRowDistance, FastenersInRowBeam, foundmatch;
		FastenersInRowTotal := table();		# splits fasteners in beams
		FastenersInRowDistance := table();		# distance of rows to beam edges

		for i in indices(a1_FastenersInRow, 'indexorder', 'nolist') do			

			if  searchtext("steel", i) > 0 then
				next
			else
				beamindex := substring(i, 1..1);
			end if;
			
			if assigned(FastenersInRowTotal[beamindex]) then
				FastenersInRowBeam := FastenersInRowTotal[beamindex]	# table where rows of fasteners are stored
			else
				FastenersInRowBeam := table();
				FastenersInRowTotal[beamindex] := eval(FastenersInRowBeam);
				FastenersInRowDistance[beamindex] := table();
			end if;

			# check if stored set of fasteners can be reduced or needs to be expanded
			foundmatch := false;
			if numelems(FastenersInRowBeam) > 0 then
				for j from 1 to numelems(FastenersInRowBeam) do
							
					if FastenersInRowBeam[j] subset a1_FastenersInRow[i] then
						FastenersInRowBeam[j] := eval(a1_FastenersInRow[i]);		# change content to new data
						foundmatch := true
					end if;

					if a1_FastenersInRow[i] subset FastenersInRowBeam[j] then	# new data is subset of existing
						foundmatch := true			
					end if;
					
				end do;
			else				
				FastenersInRowBeam[1] := eval(a1_FastenersInRow[i]);		# new line
				foundmatch := true
			end if;
			
			if foundmatch = false then
				FastenersInRowBeam[j] := eval(a1_FastenersInRow[i]);		# loop ends with j + 1
			end if;

		end do;		

		# check timber net area in grain direction
		local FastenersInColumnTotal, FastenersInColumnDistance, FastenersInColumnBeam;
		FastenersInColumnTotal := table();		# splits fasteners in beams
		FastenersInColumnDistance := table();		# distance of rows to beam edges

		for i in indices(a2_FastenersInColumn, 'indexorder', 'nolist') do			

			if  searchtext("steel", i) > 0 then
				next
			else
				beamindex := substring(i, 1..1);
			end if;
			
			if assigned(FastenersInColumnTotal[beamindex]) then
				FastenersInColumnBeam := FastenersInColumnTotal[beamindex]	# table where columns of fasteners are stored
			else
				FastenersInColumnBeam := table();
				FastenersInColumnTotal[beamindex] := eval(FastenersInColumnBeam);
				FastenersInColumnDistance[beamindex] := table();
			end if;

			# check if stored set of fasteners can be reduced or needs to be expanded
			foundmatch := false;
			if numelems(FastenersInColumnBeam) > 0 then
				for j from 1 to numelems(FastenersInColumnBeam) do
							
					if FastenersInColumnBeam[j] subset a2_FastenersInColumn[i] then
						FastenersInColumnBeam[j] := eval(a2_FastenersInColumn[i]);		# change content to new data
						foundmatch := true
					end if;

					if a2_FastenersInColumn[i] subset FastenersInColumnBeam[j] then	# new data is subset of existing
						foundmatch := true			
					end if;
					
				end do;
			else				
				FastenersInColumnBeam[1] := eval(a2_FastenersInColumn[i]);		# new line
				foundmatch := true
			end if;
			
			if foundmatch = false then
				FastenersInColumnBeam[j] := eval(a2_FastenersInColumn[i]);		# loop ends with j + 1
			end if;

		end do;		


		# calculate distances from row to left and right edge of beam
		local distL, distR, h_e, h_e_index;
		h_e := table();
		h_e_index := table();
		
		# FastenersInRowDistance
		
		for beamindex in indices(FastenersInRowTotal, 'nolist') do		# beam
			
			for i in indices(FastenersInRowTotal[beamindex], 'nolist') do		# fastener row
				
				# numelems(FastenersInRowTotal[beamindex][i]);
				distL := [];	# list of distances in row
				distR := [];
				for j in indices(FastenersInRowTotal[beamindex][i], 'nolist') do
					
					dummy := eval(FastenersInRowTotal[beamindex][i][j]);	# Fastener Point
					intPointL := cat("a_F", dummy, "BLL", beamindex);	# a_F1BLL1
					intPointR := cat("a_F", dummy, "BLR", beamindex);	# a_F1BLL1
					
					distL := [op(distL), distance[intPointL]];
					distR := [op(distR), distance[intPointR]];					
				end do;
				
				FastenersInRowDistance[beamindex][cat(i, "L")] := Statistics:-Mean(distL);
				FastenersInRowDistance[beamindex][cat(i, "R")] := Statistics:-Mean(distR);

				if assigned(h_e[cat(beamindex, "L")]) = false or h_e[cat(beamindex, "L")] < FastenersInRowDistance[beamindex][cat(i, "L")] then
					h_e[cat(beamindex, "L")] := FastenersInRowDistance[beamindex][cat(i, "L")];
					h_e_index[cat(beamindex, "L")] := i
				end if;

				if assigned(h_e[cat(beamindex, "R")]) = false or h_e[cat(beamindex, "R")] < FastenersInRowDistance[beamindex][cat(i, "R")] then
					h_e[cat(beamindex, "R")] := FastenersInRowDistance[beamindex][cat(i, "R")];
					h_e_index[cat(beamindex, "R")] := i
				end if;
				
			end do;			
			
		end do;

		distance["FastenersInRow"] := FastenersInRowTotal;
		distance["FastenersInColumn"] := FastenersInColumnTotal;
		distance["FastenersInRowDistance"] := FastenersInRowDistance;
		distance["h_e"] := h_e;					# calculated distance h_e
		distance["h_e_index"] := h_e_index;			# row index of h_e row

		return NULL		# all results are stored in WhateverYouNeed["calculatedvalues"]["distance"]
	end proc:


	calculate_a_render := proc(WhateverYouNeed::table)::set;
		description "Build plot annotations for a-values from data stored by calculate_a_compute (PRESENTATION)";
		local distance, renderData, key, rec, annotations, pStart, pEnd, segm, midpoint;

		if WhateverYouNeed["calculations"]["suppress_gui"] <> false then
			return {}
		end if;

		annotations := {};
		distance := WhateverYouNeed["calculatedvalues"]["distance"];

		if not assigned(distance["render"]) then
			return annotations
		end if;
		renderData := distance["render"];

		for key in indices(renderData, 'nolist') do
			# only draw a-values that exist and are not zero (same rule as before the split)
			if assigned(distance[key]) and distance[key] <> 0 then
				rec := renderData[key];		# [start coords, end coords, label, rotation]
				geometry:-point(pStart, rec[1]);
				geometry:-point(pEnd, rec[2]);
				geometry:-segment(segm, pStart, pEnd);
				midpoint := (rec[1] + rec[2]) / 2;
				annotations := annotations union {
					plots:-textplot([op(midpoint), rec[3]], 'align' = {'above', 'right'}, 'color' = "Blue", 'rotation' = rec[4]),
					Segment2Arrow(segm)
				}
			end if;
		end do;

		return annotations
	end proc:


	calculate_a_writecomponents := proc(WhateverYouNeed::table)
		description "Write calculated a-values to the sheet's TextArea components (PRESENTATION)";
		local i, k, dummy;

		if WhateverYouNeed["calculations"]["suppress_gui"] <> false then
			return NULL
		end if;

		for i in {"1", "2", "steel"} do		# beams
			for k in {"1", "2", "3", "4"} do	# distance
				dummy := cat("a", k, i);
				if ComponentExists(cat("TextArea_", dummy)) and GetProperty(cat("TextArea_", dummy), 'enabled') = "true" then
					if assigned(WhateverYouNeed["calculatedvalues"]["distance"][dummy]) then
						SetProperty(cat("TextArea_", dummy), 'visible', "true");
						SetProperty(cat("TextArea_", dummy), 'value', round(convert(WhateverYouNeed["calculatedvalues"]["distance"][dummy], 'unit_free')))
					else
						SetProperty(cat("TextArea_", dummy), 'visible', "false")
					end if;
				end if;
			end do;
		end do;

		return NULL
	end proc:


	CalculateForcesInConnection := proc(WhateverYouNeed::table)
		description "Calculation of inplane forces";
		local calculations, activesettings, ForcesInConnection, maxFindex, FastenerGroup, pointList, loadVector, load, centerOfFasteners, centerOfForce,
			loadcase, force, warnings, layout, activeFastenerPattern;

		calculations := WhateverYouNeed["calculations"];	
		activesettings := calculations["activesettings"];	
		warnings := WhateverYouNeed["warnings"];
		loadcase := activesettings["activeloadcase"];
		activeFastenerPattern := activesettings["activeFastenerPattern"];
		force := eval(calculations["loadcases"][loadcase]);

		FastenerGroup := table();

		# calculate forces on fasteners, get index of fastener with largest force
		# fastener pattern, calculation of fastener coordinates
		
		layout, pointList := GetPointlist(WhateverYouNeed);	# returns list of points
		if MASTERALARM(WhateverYouNeed["warnings"]) = true then
			return
		end if;
		
		if numelems(eval(pointList)) = 0 then
			Alert("Error: Pointlist has no elements", warnings, 5);
			return
		end if;
		centerOfFasteners := PointlistGetCenter(pointList);			# calculate coordinates of center of bolt group, Vector[column]
		centerOfForce := Vector(2, [eval(force["loadcenter_x"]), eval(force["loadcenter_y"])]);

		FastenerGroup["Fasteners"] := pointList;
		FastenerGroup["CenterOfFasteners"] := centerOfFasteners;
		FastenerGroup["CenterOfForce"] := centerOfForce;

		# forces on connection
		# loadVector := Vector(3, [force["F_hd"], force["F_vd"], force["M_yd"]]);	# Vector[column]
		loadVector := Vector(3, [eval(force["F_hd"]), eval(force["F_vd"]), eval(force["M_yd"])]);	# need to eval due to bug when using values from storesettings

		if WhateverYouNeed["calculations"]["structure"]["FastenerPatterns"][activeFastenerPattern]["reactionforces"] = "true" then			# calculate reaction forces instead of action forces
			loadVector := loadVector *~ (-1)
		end if;
		
		load := EccentricMoment(loadVector, centerOfFasteners, centerOfForce);			# calculate load in center of bolt group, Vector[column]
			
		ForcesInConnection := ForcesInPoint(load, pointList, centerOfFasteners, warnings);	# list of forces in every fastener node / Fh, Fv, Fres, alpha
		maxFindex := maxFIndexFastener(ForcesInConnection);

		FastenerGroup["ForcesInConnection"] := ForcesInConnection;
		FastenerGroup["maxFindex"] := maxFindex;		
		FastenerGroup["ForcesInCenterofFastener"] := load;
				
		WhateverYouNeed["results"]["FastenerGroup"] := FastenerGroup;	
			
		WhateverYouNeed["results"]["FastenerGroup"] := FastenerGroup;		# store before render (contract §2.3, backlog #7)

		# write out calculated values
		if WhateverYouNeed["calculations"]["suppress_gui"] = false then

			if ComponentExists("TextArea_M_yd1") then
				SetProperty("TextArea_M_yd1", 'value', round2(ConvertUnitfree("M_yd1", load[3], WhateverYouNeed), 2))
			end if;

			if ComponentExists("MathContainer_Fx") and ComponentExists("MathContainer_Fy") and ComponentExists("MathContainer_F")
				and ComponentExists("MathContainer_alpha") and ComponentExists("TextArea_x") and ComponentExists("TextArea_y")
				and ComponentExists("TextArea_activeloadcase") and ComponentExists("TextArea_criticalnodeCurrentloadcase") then
					
				SetProperty("MathContainer_Fx", 'value', round2(ForcesInConnection[maxFindex][1], 2));
				SetProperty("MathContainer_Fy", 'value', round2(ForcesInConnection[maxFindex][2], 2));
				SetProperty("MathContainer_F", 'value', round2(ForcesInConnection[maxFindex][3], 2));
				SetProperty("MathContainer_alpha", 'value', round2(ForcesInConnection[maxFindex][4], 2));
				SetProperty("TextArea_x", 'value', round2(FastenerGroup["Fasteners"][maxFindex][1], 2));
				SetProperty("TextArea_y", 'value', round2(FastenerGroup["Fasteners"][maxFindex][2], 2));
				SetProperty("TextArea_currentloadcase", 'value', GetProperty("TextArea_activeloadcase", value));
				SetProperty("TextArea_criticalnodeCurrentloadcase", 'value', maxFindex);
			end if;
		end if;

		# SetComponentsCriticalLoadcase("deactivate", WhateverYouNeed); # 

	end proc:


	CheckPointInPolygon := proc(WhateverYouNeed::table)::boolean;
		description "Check if point is inside a polygon";
		local structure, dummy, part, beamPoints, polygon, beamBoundarylines, fastenerPointlist, beamnumber, i, j, InsidePolygon;

		structure := WhateverYouNeed["calculations"]["structure"];
		beamPoints := WhateverYouNeed["calculatedvalues"]["graphicsElements"]["beamPoints"];
		fastenerPointlist := WhateverYouNeed["calculatedvalues"]["graphicsElements"]["fastenerPointlist"];
		beamnumber := table();
		InsidePolygon := true;

		if WhateverYouNeed["calculations"]["calculationtype"] = "NS-EN 1995-1-1, Section 8: Fasteners" then
			for part from 1 to 2 do
				
				polygon := [];

				# get index of part
				if assigned(structure["connection"][cat("connection", part)]) then
					if structure["connection"][cat("connection", part)] = "Timber" then
						beamnumber[part] := convert(part, string)
					elif structure["connection"][cat("connection", part)] = "Steel" then
						beamnumber[part] := "steel"
					end if
				end if;

				for dummy in ["BSL", "BEL", "BER", "BSR"] do		
					for j in entries(beamPoints, 'nolist') do
						if convert(j, string) = cat(dummy, beamnumber[part]) then
							polygon := [op(polygon), geometry:-coordinates(j)];			# add element to the list					
						end if;
					end do;
				end do;

				# check if fastener points are inside polygon
				for i from 1 to numelems(fastenerPointlist) do
					if ComputationalGeometry:-PointInPolygon(geometry:-coordinates(fastenerPointlist[i]), polygon) <> "inside" then
						InsidePolygon := false;
						Alert(cat("Fastener point ", i, " is outside beam ", beamnumber[part]), WhateverYouNeed["warnings"], 5);
						return InsidePolygon;
					end if;
				end do;

			end do;

		else	

			InsidePolygon := true;	# no check necessary for other calculation types

		end if;

		return InsidePolygon

	end proc:


	EccentricMoment := proc(loadVector, centerOfFasteners, centerOfForce)
		description "Calculate eccentric moment for existing forces, moment and eccentricity";
		local loadVector_centerBoltgroup;

		loadVector_centerBoltgroup := Vector[column](3, loadVector);
		loadVector_centerBoltgroup[3] := evalf(eval(loadVector[3]) + loadVector[1] * (centerOfFasteners[2] - centerOfForce[2]) - loadVector[2] * (centerOfFasteners[1] - centerOfForce[1]));
		loadVector_centerBoltgroup[3] := convert(loadVector_centerBoltgroup[3], 'units', 'kN*m');

		return loadVector_centerBoltgroup;
	end proc:


	ForcesInPoint := proc(forces::Vector, PointList, centerOfFasteners, warnings::table)::list;		# Fx (N), Fy (V), My
		description "Calculates the forces of each point in a bolt array";

		local x, y, r, r2, i, n, results_M, results, ResultVector, Fx, Fy, F_M;		
		
		# https://www.mapleprimes.com/questions/232971-Copy-Values-Of-Mutable-Content

		# calculate force due to moment around bolt center
		r2 := 0;
		for i from 1 to nops(PointList) do		# calculate r^2
			x := (PointList[i][1] - centerOfFasteners[1]);
			y := (PointList[i][2] - centerOfFasteners[2]);
			r2 := r2 + x^2 + y^2	
		end do;

		results_M := Array();
		for i from 1 to nops(PointList) do

			ResultVector := Vector(2);
			x := (PointList[i][1] - centerOfFasteners[1]);	# x distance between fastener point and center of Fasteners
			y := (PointList[i][2] - centerOfFasteners[2]);
			r := sqrt(x^2 + y^2);
			
			if r2 > 0 then
				F_M := evalf(forces[3] / r2 * r);			
			# this should just happen when there is just one bolt
			elif forces[3] = 0 then
				F_M := 0;		
			else 
				Alert("Connection with one fastener and moment impossible", warnings, 4);
			end if;
			
			# if convert(r, 'unit_free') <> 0 then		# https://www.mapleprimes.com/posts/216010-Comparing-Units	
			if r <> 0 then
				ResultVector[1] := convert(evalf(-F_M * y / r), 'units', 'kN');		# Fx
				ResultVector[2] := convert(evalf(F_M * x / r), 'units', 'kN');		# Fy
			else
				ResultVector[1] := 0;
				ResultVector[2] := 0;
			end if;
			results_M(i) := ResultVector;
		end do;

		results_M := convert(results_M, list);

		n := numelems(PointList);
		results := Array();					# list of all points

		for i from 1 to nops(PointList) do
		
			ResultVector := Vector(4);
			Fx := evalf(forces[1] / n);			# Fh
			Fy := evalf(forces[2] / n);			# Fv
		
			ResultVector[1] := evalf(Fx + results_M[i][1]);
			ResultVector[2] := evalf(Fy + results_M[i][2]);
			ResultVector[3] := evalf(sqrt(ResultVector[1]^2 + ResultVector[2]^2));		# F
			if ResultVector[1] = 0 and ResultVector[2] = 0 then
				ResultVector[4] := 0
			else
				ResultVector[4] := convert(arctan(ResultVector[2], ResultVector[1]) * Unit('rad'), 'units', 'degree')		# alpha
			end if;

			results(i) := ResultVector;
		end do;

		results := convert(results, list);

		return results
	end proc:


	GetNumberOfFastenerDefinitions := proc() :: integer;
		description "Number of fastener groups defined in sheet";
		local i, dummy, maxnumber;

		maxnumber := 0;
		for i from 1 to 10 do
			dummy := cat("ComboBox_FastenerPatternType", i);
			if ComponentExists(dummy) then
				maxnumber := i
			else
				return maxnumber
			end if;
		end do;
		return maxnumber
	end proc:


	# ============================================================================
	# GetPointlist - headless branch, REV 2 (type-tolerant)
	# ============================================================================
	# REV 2 change: the first headless run proved the imported pattern table
	# holds MIXED types - XMLRead's isNumericVariable covers pattern
	# attribute names, so e.g. center_x1 = '-144' arrives ALREADY PARSED as
	# integer -144. Rev 1's unconditional parse() double-parsed and died
	# with "parse received -144 (integer)". Rev 2 normalizes:
	#   tonum(v) - parse if string, pass through if already numeric
	#   tostr(v) - keep if string, convert if numeric (for layout stores,
	#             which hold strings in the GUI branch)
	#
	# OPEN QUESTION (inspect before trusting grids): if isNumericVariable
	# also covers grid_x/grid_y, then '2*60' was imported as 120 - the
	# n*spacing notation is LOST in the table, and tostr yields "120",
	# not "2*60". Check with the PROBE|patterns| dump:
	#   printf("PROBE|patterns|%a\n",
	#       eval(WhateverYouNeed["calculations"]["structure"]["FastenerPatterns"])):
	# If grids arrive parsed, the fix is either in XMLRead's numeric list
	# (exclude grid_* so the raw string survives) or a reconstruction rule
	# here - decide after seeing the dump. This also affects the
	# INTERACTIVE import path, which pushes the same parsed values back
	# into the TextAreas.
	#
	# Interactive branch: byte-identical to original.
	# ============================================================================

	GetPointlist := proc(WhateverYouNeed::table)
		description "Calculate coordinates of points";
		local calculations, activesettings, PointList, center, grid, alpha, dia, number, i, dummy, layout, warnings,
			fps, pat, typ, tonum, tostr;

		calculations := WhateverYouNeed["calculations"];	
		activesettings := calculations["activesettings"];	
		warnings := WhateverYouNeed["warnings"];

		PointList := [];		# list of points
		layout := table();

		# type normalizers: the imported pattern table is MIXED -
		# XMLRead parses attributes covered by isNumericVariable
		# (center_x1 = -144 as integer), leaves others as strings
		tonum := proc(v)
			if type(v, 'string') then parse(v) else v end if
		end proc:
		tostr := proc(v)
			if type(v, 'string') then v else convert(v, 'string') end if
		end proc:

		if assigned(WhateverYouNeed["headless"]) and WhateverYouNeed["headless"] = true then

			# ----------------------------------------------------------------
			# HEADLESS: pattern definitions from the imported structure table
			# ----------------------------------------------------------------
			fps := calculations["structure"]["FastenerPatterns"];
			if not assigned(fps[activesettings["activeFastenerPattern"]]) then
				Alert(cat("Headless: active pattern <", activesettings["activeFastenerPattern"],
					"> not found in structure FastenerPatterns"), warnings, 4);
				return layout, PointList
			end if;
			pat := fps[activesettings["activeFastenerPattern"]];

			layout["FastenerPatternUnits"] := tostr(pat["FastenerPatternUnits"]);
			layout["reactionforces"] := tostr(pat["reactionforces"]);
			layout["FastenerPatternCoordinates"] := tostr(pat["FastenerPatternCoordinates"]);

			for i from 1 while assigned(pat[cat("FastenerPatternType", i)]) do
				typ := tostr(pat[cat("FastenerPatternType", i)]);

				# mixed definitions: reset per slot, as the GUI branch does
				center := [];
				grid := [];
				alpha := [];
				dia := [];
				number := [];

				if typ = "grid" then

					layout[cat("FastenerPatternType", i)] := typ;
					layout[cat("center_x", i)] := tostr(pat[cat("center_x", i)]);
					layout[cat("center_y", i)] := tostr(pat[cat("center_y", i)]);
					center := [op(center), [tonum(pat[cat("center_x", i)]), tonum(pat[cat("center_y", i)])]];

					# grid values: STRING form, as the GUI branch passes them.
					# CAUTION: if the import already parsed '2*60' to 120, this
					# yields "120" - see the OPEN QUESTION in the header.
					layout[cat("grid_x", i)] := tostr(pat[cat("grid_x", i)]);
					layout[cat("grid_y", i)] := tostr(pat[cat("grid_y", i)]);
					grid := [op(grid), [tostr(pat[cat("grid_x", i)]), tostr(pat[cat("grid_y", i)])]];

					layout[cat("grid_alpha_1", i)] := tostr(pat[cat("grid_alpha_1", i)]);
					layout[cat("grid_alpha_2", i)] := tostr(pat[cat("grid_alpha_2", i)]);
					alpha := [op(alpha), [tonum(pat[cat("grid_alpha_1", i)]), tonum(pat[cat("grid_alpha_2", i)])]];

					PointList := [op(PointList), op(PointlistByGrid(center, grid, alpha, warnings))]

				elif typ = "radial" then

					layout[cat("FastenerPatternType", i)] := typ;
					layout[cat("center_x", i)] := tostr(pat[cat("center_x", i)]);
					layout[cat("center_y", i)] := tostr(pat[cat("center_y", i)]);
					center := [op(center), [tonum(pat[cat("center_x", i)]), tonum(pat[cat("center_y", i)])]];

					layout[cat("radial_diameter", i)] := tostr(pat[cat("radial_diameter", i)]);
					dia := [op(dia), tonum(pat[cat("radial_diameter", i)])];

					layout[cat("radial_items", i)] := tostr(pat[cat("radial_items", i)]);
					number := [op(number), tonum(pat[cat("radial_items", i)])];

					layout[cat("radial_alpha", i)] := tostr(pat[cat("radial_alpha", i)]);
					alpha := [op(alpha), tonum(pat[cat("radial_alpha", i)])];

					PointList := [op(PointList), op(PointlistByCircle(center, dia, number, alpha, warnings))]

				else		# "-", "false" or inactive slot - mirror the GUI's disabled-branch value
					layout[cat("FastenerPatternType", i)] := "false"
				end if;

				if MASTERALARM(WhateverYouNeed["warnings"]) = true then
					return layout, PointList
				end if;
			end do;

			if layout["FastenerPatternCoordinates"] = "true" then
				if not assigned(pat["coordinates"]) then
					Alert("Headless: coordinates-driven pattern, but no 'coordinates' attribute in file", warnings, 4)
				else
					layout["coordinates"] := tostr(pat["coordinates"]);
					PointList := [op(PointList), op(PointlistByText(tostr(pat["coordinates"]), warnings))]
				end if
			end if;

		else

			# ----------------------------------------------------------------
			# INTERACTIVE: original GUI code, unchanged
			# ----------------------------------------------------------------
			layout["FastenerPatternUnits"] := GetProperty("ComboBox_FastenerPatternUnits", value);
			layout["reactionforces"] := GetProperty("CheckBox_reactionforces", value);
			activesettings["activeFastenerPattern"] := GetProperty("ComboBox_FastenerPatterns", value);

			# read FastenerPatterns
			for i from 1 to GetNumberOfFastenerDefinitions() do

				layout[cat("FastenerPatternType", i)] := GetProperty(cat("ComboBox_FastenerPatternType", i), value);

				# we do allow for mixed definitions now, so need to reset things after each run
				center := [];
				grid := [];
				alpha := [];
				dia := [];
				number := [];

				if GetProperty(cat("ComboBox_FastenerPatternType", i), 'enabled') = "true" then		# should always be true now
								
					if layout[cat("FastenerPatternType", i)] = "grid" then

						dummy := [parse(GetProperty(cat("TextArea_center_x", i), value)), parse(GetProperty(cat("TextArea_center_y", i), value))];
						layout[cat("center_x",i)] := GetProperty(cat("TextArea_center_x", i), value);
						layout[cat("center_y",i)] := GetProperty(cat("TextArea_center_y", i), value);
						center := [op(center), dummy];

						dummy := [GetProperty(cat("TextArea_grid_x", i), value), GetProperty(cat("TextArea_grid_y", i), value)];
						layout[cat("grid_x",i)] := GetProperty(cat("TextArea_grid_x", i), value);
						layout[cat("grid_y",i)] := GetProperty(cat("TextArea_grid_y", i), value);
						grid := [op(grid), dummy];

						dummy := [parse(GetProperty(cat("TextArea_grid_alpha_1", i), value)), parse(GetProperty(cat("TextArea_grid_alpha_2", i), value))];
						layout[cat("grid_alpha_1",i)] := GetProperty(cat("TextArea_grid_alpha_1", i), value);
						layout[cat("grid_alpha_2",i)] := GetProperty(cat("TextArea_grid_alpha_2", i), value);
						alpha := [op(alpha), dummy];

						PointList := [op(PointList), op(PointlistByGrid(center, grid, alpha, warnings))]	# merge 2 lists?
					
					elif layout[cat("FastenerPatternType", i)] = "radial" then

						dummy := [parse(GetProperty(cat("TextArea_center_x", i), value)), parse(GetProperty(cat("TextArea_center_y", i), value))];
						layout[cat("center_x",i)] := GetProperty(cat("TextArea_center_x", i), value);
						layout[cat("center_y",i)] := GetProperty(cat("TextArea_center_y", i), value);
						center := [op(center), dummy];
					
						dummy := parse(GetProperty(cat("TextArea_radial_diameter", i), value));
						layout[cat("radial_diameter",i)] := GetProperty(cat("TextArea_radial_diameter", i), value);
						dia := [op(dia), dummy];

						dummy := parse(GetProperty(cat("TextArea_radial_items", i), value));
						layout[cat("radial_items",i)] := GetProperty(cat("TextArea_radial_items", i), value);
						number := [op(number), dummy];

						dummy := parse(GetProperty(cat("TextArea_radial_alpha", i), value));
						layout[cat("radial_alpha",i)] := GetProperty(cat("TextArea_radial_alpha", i), value);
						alpha := [op(alpha), dummy];

						PointList := [op(PointList), op(PointlistByCircle(center, dia, number, alpha, warnings))]

					# elif layout[cat("FastenerPatternType", i)] = "-" then
					
					end if;
				else
					layout[cat("FastenerPatternType", i)] := "false"
				end if;

				if MASTERALARM(WhateverYouNeed["warnings"]) = true then
					return layout, PointList
				end if;
			end do;

			# coordinates input
			layout["FastenerPatternCoordinates"] := GetProperty("CheckBox_FastenerPatternCoordinates", value);

			if layout["FastenerPatternCoordinates"] = "true" then			
				layout["coordinates"] := GetProperty("TextArea_coordinates", value);
				PointList := [op(PointList), op(PointlistByText(GetProperty("TextArea_coordinates", value), warnings))]			
			end if;

		end if;

		# ----------------------------------------------------------------
		# post production (common to both branches)
		# ----------------------------------------------------------------
		PointList := PointlistRemoveDuplicates(PointList);

		# WhateverYouNeed["calculations"]["structure"]["layout"] := eval(layout);

		if layout["FastenerPatternUnits"] = "m" then
			PointList := PointList *~ Unit('m')
		elif layout["FastenerPatternUnits"] = "cm" then
			PointList := PointList *~ Unit('cm')
		elif layout["FastenerPatternUnits"] = "mm" then
			PointList := PointList *~ Unit('mm')
		end if;

		return layout, PointList
	end proc:


	maxFIndexFastener := proc(results::list)
		description "returns index of fastener with Fmax";

		return max[index](convert(convert(results, Matrix)[3], list))
	end proc:


	ModifyFastenerPattern := proc(action::string, WhateverYouNeed::table)
		description "Add, delete or modify loadcase";
		local calculations, activesettings, i, layout, activeFastenerPattern, layoutnames, pointList, structure, warnings, compvariable, check_calculations, FastenerPatterns;

		calculations := WhateverYouNeed["calculations"];	
		activesettings := calculations["activesettings"];	
		structure := WhateverYouNeed["calculations"]["structure"];
		warnings := WhateverYouNeed["warnings"];
		
		activeFastenerPattern := GetProperty("TextArea_activeFastenerPattern", value);
		FastenerPatterns := structure["FastenerPatterns"];		
		check_calculations := WhateverYouNeed["componentvariables"]["var_calculations"];	# set

		if action = "AddFastenerPattern" then
			if activeFastenerPattern <> "" then
				layout, pointList := GetPointlist(WhateverYouNeed);	# returns list of points
				layout["name"] := activeFastenerPattern;
				FastenerPatterns[activeFastenerPattern] := eval(layout);
			else
				Alert(cat("Missing fastener pattern layout name ", activeFastenerPattern), warnings, 1);
				return
			end if;
			
		elif action = "SelectFastenerPattern" or action = "DeleteFastenerPattern" then
			if action = "DeleteFastenerPattern" then
				if numelems(GetProperty("ComboBox_FastenerPatterns", 'itemList')) > 1 then
					FastenerPatterns[GetProperty("ComboBox_FastenerPatterns", value)] := evaln(FastenerPatterns[GetProperty("ComboBox_FastenerPatterns", value)]);			# evaln: delete member in table
					SetProperty("ComboBox_FastenerPatterns", 'selectedindex', 0)
				else
					Alert("Last element can't be deleted", warnings, 1);
				end if;	
			end if;
			activeFastenerPattern := GetProperty("ComboBox_FastenerPatterns", value);
			SetProperty("TextArea_activeFastenerPattern", 'value', activeFastenerPattern);
			for compvariable in indices(eval(FastenerPatterns[activeFastenerPattern]), 'nolist') do
				check_calculations := WriteValueToComponent(compvariable, eval(FastenerPatterns[activeFastenerPattern][compvariable]), check_calculations)
			end do;
			NODEFastenerPattern:-SetVisibilityFastenerPattern();			# might be needed after XMLImport
		end if;

		# write out to Combobox
		layoutnames := {};
		for i from 1 to numelems(FastenerPatterns) do
			layoutnames := layoutnames union {indices(FastenerPatterns, 'nolist')[i]}
		end do;

		if numelems(FastenerPatterns) > 0 then
			SetProperty("ComboBox_FastenerPatterns", 'itemList', layoutnames);
			for i from 1 to numelems(layoutnames) do
				if layoutnames[i] = activeFastenerPattern then
					SetProperty("ComboBox_FastenerPatterns", 'selectedindex', i-1)
				end if;
			end do;
		end if;

		activesettings["activeFastenerPattern"] := activeFastenerPattern;
	end proc:


	BuildConnectionGeometry := proc(WhateverYouNeed::table)
		description "Connection geometry: fastener points and beam boundary lines (CORE, headless-safe)";
		local structure, warnings, graphicsElements, fasteners, fastenerPointlist, i, len, minimumangle, beamBoundarylines, beamPoints, alpha, beamnumber,
			part, h, sectiondataAll, lengthleft, lengthright, angleleft, angleright, cutleft, cutright, x, y, deltaangle, angleBetweenBeams, beamIds;

		warnings := WhateverYouNeed["warnings"];
		structure := WhateverYouNeed["calculations"]["structure"];
		graphicsElements := table();
		WhateverYouNeed["calculatedvalues"]["graphicsElements"] := graphicsElements;		# stores beamBoundarylines, etc.

		if MASTERALARM(warnings) = true then
			return NULL
		end if;

		sectiondataAll := WhateverYouNeed["sectiondataAll"];
		minimumangle := 15 * Unit('degree');
		beamIds := [];

		# fastener points F1, F2, ... (geometry package objects)
		if WhateverYouNeed["calculations"]["calculationtype"] = "NS-EN 1995-1-1, Section 8: Fasteners" or
			WhateverYouNeed["calculations"]["calculationtype"] = "Loads on Fastener Group" then
			fasteners := WhateverYouNeed["results"]["FastenerGroup"]["Fasteners"];
			fastenerPointlist := [];
			for i from 1 to numelems(fasteners) do
				geometry:-point(parse(cat("F", i)), convert~(convert(fasteners[i], list), 'unit_free'));
				fastenerPointlist := [op(fastenerPointlist), parse(cat("F", i))];
			end do;
			graphicsElements["fastenerPointlist"] := fastenerPointlist;
		end if;

		# geometry of beams
		len := 100;		# length of beam
		geometry:-point(BOrigin, [0, 0]);	# origo; not named O, which is protected in Maple (backlog #16)
		beamBoundarylines := [];			
		beamPoints := [];
		alpha := table();
		beamnumber := table();
		# centerlines := table();

		if assigned(structure["connection"]) then       # find item number of 2 beams, will not be run in "Loads on Fastener Group"
			
			for part from 1 to 2 do

				# check if we have a connection calculation with 2 items, or a different calculation with just 1 part
				if WhateverYouNeed["calculations"]["calculationtype"] = "Timber beam with opening" and part = 1 then
					i := "1"
				elif WhateverYouNeed["calculations"]["calculationtype"] = "Timber beam with opening" and part = 2 then
					next part
				else
					if assigned(structure["connection"][cat("connection", part)]) then
						if structure["connection"][cat("connection", part)] = "Timber" then
							beamnumber[part] := convert(part, string)
						elif structure["connection"][cat("connection", part)] = "Steel" then
							beamnumber[part] := "steel"
						end if
					end if;
					i := beamnumber[part];		# "1", "2", "steel"
				end if;
	
				alpha[i] := evalf(WhateverYouNeed["calculations"]["structure"]["connection"][cat("graindirection", i)]);
				beamIds := [op(beamIds), i];
	
				# 1.) create center points and line
				# 1a) BPC...Beam Point Center (point)
				geometry:-point(parse(cat("BPC", i)), [len * cos(alpha[i]), len * sin(alpha[i])]);			
				beamPoints := [op(beamPoints), parse(cat("BPC", i))];
				# BC...Beam Center (line)
				geometry:-line(parse(cat("BC", i)),  [BOrigin, parse(cat("BPC", i))]);			# centerline, from origo BOrigin to beam endpoint B1, or B2

	
				h := convert(sectiondataAll[i]["h"], 'unit_free');
			
				# 2.) create left and right beam sides
				# 2a.)BOL...Beam Origo Left, BOR...Beam Origo Right
				geometry:-point(parse(cat("BOL", i)), [geometry:-coordinates(BOrigin)[1] - h / 2 * sin(alpha[i]), geometry:-coordinates(BOrigin)[2] + h / 2 * cos(alpha[i])]);		# point on left side of beam grid line
				geometry:-point(parse(cat("BOR", i)), [geometry:-coordinates(BOrigin)[1] + h / 2 * sin(alpha[i]), geometry:-coordinates(BOrigin)[2] - h / 2 * cos(alpha[i])]);		# point on right side of beam grid line
				beamPoints := [op(beamPoints), parse(cat("BOL", i)), parse(cat("BOR", i))];

				# 2b.) BLL...beam line left, BLR...beam line right
				geometry:-ParallelLine(parse(cat("BLL", i)), parse(cat("BOL", i)), parse(cat("BC", i)));
				geometry:-ParallelLine(parse(cat("BLR", i)), parse(cat("BOR", i)), parse(cat("BC", i)));

				# 3.) create Beam Start and End Center points
				# lengthleft := convert(WhateverYouNeed["calculations"]["structure"]["connection"][cat("lengthleft", i)], 'unit_free');				# could be "false"
				# lengthright := convert(WhateverYouNeed["calculations"]["structure"]["connection"][cat("lengthright", i)], 'unit_free');
				lengthleft := ConvertUnitfree(cat("lengthleft", i), WhateverYouNeed["calculations"]["structure"]["connection"][cat("lengthleft", i)], WhateverYouNeed);	# could be "false"
				lengthright := ConvertUnitfree(cat("lengthright", i), WhateverYouNeed["calculations"]["structure"]["connection"][cat("lengthright", i)], WhateverYouNeed);

				angleleft := evalf(WhateverYouNeed["calculations"]["structure"]["connection"][cat("angleleft", i)]);				# could be "false"
				angleright := evalf(WhateverYouNeed["calculations"]["structure"]["connection"][cat("angleright", i)]);
				
				cutleft := WhateverYouNeed["calculations"]["structure"]["connection"][cat("cutleft", i)];
				cutright := WhateverYouNeed["calculations"]["structure"]["connection"][cat("cutright", i)];					

				# BSC...Beam Start Center, BEC...Beam End Center (points), calculated with lengths
				# length... = "false" should not be possible anymore, as we allow for parallel lines to other beam with values
				x := geometry:-coordinates(BOrigin)[1] - lengthleft * cos(alpha[i]);
				y := geometry:-coordinates(BOrigin)[2] - lengthleft * sin(alpha[i]);
				geometry:-point(parse(cat("BSC", i)), [x, y]);

				x := geometry:-coordinates(BOrigin)[1] + lengthright * cos(alpha[i]);
				y := geometry:-coordinates(BOrigin)[2] + lengthright * sin(alpha[i]);
				geometry:-point(parse(cat("BEC", i)), [x, y]);
	
				# 4.) create start and end line of beam
				# 4a.) start (left) side beam
				if angleleft <> "false" then
					if angleleft < minimumangle or angleleft > 180 * Unit('degree') - minimumangle then
						Alert("Angle left outside range", warnings, 2);
						angleleft := 90 * Unit('degree');
						WhateverYouNeed["calculations"]["structure"]["connection"][cat("angleleft", i)] := angleleft;   # data correction - keep in all modes
						if NODEPresentation:-GuiActive() then
							SetProperty(cat("TextArea_angleleft", i), 'value', round2(ConvertUnitfree(cat("TextArea_angleleft", i), angleleft, WhateverYouNeed), 2))
						end if;
					end if;
					deltaangle := alpha[i] + angleleft;
				else
					deltaangle := alpha[i] + 90 * Unit('degree');	# temporary solution, should be cut to other beam
				end if;

				# coordinate for direction
				x := geometry:-coordinates(parse(cat("BSC", i)))[1] + len * cos(deltaangle);
				y := geometry:-coordinates(parse(cat("BSC", i)))[2] + len * sin(deltaangle);
				geometry:-point(parse(cat("BSC_", i)), [x, y]);

				# BLS...beam line start
				geometry:-line(parse(cat("BLS", i)), [parse(cat("BSC", i)), parse(cat("BSC_", i))]);

				# 4b.) end (right) side beam
				if angleright <> "false" then
			   		if angleright < minimumangle or angleright > 180 * Unit('degree') - minimumangle then
						Alert("Angle right outside range", warnings, 2);
						angleright := 90 * Unit('degree');
						WhateverYouNeed["calculations"]["structure"]["connection"][cat("angleright", i)] := angleright;  # data correction - keep in all modes
						if NODEPresentation:-GuiActive() then
							SetProperty(cat("TextArea_angleright", i), 'value', round2(ConvertUnitfree(cat("TextArea_angleright", i), angleright, WhateverYouNeed), 2))
						end if;
					end if;
					deltaangle := alpha[i] + angleright;
				else
					deltaangle := alpha[i] + 90 * Unit('degree');	# temporary solution, should be cut to other beam
				end if;

				# coordinate for direction
				x := geometry:-coordinates(parse(cat("BEC", i)))[1] + len * cos(deltaangle);
				y := geometry:-coordinates(parse(cat("BEC", i)))[2] + len * sin(deltaangle);
				geometry:-point(parse(cat("BEC_", i)), [x, y]);

				# BLE...beam line end
				geometry:-line(parse(cat("BLE", i)), [parse(cat("BEC", i)), parse(cat("BEC_", i))]);

				# 5.) corner points of beams as intersection
				# BSL...Beam Start Left, BSR...Beam Start Right
				# BEL...Beam End Left, BER...Beam End Right
				geometry:-intersection(parse(cat("BSL", i)), parse(cat("BLL", i)), parse(cat("BLS", i)));
				geometry:-intersection(parse(cat("BEL", i)), parse(cat("BLL", i)), parse(cat("BLE", i)));
				geometry:-intersection(parse(cat("BSR", i)), parse(cat("BLR", i)), parse(cat("BLS", i)));
				geometry:-intersection(parse(cat("BER", i)), parse(cat("BLR", i)), parse(cat("BLE", i)));
			
			end do;

			# need to redefine line and segment positions if lines if they are cut
			# probably enough to just move point positions
			for part from 1 to 2 do

				if WhateverYouNeed["calculations"]["calculationtype"] = "Timber beam with opening" and part = 1 then
					i := "1"
				elif WhateverYouNeed["calculations"]["calculationtype"] = "Timber beam with opening" and part = 2 then
					next part		
				else
					i := beamnumber[part];		# "1", "2", "steel"
				end if;

				# lengthleft := convert(WhateverYouNeed["calculations"]["structure"]["connection"][cat("lengthleft", i)], 'unit_free');				# could be "false"
				# lengthright := convert(WhateverYouNeed["calculations"]["structure"]["connection"][cat("lengthright", i)], 'unit_free');
				lengthleft := ConvertUnitfree(cat("lengthleft", i), WhateverYouNeed["calculations"]["structure"]["connection"][cat("lengthleft", i)], WhateverYouNeed);	# could be "false"
				lengthright := ConvertUnitfree(cat("lengthright", i), WhateverYouNeed["calculations"]["structure"]["connection"][cat("lengthright", i)], WhateverYouNeed);

				angleleft := evalf(WhateverYouNeed["calculations"]["structure"]["connection"][cat("angleleft", i)]);				# could be "false"
				angleright := evalf(WhateverYouNeed["calculations"]["structure"]["connection"][cat("angleright", i)]);
				
				cutleft := WhateverYouNeed["calculations"]["structure"]["connection"][cat("cutleft", i)];
				cutright := WhateverYouNeed["calculations"]["structure"]["connection"][cat("cutright", i)];
				
				if cutleft = "cut profile" then		# angleleft = false
					
					angleBetweenBeams := abs(alpha[beamnumber[2]] - alpha[beamnumber[1]]);

					if angleBetweenBeams <= 90 * Unit('degree') and angleBetweenBeams >= minimumangle then
						
						if part = 1 then
							
							if alpha[beamnumber[2]] - alpha[beamnumber[1]] > 0 and alpha[beamnumber[2]] - alpha[beamnumber[1]] < 180 then
								geometry:-intersection(parse(cat("BSL", i)), parse(cat("BLL", beamnumber[1])), parse(cat("BLL", beamnumber[2])));
								geometry:-intersection(parse(cat("BSR", i)), parse(cat("BLR", beamnumber[1])), parse(cat("BLL", beamnumber[2])));															
							else
								geometry:-intersection(parse(cat("BSL", i)), parse(cat("BLL", beamnumber[1])), parse(cat("BLR", beamnumber[2])));
								geometry:-intersection(parse(cat("BSR", i)), parse(cat("BLR", beamnumber[1])), parse(cat("BLR", beamnumber[2])));							
							end if;															
							
						elif part = 2 then
							
							if alpha[beamnumber[2]] - alpha[beamnumber[1]] > 0 and alpha[beamnumber[2]] - alpha[beamnumber[1]] < 180 then
								geometry:-intersection(parse(cat("BSL", i)), parse(cat("BLR", beamnumber[1])), parse(cat("BLL", beamnumber[2])));
								geometry:-intersection(parse(cat("BSR", i)), parse(cat("BLR", beamnumber[1])), parse(cat("BLR", beamnumber[2])));
							else
								geometry:-intersection(parse(cat("BSL", i)), parse(cat("BLL", beamnumber[1])), parse(cat("BLL", beamnumber[2])));
								geometry:-intersection(parse(cat("BSR", i)), parse(cat("BLL", beamnumber[1])), parse(cat("BLR", beamnumber[2])));
							end if;

						end if;

						x := geometry:-coordinates(parse(cat("BSL", i)))[1] - lengthleft * cos(alpha[i]);
						y := geometry:-coordinates(parse(cat("BSL", i)))[2] - lengthleft * sin(alpha[i]);
						geometry:-point(parse(cat("BSL", i)), [x, y]);

						x := geometry:-coordinates(parse(cat("BSR", i)))[1] - lengthleft * cos(alpha[i]);
						y := geometry:-coordinates(parse(cat("BSR", i)))[2] - lengthleft * sin(alpha[i]);
						geometry:-point(parse(cat("BSR", i)), [x, y]);
						
					else
						
						Alert(cat("Connection geometry: beam " ,i," cut profile left side: Alpha angle between beams outside range: ", angleBetweenBeams), warnings, 2);
						
					end if;
					
				end if;
				
				if cutright = "cut profile" then

					angleBetweenBeams := abs(alpha[beamnumber[2]] - alpha[beamnumber[1]]);
					
					if angleBetweenBeams <= 90 * Unit('degree') and angleBetweenBeams >= minimumangle then
					
						if part = 1 then
							if alpha[beamnumber[2]] - alpha[beamnumber[1]] > 0 and alpha[beamnumber[2]] - alpha[beamnumber[1]] < 180 then
								geometry:-intersection(parse(cat("BEL", i)), parse(cat("BLL", beamnumber[1])), parse(cat("BLR", beamnumber[2])));
								geometry:-intersection(parse(cat("BER", i)), parse(cat("BLR", beamnumber[1])), parse(cat("BLR", beamnumber[2])));							
							else
								geometry:-intersection(parse(cat("BEL", i)), parse(cat("BLL", beamnumber[1])), parse(cat("BLL", beamnumber[2])));
								geometry:-intersection(parse(cat("BER", i)), parse(cat("BLR", beamnumber[1])), parse(cat("BLL", beamnumber[2])));							
							end if;
							
						elif part = 2 then

							if alpha[beamnumber[2]] - alpha[beamnumber[1]] > 0 and alpha[beamnumber[2]] - alpha[beamnumber[1]] < 180 then
								geometry:-intersection(parse(cat("BEL", i)), parse(cat("BLL", beamnumber[1])), parse(cat("BLL", beamnumber[2])));
								geometry:-intersection(parse(cat("BER", i)), parse(cat("BLL", beamnumber[1])), parse(cat("BLR", beamnumber[2])));							
							else
								geometry:-intersection(parse(cat("BEL", i)), parse(cat("BLR", beamnumber[1])), parse(cat("BLL", beamnumber[2])));
								geometry:-intersection(parse(cat("BER", i)), parse(cat("BLR", beamnumber[1])), parse(cat("BLR", beamnumber[2])));							
							end if;

						end if;

						x := geometry:-coordinates(parse(cat("BEL", i)))[1] + lengthright * cos(alpha[i]);
						y := geometry:-coordinates(parse(cat("BEL", i)))[2] + lengthright * sin(alpha[i]);
						geometry:-point(parse(cat("BEL", i)), [x, y]);

						x := geometry:-coordinates(parse(cat("BER", i)))[1] + lengthright * cos(alpha[i]);
						y := geometry:-coordinates(parse(cat("BER", i)))[2] + lengthright * sin(alpha[i]);
						geometry:-point(parse(cat("BER", i)), [x, y]);
						
					else

						Alert(cat("Connection geometry: beam " ,i," cut profile right side: Alpha angle between beams outside range: ", angleBetweenBeams), warnings, 2);

					end if;
				end if;
		
				# 2. part, start- and endlines
				geometry:-line(parse(cat("BLS", i)), [parse(cat("BSL", i)), parse(cat("BSR", i))]);
				geometry:-line(parse(cat("BLE", i)), [parse(cat("BEL", i)), parse(cat("BER", i))]);	

				# BLL...beam line left, BLR...beam line right, BLS...beam line start, BLE...beam line end
				beamBoundarylines := [op(beamBoundarylines), parse(cat("BLL", i)), parse(cat("BLR", i)), parse(cat("BLS", i)), parse(cat("BLE", i))];

				# add beam points to list													
				beamPoints := [op(beamPoints), parse(cat("BSC", i)), parse(cat("BEC", i))];
				beamPoints := [op(beamPoints), parse(cat("BSL", i)), parse(cat("BEL", i)), parse(cat("BSR", i)), parse(cat("BER", i))];

			end do;

			graphicsElements["beamBoundarylines"] := beamBoundarylines;
			graphicsElements["beamPoints"] := beamPoints;
			graphicsElements["alpha"] := alpha;		# grain direction per beam id, used by the opening drawing
			graphicsElements["beamIds"] := beamIds;	# "1", "2", "steel", in processing order
			graphicsElements["h"] := h;			# section height of the last beam processed (opening drawing)
		end if;
		return NULL
	end proc:


	CalculateConnectionGeometry := proc(WhateverYouNeed::table)
		description "Geometry and a-distances of the connection, every loadcase (CORE, headless-safe, backlog #6)";
		BuildConnectionGeometry(WhateverYouNeed);
		if MASTERALARM(WhateverYouNeed["warnings"]) = true then
			return NULL
		end if;
		if assigned(WhateverYouNeed["calculations"]["structure"]["connection"])
			and WhateverYouNeed["calculations"]["calculationtype"] = "NS-EN 1995-1-1, Section 8: Fasteners"
			and CheckPointInPolygon(WhateverYouNeed) then		# same gate as in PlotResults
			calculate_a_compute(WhateverYouNeed)
		end if;
		return NULL
	end proc:


	PlotResults := proc(WhateverYouNeed::table, {prebuilt::truefalse := false})
		uses plots, plottools;
		description "Plot results of calculation";
		local structure, i, displayForceVectors, fastener, fasteners, fastenervalues, fastenerPointlist, results, scalefactor, r, alpha, geometryList, graphicsElements, warnings, sectiondataAll, h, annotations_a, annotations, x, y, beams, clr, minimumangle, plotitems, displayBlockShear, openingOutline, d_;

		warnings := WhateverYouNeed["warnings"];
		structure := WhateverYouNeed["calculations"]["structure"];
		minimumangle := 15 * Unit('degree');
		geometryList := [];	# list of geometry elements to be plotted
		# displayPoints := [];
		fastenerPointlist := [];

		if d_ = "false" or d_ = 0 then
    		Alert("Fastener diameter not defined", warnings, 3);
			d_ := 0;
		else
			d_ := ConvertUnitfree("fastener_d", structure["fastener"]["fastener_d"], WhateverYouNeed);			# could d_ = false?
		end if;
		

		if assigned(WhateverYouNeed["calculations"]["structure"]["fastener"]["fastener_d"]) then
			r := round(d_ / 2)		# need to convert to posint, diameter to radius
		else
			r := 20
		end if;

		# https://www.mapleprimes.com/questions/242031-Redefinition-Of-Geometry-Object-Throws-Error
		# You could instead pass 'H', within unevaluation quotes (ie. single right-ticks), if you want to re-use that name.

		if not prebuilt or not type(WhateverYouNeed["calculatedvalues"]["graphicsElements"], table) then
			BuildConnectionGeometry(WhateverYouNeed)		# CORE: fastener points, beam boundary lines
		end if;
		graphicsElements := WhateverYouNeed["calculatedvalues"]["graphicsElements"];

		if MASTERALARM(warnings) = false then

			results := WhateverYouNeed["results"]["FastenerGroup"]["ForcesInConnection"];			
			fastener := WhateverYouNeed["calculations"]["structure"]["fastener"];
			fasteners := WhateverYouNeed["results"]["FastenerGroup"]["Fasteners"];
			fastenervalues := WhateverYouNeed["calculatedvalues"]["fastenervalues"];
			sectiondataAll := WhateverYouNeed["sectiondataAll"];

			if ComponentExists("Slider_scalefactor") then
				scalefactor := GetProperty("Slider_scalefactor", value);
			elif ComponentExists("TextArea_scalefactor") then
				scalefactor := parse(GetProperty("TextArea_scalefactor", value));
			else
				scalefactor := 1
			end if;

			# pointplot works with units, textplot doesn't
			# https://www.mapleprimes.com/questions/234265-Textplot-With-Units?sq=234265

			# points
			
			# CenterOfFasteners
			# CenterOfForce			
			# https://mapleprimes.com/questions/236156-Convert-In-Nested-Lists?reply=reply
			if WhateverYouNeed["calculations"]["calculationtype"] = "NS-EN 1995-1-1, Section 8: Fasteners" or 
				WhateverYouNeed["calculations"]["calculationtype"] = "Loads on Fastener Group" then

				# Fasteners are defined with user-defined units
				# no need to call ConvertUnitfree
				geometry:-point('CenterOfFasteners', convert~(convert(WhateverYouNeed["results"]["FastenerGroup"]["CenterOfFasteners"], list), 'unit_free'));
				geometry:-point('CenterOfForce', convert~(convert(WhateverYouNeed["results"]["FastenerGroup"]["CenterOfForce"], list), 'unit_free'));
				geometryList := [op(geometryList), CenterOfFasteners('symbol' = 'cross', 'color' = "SteelBlue", 'symbolsize' = 30)];
				geometryList := [op(geometryList), CenterOfForce('symbol' = 'diagonalcross', 'color' = "Red", 'symbolsize' = 30)];
						
				# displayPoints := [pointplot(convert~(WhateverYouNeed["results"]["FastenerGroup"]["CenterOfFasteners"], 'unit_free'), symbol = 'cross', 'color' = "SteelBlue", 'symbolsize' = 30), 
				#	pointplot(convert~(WhateverYouNeed["results"]["FastenerGroup"]["CenterOfForce"], 'unit_free'), symbol = 'diagonalcross', 'color' = "Red", 'symbolsize' = 30, 'scaling' = constrained)];

				# Fasteners
				for i from 1 to numelems(fasteners) do
					if assigned(WhateverYouNeed["calculations"]["structure"]["fastener"]["fastener_d"]) = false then										
						geometryList := [op(geometryList), parse(cat("F", i))('symbol' = 'solidcircle', 'color' = "SteelBlue", 'symbolsize' = r)];
					else										
						geometry:-circle(parse(cat("fastener", i)), [parse(cat("F", i)), r], 'centername' = parse(cat("F", i)));
						geometryList := [op(geometryList), parse(cat("fastener", i))('color' = "Black", 'filled' = true)];
					end if;

					# Shear Connectors
					if fastener["ShearConnector"] = "Toothed-plate" then
						# outer circle
						geometry:-circle(parse(cat("fastener", i,"_bulldogo")), [parse(cat("F", i)), convert(fastener["ToothedPlatedc"] / 2, 'unit_free')]);
						geometryList := [op(geometryList), parse(cat("fastener", i,"_bulldogo"))('color' = "Niagara DarkOrchid", 'linestyle' = "dash")];
						# inner circle				
						geometry:-circle(parse(cat("fastener", i,"_bulldogi")), [parse(cat("F", i)), convert(fastenervalues["ToothedPlated1"] / 2, 'unit_free')]);
						geometryList := [op(geometryList), parse(cat("fastener", i,"_bulldogi"))('color' = "Niagara DarkOrchid", 'linestyle' = "dash")];

					elif fastener["ShearConnector"] = "Split ring" then
						# outer circle
						geometry:-circle(parse(cat("fastener", i,"_bulldogo")), [parse(cat("F", i)), convert(fastener["SplitRingdc"] / 2, 'unit_free')]);
						geometryList := [op(geometryList), parse(cat("fastener", i,"_bulldogo"))('color' = "Niagara DarkOrchid", 'linestyle' = "dash")];
					end if;
					
				end do;

				#if assigned(WhateverYouNeed["calculations"]["structure"]["fastener"]["fastener_d"]) = false then
					# displayPoints := [op(displayPoints), pointplot((convert~)~(fasteners, 'unit_free'), symbol = 'solidcircle', 'color' = "SteelBlue", 'symbolsize' = r)]
					
				#else
				#	for i from 1 to numelems(fasteners) do
				#		fastener := disk(convert~([fasteners[i][1], fasteners[i][2]], 'unit_free'), r, 'color' = "SteelBlue");
				#		displayPoints := [op(displayPoints), fastener]
				#	end do
					# displayPoints := [op(displayPoints), disk((convert~)~(fasteners, 'unit_free'), r, 'color' = "SteelBlue")]
				# end if;

				# forces
				# https://www.mapleprimes.com/questions/232971-Copy-Values-Of-Mutable-Content
				
				displayForceVectors := table();
				for i from 1 to nops(results) do
					displayForceVectors[i] := arrow(convert~([fasteners[i][1], fasteners[i][2]], 'unit_free'), [convert(results[i][1], 'unit_free') * scalefactor, convert(results[i][2], 'unit_free') * scalefactor], 'color'='blue');	# if results includes joint coordinates
				end do;
				displayForceVectors := convert(displayForceVectors, list);

				# text
				annotations := [textplot([seq([convert(fasteners[i][1], 'unit_free'), convert(fasteners[i][2], 'unit_free'), convert(i, string)], i = 1 .. nops(fasteners))], 'align'={'below', 'right'}),
					textplot([convert(WhateverYouNeed["results"]["FastenerGroup"]["CenterOfFasteners"][1], 'unit_free'), convert(WhateverYouNeed["results"]["FastenerGroup"]["CenterOfFasteners"][2], 'unit_free'), "Fasteners"],'align'={'below', 'right'}), 
					textplot([convert(WhateverYouNeed["results"]["FastenerGroup"]["CenterOfForce"][1], 'unit_free'), convert(WhateverYouNeed["results"]["FastenerGroup"]["CenterOfForce"][2], 'unit_free'), "Force"], 'align'={'below', 'right'})];

			end if;

			# geometry of beams
			# Beams
			beams := table();
			alpha := graphicsElements["alpha"];		# built by BuildConnectionGeometry
			h := graphicsElements["h"];

			if assigned(structure["connection"]) then       # will not be run in "Loads on Fastener Group"

				# centerlines
				for i in graphicsElements["beamIds"] do
					geometryList := [op(geometryList), parse(cat("BC", i))('color' = "Red", 'linestyle' = 'dashdot')];
				end do;

				# plot polygons
				for i in {"1", "2", "steel"} do
					if assigned(WhateverYouNeed["calculations"]["structure"]["connection"][cat("graindirection", i)]) 
						and WhateverYouNeed["calculations"]["structure"]["connection"][cat("graindirection", i)] <> "false" then

						# polygonplot
						if i = "1" then
							clr := "Orange" 
						elif i = "2"then
							clr := "Olive"
						elif i = "steel" then
							clr := "Turquoise"
						end if;
						beams[i] := polygonplot(Matrix([geometry:-coordinates(parse(cat("BSL", i))), 
								geometry:-coordinates(parse(cat("BEL", i))),
								geometry:-coordinates(parse(cat("BER", i))),
								geometry:-coordinates(parse(cat("BSR", i)))], 'datatype' = float), 'transparency' = 0.3, 'color' = clr);
													
						# segments
						# BL...beam left, BR...beam right, BS...beam start, BE...beam end
						geometry:-segment(parse(cat("BL", i)), parse(cat("BSL", i)), parse(cat("BEL", i)));
						geometry:-segment(parse(cat("BR", i)), parse(cat("BSR", i)), parse(cat("BER", i)));
						geometry:-segment(parse(cat("BS", i)), parse(cat("BSL", i)), parse(cat("BSR", i)));
						geometry:-segment(parse(cat("BE", i)), parse(cat("BEL", i)), parse(cat("BER", i)));										

						geometryList := [op(geometryList), 
								parse(cat("BL", i))('color' = "Black", 'linestyle' = 'solid'),
								parse(cat("BR", i))('color' = "Black", 'linestyle' = 'solid'),
								parse(cat("BS", i))('color' = "Red", 'linestyle' = 'solid'),		# left, port side
								parse(cat("BE", i))('color' = "Green", 'linestyle' = 'solid')];		# right, starboard side
					end if;
				end do;

				# opening
				if assigned(WhateverYouNeed["calculations"]["structure"]["opening"]) then

					local opening, openingResult, cracklength, CrackLeft, CrackRight, a, hd, e, alphaScrew, a3c_min_max, ls, h_r, opening_r;

					opening := WhateverYouNeed["calculations"]["structure"]["opening"];
					openingResult := WhateverYouNeed["results"]["opening"];
					
					a := ConvertUnitfree("opening_a", opening["opening_a"], WhateverYouNeed);
					e := ConvertUnitfree("opening_e", opening["opening_e"], WhateverYouNeed);
					ls := ConvertUnitfree("fastener_ls", WhateverYouNeed["calculations"]["structure"]["fastener"]["fastener_ls"], WhateverYouNeed);
					h_r := ConvertUnitfree("h_r", openingResult["h_r"], WhateverYouNeed);		# should work with tables, lists, set also now

	#				lv := opening["opening_lv"];
	#				lA := opening["opening_lA"];
	#				lz := opening["opening_lz"];

					# draw opening
					if opening["openingtype"] = "circular" then

						geometry:-circle('OPENING', [geometry:-point('POpening', [0, e]), a/2]);
						openingOutline := disk([0, e], a/2, 'color' = "black");

						# openingOutline := [op(openingOutline), OPENING];
						# graphicsElements["opening"] := openingOutline;
						# geometryList := [op(geometryList), OPENING('color' = "black")];

					elif opening["openingtype"] = "rectangular" then
						
						opening_r := ConvertUnitfree("opening_r", opening["opening_r"], WhateverYouNeed);
						hd := ConvertUnitfree("opening_hd", opening["opening_hd"], WhateverYouNeed);

						if opening_r = 0 then
							geometry:-point('P3', [-a/2, -hd/2]);
							# geometry:-point('P2', [-a/2, hd/2]);
							geometry:-point('P1', [a/2, hd/2]);
							# geometry:-point('P4', [-/2, -hd/2]);
							openingOutline := polygonplot(Matrix([[-a/2, -hd/2], [-a/2, hd/2], [a/2, hd/2], [a/2, -hd/2]], datatype = float), 'color' = "black")

						else
							geometry:-point('P3', [-a/2 + opening_r, -hd/2]);
							# geometry:-point('P2', [-a/2, hd/2]);
							geometry:-point('P1', [a/2 - opening_r, hd/2]);
							# geometry:-point('P4', [-/2, -hd/2]);

							local step_size, arc_points, t;
							arc_points := table();

							# Define a variable for the step size, ensuring it's a numeric float.
							step_size := evalf(Pi/180):

							# Define points for the arc, using the pre-calculated step_size.
							arc_points[1] := [seq([evalf(a/2 - opening_r + opening_r*cos(t)), evalf(hd/2 - opening_r + opening_r*sin(t))], t = 0 .. evalf(Pi/2), step_size)];
							arc_points[2] := [seq([evalf((-a/2 + opening_r) + opening_r*cos(t)), evalf(hd/2 - opening_r + opening_r*sin(t))], t = evalf(Pi/2) .. evalf(Pi), step_size)];
							arc_points[3] := [seq([evalf((-a/2 + opening_r) + opening_r*cos(t)), evalf((-hd/2 + opening_r) + opening_r*sin(t))], t = evalf(Pi) .. evalf((3*Pi)/2), step_size)];
							arc_points[4] := [seq([evalf(a/2 - opening_r + opening_r*cos(t)), evalf((-hd/2 + opening_r) + opening_r*sin(t))], t = evalf((3*Pi)/2) .. evalf(2*Pi), step_size)];

							# Plot the shape with a yellow fill.
							openingOutline := polygonplot([op(arc_points[1]), op(arc_points[2]), op(arc_points[3]), op(arc_points[4])], color = "white");
						end if;

					end if;

					# draw crackline				
					if openingResult["cracked"] then

						if opening["openingtype"] = "circular" then

							# l_ad := convert~(openingResult["l_ad"], 'unit_free');		

							# point on crack line left and right side of opening
							geometry:-point('POCL', [geometry:-coordinates(POpening)[1] + (h / 2 - h_r["left"]) * sin(alpha["1"]), geometry:-coordinates(POpening)[2] - (h / 2 - h_r["left"]) * cos(alpha["1"])]);
							geometry:-point('POCR', [geometry:-coordinates(POpening)[1] - (h / 2 - h_r["right"]) * sin(alpha["1"]), geometry:-coordinates(POpening)[2] + (h / 2 - h_r["right"]) * cos(alpha["1"])]);

							# line through crack point
							geometry:-ParallelLine('LCL', POCL, BC1);
							geometry:-ParallelLine('LCR', POCR, BC1);

							# intersection between crack line and circle
							geometry:-intersection('PCL', LCL, OPENING);		# 2 intersections, left one is interesting
							geometry:-intersection('PCR', LCR, OPENING);		# 2 intersections, right one interesting

							# end points of crack
							cracklength := a/2;				# for visualization, let's start with that
							
							x := geometry:-coordinates(PCL[2])[1] - cracklength * cos(alpha["1"]);
							y := geometry:-coordinates(PCL[2])[2] - cracklength * sin(alpha["1"]);
							geometry:-point('PCLE', [x, y]);

							x := geometry:-coordinates(PCR[1])[1] + cracklength * cos(alpha["1"]);
							y := geometry:-coordinates(PCR[1])[2] + cracklength * sin(alpha["1"]);
							geometry:-point('PCRE', [x, y]);

							# draw crackline						
							geometry:-segment('CrackLeft', PCL[2], PCLE);
							geometry:-segment('CrackRight', PCR[1], PCRE);
							
						elif opening["openingtype"] = "rectangular" then		

							# end points of crack
							cracklength := max(a/2, 100);				# for visualization, let's start with that

							x := geometry:-coordinates(P3)[1] - cracklength * cos(alpha["1"]);
							y := geometry:-coordinates(P3)[2] - cracklength * sin(alpha["1"]);
							geometry:-point('PCLE', [x, y]);

							x := geometry:-coordinates(P1)[1] + cracklength * cos(alpha["1"]);
							y := geometry:-coordinates(P1)[2] + cracklength * sin(alpha["1"]);
							geometry:-point('PCRE', [x, y]);

							# draw crackline						
							geometry:-segment('CrackLeft', P3, PCLE);
							geometry:-segment('CrackRight', P1, PCRE);

						end if;

						# plot items
						# geometryList := [op(geometryList), openingOutline];
						geometryList := [op(geometryList), CrackLeft('color' = "coral", 'linestyle' = 'longdash')];
						geometryList := [op(geometryList), CrackRight('color' = "coral", 'linestyle' = 'longdash')];

					end if;

					# draw screws
					if opening["reinforcement"] = "interior" then

						if opening["openingtype"] = "circular" then

							# plot fastener
							alphaScrew := structure["fastener"]["alphaScrew"];	# inclination of fastener

							# a3c values different from usual formula from EC5 (usually 7*d)
							# a3c_min_max := convert(WhateverYouNeed["calculatedvalues"]["distance"]["a3c_min_max1"], 'unit_free');
							# 2.5d <= a3c <= 4*d
							a3c_min_max := 3 * d_;		# could it be that d_ is not defined ? (false)

							geometry:-circle('CircleOnFastener', [geometry:-point(POpening, 0, e), a/2 + a3c_min_max]);		# circle where fastener tangent
							geometry:-point('FastenerOnCircleLeft', [geometry:-coordinates(POpening)[1] - (a/2 + a3c_min_max) * sin(alphaScrew),
																		geometry:-coordinates(POpening)[2] - (a/2 + a3c_min_max) * cos(alphaScrew)]);
							geometry:-point('FastenerOnCircleRight', [geometry:-coordinates(POpening)[1] + (a/2 + a3c_min_max) * sin(alphaScrew),
																		geometry:-coordinates(POpening)[2] + (a/2 + a3c_min_max) * cos(alphaScrew)]);

							# line through both points
							geometry:-line('LineThroughFasteners', [FastenerOnCircleLeft, FastenerOnCircleRight]);

							# fasteners
							geometry:-PerpendicularLine('FastenerLineLeft', FastenerOnCircleLeft, LineThroughFasteners);
							geometry:-PerpendicularLine('FastenerLineRight', FastenerOnCircleRight, LineThroughFasteners);

						elif opening["openingtype"] = "rectangular" then

							# plot fastener
							alphaScrew := structure["fastener"]["alphaScrew"];	# inclination of fastener

							# a3c values different from usual formula from EC5 (usually 7*d)
							# a3c_min_max := convert(WhateverYouNeed["calculatedvalues"]["distance"]["a3c_min_max1"], 'unit_free');
							# 2.5d <= a3c <= 4*d
							a3c_min_max := 3 * d_;		# could d_ be "false" ?

							geometry:-circle('CircleOnFastenerLeft', [geometry:-point('P3C', [-a/2 + opening_r, -hd/2 + opening_r]), opening_r + a3c_min_max]);		# circle where fastener tangent
							geometry:-circle('CircleOnFastenerRight', [geometry:-point('P1C', [a/2 - opening_r, hd/2 - opening_r]), opening_r + a3c_min_max]);		# circle where fastener tangent

							geometry:-point('FastenerOnCircleLeft', [geometry:-coordinates(P3C)[1] - (opening_r + a3c_min_max) * sin(alphaScrew),
																	geometry:-coordinates(P3C)[2] - (opening_r + a3c_min_max) * cos(alphaScrew)]);

							geometry:-point('FastenerOnCircleRight', [geometry:-coordinates(P1C)[1] + (opening_r + a3c_min_max) * sin(alphaScrew),
																	geometry:-coordinates(P1C)[2] + (opening_r + a3c_min_max) * cos(alphaScrew)]);

							# line through both points
							geometry:-line('LineThroughFastenerLeft', [FastenerOnCircleLeft, P3C]);
							geometry:-line('LineThroughFastenerRight', [FastenerOnCircleRight, P1C]);

							# fasteners
							geometry:-PerpendicularLine('FastenerLineLeft', FastenerOnCircleLeft, LineThroughFastenerLeft);
							geometry:-PerpendicularLine('FastenerLineRight', FastenerOnCircleRight, LineThroughFastenerRight);

						end if;

						# point where head is
						if structure["opening"]["screwposition"] = "Top" then
							geometry:-intersection('HeadLeft', FastenerLineLeft, BLL1);
							geometry:-intersection('HeadRight', FastenerLineRight, BLL1);

						elif structure["opening"]["screwposition"] = "Bottom" then
							geometry:-intersection('HeadLeft', FastenerLineLeft, BLR1);
							geometry:-intersection('HeadRight', FastenerLineRight, BLR1);

						elif structure["opening"]["screwposition"] = "Bottom / Top" then
							geometry:-intersection('HeadLeft', FastenerLineLeft, BLR1);
							geometry:-intersection('HeadRight', FastenerLineRight, BLL1);

						else
							Alert(cat("Screw position ", structure["opening"]["screwposition"], " unknown"), warnings, 3);

						end if;

						# tip ends
						if structure["opening"]["screwposition"] = "Top" then
							geometry:-point('TipLeft', [geometry:-coordinates(HeadLeft)[1] + ls * cos(alphaScrew), geometry:-coordinates(HeadLeft)[2] - ls * sin(alphaScrew)]);
							geometry:-point('TipRight', [geometry:-coordinates(HeadRight)[1] + ls * cos(alphaScrew), geometry:-coordinates(HeadRight)[2] - ls * sin(alphaScrew)]);


						elif structure["opening"]["screwposition"] = "Bottom" then
							geometry:-point('TipLeft', [geometry:-coordinates(HeadLeft)[1] - ls * cos(alphaScrew), geometry:-coordinates(HeadLeft)[2] + ls * sin(alphaScrew)]);
							geometry:-point('TipRight', [geometry:-coordinates(HeadRight)[1] - ls * cos(alphaScrew), geometry:-coordinates(HeadRight)[2] + ls * sin(alphaScrew)]);


						elif structure["opening"]["screwposition"] = "Bottom / Top" then
							geometry:-point('TipLeft', [geometry:-coordinates(HeadLeft)[1] - ls * cos(alphaScrew), geometry:-coordinates(HeadLeft)[2] + ls * sin(alphaScrew)]);
							geometry:-point('TipRight', [geometry:-coordinates(HeadRight)[1] + ls * cos(alphaScrew), geometry:-coordinates(HeadRight)[2] - ls * sin(alphaScrew)]);

						else
							Alert(cat("Screw position ", structure["opening"]["screwposition"], " unknown"), warnings, 3);

						end if;

						# draw segment
						geometry:-segment('FastenerLeft', HeadLeft, TipLeft);
						geometry:-segment('FastenerRight', HeadRight, TipRight);

						# add to plot
						geometryList := [op(geometryList), FastenerLeft('color' = "black", 'linestyle' = 'solid')];
						geometryList := [op(geometryList), FastenerRight('color' = "black", 'linestyle' = 'solid')];
		
					end if;

				end if;

				if CheckPointInPolygon(WhateverYouNeed) then		# check if fasteners are inside of parts

					if WhateverYouNeed["calculations"]["calculationtype"] = "NS-EN 1995-1-1, Section 8: Fasteners" then
						if not prebuilt then								# else done by CalculateConnectionGeometry
							calculate_a_compute(WhateverYouNeed)			# CORE: a-values according to EC5, distance tables
						end if;
						calculate_a_writecomponents(WhateverYouNeed);		# PRESENTATION: write a-values to sheet (returns at once when suppress_gui)
						annotations_a := calculate_a_render(WhateverYouNeed);	# PRESENTATION: plot annotations (empty set when suppress_gui)
						displayBlockShear := BlockShearPath(WhateverYouNeed);	# calculate BlockShear
					end if;					
					# geometryList := [op(geometryList), op(segmentlist)];

					if MASTERALARM(warnings) = true then
						return
					end if;

					# render region (geometry: BuildConnectionGeometry, backlog #6)
					if WhateverYouNeed["calculations"]["suppress_gui"] = false then
#
						beams := convert(beams, list);

						plotitems := [op(beams)];

						if assigned(annotations) and GetProperty("CheckBox_GraphicsShowAnnotations", value) = "true" then
							if numelems(annotations) > 0 then
								plotitems := [op(plotitems), op(annotations)]
							end if;
						end if;
					
						if assigned(annotations_a) and GetProperty("CheckBox_GraphicsShowDistances", value) = "true" then
							if numelems(annotations_a) > 0 then
								plotitems := [op(plotitems), op(annotations_a)]
							end if;
						end if;
					
						if assigned(displayForceVectors) and GetProperty("CheckBox_GraphicsShowForces", value) = "true" then
							if numelems(displayForceVectors) > 0 then
								plotitems := [op(plotitems), op(displayForceVectors)]
							end if
						end if;
						
						if assigned(displayBlockShear) and GetProperty("CheckBox_GraphicsShowBlockShear", value) = "true" then
							if numelems(displayBlockShear) > 0 then
								plotitems := [op(plotitems), geometry:-draw(displayBlockShear)]
							end if;
						end if;

						if assigned(openingOutline) then
							plotitems := [op(plotitems), openingOutline]
						end if;

						SetProperty("Plot_result", 'value', display(geometry:-draw(geometryList), plotitems));		# combine geometry and plots elements

					end if;

				else # fasteners outside of beams

					return

				end if;
				
			else	# e.g. "Loads on Fastener Group"

				if WhateverYouNeed["calculations"]["suppress_gui"] = false then
					SetProperty("Plot_result", 'value', display(displayForceVectors, annotations));		# combine geometry and plots elements
				end if;
				
			end if;
			
		else	# MASTERALARM(WhateverYouNeed["warnings"]) = true
		
		end if;
	end proc:


	PointlistGeta12 := proc(var::string, pointList::list, tolerance)
		description "Calculates a1/a2 acc. to EC5, fig. 8.7a of a pointlist";
		local val, coord1, coord2, i, a_min, a;

		a := 1000;	# default value for a1 or a2

		# get list over y coordinates
		# for a1: y-coordinates
		# for a2: x-coordinates
		coord2 := {};
		for i from 1 to nops(pointList) do
			if var = "a1" then
				coord2 := coord2 union {pointList[i][2]}
			elif var = "a2" then
				coord2 := coord2 union {pointList[i][1]}
			else
				error "Unknown variable"
			end if;
		end do;

		a_min := 0;
		# store values
		for val in coord2 do
			coord1 := {};
			for i from 1 to nops(pointList) do
				if var = "a1" then
					if abs(pointList[i][2] - val) < tolerance then
						coord1 := coord1 union {pointList[i][1]};
					end if
				elif var = "a2" then
					if abs(pointList[i][1] - val) < tolerance then
						coord1 := coord1 union {pointList[i][2]};
					end if
				end if;
			end do;

			if nops(coord1) > 1 then
				a := abs(coord1[2] - coord1[1]);
				for i from 3 to nops(coord1) do
					a := min(a, abs(coord1[i] - coord1[i-1]));
				end do;
			end if;

			if a_min = 0 or a < a_min then
				a_min := a
			end if;
		end do;

		return a_min;
	end proc:


	PointlistByGrid := proc(center, grid, alpha, warnings)::list;		# list of parameters
		description "Constructs grid of points in x and y direction inclined angle alpha";
		uses StringTools;

		local aPointList, nx, ny, dx, dy, i, j, maxX, maxY, x, y, deltaX, deltaY, valX, valY, ind, valCenter, dummy, counter, xtable, ytable, xsum, ysum;

		aPointList := [];		# list of points

		if (numelems(center) <> numelems(grid)) or (numelems(grid) <> numelems(alpha)) then
			Alert("Unequal number of center and grid definitions", warnings, 5);
			return aPointList;
		end if;

		for ind, valCenter in center do 						# loop over groups of connections
		
			valX := grid[ind][1];		# 3*30 or 30			# string
			valY := grid[ind][2];

			valX := StringTools:-Split(valX, " ");		# list
			valX := remove(type, valX, "");			# remove whitespace
			
			valY := StringTools:-Split(valY, " ");		# list
			valY := remove(type, valY, "");			# remove whitespace

			xtable := table();
			xtable[0] := 0;			
			counter := 1;

			for dummy in valX do
				if SearchText("*", dummy) > 0 then		# 3*30
					nx := parse(StringTools:-Split(dummy, "*")[1]);	# number of gaps
					dx := parse(StringTools:-Split(dummy, "*")[2]);	# gap distance
					for i from 1 to nx do
						xtable[counter] := dx;
						counter := counter + 1
					end do;
				else								# 30
					dx := parse(convert(dummy, string));
					if dx = 0 then
						nx := 0;
					else
						nx := 1;
						xtable[counter] := dx;
						counter := counter + 1
					end if;
				end if;
			end do;

			ytable := table();
			ytable[0] := 0;
			counter := 1;
			for dummy in valY do
				if SearchText("*", dummy) > 0 then
					ny := parse(StringTools:-Split(dummy, "*")[1]);
					dy := parse(StringTools:-Split(dummy, "*")[2]);
					for i from 1 to ny do
						ytable[counter] := dy;
						counter := counter + 1
					end do;
				else
					dy := parse(convert(dummy, string));
					if dy = 0 then
						ny := 0;
					else
						ny := 1;
						ytable[counter] := dy;
						counter := counter + 1
					end if;
				end if;
			end do;

			maxX := 0;
			for i in entries(xtable, 'nolist') do
				maxX := maxX + i
			end do;

			maxY := 0;
			for i in entries(ytable, 'nolist') do
				maxY := maxY + i
			end do;

			xsum := 0;
			for i in entries(xtable, 'nolist') do
				xsum := xsum + i;
				ysum := 0;
				for j in entries(ytable, 'nolist') do
					ysum := ysum + j;
					deltaX := evalf(-maxY/2 + ysum) * tan(alpha[ind][1] * Unit('degree'));		# alpha1 moves positions sideways in x direction
					x := evalf(valCenter[1] - maxX/2 + xsum - deltaX);
			
					deltaY := evalf(-maxX/2 + xsum) * tan(alpha[ind][2] * Unit('degree'));		# alpha2 moves positions up and down i y direction
					y := evalf(valCenter[2] - maxY/2 + ysum + deltaY);
			
					aPointList := [op(aPointList), Vector[column](2,[x,y])];		# append a new element to a list
				end do;
			end do;

		end do;

		return aPointList
	end proc:


	PointlistByCircle := proc(center, dia, number, alpha, warnings)::list;
		description "Construct a circle of points rotated by angle alpha in a distance of diameter";
		local aPointList, j, x, y, AngleOfSector, ind, valCenter;

		aPointList := [];		# list of points

		if (numelems(center) <> numelems(dia)) or (numelems(dia) <> numelems(number)) or (numelems(number) <> numelems(alpha)) then
			Alert("Invalid: unequal number of groups in circle definition", warnings, 5);
			return aPointList
		end if;

		for ind, valCenter in center do 						# loop over groups of connections
			
			if dia[ind] <= 0 then		# no diameter, only one bolt in center of circle ?
				Alert("Invalid diameter, must be bigger than 0", warnings, 5);
				return aPointList
			
			elif number[ind] < 1 then		# must have more than 1 item in circle
				Alert("Invalid: must have more than 1 item in circle", warnings, 5);
				return aPointList
			
			end if;

			AngleOfSector := evalf(360 * Unit('degree') / number[ind]);

			for j from 0 to number[ind] - 1 do		# go along the circle
				x := evalf(valCenter[1] - dia[ind] * sin(j * AngleOfSector + alpha[ind] * Unit('degree')));
				y := evalf(valCenter[2] + dia[ind] * cos(j * AngleOfSector + alpha[ind] * Unit('degree')));

				aPointList := [op(aPointList), Vector[column](2,[x,y])];		# append a new element to a list
			end do;
		
		end do;
		
		return aPointList
	end proc:


	PointlistByText := proc(textinput::string, warnings::table)::list;
		uses StringTools;
		description "Get points by coordinate entries, separated by comma";
		local aPointList, points, i, dummy;

		aPointList := [];		# list of points

		points := Split(textinput, ",");

		for i from 1 to numelems(points) do
			dummy := Split(points[i]);
			dummy := remove(type, dummy, "");			# remove white spaces
			if numelems(dummy) <> 2 then
				Alert("Unable to read coordinate list", warnings, 4);
				return aPointList
			end if;
			aPointList := [op(aPointList), Vector[column](2,[parse(dummy[1]), parse(dummy[2])])];
		end do;

		return aPointList
	end proc:


	PointlistRemoveDuplicates := proc(aPointList::list)::list;
		description "Remove duplicates in point list";
		local newPointList;

		# Remove duplicates, but that needs to be done by converting vectors to lists and back again.
		# https://www.mapleprimes.com/questions/232959-Convert-List-With-Vectors-To-Set
		# 1. convert elements (Vectors) to list
		# 2. convert list to set (eliminating duplicates)
		# 3. convert set to list
		# 4. convert elements (lists) to Vectors
		newPointList := convert~(convert(convert(convert~(aPointList, list), set), list), Vector);
		
		return newPointList
	end proc:


	PointlistRotate := proc(PointList, phi)
		description "Rotate Pointlist angle alpha";
		local rotMatrix, i;

		# https://de.wikipedia.org/wiki/Koordinatentransformation
		rotMatrix := Matrix([[cos(phi), -sin(phi)], [sin(phi), cos(phi)]]);

		return evalf([seq(rotMatrix.PointList[i], i=1..nops(PointList))]);		
	end proc:


	PointlistGetCenter := proc(pointlist)
		description "Calculate center of point list";
		local center, i;

		center := Vector(2);
		for i from 1 to nops(pointlist) do
			center[1] := center[1] + pointlist[i][1];
			center[2] := center[2] + pointlist[i][2];
		end do;

		center := center /~ nops(pointlist);

		return center;
	end proc:


	SetVisibilityFastenerPattern := proc()
		description "Set visibility of fastener layout";
		local i, j, allcomponents, components, val, FastenerPatternType;

		# We do allow a mix of radial, grid and coordinate input now

		components := table();

		allcomponents := {"grid", "radial", "common"};
		components["grid"] := ["TextArea_grid_x", "TextArea_grid_y", "TextArea_grid_alpha_1", "TextArea_grid_alpha_2"];
		components["radial"] := ["TextArea_radial_diameter", "TextArea_radial_items", "TextArea_radial_alpha"];
		components["common"] := ["TextArea_center_x", "TextArea_center_y"];

		# deenable everything first
		for i from 1 to GetNumberOfFastenerDefinitions() do
			for j in allcomponents do
				for val in components[j] do
					SetProperty(cat(val, i), 'enabled', "false");
				end do;
			end do;
		end do;
		
		for i from 1 to GetNumberOfFastenerDefinitions() do
			SetProperty(cat("ComboBox_FastenerPatternType", i), 'enabled', "true");
			FastenerPatternType := GetProperty(cat("ComboBox_FastenerPatternType", i), value);
			if FastenerPatternType <> "-" then
				for val in components["common"] do
					SetProperty(cat(val, i), 'enabled', "true");
				end do;
				for val in components[FastenerPatternType] do
					SetProperty(cat(val, i), 'enabled', "true");
				end do;
			end if;				
		end do;			

		if GetProperty("CheckBox_FastenerPatternCoordinates", value) = "true" then
			SetProperty("TextArea_coordinates", 'enabled', "true");			
		else
			SetProperty("TextArea_coordinates", 'enabled', "false");
		end if;		

	end proc:


	# deprecated ? (used in NODEFunctions:-CalculateAllLoadcases)
	SetComponentsCriticalLoadcase := proc(action::string, WhateverYouNeed::table)
		local maxloadedFastener;
		
		if action = "activate" then
			if ComponentExists("TextArea_loadcaseMax") and ComponentExists("TextArea_criticalnodeAllloadcases") and
				ComponentExists("TextArea_xMax") and ComponentExists("TextArea_yMax") then

				SetProperty("TextArea_loadcaseMax", 'enabled', "true");
				# SetProperty("MathContainer_maxF", 'enabled', "true");
				# SetProperty("MathContainer_maxF_Fx", 'enabled', "true");
				# SetProperty("MathContainer_maxF_Fy", 'enabled', "true");
				SetProperty("TextArea_xMax", 'enabled', "true");
				SetProperty("TextArea_yMax", 'enabled', "true");

				maxloadedFastener := WhateverYouNeed["results"]["maxloadedFastener"];
				
				SetProperty("MathContainer_FxMax", 'value', round2(maxloadedFastener["Fx"], 2));
				SetProperty("MathContainer_FyMax", 'value', round2(maxloadedFastener["Fy"], 2));
				SetProperty("MathContainer_FMax", 'value', round2(maxloadedFastener["F"], 2));
				SetProperty("MathContainer_alphaMax", 'value', round2(maxloadedFastener["alpha"], 2));
				SetProperty("TextArea_xMax", 'value', round2(maxloadedFastener["x"], 2));
				SetProperty("TextArea_yMax", 'value', round2(maxloadedFastener["y"], 2));
				SetProperty("TextArea_loadcaseMax", 'value', round2(maxloadedFastener["loadcase"], 2));
				SetProperty("TextArea_criticalnodeAllloadcases", 'value', round2(maxloadedFastener["fastener"], 2));				
			end if;
			
		elif action = "deactivate" then
			if ComponentExists("TextArea_loadcaseMax") and ComponentExists("TextArea_criticalnodeAllloadcases") and
				ComponentExists("TextArea_xMax") and ComponentExists("TextArea_yMax") then
					
				SetProperty("TextArea_loadcaseMax", 'enabled', "false");
				# SetProperty("MathContainer_maxF", 'enabled', "false");
				# SetProperty("MathContainer_maxF_Fx", 'enabled', "false");
				# SetProperty("MathContainer_maxF_Fy", 'enabled', "false");
				SetProperty("TextArea_xMax", 'enabled', "false");
				SetProperty("TextArea_yMax", 'enabled', "false");
			end if;
		end if;
	end proc:

end module: