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
# 5. TimberFastenerPattern  (block: Geometry)  - UNLIMITED list of patterns
#    Each pattern = grid group(s) OR an explicit coordinate list (never both).
#    Grid definitions use Tekla notation strings ('2*60', '4*100 3*100') -
#    passed through unmodified; parsing happens on the Maple side.
#    The group inputs are lists with one value per group (at most 3 groups).
# Inputs:
#   Name           : pattern name, as in the sheet's pattern list; optional,
#                    default = position in the runner's pattern list (1, 2, ...)
#   PatternType    : "grid" (radial patterns are not supported yet)
#   CenterX        : x coordinate of the group centre [mm] (list, one per group)
#   CenterY        : y coordinate of the group centre [mm] (list, one per group)
#   GridDefX       : grid in x, Tekla notation, e.g. "4*100" (list, one per group)
#   GridDefY       : grid in y, Tekla notation, e.g. "2*100" (list, one per group)
#   Alpha1         : skew angle of the grid, shifts the rows sideways in x [deg]
#                    (list, one per group)
#   Alpha2         : skew angle of the grid, shifts the columns up/down in y [deg]
#                    (list, one per group)
#   Coordinates    : explicit fastener coordinates, e.g. "0, 0, 0-100, 0-200";
#                    optional, instead of the grid inputs
#   ReactionForces : pattern takes reaction forces (bool), default False
#   Units          : unit of the coordinates, default "mm"
# Output:
#   pattern        : pattern (JSON text), one per component instance; the runner
#                    takes a list of these
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberFastenerPattern(PatternType, CenterX, CenterY,
                          GridDefX, GridDefY, Alpha1, Alpha2,
                          Coordinates=None, ReactionForces=False, Units="mm", Name=None):
    Units = Units or "mm"                       # unconnected input arrives as None
    if PatternType != "grid":
        _fail("PatternType must be grid (radial patterns are not supported yet), got %r" % PatternType)
    Name = str(Name).strip() if Name is not None else ""
    p = {"_type": "pattern", "name": Name or None, "pattern_type": PatternType,
         "reactionforces": bool(ReactionForces), "units": Units,
         "groups": [], "coordinates": None}
    if Coordinates is not None:
        if GridDefX or GridDefY:
            _fail("A pattern takes EITHER grid groups OR a coordinate list")
        p["coordinates"] = Coordinates          # passthrough, Maple parses
    else:
        n = len(CenterX)
        if not (len(CenterY) == len(GridDefX) == len(GridDefY)
                == len(Alpha1) == len(Alpha2) == n):
            _fail("Pattern group lists must have equal length (one per group)")
        for i in range(n):
            p["groups"].append({
                "center_x": float(CenterX[i]),   # mm
                "center_y": float(CenterY[i]),   # mm
                "grid_x": str(GridDefX[i]),      # Tekla notation, unparsed
                "grid_y": str(GridDefY[i]),
                "alpha1": float(Alpha1[i]),      # deg
                "alpha2": float(Alpha2[i]),      # deg
            })
    return p


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    pattern = TimberFastenerPattern(PatternType, CenterX, CenterY, GridDefX, GridDefY,
                                    Alpha1, Alpha2, Coordinates, ReactionForces, Units, Name)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    pattern = json.dumps(pattern)
