# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# NationalAnnexValue.mm : lookup of a national annex value
#
# Shared by the annex modules of the libraries (NODELoadsAnnex, NODETimberAnnex,
# NODESteelAnnex, NODEConcreteAnnex); each module has its own dataTable.
# Example: NODETimberAnnex:-Value("EN 1995-1-1", "gamma_M", "Connections")

	Value := proc(eurocode::string, parameter::string, appliesTo::string, annex::string := "NO", generation::posint := 1)
		description "Nationally determined value from the sheet national annex in Materialdata.xlsx";
		if assigned(dataTable[eurocode, generation, annex, parameter, appliesTo]) then
			return dataTable[eurocode, generation, annex, parameter, appliesTo]
		else
			error("National annex %1, %2, generation %3: %4 (%5) is not defined", annex, eurocode, generation, parameter, appliesTo)
		end if;
	end proc:
