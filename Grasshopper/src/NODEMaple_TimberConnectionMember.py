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
#    2 = inside). A member whose connection material (TimberConnectionDefinition)
#    is "Steel" is a steel plate, e.g. NTNU C4 (Timber outside, Steel inside).
# Inputs:
#   MaterialStandard : material standard, e.g. "Glued laminated timber"; steel
#                      plate: steel standard, e.g. "NS-EN 10025-2" (list of 2);
#                      optional when the steel grade carries its standard
#                      ("S 355@NS-EN 10025-2"), not used for timber
#   Grade            : strength class, e.g. "C24" | "GL 32c"; steel plate: steel
#                      grade, e.g. "S 355", or "S 355@NS-EN 10025-2" as the
#                      MaterialDefinitions value lists give it (list of 2)
#   SubClass         : steel thickness class "0 - 40 mm" | "40 - 80 mm"; steel
#                      plate only, ignored for timber; optional, empty = from the
#                      plate thickness (Width) (list; one value is enough)
#   GrainDirection   : grain direction of the member [deg]; not used for a steel
#                      plate (list of 2)
#   Width            : member width (thickness across the connection) [mm];
#                      steel plate: plate thickness (list of 2)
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
    std = two(MaterialStandard, "MaterialStandard", "")
    grd = two(Grade, "Grade")
    # "grade@standard" from the MaterialDefinitions value lists (steel grades
    # carry their standard, as one grade exists in several standards)
    for i in range(2):
        g = str(grd[i]).strip()
        if "@" in g:
            g, code = [s.strip() for s in g.split("@", 1)]
            s = "" if std[i] is None else str(std[i]).strip()
            if s and s != code:
                _fail("TimberConnectionMember: Grade %r belongs to standard %r, not "
                      "MaterialStandard %r (member %d)" % (grd[i], code, s, i + 1))
            std[i], grd[i] = code, g
    gd, w, h = two(GrainDirection, "GrainDirection"), two(Width, "Width"), two(Height, "Height")
    ll, lr = two(LengthLeft, "LengthLeft"), two(LengthRight, "LengthRight")
    cl, cr = two(CutLeft, "CutLeft", "cut rect."), two(CutRight, "CutRight", "cut rect.")
    al, ar = two(AngleLeft, "AngleLeft", 90.0), two(AngleRight, "AngleRight", 90.0)
    # steel thickness class: optional; one value applies to both members
    # (timber ignores it), so it need not sit at the steel member's position
    subs = [None if s is None or not str(s).strip() else str(s).strip()
            for s in (SubClass or [])]
    subs = subs * 2 if len(subs) == 1 else subs + [None, None]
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
