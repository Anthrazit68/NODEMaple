# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# NationalAnnexValue.mm : lookup of a national annex value
#
# Shared by the annex modules of the libraries (NODELoadsAnnex, NODETimberAnnex,
# NODESteelAnnex, NODEConcreteAnnex); each module has its own dataTable.
# Example: NODETimberAnnex:-Value("EN 1995-1-1", "gamma_M", "Connections", WhateverYouNeed)
# Annex and generation are the settings national_annex and generation of the
# calculation; without them the Norwegian annex and the 1st generation are used.

	Value := proc(eurocode::string, parameter::string, appliesTo::string, WhateverYouNeed::table := table())
		description "Nationally determined value from the sheet national annex in Materialdata.xlsx";
		local annex, generation;

		annex := WhateverYouNeed["calculations"]["activesettings"]["national_annex"];
		if not type(annex, 'string') then annex := "NO" end if;
		generation := WhateverYouNeed["calculations"]["activesettings"]["generation"];
		if type(generation, 'string') then generation := parse(generation) else generation := 1 end if;

		if assigned(dataTable[eurocode, generation, annex, parameter, appliesTo]) then
			return dataTable[eurocode, generation, annex, parameter, appliesTo]
		else
			error("National annex %1, %2, generation %3: %4 (%5) is not defined", annex, eurocode, generation, parameter, appliesTo)
		end if;
	end proc:
