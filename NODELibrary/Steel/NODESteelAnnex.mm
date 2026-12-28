# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# NODESteelAnnex.mm : national annex values of EN 1993-1-1, EN 1993-1-8
# Source: Data/Materialdata.xlsx, sheet "national annex" (read when the library is built)

NODESteelAnnex := module()
	description "National annex values of EN 1993-1-1, EN 1993-1-8";
	option package;
	export Value;
	local dataTable;

$include "Steel/Data_NODESteelAnnex.mm"
$include "Tools/NationalAnnexValue.mm"

end module:
