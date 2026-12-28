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

# Part of the Grasshopper timber design, NS-EN 1995-1-1 Section 6 (see
# NODEMaple_TimberDesignCheck.py for the overview and the runner).
# Paste the whole file into one GHPython component; name its inputs and
# outputs as listed below.

# ----------------------------------------------------------------------------
# LoadDefinition  (block: Loads) - design values
# Inputs (item access, or list access for several loadcases):
#   name  : loadcase name; default LC1, LC2, ...
#   alpha : angle between force and grain [deg]
#   F_xd  : axial force [kN]
#   M_yd  : bending moment about the y-axis [kNm]
#   M_zd  : bending moment about the z-axis [kNm]
#   V_yd  : shear force in y [kN]
#   V_zd  : shear force in z [kN]
#   M_td  : torsional moment [kNm]
# Output:
#   loadcase : loadcases (list of JSON texts, one per loadcase)
# ----------------------------------------------------------------------------
"""
NODEMaple_LoadDefinition

One component per loadcase (Item access), or several rows via List
access. Design values [kN], [kNm]; alpha [deg].
Connect all outputs to the runner input "loadcases" (flatten it).
"""
import json

def _s(v):
    return "" if v is None else str(v).strip()

def _lst(v):
    if v is None:
        return []
    if hasattr(v, "Branches"):
        out = []
        for br in v.Branches:
            out.extend(x for x in br)
        return out
    if isinstance(v, (list, tuple)):
        return list(v)
    return [v]

names = _lst(name)
n_rows = max(1, len(names)) if names else 1

rows = []
for i in range(n_rows):
    def _get(vs, default=""):
        return _s(vs[i]) if i < len(vs) and vs[i] is not None else default
    def _getn(vs):
        try:
            return float(_get(vs, 0))
        except (TypeError, ValueError):
            return 0.0
    rows.append({
        "name":   _get(names) or "LC%d" % (i + 1),
        "alpha":  _getn(_lst(alpha)),
        "F_xd":   _getn(_lst(F_xd)),
        "M_yd":   _getn(_lst(M_yd)),
        "M_zd":   _getn(_lst(M_zd)),
        "V_yd":   _getn(_lst(V_yd)),
        "V_zd":   _getn(_lst(V_zd)),
        "M_td":   _getn(_lst(M_td)),
    })

loadcase = [json.dumps(r) for r in rows]
