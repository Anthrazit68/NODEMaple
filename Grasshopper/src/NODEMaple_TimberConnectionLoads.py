# SPDX-License-Identifier: LGPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details: https://www.gnu.org/licenses/lgpl-3.0.txt

# Part of the Grasshopper timber fastener design (see
# NODEMaple_TimberFastenerDesign.py for the overview and the runner).
# Paste the whole file into one GHPython component; name its inputs and
# outputs as listed below; inputs marked "list" need List Access.

# ----------------------------------------------------------------------------
# 6. TimberConnectionLoads  (block: Loads) - DESIGN VALUES ONLY (Rev 4/Q3)
#    One object per loadcase; the runner takes a list of these.
#    Forces and moments keep their Eurocode symbols (F_axd ...), as on
#    LoadDefinition. Input order: name - force values - additional input.
#    Directions: the loads are the forces and the moment acting ON THE
#    CONNECTION at the load centre, in global axes - x to the right, y up,
#    M counterclockwise positive (F_hd > 0 to the right, F_vd > 0 upwards).
#    They are not internal forces N(x), V(x), M(x): on the two sides of a
#    cut the same internal force acts in opposite directions (see NTNU C3
#    left/right).
# Inputs:
#   loadcase_name : loadcase name, free text (e.g. "13", "Anet"); optional,
#                   default "loadcase 1" (names must differ between loadcases)
#   F_axd         : design axial force along the fastener [kN]; optional, default 0
#   F_hd          : design horizontal force [kN], positive to the right (+x);
#                   optional, default 0
#   F_vd          : design vertical force [kN], positive upwards (+y);
#                   optional, default 0
#   M_yd          : design moment about the fastener axis [kNm], positive
#                   counterclockwise; optional, default 0
#   f_814         : reduction factor for shear, 8.1.4 (0.5 - 1.0); optional,
#                   default 1.0
#   load_center_x : x coordinate of the load centre [mm]; optional, default 0
#   load_center_y : y coordinate of the load centre [mm]; optional, default 0
# Output:
#   load          : loadcase (JSON text)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberConnectionLoads(loadcase_name=None, F_axd=None, F_hd=None, F_vd=None, M_yd=None,
                          f_814=None, load_center_x=None, load_center_y=None):
    name = "" if loadcase_name is None else str(loadcase_name).strip()
    name = name or "loadcase 1"                      # unconnected arrives as None
    f814 = 1.0 if f_814 is None else float(f_814)     # unconnected arrives as None
    if not 0.5 <= f814 <= 1.0:
        _fail("f_814 (reduction factor for shear) must be within 0.5 - 1.0, got %r" % f_814)
    num = lambda v: 0.0 if v is None else float(v)   # unconnected arrives as None
    return {
        "_type": "load",
        "name": name,                        # free-text, NOT an integer
        "F_axd": num(F_axd),                 # kN
        "F_hd": num(F_hd),                   # kN
        "F_vd": num(F_vd),                   # kN
        "M_yd": num(M_yd),                   # kNm
        "f_814": f814,
        "center_x": num(load_center_x),      # mm
        "center_y": num(load_center_y),      # mm
    }


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    load = TimberConnectionLoads(loadcase_name, F_axd, F_hd, F_vd, M_yd, f_814,
                                 load_center_x, load_center_y)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    load = json.dumps(load)
