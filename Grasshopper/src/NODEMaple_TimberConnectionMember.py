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
# 3. TimberConnectionMember  (block: Material and section data of the
#    two connection members)
#    EXACTLY two members, one value per member in each list (1 = outside,
#    2 = inside). Timber/timber only: steel members are not yet supported by
#    the Grasshopper path (no validated steel example yet).
# Inputs:
#   MaterialStandard : material standard, e.g. "Solid timber" | "Glulam" (list of 2)
#   Grade            : strength class, e.g. "C24" | "GL 32c" (list of 2)
#   SubClass         : steel subclass; steel members only, may stay unconnected (list)
#   GrainDirection   : grain direction of the member [deg] (list of 2)
#   Width            : member width (thickness across the connection) [mm] (list of 2)
#   Height           : member height [mm] (list of 2)
#   LengthLeft       : member length left of the connection centre [mm] (list of 2);
#                      defines the member outline and so the end distances
#   LengthRight      : member length right of the connection centre [mm] (list of 2)
#   CutLeft          : end cut on the left, default "cut rect." (list of 2)
#   CutRight         : end cut on the right, default "cut rect." (list of 2)
#   AngleLeft        : end cut angle on the left [deg], default 90 (list of 2)
#   AngleRight       : end cut angle on the right [deg], default 90 (list of 2)
# Output:
#   members          : list of 2 members (JSON text each)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberConnectionMember(MaterialStandard, Grade, SubClass,
                     GrainDirection, Width, Height,
                     LengthLeft, LengthRight,
                     CutLeft=None, CutRight=None,
                     AngleLeft=None, AngleRight=None):
    def two(v, name, default=None):
        v = list(v) if v else []
        if not v and default is not None:
            v = [default, default]
        if len(v) != 2:
            _fail("TimberConnectionMember: %s needs exactly 2 values (one per member)" % name)
        return v
    std, grd = two(MaterialStandard, "MaterialStandard"), two(Grade, "Grade")
    gd, w, h = two(GrainDirection, "GrainDirection"), two(Width, "Width"), two(Height, "Height")
    ll, lr = two(LengthLeft, "LengthLeft"), two(LengthRight, "LengthRight")
    cl, cr = two(CutLeft, "CutLeft", "cut rect."), two(CutRight, "CutRight", "cut rect.")
    al, ar = two(AngleLeft, "AngleLeft", 90.0), two(AngleRight, "AngleRight", 90.0)
    subs = list(SubClass or []) + [None, None]     # pad: steel subclass optional
    members = []
    for i in range(2):
        members.append({
            "_type": "member",
            "index": i + 1,                        # 1 = outside, 2 = inside
            "standard": str(std[i]),               # 'Solid timber' | 'Glulam' ...
            "grade": str(grd[i]),                  # 'C24' | 'GL 32c'
            "subclass": subs[i],
            "grain_direction": float(gd[i]),       # deg
            "width": float(w[i]),                  # mm
            "height": float(h[i]),                 # mm
            "length_left": float(ll[i]),           # mm
            "length_right": float(lr[i]),          # mm
            "cut_left": str(cl[i]),
            "cut_right": str(cr[i]),
            "angle_left": float(al[i]),            # deg
            "angle_right": float(ar[i]),           # deg
        })
    return members


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    members = TimberConnectionMember(MaterialStandard, Grade, SubClass, GrainDirection,
                               Width, Height, LengthLeft, LengthRight,
                               CutLeft, CutRight, AngleLeft, AngleRight)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    members = [json.dumps(m) for m in members]
