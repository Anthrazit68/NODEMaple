# EC5_83.mm : Eurocode 5 chapter 8.3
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

# Kapittel 8.3 Spikerforbindelser

# 8.3.1.1(1)
# extending procedure for use when calculating reinforcements with metal fasteners in beams (beam with opening)
# in that case height and split heights will replace beam widths of the specific beams
calculate_t := proc()
	description "Calculate t and t_pen / effective part thickness and penetration depth";
	local shearplanes, t_total, t, t_eff, t_ef_814_NA_DE, t_pen, l_tip, n_tip, n_head, ls, d, chosenFastener, connection, alphaScrew,
		checkPassed, structure, sectiondataAll, warnings, comments, fastenervalues, timberlayers, i, nailSurface, b_max, l1, lmin, h, l_ad, h_r;

	# define local variables
	structure := WhateverYouNeed["calculations"]["structure"];
	sectiondataAll := WhateverYouNeed["sectiondataAll"];
	warnings := WhateverYouNeed["warnings"];
	comments := WhateverYouNeed["results"]["comments"];
	fastenervalues := WhateverYouNeed["calculatedvalues"]["fastenervalues"];

	# structure / fastener
	chosenFastener := structure["fastener"]["chosenFastener"];
	ls := structure["fastener"]["fastener_ls"];									# length of fastener
	b_max := WhateverYouNeed["calculatedvalues"]["fastenervalues"]["b_max"];	# SDB dowels
	l1 := WhateverYouNeed["calculatedvalues"]["fastenervalues"]["l1"];			# SDB dowels

	alphaScrew := structure["fastener"]["alphaScrew"];	# inclination of fastener
	d := structure["fastener"]["fastener_d"];					# diameter
	nailSurface := structure["fastener"]["nailSurface"];
	
	# structure / connection
	connection := structure["connection"];
	shearplanes := fastenervalues["shearplanes"];		# number of shearplanes due to geometry (theoretical, independent of fasteners)
	t_total := WhateverYouNeed["calculatedvalues"]["t_total"];		# total thickness of connection
	timberlayers := WhateverYouNeed["calculatedvalues"]["layers"];

	h := WhateverYouNeed["sectiondataAll"]["1"]["h"];
	h_r := WhateverYouNeed["results"]["opening"]["h_r"];		# minimum distance between beam edge and crack line, normal to grain direction
	l_ad := WhateverYouNeed["results"]["opening"]["l_ad"];		# distance from edge to crack, left & right side of opening
	
	if chosenFastener = "Screw" then		
		l_tip := min(l1 / 10, 10 * Unit('mm'))		# assume length of tip, reduces t_pen (see 8.24, A2)t
	else
		l_tip := 0	
	end if;
	
	# materialdata
	t := table();

	if WhateverYouNeed["calculations"]["calculationtype"] = "Timber beam with opening" then

		t_total := h;

		if structure["opening"]["reinforcement"] = "-" then

			t["1"] := min(entries(h_r));
			t["2"] := evalf((h - max(entries(h_r))));	# minimum thickness of part with tip, but along screw

			WriteValueToComponent("t1", round(t["1"]), {"nocheck"});
			WriteValueToComponent("t2", round(t["2"]), {"nocheck"});
			WriteValueToComponent("t_eff1", 0, {"nocheck"});
			WriteValueToComponent("t_eff2", 0, {"nocheck"});
			WriteValueToComponent("t_pen", 0, {"nocheck"});

			fastenervalues["t"] := eval(t);
			return;

		elif structure["opening"]["reinforcement"] = "interior" then

			if structure["opening"]["screwposition"] = "Top" then

				t["1"] := h_r["right"];
				t["2"] := h_r["left"]

			elif structure["opening"]["screwposition"] = "Bottom" then

				t["1"] := h_r["left"];
				t["2"] := h_r["right"]

			elif structure["opening"]["screwposition"] = "Bottom / Top" then

				t["1"] := min(entries(h_r));
				t["2"] := evalf((h - max(entries(h_r))));	# minimum thickness of part with tip, but along screw

			end if;		

		end if;
		
		t["steel"] := 0		

	else	# no influence of screw angle implemented yet

		if assigned(sectiondataAll["1"]["b"]) then
			t["1"] := sectiondataAll["1"]["b"];
		else
			t["1"] := 0
		end if;

		if assigned(sectiondataAll["2"]["b"]) then
			t["2"] := sectiondataAll["2"]["b"];
		else
			t["2"] := 0
		end if;

		if assigned(sectiondataAll["steel"]["b"]) then
			t["steel"] := sectiondataAll["steel"]["b"];
		else
			t["steel"] := 0
		end if;

	end if;

	t_eff := table();
	t_ef_814_NA_DE := table();
	
	# reset specific settings for overlap and doublesided
	# fastenervalues["overlap"] := evaln(fastenervalues["overlap"]);
	# fastenervalues["doublesided"] := evaln(fastenervalues["doublesided"]);
	# fastenervalues["SingleShearplane"] := evaln(fastenervalues["SingleShearplane"]);
	fastenervalues["overlap"] := false;
	fastenervalues["doublesided"] := false;
	fastenervalues["SingleShearplane"] := false;

	comments["overlap"] := evaln(comments["overlap"]);
	comments["doublesided"] := evaln(comments["doublesided"]);
	comments["SingleShearplane"] := evaln(comments["SingleShearplane"]);
	
	# t_eff["1"], t_eff["2"]
	if chosenFastener = "Bolt" or chosenFastener = "Dowel" then

		if WhateverYouNeed["calculations"]["calculationtype"] = "Timber beam with opening" then

			Alert("Timber beam with opening / calculate_t: missing implementation of Bolt or Dowel used", warnings, 3);

		else

			if evalf(ls * sin(alphaScrew)) < t_total then		# needs to go through the whole section, screw angle implementation not verified yet
				# check if dowel of type 
				if WhateverYouNeed["calculatedvalues"]["fastenervalues"]["detailinformation"] = "Self-drilling dowel" then
					if b_max < t_total then
						Alert("Self-drilling dowel too short", warnings, 5);
					end if;
				else
					Alert("Fastener too short", warnings, 5);
				end if;
				return
			else
				# only dowels should end flush; a bolt has to be longer than the connection (washers, nut) (backlog #28)
				if chosenFastener = "Dowel" and evalf(ls * sin(alphaScrew) - t_total) > 0.1 * Unit('mm') then
					Alert("Fastener too long", warnings, -2);
				end if;
				ls := t_total			# probably need to limit length to section depth
			end if;

			if connection["connection1"] = "Timber" and connection["connection2"] = "Timber" then	# figure 8.2, 8.4
				t_eff["1"] := t["1"];
				t_eff["2"] := t["2"]
				
			elif connection["connection1"] = "Timber" and connection["connection2"] = "Steel" then	# figure 8.3 a - h
				t_eff["1"] := t["1"];	# if Self-drilling dowel, t_eff["1"] will be changed later
				t_eff["2"] := 0
				
			elif connection["connection1"] = "Steel" and connection["connection2"] = "Timber" then	# figure 8.3 j - m
				if chosenFastener = "Bolt" then
					t_eff["1"] := 0;
					t_eff["2"] := t["2"]
				elif chosenFastener = "Dowel" then
					Alert("Outside steelplates cannot be used together with dowels", warnings, 5);
					return
				end if			
			end if;

			# t_eff for Self-drilling dowels
			if WhateverYouNeed["calculatedvalues"]["fastenervalues"]["detailinformation"] = "Self-drilling dowel" then
				local d_ls, b_cover, t1;

				d_ls := ls - l1;											# difference between full and effective length of SDB
				b_cover := evalf((t_total - ls * sin(alphaScrew)) / 2);			# average cover both sides for SDB

				if shearplanes = 2 then
					
					t_eff["1"] := t["1"] - b_cover - d_ls / 2;				# reduction for dowel cover and effective length reduction (assumed equal on both sides)

				elif shearplanes = 4 then

					t_eff["1"] := t["1"];

				else

					Alert("Self-drilling dowels not valid other than 1 or 2 steelplates", warnings, 5);

				end if;

			end if;

			# t_ef for 8.1.4 NA DE, limtreboka p. 251
			# tpen not possible to use as bolts and dowels need to go through all parts		
			for i in {"1", "2"} do
				
				if timberlayers[i] > 0 then
					
					if shearplanes = 1 then	# single sided connection
						t_ef_814_NA_DE[i] := min(t[i] * timberlayers[i], 6 * d)
					else
						t_ef_814_NA_DE[i] := min(t[i] * timberlayers[i], 12 * d)
					end if;
					
				end if;
				
			end do;

			n_tip := 0; 		# part number for which t_pen is defined
			n_head := 0;
			t_pen := 0;

		end if;
		
	elif chosenFastener = "Nail" or chosenFastener = "Screw" then

		# extending formula for inclined screws
		if alphaScrew <> 90  * Unit('degree') then
			comments["alphaScrew"] := cat("screw inclined ", ConvertUnitfree("alphaScrew", alphaScrew, WhateverYouNeed), " degrees")
		elif assigned(comments["alphaScrew"]) then 
			comments["alphaScrew"] := evaln(comments["alphaScrew"])
		end if;

		if evalf(ls * sin(alphaScrew)) > t_total then		# nail sticks out of section
			Alert("Nail / screw too long", warnings, 5);
			return
		end if;

		if WhateverYouNeed["calculations"]["calculationtype"] = "Timber beam with opening" and structure["opening"]["reinforcement"] = "interior" then

			t_eff["1"] := evalf(min(t["1"] / sin(alphaScrew), ls));
			t_eff["2"] := evalf(t["2"] / sin(alphaScrew));

			if structure["opening"]["screwposition"] = "Top" then
				t_eff["2"] := evalf(min(t_eff["2"], ls - (h - h_r["left"]) / sin(alphaScrew)));	# part with tip, l_ad left side is maximum

			elif structure["opening"]["screwposition"] = "Bottom" then
				t_eff["2"] := evalf(min(t_eff["2"], ls - (h - h_r["right"]) / sin(alphaScrew)));	# part with tip, l_ad right side is maximum

			elif structure["opening"]["screwposition"] = "Bottom / Top" then
				t_eff["2"] := evalf(min(t["2"], ls - max(entries(h_r)) / sin(alphaScrew)));

			else
				Alert(cat("Screw position ", structure["opening"]["screwposition"], " unknown"), warnings, 3);

			end if;

			t_pen := evalf(t_eff["2"] - l_tip);
			n_tip := "2";				# number of part with the tip
			n_head := "1";

			if chosenFastener = "Nail" and nailSurface = "smooth" then
				lmin := 8 * d
			else
				lmin := 6 * d
			end if;

			if t_pen < lmin then		# 8.3.1.2				
				# Alert(cat("calculate_t: ", chosenFastener, " ", round(evalf(lmin - t_pen)), " too short"), warnings, 5);		# bug in round? https://mapleprimes.com/questions/241946-Bug-In-Round-With-Units?sq=241946
				Alert(cat("calculate_t: ", chosenFastener, " tpen < lmin, ", round2(evalf(lmin - t_pen), 0), " too short"), warnings, 5);
				return

			elif t_pen < evalf(min(entries(l_ad)) / sin(alphaScrew)) then		# limtreboka p. 92, min length screw >= 2 * l_ad

				Alert(cat("beam with opening: tpen < l_ad, reduced capacity, minimum length ", round(evalf(ls + min(entries(l_ad)) / sin(alphaScrew) - t_pen))), warnings, 3);

			end if;

		elif shearplanes = 1 then			# just 2 parts
			
			# for timber - timber connections with one shearplane, fastener tip is always considered to be in part 2
			if connection["connection1"] = "Timber" and connection["connection2"] = "Timber" then		# figure 8.2 a - f

				t_eff["1"] := min(t["1"], evalf(ls * sin(alphaScrew)));						
				t_eff["2"] := evalf(min(t["2"], evalf(ls * sin(alphaScrew) - t["1"])));				# figure 8.4(a)
				t_pen := t_eff["2"] - l_tip;
				n_tip := "2";				# number of part with the tip
				n_head := "1";

				if chosenFastener = "Nail" and nailSurface = "smooth" then
					lmin := 8 * d
				else
					lmin := 6 * d
				end if;

				if t_pen < lmin then		# 8.3.1.2
					Alert(cat("calculate_t: ", chosenFastener, " ", round(evalf(lmin - t_pen)), " too short"), warnings, 5);
					return
				else
					fastenervalues["doublesided"] := false;
				end if;

			# for timber - steel connections with one shearplane, fastener tip is always considered to go into part 1 (different from above)
			elif connection["connection1"] = "Timber" and connection["connection2"] = "Steel" then		# Figur 8.3 a - e

				t_eff["1"] := evalf(min(t["1"], evalf(ls * sin(alphaScrew) - t["steel"])));	
				t_eff["2"] := 0;
				t_pen := t_eff["1"] - l_tip;
				n_tip := "1";
				n_head := 0;

				if chosenFastener = "Nail" and nailSurface = "smooth" then
					lmin := 8 * d
				else
					lmin := 6 * d
				end if;

				if t_pen < lmin then		# 8.3.1.2
					Alert(cat("calculate_t: ", chosenFastener, " ", round(evalf(lmin - t_pen)), " too short"), warnings, 5);
					return
				else
					fastenervalues["doublesided"] := false;
				end if;

			else

				Alert("calculate_t: undefined material combination with 1 shearplane", warnings, 5);
				return

			end if;
						
		elif shearplanes = 2 then		# 3 parts, 2 outer, 1 inner
	
			# check if connection should be doublesided
			if connection["connection1"] = "Timber" and connection["connection2"] = "Timber" then	# figure 8.2 g - k

				# check if nail is in part 1, 2 or 3

				if evalf(ls * sin(alphaScrew)) <= t["1"] then		# fastener in part 1, too short

					Alert(cat("calculate_t: ", chosenFastener, " tip in part 1, too short"), warnings, 5);
					return

				elif evalf(ls * sin(alphaScrew)) > t["1"] and evalf(ls * sin(alphaScrew)) <= t["1"] + t["2"] then	# fastener in part 2
					
					t_eff["1"] := t["1"];
					t_eff["2"] := evalf(ls * sin(alphaScrew) - t["1"]);
					t_pen := evalf(t_eff["2"] / sin(alphaScrew) - l_tip);
					n_tip := "2";
					n_head := "1";

					if t["2"] - t_pen < 4 * d then	# 8.3.1.1(7)
						Alert("8.3.1.1(7): Warning: t-t2 < 4d, overlap not allowed", warnings, 3);
						fastenervalues["overlap"] := false;
					else
						fastenervalues["overlap"] := true;
					end if;

					if (chosenFastener = "Nail" and nailSurface = "smooth" and t_pen < 8 * d) or t_pen < 6 * d then		# 8.3.1.2				
						Alert(cat("calculate_t: ", chosenFastener, " tip in part 2, anchorage length too short"), warnings, 5);
						return
					else
						fastenervalues["doublesided"] := true;
						fastenervalues["SingleShearplane"] := true;
						comments["SingleShearplane"] := cat(chosenFastener, " tip in part 2 -> doublesided, single shearplane");
					end if;					

				else	# fastener in part 3

					t_eff["1"] := evalf(min(t["1"], ls * sin(alphaScrew) - t["2"] - t["1"]));	# 8.4(b)
					t_eff["2"] := t["2"];
					t_pen := evalf(t_eff["1"] / sin(alphaScrew) - l_tip);
					n_tip := "1";
					n_head := "1";

					# might be too short for proper 2 shearplane connection
					if (chosenFastener = "Nail" and nailSurface = "smooth" and t_pen < 8 * d) or t_pen < 6 * d then		# 8.3.1.2

						fastenervalues["doublesided"] := true;
						fastenervalues["SingleShearplane"] := true;
						fastenervalues["overlap"] := false;						
						comments["SingleShearplane"] := cat(chosenFastener, " anchorage length too short in part 3, single shearplane");
						t_eff["1"] := t["1"];
						t_eff["2"] := t["2"];
						t_pen := t["2"];		# do not reduce with tip length ?
						n_tip := "2";
						n_head := "1";						

					else

						fastenervalues["doublesided"] := false;
						fastenervalues["SingleShearplane"] := false;
						fastenervalues["overlap"] := false;

					end if;

				end if;

			elif connection["connection1"] = "Steel" then	# steel - timber - steel / nail, screw must always be doublesided

				t_eff["1"] := 0;
				t_eff["2"] := evalf(min(t["2"], ls * sin(alphaScrew) - t["steel"]));					
				t_pen := evalf(t_eff["2"] / sin(alphaScrew) - l_tip);
				n_tip := "2";
				n_head := 0;
				fastenervalues["doublesided"] := true;
				fastenervalues["SingleShearplane"] := true;

				if t["2"] - t_pen < 4 * d then	# 8.3.1.1(7)
					Alert("8.3.1.1(7): Warning: t-t2 < 4d, overlap not allowed", warnings, 3);
					fastenervalues["overlap"] := false;
				else
					comments["SingleShearplane"] := cat(chosenFastener, " overlap in part 2, single shearplane");
					fastenervalues["overlap"] := true;
				end if;

				if evalf(ls * sin(alphaScrew)) > t["2"] + t["steel"] then

					Alert(cat(chosenFastener, " too long"), warnings, 5);
					return

				elif (chosenFastener = "Nail" and nailSurface = "smooth" and t_pen < 8 * d) or t_pen < 6 * d then		# 8.3.1.2				

					Alert(cat("calculate_t: ", chosenFastener, " in part 2, anchorage length too short"), warnings, 5);
					return

				end if;					

			elif connection["connection2"] = "Steel" then	# Rothoblaas Alumini / Alumega with predrilled holes and screws (LBA, LBS)

				t_eff["1"] := evalf(min(t["1"], ls * sin(alphaScrew) - t["1"] - t["steel"]));
				t_eff["2"] := 0;
				t_pen := evalf(t_eff["1"] / sin(alphaScrew) - l_tip);
				n_tip := "1";
				n_head := "1";

				fastenervalues["doublesided"] := false;
				fastenervalues["SingleShearplane"] := false;
				fastenervalues["overlap"] := false;
								
				if (chosenFastener = "Nail" and nailSurface = "smooth" and t_pen < 8 * d) or t_pen < 6 * d then		# 8.3.1.2

					Alert(cat("calculate_t: ", chosenFastener, " anchorage length too short"), warnings, 5);
					return

				end if;				

			end if;			
			
		else	# more than 2 shearplanes
					
			Alert("Connection with > 2 shearplanes can not be dimensioned with nails / screws", warnings, 5);			
			return
			
		end if;
		
		# t_ef for 8.1.4 NA DE
		if assigned(WhateverYouNeed["calculations"]["activesettings"]["calculate_814_NA_DE"])
			 and WhateverYouNeed["calculations"]["activesettings"]["calculate_814_NA_DE"] = "true" then
			for i in {"1", "2"} do
				
				if timberlayers[i] > 0 then
					
					if shearplanes = 1 then	# single sided connection
							
						if connection["connection1"] = "Timber" and connection["connection2"] = "Timber" then
							t_ef_814_NA_DE[i] := min(t[i] * timberlayers[i], t_pen, 12 * d)
						else
							t_ef_814_NA_DE[i] := min(t[i] * timberlayers[i], t_pen, 15 * d)	# steel - timber connection, nail (and screw)						
						end if;
					
					else					# symmectric connections
					
						if connection["connection1"] = "Timber" and connection["connection2"] = "Timber" then
							t_ef_814_NA_DE[i] := min(t[i] * timberlayers[i], 2 * t_pen, 24 * d)						
						else
							t_ef_814_NA_DE[i] := min(t[i] * timberlayers[i], 2 * t_pen, 30 * d)	# steel - timber connection, nail (and screw)						
						end if;
									
					end if;
									
				end if;
				
			end do;					
		end if;

		t_pen := evalf(t_pen);

		fastenervalues["t_pen_total"] := t_pen;		# penetration depth including unthreaded part, for check acc. to 8.3.2(7)

		# check if thread length is shorter than penetration depth (screws, and ring shank nails with known thread length, 8.3.2(2))
		if structure["fastener"]["chosenFastener"] = "Screw" or (structure["fastener"]["chosenFastener"] = "Nail" and fastenervalues["l1"] > 0) then

			if fastenervalues["l1"] - l_tip < t_pen then		# t_pen is already reduced by the tip, compare with the thread without tip
				t_pen := fastenervalues["l1"] - l_tip;
				comments["threadlength"] := cat("t,pen limited by thread length (", round(t_pen), ")");
			elif assigned(comments["threadlength"]) then
				comments["threadlength"] := evaln(comments["threadlength"])	
			end if

		elif assigned(comments["threadlength"]) then

			comments["threadlength"] := evaln(comments["threadlength"])	

		end if;		

	else

		Alert("calculate_t: unknown fastener type", warnings, 3);

	end if;

	for i in {"overlap", "doublesided"} do		# "SingleShearplane" is defined directly

		if assigned(fastenervalues[i]) then
			if fastenervalues[i] = true then
				comments[i] := i;
			else
				# comments[i] := cat("no ", i);	# write text that says 
			end if;
		end if;

	end do;
	
	# store results BEFORE writing to the GUI (Architecture Contract section 2.3, backlog #3)
	fastenervalues["t"] := eval(t);
	fastenervalues["t_eff"] := eval(t_eff);
	fastenervalues["t_ef_814_NA_DE"] := t_ef_814_NA_DE;
	fastenervalues["t_pen"] := t_pen;
	fastenervalues["n_tip"] := n_tip;
	fastenervalues["n_head"] := n_head;

	WriteValueToComponent("t1", round(t["1"]), {"nocheck"});
	WriteValueToComponent("t2", round(t["2"]), {"nocheck"});
	WriteValueToComponent("t_eff1", round(t_eff["1"]), {"nocheck"});
	WriteValueToComponent("t_eff2", round(t_eff["2"]), {"nocheck"});
	WriteValueToComponent("t_pen", round(t_pen), {"nocheck"});
	WriteValueToComponent("shearplanes", fastenervalues["shearplanes"], {"nocheck"});

end proc:


# 8.3.2, 8.7.2

# Capacity of the washer (backlog #40): head pull-through of a washer made for the screw with the density
# factor k_rho, otherwise the contact area with 3 f_c,90,k of the timber, EN 1995-1-1, 8.5.2(2)
washerCapacity := proc(n_head, k_rho)
	description "Capacity of the washer in the actual timber";
	local fastener, fastenervalues, connection, materialdataAll, n, f, f_c90k;

	fastener := WhateverYouNeed["calculations"]["structure"]["fastener"];
	connection := WhateverYouNeed["calculations"]["structure"]["connection"];
	fastenervalues := WhateverYouNeed["calculatedvalues"]["fastenervalues"];
	materialdataAll := WhateverYouNeed["materialdataAll"];

	if fastenervalues["washer_rule"] = "head" then
		return fastenervalues["washer_N_axk"] * k_rho
	end if;

	# a bolt has washers on both sides: the weaker timber decides
	f_c90k := [];
	for n in `if`(fastener["chosenFastener"] = "Bolt", ["1", "2"], [n_head]) do
		if connection[cat("connection", n)] = "Timber" then
			f := materialdataAll[n]["f_c90k"];
			if type(f, 'with_unit') then
				f_c90k := [op(f_c90k), convert(convert(f, 'units', 'N'/'mm^2'), 'unit_free')]
			end if;
		end if;
	end do;
	if f_c90k = [] then
		return fastenervalues["washer_N_axk"]
	end if;
	return evalf(fastenervalues["washer_N_axk"] * min(op(f_c90k)) / 2.5)
