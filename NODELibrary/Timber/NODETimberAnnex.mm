# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# NODETimberAnnex.mm : national annex values of EN 1995-1-1
# Source: Data/Materialdata.xlsx, sheet "national annex" (read when the library is built)

NODETimberAnnex := module()
	description "National annex values of EN 1995-1-1";
	option package;
	export Value;
	local dataTable;

$include "Timber/Data_NODETimberAnnex.mm"
$include "Tools/NationalAnnexValue.mm"

end module:
