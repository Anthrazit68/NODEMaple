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
# 3. TimberConnectionMember  (block: Material and section data of the
#    two connection members)
#    EXACTLY two members, one value per member in each list (1 = outside,
#    2 = inside). A member whose connection material (TimberConnectionDefinition)
#    is "Steel" is a steel plate, e.g. NTNU C4 (Timber outside, Steel inside).
# Inputs (all list):
#   grade             : strength class, e.g. "C24" | "GL 32c"; steel plate: steel
#                       grade, e.g. "S 355", or "S 355@NS-EN 10025-2" as the
#                       MaterialDefinitions value lists give it (list of 2)
#   grain_direction   : grain direction of the member [deg]; not used for a steel
#                       plate (list of 2)
#   width             : member width (thickness across the connection) [mm];
#                       steel plate: plate thickness (list of 2)
#   height            : member height [mm] (list of 2)
#   length_left       : member length left of the connection centre [mm] (list
#                       of 2); defines the member outline and so the end distances
#   length_right      : member length right of the connection centre [mm] (list of 2)
#   material_standard : steel plate: steel standard, e.g. "NS-EN 10025-2"; not
#                       used for timber (list of 2); optional, empty = the
#                       standard carried by the grade ("S 355@NS-EN 10025-2")
#   sub_class         : steel thickness class "0 - 40 mm" | "40 - 80 mm"; steel
#                       plate only, ignored for timber (list; one value is
#                       enough); optional, empty = from the plate thickness (width)
#   cut_left          : end cut on the left (list of 2); optional, default "cut rect."
#   cut_right         : end cut on the right (list of 2); optional, default "cut rect."
#   angle_left        : end cut angle on the left [deg] (list of 2); optional,
#                       default 90
#   angle_right       : end cut angle on the right [deg] (list of 2); optional,
#                       default 90
# Output:
#   members           : list of 2 members (JSON text each)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberConnectionMember(grade, grain_direction, width, height,
                           length_left, length_right,
                           material_standard=None, sub_class=None,
                           cut_left=None, cut_right=None,
                           angle_left=None, angle_right=None):
    def two(v, name, default=None):
        v = [x for x in v if x is not None] if v else []
        if not v:
            if default is None:
                _fail("TimberConnectionMember: %s is required (2 values, one per member)" % name)
            v = [default, default]
        if len(v) != 2:
            _fail("TimberConnectionMember: %s needs exactly 2 values (one per member)" % name)
        return v
    std = two(material_standard, "material_standard", "")
    grd = two(grade, "grade")
    # "grade@standard" from the MaterialDefinitions value lists (steel grades
    # carry their standard, as one grade exists in several standards)
    for i in range(2):
        g = str(grd[i]).strip()
        if "@" in g:
            g, code = [s.strip() for s in g.split("@", 1)]
            s = "" if std[i] is None else str(std[i]).strip()
            if s and s != code:
                _fail("TimberConnectionMember: grade %r belongs to standard %r, not "
                      "material_standard %r (member %d)" % (grd[i], code, s, i + 1))
            std[i], grd[i] = code, g
    gd, w, h = two(grain_direction, "grain_direction"), two(width, "width"), two(height, "height")
    ll, lr = two(length_left, "length_left"), two(length_right, "length_right")
    cl, cr = two(cut_left, "cut_left", "cut rect."), two(cut_right, "cut_right", "cut rect.")
    al, ar = two(angle_left, "angle_left", 90.0), two(angle_right, "angle_right", 90.0)
    # steel thickness class: optional; one value applies to both members
    # (timber ignores it), so it need not sit at the steel member's position
    subs = [None if s is None or not str(s).strip() else str(s).strip()
            for s in (sub_class or [])]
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
    members = TimberConnectionMember(grade, grain_direction, width, height,
                                     length_left, length_right,
                                     material_standard, sub_class,
                                     cut_left, cut_right, angle_left, angle_right)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    members = [json.dumps(m) for m in members]