end proc:


calculate_F_axR := proc()
	description "calculate F_axR for nails and screws";

	local calculatedFastener, chosenFastener, t, t_pen, n_tip, rho_k, connection, nailSurface, d, dh, f_axk, f_headk, f_tensk, screwWithWasher, alphaScrew, calculateAsNail;
	local F_axRk, F_axRd, F_axRd_fastener, k_rho, R_axk, R_headk, k_d, n_head, R_axk_n_head, gamma_M, k_mod, ls, t_pen_check, l_thread, k_rho_nail;
	local fastener, structure, materialdataAll, sectiondataAll, warnings, comments, fastenervalues, numberOfFasteners, k_ef;

	# define local variables
	gamma_M := NODETimberEN1995:-gamma_M("Connections", WhateverYouNeed); 		# NS-EN 1995, NA.2.4.1
	structure := WhateverYouNeed["calculations"]["structure"];
	materialdataAll := WhateverYouNeed["materialdataAll"];	
	sectiondataAll := WhateverYouNeed["sectiondataAll"];
	warnings := WhateverYouNeed["warnings"];
	comments := WhateverYouNeed["results"]["comments"];
	fastenervalues := WhateverYouNeed["calculatedvalues"]["fastenervalues"];	
	connection := structure["connection"];

	k_rho := table();		# correction for non default timber density
	R_axk := 0;
	R_axk_n_head := 0;
	R_headk := 0;

	# structure / fastener
	fastener := structure["fastener"];
	chosenFastener := fastener["chosenFastener"];
	calculatedFastener := fastenervalues["calculatedFastener"];
	calculateAsNail := fastener["calculateAsNail"];
	nailSurface := fastener["nailSurface"];
	d := fastener["fastener_d"];
	dh := fastener["fastener_dh"];
	screwWithWasher := fastener["screwWithWasher"];
	f_axk := fastenervalues["f_axk"];
	f_headk := fastenervalues["f_headk"];
	f_tensk := fastenervalues["f_tensk"];
	alphaScrew := fastener["alphaScrew"];
	ls := fastener["fastener_ls"];			# length of fastener

	rho_k := table();
	rho_k["1"] := materialdataAll["1"]["rho_k"];
	rho_k["2"] := materialdataAll["2"]["rho_k"];

	t := fastenervalues["t"];
	n_tip := fastenervalues["n_tip"];
	n_head := fastenervalues["n_head"];
	t_pen := fastenervalues["t_pen"];
	t_pen_check := t_pen;

	# nail with thread length in the database is a ring shank nail, independent of the chosen surface
	if chosenFastener = "Nail" and fastenervalues["l1"] > 0 then
		nailSurface := "non smooth";
		t_pen_check := fastenervalues["t_pen_total"]
	end if;
	
	# modification factor for f_axk, which is defined for timber with 350 kg/m3
	# for screws: (8.39) uses rho_k ^ 0.8, (8.40b) uses the same formula
	# for smooth nails: (8.25), (8.26) use rho_k ^ 2
	# for other nails:  0.8 for higher densities (e.g. ETA-22/0002), 2 for lower densities is on the safe side
	if chosenFastener = "Nail" then
		k_rho_nail := proc(n)
			local r;
			if n = 0 then		# no timber part, e.g. steel plate
				return 1
			end if;
			r := evalf(rho_k[n] / (350.0 * Unit(('kg')/'m'^3)));
			if nailSurface <> "smooth" and r > 1 then
				return r ^ 0.8
			else
				return r ^ 2
			end if
		end proc;
		k_rho[n_tip] := k_rho_nail(n_tip);
		k_rho[n_head] := k_rho_nail(n_head);
		
	elif chosenFastener = "Screw" then
		k_rho[n_tip] := evalf((rho_k[n_tip] / (350.0 * Unit(('kg')/'m'^3))) ^ 0.8); 	
		k_rho[n_head] := evalf((rho_k[n_head] / (350.0 * Unit(('kg')/'m'^3))) ^ 0.8); 
	else
		k_rho[n_tip] := 1;
		k_rho[n_head] := 1
	end if;
	
	if n_tip <> 0 then
		WriteValueToComponent(cat("k_rho", n_tip), round2(k_rho[n_tip], 2), {"nocheck"});
	else
		WriteValueToComponent("k_rho1", 1, {"nocheck"});
	end if;
	
	if n_head <> 0 then
		WriteValueToComponent(cat("k_rho", n_head), round2(k_rho[n_head], 2), {"nocheck"});
	else
		WriteValueToComponent("k_rho2", 1, {"nocheck"});
	end if;

	# checking agains calculated fastener, might be nail, bolt, dowel or screw
	# if calculatedFastener = "Nail" or (chosenFastener = "Screw" and calculateAsNail = "true") then
	if calculatedFastener = "Nail" then

		# capacity of tip
		# f_axk, R_axk
		if f_axk = 0 then
			calculate_f_axk();
			f_axk := fastenervalues["f_axk"]
		end if;

		R_axk := evalf(f_axk * d * t_pen * k_rho[n_tip]);		# (8.23), (8.24) part with the tip of the nail, same formula for all nails

		# check if penetration depth is sufficient
		# 8.3.2 (7)
		if calculatedFastener = "Nail" and nailSurface = "smooth" then
			if t_pen_check < 8 * d then
				R_axk := 0			
			elif t_pen_check < 12 * d then
				R_axk := R_axk * (t_pen_check / (4 * d) - 2)
			end if;
		else
			if t_pen_check < 6 * d then
				R_axk := 0
			elif t_pen_check < 8 * d then
				R_axk := R_axk * (t_pen_check / (2 * d) - 3)			
			end if;			
		end if;	

		# capacity of head
		# R_axk_n_head
		if connection[cat("connection", n_head)] = "Timber" then		
			if chosenFastener = "Nail" and nailSurface = "smooth" then		# smooth shank carries in complete thickness, 8.24
				l_thread := evalf(t[n_head] / sin(alphaScrew))
			elif fastenervalues["l2"] > 0 then		# screw with splitted thread
				l_thread := evalf(min(t[n_head] / sin(alphaScrew), fastenervalues["l2"]))
			elif fastenervalues["l1"] > 0 then		# only threaded part, 8.3.2(2)
				l_thread := evalf(t[n_head] / sin(alphaScrew) - ls + fastenervalues["l1"])
			else		# unknown thread length gives no contribution
				l_thread := 0
			end if;
			if l_thread > 0 then
				R_axk_n_head := evalf(f_axk * d * l_thread * k_rho[n_head])
			else
				R_axk_n_head := 0
			end if;
			# structure["calculatedvalues"]["R_axk_n_head"] := convert(R_axk_n_head, 'units', 'kN');
		else
			R_axk_n_head := 0
		end if;

		# f_headk, pull through capacity
		if f_headk = 0 then
			calculate_f_headk();
			f_headk := fastenervalues["f_headk"]
		end if;
		if connection[cat("connection", n_head)] = "Timber" then
			if screwWithWasher = "true" and assigned(fastenervalues["washer_N_axk"]) then		# for some 6mm screws there could be washer (just Rothoblaas HBS for the moment)
				R_headk := washerCapacity(n_head, k_rho[n_head]);
			else
				R_headk := f_headk * dh^2 * k_rho[n_head];
			end if;
		else
			R_headk := f_tensk
		end if;	
		
		# total capacity
		# F_axkRk
		if connection[cat("connection", n_head)] = "Timber" then
			if chosenFastener = "Nail" and nailSurface = "smooth" then
				F_axRk := evalf(min(R_axk, R_axk_n_head + R_headk));	# 8.24
				
			elif nailSurface = "non smooth" or chosenFastener = "Screw" then							
				F_axRk := evalf(min(R_axk, max(R_headk, R_axk_n_head)));	# 8.23 with modification for screws with thread in complete length
				# https://www.linkedin.com/posts/andreaszieritz_timberengineering-timberscrews-eurocode5-activity-7344732846957154304-_-QB
			else
				F_axRk := 0
				
			end if;
	
		else	# steel plate on outside
			F_axRk := R_axk			
			
		end if;			

		F_axRk := evalf(min(F_axRk, f_tensk));	# check for steel failure

		k_ef := 1;		# reduction factor for connection

	elif calculatedFastener = "Dowel" then
		F_axRk := 0;
		k_ef := 1;		# reduction factor for connection

		# screws >= 6mm and <= 12mm calculted acc. 8.7.2
		# chose to calculate screws >6mm acc. 8.7.2, though screws with d = 6mm should be calculated as nails (see 8.7.1(5))

	elif chosenFastener = "Screw" then

		k_d := min(d / ( 8 * Unit('mm')), 1);			# (8.40)
		
		# capacity of the tip
		# f_axk, R_axk
		if f_axk = 0 then
			calculate_f_axk();
			f_axk := fastenervalues["f_axk"]
		end if;

		R_axk := evalf(f_axk * d * t_pen * k_d / (1.2 * cos(alphaScrew)^2 + sin(alphaScrew)^2) * k_rho[n_tip]);	# (8.38)
		
		# capacity of the head
		# R_axk_n_head
		if connection[cat("connection", n_head)] = "Timber" then
			local lg;			# length of threaded part in part for head	

			if fastenervalues["l2"] > 0 then	# screw with splitted thread
				comments["doublethreaded"] := "double-threaded screw";
				lg := evalf(min(t[n_head] / sin(alphaScrew), fastenervalues["l2"]));
			else
				if assigned(comments["doublethreaded"]) then
					comments["doublethreaded"] := evaln(comments["doublethreaded"]);
				end if;
				lg := evalf(t[n_head] / sin(alphaScrew) - ls + fastenervalues["l1"]);
			end if;				

			if lg > 0 then		# shouldn't be necessary, but negative capacities don't look good in the sheet, so we set them to zero
				R_axk_n_head := evalf(f_axk * d * lg * k_d / (1.2 * cos(alphaScrew)^2 + sin(alphaScrew)^2) * k_rho[n_head]);	# (8.38)
			else
				R_axk_n_head := 0
			end if;
			
			if screwWithWasher = "true" and assigned(fastenervalues["washer_N_axk"]) then		# 6mm screws could be with washers (just Rothoblaas HBS for the moment)
				R_headk := washerCapacity(n_head, k_rho[n_head]);
			else
				R_headk := f_headk * dh^2 * k_rho[n_head];		# 8.40b
			end if;
			
		else # screw against steel
			R_headk := f_tensk;
			
		end if;

		# https://www.linkedin.com/posts/andreaszieritz_timberengineering-timberscrews-eurocode5-activity-7344732846957154304-_-QB
		# Head and thread capacity are not combined, so we take the larger of those
		F_axRk := evalf(min(R_axk, max(R_axk_n_head, R_headk), f_tensk));

		k_ef := 0.9;	# reduction factor for connection

	elif chosenFastener = "Bolt" then # with washer
		R_axk := 0;
		R_axk_n_head := 0;
		k_ef := 1;		# reduction factor for connection

		# the axial capacity of a bolt comes from its washer: without one
		# washer_N_axk is unassigned and the unit conversion below fails
		if not assigned(fastenervalues["washer_N_axk"]) then
			error "a bolt needs a washer (washerProducer / washerProduct): its axial capacity comes from the washer";
		end if;
		R_headk := washerCapacity(n_head, k_rho[n_head]);
		F_axRk := evalf(min(f_tensk, R_headk))
		
	end if;
	
	R_headk := convert(R_headk, 'units', 'kN');
	R_axk := convert(R_axk, 'units', 'kN');
	R_axk_n_head := convert(R_axk_n_head, 'units', 'kN');
	F_axRk := convert(F_axRk, 'units', 'kN');

	# calculate F_axRd	
	k_mod := 0;

	if connection["connection1"] = "Timber" then		
		k_mod := materialdataAll["1"]["k_mod"]
	end if;

	if connection["connection2"] = "Timber" then
		if k_mod = 0 or k_mod > materialdataAll["2"]["k_mod"] then			
			k_mod := materialdataAll["2"]["k_mod"]		
		end if;
	end if;
	
	# F_axRd is for single shearplane, one fastener
	F_axRd := evalf(F_axRk * k_mod / gamma_M);

	if WhateverYouNeed["calculations"]["calculationtype"] = "Timber beam with opening" then
		numberOfFasteners := fastener["numberOfFasteners"]		# defined by user
	else
		numberOfFasteners := numelems(WhateverYouNeed["results"]["FastenerGroup"]["Fasteners"]);
	end if;

	F_axRd_fastener := F_axRd * (numberOfFasteners ^ k_ef / numberOfFasteners);

	# store results BEFORE writing to the GUI (Architecture Contract section 2.3, backlog #3)
	fastenervalues["R_headk"] := R_headk;
	fastenervalues["R_axk"] := R_axk;
	fastenervalues["R_axk_n_head"] := R_axk_n_head;
	fastenervalues["F_axRk"] := F_axRk;
	fastenervalues["F_axRd"] := F_axRd;
	fastenervalues["F_axRd_fastener"] := F_axRd_fastener;

	# write to GUI (no-op headless, see NODEPresentation:-WriteValueToComponent)
	WriteValueToComponent("R_axk1", 0, {"nocheck"});
	WriteValueToComponent("R_axk2", 0, {"nocheck"});
	WriteValueToComponent("R_headk1", 0, {"nocheck"});
	WriteValueToComponent("R_headk2", 0, {"nocheck"});

	if n_tip = "1" or n_tip = "2" then
		WriteValueToComponent(cat("R_axk", n_tip), round2(R_axk, 1), {"nocheck"});
	end if;
	
	if n_head = "1" or n_head = "2" then
		WriteValueToComponent(cat("R_axk", n_head), round2(R_axk_n_head, 1), {"nocheck"});
	end if;
	
	if n_head = "1" or n_head = "2" then
		WriteValueToComponent(cat("R_headk", n_head), round2(R_headk, 1), {"nocheck"});
	end if;
	
	WriteValueToComponent("F_axRk", round2(F_axRk, 1), {"nocheck"});

	WriteValueToComponent("F_axRd", round2(F_axRd, 1), {"nocheck"});
	WriteValueToComponent("F_axRd_fastener", round2(F_axRd_fastener, 1), {"nocheck"});
	WriteValueToComponent("gamma_M", round2(gamma_M, 2), {"nocheck"});

end proc:


# 8.3.1.1(2)
checkPredrilled := proc()
	description "Check if predrilled is required";
	local rho_k, d, predrilled, check_predrilled, chosenFastener, t, connection, ignoreReqPredrilled;
	local structure, materialdataAll, sectiondataAll, warnings, comments;

	# define local variables
	structure := WhateverYouNeed["calculations"]["structure"];
	materialdataAll := WhateverYouNeed["materialdataAll"];	
	sectiondataAll := WhateverYouNeed["sectiondataAll"];
	warnings := WhateverYouNeed["warnings"];
	comments := WhateverYouNeed["results"]["comments"];

	check_predrilled := false;
	
	chosenFastener := structure["fastener"]["chosenFastener"];
	connection := structure["connection"];
	d := structure["fastener"]["fastener_d"];
	predrilled := structure["fastener"]["predrilled"];
	ignoreReqPredrilled := structure["fastener"]["ignoreReqPredrilled"];
	
	t := table();
	t["1"] := sectiondataAll["1"]["b"];
	t["2"] := sectiondataAll["2"]["b"];

	rho_k := table();
	rho_k["1"] := materialdataAll["1"]["rho_k"];
	rho_k["2"] := materialdataAll["2"]["rho_k"];

	if chosenFastener = "Nail" then		# (8.18)
		if connection["connection1"] = "Timber" and connection["connection2"] = "Timber" then
			if evalb(min(t["1"], t["2"]) < max(7 * d, (13 * d - 30 * Unit('mm')) * rho_k["1"] / (400 * Unit('kg/m^3')))) then
				check_predrilled := true
			end if;
		elif connection["connection1"] = "Timber" and connection["connection2"] = "Steel" then
			if evalb(t["1"] < max(7 * d, (13 * d - 30 * Unit('mm')) * rho_k["1"] / (400 * Unit('kg/m^3')))) then
				check_predrilled := true
			end if;
		elif connection["connection1"] = "Steel" and connection["connection2"] = "Timber" then
			if evalb(t["2"] < max(7 * d, (13 * d - 30 * Unit('mm')) * rho_k["2"] / (400 * Unit('kg/m^3')))) then
				check_predrilled := true
			end if;
		end if;
	elif chosenFastener = "Screw" then		# (10.4.5)
		if d > 6 * Unit('mm') then
			check_predrilled := true
		end if;
	else
		check_predrilled := true		# dowels and bolts need to be predrilled anyway
	end if;

	if predrilled = "true" then
		comments["predrilled"] := "predrilled";
	elif assigned(comments["predrilled"]) then
		comments["predrilled"] := evaln(comments["predrilled"])		# remove entry
	end if;

	if ignoreReqPredrilled = "true" then
		comments["ignoreReqPredrilled"] := "required predrill ignored"
	elif assigned(comments["ignoreReqPredrilled"]) then
		comments["ignoreReqPredrilled"] := evaln(comments["ignoreReqPredrilled"])
	end if;

	if check_predrilled = true and predrilled = "false" and ignoreReqPredrilled = "false" then
		Alert("predrill required", warnings, 3)
	end if;	
	
end proc:


GetFastenervalues := proc()
	description "check if fastenervalues are predefined or need to be calculated";
	local comments, structure, fastener, fastenervalues, calculatedFastener, nailSurface, nailForm, f_uk, d, d_, M_yRk, boltgrade, f_tensk, warnings;

	comments := WhateverYouNeed["results"]["comments"];
	structure := WhateverYouNeed["calculations"]["structure"];
	fastener := structure["fastener"];
	fastenervalues := WhateverYouNeed["calculatedvalues"]["fastenervalues"];
	warnings := WhateverYouNeed["warnings"];
	d := structure["fastener"]["fastener_d"];
	d_ := ConvertUnitfree("fastener_d", d, WhateverYouNeed);
	
	# M_yRk					
	if fastenervalues["M_yRk"] = 0 then
		# 8.3.1.1(4)
		# Case - 00078221 | Re: Error, (in Units:-getUnitStruct) invalid subscript selector
		# If you assign the unit function call to a global variable and then examine its attributes, it works as expected. 
		# However, if you use a local variable in a procedure, or access the attributes before assigning to a variable as in the command above, it returns NULL. 
	
		# Men jeg fant ut at problemet forsvinner, hvis en legger en extra eval( ) rundt funksjonen, f�r en lagrer det til en lokal variabel

		calculatedFastener := WhateverYouNeed["calculatedvalues"]["fastenervalues"]["calculatedFastener"];
		nailSurface := structure["fastener"]["nailSurface"];
		nailForm := structure["fastener"]["nailForm"];		
		

		if assigned(fastener["boltgrade"]) then			# boltgrade is just assigned if chosen bolttype opens up for this, otherwise undefined
			boltgrade := fastener["boltgrade"];		# "4.6", "8.8"
			f_uk := NODESteelbolts:-f_ub[boltgrade];
			fastenervalues["f_uk"] := f_uk			# [N/mm^2]
		else
			f_uk := fastenervalues["f_uk"];			# [N/mm^2]
			# ISO 4014 bolts have no strength in the fastener database: it comes from the bolt grade
			if fastener["chosenFastener"] = "Bolt" and evalb(convert(f_uk, 'unit_free') = 0) then
				error "the %1 bolt needs a bolt grade (boltgrade, e.g. \"8.8\"): the fastener database holds no strength for it", fastener["fastenerProducer"];
			end if;
#		else
#			f_uk := 0;
#			Alert("GetFastenervalues: fastener f_uk not defined", warnings, 3)
		end if;
	
		if calculatedFastener = "Nail" and nailSurface = "smooth" and evalb(f_uk > 600 * Unit('N'/'mm^2')) then
		
			if nailForm = "round" then
				M_yRk := (0.3 * convert(f_uk, 'unit_free') * d_^2.6)/1000 * Unit('N'*'m')		# 8.14
			else
				M_yRk := (0.45 * convert(f_uk, 'unit_free') * d_^2.6)/1000 * Unit('N'*'m')		# 8.14
			end if;
		
		elif calculatedFastener = "Bolt" or calculatedFastener = "Dowel" then
		
			M_yRk := (0.3 * convert(f_uk, 'unit_free') * d_^2.6)/1000 * Unit('N'*'m')			# 8.30
		
		end if;

		fastenervalues["M_yRk"] := M_yRk;
		comments["M_yRk"] := "M_yRk calculated";
		WriteValueToComponent("M_yRk", round2(fastenervalues["M_yRk"], 2), {"nocheck"});
			
	elif assigned(comments["M_yRk"]) then
			
		comments["M_yRk"] := evaln(comments["M_yRk"])
			
	end if;
		
	# f_tensk	
	if fastenervalues["f_tensk"] = 0 then

		if assigned(fastener["boltgrade"]) then			# boltgrade is just assigned if chosen bolttype opens up for this, otherwise undefined
			f_tensk := NODESteelbolts:-F_tRk(cat("M", round(d_)), fastener["boltgrade"]);		# "M12", "5.6"
		else			
			f_tensk := 0;			
		end if;

		fastenervalues["f_tensk"] := f_tensk;
		comments["f_tensk"] := "f_tensk calculated";
		WriteValueToComponent("f_tensk", round2(fastenervalues["f_tensk"], 2), {"nocheck"});

	elif assigned(comments["f_tensk"]) then

		comments["f_tensk"] := evaln(comments["f_tensk"])
		
	end if;	

end proc:


# 8.3.1.1(5)
calculate_f_h0k := proc()
	description "precalculate f_h0k for each beam, called by Main";
	local calculatedvalues, calculatedFastener, d, d_, predrilled, chosenFastener, calculateAsNail, structure, rho_k, rho_k_, material, f_h0k, part;

	structure := WhateverYouNeed["calculations"]["structure"];
	calculatedvalues := WhateverYouNeed["calculatedvalues"];
	calculatedFastener := WhateverYouNeed["calculatedvalues"]["fastenervalues"]["calculatedFastener"];
	chosenFastener := structure["fastener"]["chosenFastener"];
	calculateAsNail := structure["fastener"]["calculateAsNail"];
	predrilled := structure["fastener"]["predrilled"];
	d := structure["fastener"]["fastener_d"];
	d_ := ConvertUnitfree("fastener_d", d, WhateverYouNeed);

	f_h0k := table();

	for part in {"1", "2"} do

		material := WhateverYouNeed["materialdataAll"][part]["material"];
		rho_k := WhateverYouNeed["materialdataAll"][part]["rho_k"];
		rho_k_ := convert(rho_k, 'unit_free'); # [kg/m3]
	
		if material = "timber" then

			if calculatedFastener = "Nail" or (chosenFastener = "Screw" and calculateAsNail = "true") then

				if predrilled = "true" then
					f_h0k[part] := (0.082 * (1 - 0.01 * d_) * rho_k_) * Unit('N'/'mm^2');
				else
					f_h0k[part] := (0.082 * rho_k_ * d_^(-0.3)) * Unit('N'/'mm^2')
				end if;
				
			elif calculatedFastener = "Bolt" or calculatedFastener = "Dowel" then
				
				f_h0k[part] := (0.082 * (1 - 0.01 * d_) * rho_k_) * Unit('N'/'mm^2');
				
			end if;

		else

			f_h0k[part] := 0

		end if;
		
	end do;
	
	WhateverYouNeed["calculatedvalues"]["f_h0k"] := f_h0k;

end proc:


# 8.3.1.1(8)
# calculating k_n_ef as a reduction factor for capacity due to number of fasteners in a row
calculate_n_ef := proc()
	description "calculate reduction factor of capacity of one single fastener";
	local staggered, calculatedFastener, a1, d, chosenFastener, calculateAsNail, part, structure, distance, k_ef, n_ef0, n1, k_n_ef0, comments, ShearConnector;

	structure := WhateverYouNeed["calculations"]["structure"];	
	chosenFastener := structure["fastener"]["chosenFastener"];	
	calculateAsNail := structure["fastener"]["calculateAsNail"];
	calculatedFastener := WhateverYouNeed["calculatedvalues"]["fastenervalues"]["calculatedFastener"];
	distance := WhateverYouNeed["calculatedvalues"]["distance"];
	d := structure["fastener"]["fastener_d"];
	comments := WhateverYouNeed["results"]["comments"];
	ShearConnector := WhateverYouNeed["calculations"]["structure"]["fastener"]["ShearConnector"];

	for part in {"1", "2"} do

		staggered := structure["fastener"][cat("staggered", part)];
		if staggered = "false" then		# staggered parallel to grain direction with distance d
			comments[cat("staggered", part)] := evaln(comments[cat("staggered", part)]);
		end if;

		if structure["connection"][cat("connection", part)] = "Timber" then

			if assigned(WhateverYouNeed["calculatedvalues"]["distance"]["a1_nFastenersInRow"][part]) then
				n1 := WhateverYouNeed["calculatedvalues"]["distance"]["a1_nFastenersInRow"][part]
			else
				n1 := 1
			end if;
			
			if ShearConnector = "Split ring" then
				n_ef0 := evalf(2 + (1 - n1/20) * (n1 - 2));		# (8.71)

			elif calculatedFastener = "Nail" or (chosenFastener = "Screw" and calculateAsNail = "true") then
				if staggered = "false" then		# staggered parallel to grain direction with distance d
					k_ef := calculate_k_ef(part);
					n_ef0 := n1^k_ef;			# (8.17)
				else
					comments[cat("staggered", part)] := cat("row parallel to grain ", part, " staggered");
					k_ef := 1;
					n_ef0 := n1
				end if;
	
			elif calculatedFastener = "Bolt" or calculatedFastener = "Dowel" then
				if assigned(distance[cat("a1", part)]) then
					a1 := eval(distance[cat("a1", part)]);
					k_ef := 1;
					n_ef0 := min(n1, n1^0.9 * root((a1 / (13 * d)), 4) );		# (8.34), capacity in grain direction
				else
					k_ef := 0;
					n_ef0 := 1
				end if;
	
			end if;

			k_n_ef0 := n_ef0 / n1;

			WhateverYouNeed["calculatedvalues"][cat("k_ef", part)] := k_ef;
			WhateverYouNeed["calculatedvalues"][cat("n_ef0", part)] := n_ef0;
			WhateverYouNeed["calculatedvalues"][cat("k_n_ef0", part)] := k_n_ef0;	# reduction factor for n_ef

			if ComponentExists(cat("TextArea_k_ef", part)) then
				WriteValueToComponent("k_ef", round2(k_ef, 2), {"nocheck"});
			end if;
			if ComponentExists(cat("TextArea_n_ef0", part)) then
				WriteValueToComponent("n_ef0", round2(n_ef0, 2), {"nocheck"});
			end if;
			if ComponentExists(cat("TextArea_k_n_ef0", part)) then
				WriteValueToComponent("k_n_ef0", round2(k_n_ef0, 2), {"nocheck"});
			end if;

#			if part = 1 or assigned(WhateverYouNeed["calculatedvalues"]["k_n_ef"]) = false then
#				WhateverYouNeed["calculatedvalues"]["k_n_ef0"] := k_n_ef0
				
#			elif k_n_ef0 < WhateverYouNeed["calculatedvalues"]["k_n_ef0"] then
#				WhateverYouNeed["calculatedvalues"]["k_n_ef0"] := k_n_ef0
			
#			end if;
			
		end if;
	end do;
	
end proc:


# 8.3.1.1(8)
calculate_k_ef := proc(part::string)
	description "calculate reduction factor k_ef for nails";
	local k_ef, d, predrilled, distance, a1, structure;

	structure := WhateverYouNeed["calculations"]["structure"];
	d := structure["fastener"]["fastener_d"];
	predrilled := structure["fastener"]["predrilled"];
	distance := WhateverYouNeed["calculatedvalues"]["distance"];

	if assigned(distance[cat("a1", part)]) then
		a1 := eval(distance[cat("a1", part)]);
	
		if a1 >= 14*d then
			k_ef := 1
		elif a1 >= 10*d then
			k_ef := 0.85 + (a1 - 10*d) * (1 - 0.85) / (4 * d)
		elif a1 >= 7*d then
			k_ef := 0.7 + (a1 - 7*d) * (0.85 - 0.7) / (3 * d)
		elif a1 >= 4*d and predrilled = "true" then
			k_ef := 0.5 + (a1 - 4*d) * (0.7 - 0.5) / (3 * d)
		else
			k_ef := 0
		end if;
		
	else
		k_ef := 0
	end if;
	
	return k_ef
end proc:


calculate_f_axk := proc()
	description "calculate f_axk according to formula in EC 5";
	local f_axk, chosenFastener, d, d_, t_pen, nailSurface, calculatedvalue, structure, fastenervalues;

	# local variables
	structure := WhateverYouNeed["calculations"]["structure"];
	fastenervalues := WhateverYouNeed["calculatedvalues"]["fastenervalues"];
	calculatedvalue := false;
	# comments := table(comments);
	chosenFastener := structure["fastener"]["chosenFastener"];
	nailSurface := structure["fastener"]["nailSurface"];
	d := structure["fastener"]["fastener_d"];
	d_ := ConvertUnitfree("fastener_d", d, WhateverYouNeed);
	t_pen := fastenervalues["t_pen"];		# penetration depth, limited by thread length when using screws [mm]
	# f_axk := WhateverYouNeed["calculatedvalues"]["fastenervalues"]["f_axk"];

	if chosenFastener = "Nail" and nailSurface = "smooth" and evalb(t_pen > 12 * d) then
		f_axk := 20*10^(-6) * 350 ^ 2 * Unit('N/mm^2');															# (8.25)
		calculatedvalue := true
	elif chosenFastener = "Screw" then
		f_axk := 0.52 * d_ ^ (-0.5) * convert(t_pen, 'unit_free') ^ (-0.1) * 350 ^ 0.8 * Unit('N/mm^2');		# (8.39)
		calculatedvalue := true
	end if;

	if calculatedvalue then
		WhateverYouNeed["calculatedvalues"]["fastenervalues"]["f_axk"] := eval(f_axk);
		if ComponentExists("MathContainer_f_axk") then
			SetProperty("MathContainer_f_axk", 'fillcolor', "coral");		
			WriteValueToComponent("f_axk", round2(f_axk, 2), {"nocheck"});
		end if
	else
		if ComponentExists("MathContainer_f_axk") then
			SetProperty("MathContainer_f_axk", 'fillcolor', "white")
		end if;
	end if;
	
end proc:


calculate_f_headk := proc()
	description "Calculate f_head,k according to EC5";
	local f_headk, chosenFastener, d, t_pen, nailSurface, calculatedvalue, structure, fastenervalues;

	structure := WhateverYouNeed["calculations"]["structure"];
	fastenervalues := WhateverYouNeed["calculatedvalues"]["fastenervalues"];
	calculatedvalue := false;
	chosenFastener := structure["fastener"]["chosenFastener"];
	nailSurface := structure["fastener"]["nailSurface"];
	d := structure["fastener"]["fastener_d"];
	t_pen := fastenervalues["t_pen"];
	
	if chosenFastener = "Nail" and nailSurface = "smooth" and evalb(t_pen > 12 * d) then
		f_headk := 70*10^(-6) * 350 ^ 2 * Unit('N/mm^2');															# (8.26)
		calculatedvalue := true;
	end if;

	if calculatedvalue then
		fastenervalues["f_headk"] := eval(f_headk);
		if ComponentExists("MathContainer_f_headk") then
			SetProperty("MathContainer_f_headk", 'fillcolor', "orange");
			WriteValueToComponent("f_headk", round2(f_headk, 2), {"nocheck"});		
		end if;
	else
		if ComponentExists("MathContainer_f_headk") then
			SetProperty("MathContainer_f_headk", 'fillcolor', "white");
		end if;
	end if;
	
end proc:


EC5_832 := proc()
	description "8.3.2/8.7.2 Axially loaded nails/screw";
	local eta_active, usedcode, comments, F_axd, activeloadcase, F_axRd_fastener, numberOfFasteners;

	activeloadcase := WhateverYouNeed["calculations"]["activesettings"]["activeloadcase"];
	F_axd := WhateverYouNeed["calculations"]["loadcases"][activeloadcase]["F_axd"];

	F_axRd_fastener :=  WhateverYouNeed["calculatedvalues"]["fastenervalues"]["F_axRd_fastener"];	# capacity for one screw
	numberOfFasteners := numelems(WhateverYouNeed["results"]["FastenerGroup"]["Fasteners"]);

	if WhateverYouNeed["calculatedvalues"]["axiallyLoaded"] = true then
		if numberOfFasteners * F_axRd_fastener <> 0 then
			eta_active := F_axd / (numberOfFasteners * F_axRd_fastener);
		else
			eta_active := 99
		end if
	else
		eta_active := 0
	end if;

	# need to check maximum of loadcases as well sometime
	
	usedcode := "8.3.2 / 8.7.2";
	comments := "Axially loaded nails/screw";
	return eta_active, usedcode, comments;

end proc:


EC5_833 := proc()
	description "8.3.3 Combined laterally and axially loaded nails";
	local chosenFastener, nailSurface, structure, eta, usedcode, warnings, comments, eta_active;

	structure := WhateverYouNeed["calculations"]["structure"];
	chosenFastener := structure["fastener"]["chosenFastener"];
	nailSurface := structure["fastener"]["nailSurface"];
	
	eta := WhateverYouNeed["results"]["eta"];	
	warnings := WhateverYouNeed["warnings"];

	if chosenFastener = "Nail" and nailSurface = "smooth" then
		eta_active := eta["832"] + eta["812"];		# (8.27)
		usedcode := "8.3.3";
		comments := "Combined laterally and axially loaded nails"

	elif chosenFastener = "Nail" or chosenFastener = "Screw" then		# non smooth surface, screws 8.7.3
		if eta["832"] > 0 and eta["812"] > 0 then					# we don't square utilization if it is not a combined load situation
			eta_active := eta["832"]^2 + eta["812"]^2;		# (8.28)
			usedcode := "8.3.3";
			comments := "Combined laterally and axially loaded nails"
		else
			eta_active := 0;		# (8.27)
		end if;

	
	elif WhateverYouNeed["results"]["832"] = 0 then
		# bolts or dowels with no axial load
		eta_active := 0

	elif chosenFastener = "Bolt" then		# 8.5 does not give any clue about how to combine shear and tension in bolts, therefore no combination necessary is assumed
		eta_active := 0		
		
	else
		Alert("8.3.3 No valid fastener for combined laterally and axially loads", warnings, 5);
		
	end if;	

	return eta_active, usedcode, comments;
end proc: