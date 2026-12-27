# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# NODEConcreteAnnex.mm : national annex values of EN 1992-1-1
# Source: Data/Materialdata.xlsx, sheet "national annex" (read when the library is built)

NODEConcreteAnnex := module()
	description "National annex values of EN 1992-1-1";
	option package;
	export Value;
	local dataTable;

$include "Concrete/Data_NODEConcreteAnnex.mm"
$include "Tools/NationalAnnexValue.mm"

end module:
