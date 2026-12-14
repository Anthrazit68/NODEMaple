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

# Part of the Grasshopper timber fastener design (see
# NODEMaple_TimberFastenerDesign.py for the overview and the runner).
# Paste the whole file into one GHPython component; name its inputs and
# outputs as listed below; inputs marked "list" need List Access.

# ----------------------------------------------------------------------------
# 6. TimberConnectionLoads  (block: Loads) - DESIGN VALUES ONLY (Rev 4/Q3)
#    One object per loadcase; the runner takes a list of these.
# Inputs:
#   LoadcaseName   : loadcase name, free text (e.g. "13", "Anet")
#   F_axd          : design axial force along the fastener [kN]
#   F_hd           : design horizontal force [kN]
#   F_vd           : design vertical force [kN]
#   M_yd           : design moment about the fastener axis [kNm]
#   RedFactor_f814 : reduction factor for shear, 8.1.4 (0.5 - 1.0)
#   LoadCenterX    : x coordinate of the load centre [mm], default 0
#   LoadCenterY    : y coordinate of the load centre [mm], default 0
# Output:
#   load           : loadcase (JSON text)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberConnectionLoads(LoadcaseName, F_axd, F_hd, F_vd,
                          M_yd, RedFactor_f814,
                          LoadCenterX=0.0, LoadCenterY=0.0):
    LoadCenterX = LoadCenterX or 0.0            # unconnected input arrives as None
    LoadCenterY = LoadCenterY or 0.0
    f814 = float(RedFactor_f814)
    if not 0.5 <= f814 <= 1.0:
        _fail("f_814 (red.factor shear) must be within 0.5 - 1.0")
    return {
        "_type": "load",
        "name": str(LoadcaseName),           # free-text, NOT an integer
        "F_axd": float(F_axd),               # kN
        "F_hd": float(F_hd),                 # kN
        "F_vd": float(F_vd),                 # kN
        "M_yd": float(M_yd),                 # kNm
        "f_814": f814,
        "center_x": float(LoadCenterX),      # mm
        "center_y": float(LoadCenterY),      # mm
    }


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    load = TimberConnectionLoads(LoadcaseName, F_axd, F_hd, F_vd, M_yd,
                                 RedFactor_f814, LoadCenterX, LoadCenterY)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    load = json.dumps(load)
