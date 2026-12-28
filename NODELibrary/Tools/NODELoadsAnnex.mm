# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# NODELoadsAnnex.mm : national annex values of EN 1990
# Source: Data/Materialdata.xlsx, sheet "national annex" (read when the library is built)

NODELoadsAnnex := module()
	description "National annex values of EN 1990";
	option package;
	export Value;
	local dataTable;

$include "Tools/Data_NODELoadsAnnex.mm"
$include "Tools/NationalAnnexValue.mm"

end module:
