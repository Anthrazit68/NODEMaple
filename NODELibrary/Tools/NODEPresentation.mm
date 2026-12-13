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

# NODEPresentation.mm : PRESENTATION layer (Architecture Contract section 2).
#
# The single owner of writing to GUI components. Calculation code (CORE) may
# call these procedures freely: every procedure here returns at once when no
# GUI is active, so the same calculation runs in the Maple window, in cmaple
# and from Grasshopper.
#
# Built into NODELibrary.Utils.maple after NODEFunctions (build/Utils.mpl).
# Migration status: backlog #2 WriteValueToComponent moved here; NODEFunctions
# keeps a forwarder with the same name so existing callers are unchanged.

NODEPresentation := module()
	description "Presentation layer: all writing to GUI components";
	option package;
	# NODEFunctions is NOT in "uses": it exports a forwarder named WriteValueToComponent,
	# which would clash with ours. Its helpers are called fully qualified instead.
	uses DocumentTools, Units[Simple];

	export GuiActive, WriteValueToComponent, RenderAlert, RenderWarnings;


	GuiActive := proc()::boolean;
		description "true when a GUI document is available and GUI updates are not suppressed";
		# IsWorksheetInterface(): false in cmaple (no document, DocumentTools unsupported)
		# IsHeadless(): suppress_gui flag set by the caller (bridge, scripts, statics)
		return IsWorksheetInterface() and not NODEFunctions:-IsHeadless()
	end proc:

	WriteValueToComponent := proc(compvariable::string, b, check_calculations::set)
		description "Write a value to its GUI component, if any (PRESENTATION)";
		uses ListTools;
		global WhateverYouNeed;
		local foundvalue, upd_check_calculations, componentvalue, checkvar;

		# Single environment guard (Architecture Contract section 2.2): no GUI
		# (cmaple / Grasshopper bridge) or suppress_gui -> nothing to write.
		# Returning check_calculations unchanged keeps the old suppress_gui behaviour.
		if not GuiActive() then
			return check_calculations
		end if;

		if member("nocheck", check_calculations) then
			checkvar := false
		else
			checkvar := true
		end if;

		if checkvar and evalb(compvariable in check_calculations) = false then		# variable is not in list of predefined, needed variables for calculation, etc.
			return check_calculations
		end if;

		upd_check_calculations := check_calculations;

		componentvalue := b;		# need to copy that to a local variable, as we need to strip value of units

		# 2025-09-21, add MathContainer check before rest
		if NODEFunctions:-ComponentExists(cat("MathContainer_", compvariable)) then

			SetProperty(cat("MathContainer_", compvariable), 'value', componentvalue);

		else

			if type(componentvalue, 'with_unit') then
				componentvalue := NODEFunctions:-ConvertUnitfree(compvariable, componentvalue, WhateverYouNeed)
			end if;
		
			if NODEFunctions:-ComponentExists(cat("TextArea_", compvariable)) then
				if componentvalue = "false" or componentvalue = false then
					SetProperty(cat("TextArea_", compvariable), 'enabled', "false");
				else
					SetProperty(cat("TextArea_", compvariable), 'value', componentvalue);
					NODEFunctions:-SyncSliderWithTextArea(compvariable)		# there could be a slider to be adjusted as well
				end if;
				if checkvar then
					upd_check_calculations := upd_check_calculations minus {compvariable};
				end if;

			# ComboBox with predefined values
			elif NODEFunctions:-ComponentExists(cat("ComboBox_", compvariable)) then
				foundvalue := ListTools:-Search(convert(componentvalue, string), DocumentTools:-GetProperty(cat("ComboBox_", compvariable), 'itemList'));		# need to convert to string
				if foundvalue > 0 then
					SetProperty(cat("ComboBox_", compvariable), 'enabled', "true");
					SetProperty(cat("ComboBox_", compvariable), 'selectedindex', foundvalue - 1);
					if checkvar then
						upd_check_calculations := upd_check_calculations minus {compvariable};
					end if;
				else
					if componentvalue = "false" or componentvalue = false then
						SetProperty(cat("ComboBox_", compvariable), 'enabled', "false");
						if checkvar then
							upd_check_calculations := upd_check_calculations minus {compvariable};
						end if;
					elif checkvar then
						NODEFunctions:-Alert(cat("ComboBox_", compvariable, ": no value found ", componentvalue), table(), 1)
					end if;
				end if;

			elif NODEFunctions:-ComponentExists(cat("CheckBox_", compvariable)) then
				SetProperty(cat("CheckBox_", compvariable), 'value', componentvalue);
				if checkvar then
					upd_check_calculations := upd_check_calculations minus {compvariable};
				end if;

			# contrary to other fields, slider values must be numeric, not string!
			elif NODEFunctions:-ComponentExists(cat("Slider_", compvariable)) then
				if type(componentvalue, string) and NODEFunctions:-isNumericValue(componentvalue) then
					SetProperty(cat("Slider_", compvariable), 'value', parse(componentvalue))
				elif type(componentvalue, numeric) then
					SetProperty(cat("Slider_", compvariable), 'value', componentvalue)
				elif type(componentvalue, 'with_unit') then
					SetProperty(cat("Slider_", compvariable), 'value', NODEFunctions:-ConvertUnitfree(compvariable, componentvalue, WhateverYouNeed))
				else
					NODEFunctions:-Alert("Can't set value to slider component", table(), 1)
				end if;
				if checkvar then
					upd_check_calculations := upd_check_calculations minus {compvariable};
				end if;

			elif NODEFunctions:-ComponentExists(compvariable) then			# some variables are defined with componentsettings
				if searchtext("ComboBox", compvariable) = 1 then
					foundvalue := ListTools:-Search(componentvalue, DocumentTools:-GetProperty(compvariable, 'itemList'));
					if foundvalue > 0 then
						SetProperty(compvariable, 'enabled', "true");
						SetProperty(compvariable, 'selectedindex', foundvalue - 1);
						if checkvar then
							upd_check_calculations := upd_check_calculations minus {compvariable};
						end if;
					else
						if componentvalue = "false" or componentvalue = false then
							DocumentTools:-SetProperty(compvariable, 'enabled', "false");
							if checkvar then
								upd_check_calculations := upd_check_calculations minus {compvariable};
							end if;
						elif checkvar then
							NODEFunctions:-Alert(cat(compvariable, ": value not found ", componentvalue), table(), 1)
						end if;
					end if;
				elif searchtext("CheckBox", compvariable) = 1 then
					DocumentTools:-SetProperty(compvariable, 'value', componentvalue);
					if checkvar then
						upd_check_calculations := upd_check_calculations minus {compvariable};
					end if;
				elif checkvar then
					NODEFunctions:-Alert(cat("No component found for ", compvariable), table(), 1)
				end if
			
			else
				if componentvalue <> "" and checkvar then
					NODEFunctions:-Alert(cat("No component found for ", compvariable), table(), 1)
				end if;
			end if;
		end if;

		return upd_check_calculations
	end proc:


	RenderAlert := proc(msg::string, opts::string, level::integer, isnew::boolean, warnings::table)
		description "Display an alert recorded by NODEFunctions:-Alert: popup and warnings TextArea (backlog #8)";
		# Popups only with an active GUI: Maplets dialogs DO render from cmaple
		# (A_622 incident, 2026-11-25), a hang risk for pipe-connected runs.
		if level > 0 and isnew and GuiActive() then
			try
				Maplets[Examples]:-Alert(msg, 'title' = opts);
			catch:
				NULL;
			end try;
		end if;
		if level <> 1 then
			RenderWarnings(warnings)
		end if;
		return NULL
	end proc:


	RenderWarnings := proc(warnings::table)
		description "Write the warnings table to TextArea_warnings, coloured by the most severe entry";
		local dummy, j;
		if not IsWorksheetInterface() or not NODEFunctions:-ComponentExists("TextArea_warnings") then
			return NULL
		end if;
		dummy := "";
		for j in sort([indices(warnings, 'nolist')]) do		# in the order recorded
			if dummy = "" then
				dummy := warnings[j]
			else
				dummy := cat(dummy, ", ", warnings[j])
			end if;
		end do;

		if SearchText("CRITICAL ERROR", dummy) > 0 then
			SetProperty("TextArea_warnings", 'fontcolor', "Red");
		elif SearchText("ERROR", dummy) > 0 then
			SetProperty("TextArea_warnings", 'fontcolor', "OrangeRed");
		elif SearchText("WARNING", dummy) > 0 then
			SetProperty("TextArea_warnings", 'fontcolor', "Purple");
		elif SearchText("Warning", dummy) > 0 then
			SetProperty("TextArea_warnings", 'fontcolor', "Violet");
		else
			SetProperty("TextArea_warnings", 'fontcolor', "Black");
		end if;

		SetProperty("TextArea_warnings", 'value', dummy);
		return NULL
	end proc:

end module:
