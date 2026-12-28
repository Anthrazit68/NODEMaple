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
# 5. TimberFastenerPattern  (block: Geometry)  - UNLIMITED list of patterns
#    Each pattern = grid group(s) OR an explicit coordinate list (never both).
#    Grid definitions use Tekla notation strings ('2*60', '4*100 3*100') -
#    passed through unmodified; parsing happens on the Maple side.
#    The group inputs are lists with one value per group (at most 3 groups).
#    Input order as in the Maple sheet: name - pattern type - centre - grid -
#    inclination - alternative coordinates.
# Inputs:
#   name            : pattern name, as in the sheet's pattern list; optional,
#                     default = position in the runner's pattern list (1, 2, ...)
#   pattern_type    : "grid" (radial patterns are not supported yet); optional,
#                     default "grid"
#   center_x        : x coordinate of the group centre [mm] (list, one per
#                     group); required unless coordinates is given
#   center_y        : y coordinate of the group centre [mm] (list, one per
#                     group); required unless coordinates is given
#   grid_def_x      : grid in x, Tekla notation, e.g. "4*100" (list, one per
#                     group); required unless coordinates is given
#   grid_def_y      : grid in y, Tekla notation, e.g. "2*100" (list, one per
#                     group); required unless coordinates is given
#   alpha1          : skew angle of the grid, shifts the rows sideways in x [deg]
#                     (list, one per group); optional, default 0
#   alpha2          : skew angle of the grid, shifts the columns up/down in y
#                     [deg] (list, one per group); optional, default 0
#   coordinates     : explicit fastener coordinates, e.g. "0, 0, 0-100, 0-200";
#                     optional, instead of the grid inputs
#   reaction_forces : pattern takes reaction forces (bool); optional, default False
#   units           : unit of the coordinates; optional, default "mm"
# Output:
#   pattern         : pattern (JSON text), one per component instance; the runner
#                     takes a list of these
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberFastenerPattern(name=None, pattern_type=None, center_x=None, center_y=None,
                          grid_def_x=None, grid_def_y=None, alpha1=None, alpha2=None,
                          coordinates=None, reaction_forces=None, units=None):
    lst = lambda v: [x for x in v if x is not None] if v else []
    pattern_type = str(pattern_type).strip() if pattern_type else "grid"
    units = units or "mm"                       # unconnected input arrives as None
    if pattern_type != "grid":
        _fail("pattern_type must be grid (radial patterns are not supported yet), got %r"
              % pattern_type)
    name = str(name).strip() if name is not None else ""
    p = {"_type": "pattern", "name": name or None, "pattern_type": pattern_type,
         "reactionforces": bool(reaction_forces), "units": units,
         "groups": [], "coordinates": None}
    cx, cy, gx, gy = lst(center_x), lst(center_y), lst(grid_def_x), lst(grid_def_y)
    if coordinates is not None and str(coordinates).strip():
        if gx or gy:
            _fail("A pattern takes EITHER grid groups OR coordinates")
        p["coordinates"] = coordinates          # passthrough, Maple parses
        return p
    for nm, v in (("center_x", cx), ("center_y", cy), ("grid_def_x", gx), ("grid_def_y", gy)):
        if not v:
            _fail("%s is required (or give coordinates instead of the grid)" % nm)
    n = len(cx)
    a1, a2 = lst(alpha1) or [0.0] * n, lst(alpha2) or [0.0] * n
    if not (len(cy) == len(gx) == len(gy) == len(a1) == len(a2) == n):
        _fail("The group inputs center_x, center_y, grid_def_x, grid_def_y, alpha1 "
              "and alpha2 need one value per group (equal list lengths)")
    for i in range(n):
        p["groups"].append({
            "center_x": float(cx[i]),    # mm
            "center_y": float(cy[i]),    # mm
            "grid_x": str(gx[i]),        # Tekla notation, unparsed
            "grid_y": str(gy[i]),
            "alpha1": float(a1[i]),      # deg
            "alpha2": float(a2[i]),      # deg
        })
    return p


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    pattern = TimberFastenerPattern(name, pattern_type, center_x, center_y,
                                    grid_def_x, grid_def_y, alpha1, alpha2,
                                    coordinates, reaction_forces, units)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    pattern = json.dumps(pattern)
