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
# SupportCheck  (block: 6.1.5 Supports)
# Inputs (item access):
#   support_type : "a" (continuous support) | "b" (discrete support), default "b"
#   a            : distance a, Figure 6.2 [mm]
#   l            : bearing length l, Figure 6.2 [mm]
#   l1           : distance l1, Figure 6.2 [mm]
# Output:
#   support_check : support data (JSON text)
# ----------------------------------------------------------------------------
"""
NODEMaple_SupportCheck

6.1.5 Continuous and discrete supports (worksheet page 2).
Writes structure["code_615"] = {type_615, a_615, l_615, l1_615}.

Connect this block whenever a loadcase computes 6.1.5 (alpha = 90
deg, F_xd <= 0): the runner refuses to run the check without it
rather than calculate on example geometry.
"""
import json

def _s(v):
    return "" if v is None else str(v).strip()

def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0

t = _s(support_type) or "b"
support_check = json.dumps({
    "type": t,
    "a": _f(a),
    "l": _f(l),
    "l1": _f(l1),
})
