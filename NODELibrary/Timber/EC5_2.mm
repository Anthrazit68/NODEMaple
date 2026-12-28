# EC5_2.mm : Eurocode 5 chapter 2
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

# the values are in Data/Materialdata.xlsx, sheet "national annex"

gamma_M := proc(MatConntype::string, WhateverYouNeed::table := table())
	description "Partial factor for material properties and connections, 2.4.1";

	if member(MatConntype, {"Solid timber", "Glued laminated timber", "CLT", "Connections"}) then
		return NODETimberAnnex:-Value("EN 1995-1-1", "gamma_M", MatConntype, WhateverYouNeed)
	else
		return 9999
	end if;

end proc:

k_cr := proc(timbertype::string, WhateverYouNeed::table := table())
	description "Crack factor for shear, b_ef = k_cr * b, 6.1.7(2)";

	if member(timbertype, {"Solid timber", "Glued laminated timber", "CLT"}) then
		return NODETimberAnnex:-Value("EN 1995-1-1", "k_cr", timbertype, WhateverYouNeed)
	else
		return 1
	end if;

end proc:
