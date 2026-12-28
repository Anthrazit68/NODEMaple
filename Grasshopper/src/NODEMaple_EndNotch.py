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
# EndNotch  (block: 6.5.2 End-notched beams)
# Inputs (item access):
#   endnotched : beam is end-notched (bool)
#   notch_type : "6.11(a)" | "6.11(b)", default "6.11(b)"
#   h_ef       : effective (remaining) height [mm]
#   l_incl     : inclination length i(h - h_ef) [mm]
#   x          : distance x, Figure 6.11(a) [mm]
# Output:
#   end_notch  : end notch data (JSON text)
# ----------------------------------------------------------------------------
"""
NODEMaple_EndNotch

6.5.2 End-notched beams (worksheet page 4).
Writes structure["code_652"] = {endnotched, endnotchedType, h_ef,
l_incl, x_652}. Optional input: unconnected -> not end-notched,
h_ef = 80, l_incl = 100, x = 0 (current runner defaults).
"""
import json

def _s(v):
    return "" if v is None else str(v).strip()

def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0

end_notch = json.dumps({
    "endnotched": "true" if endnotched else "false",
    "notch_type": _s(notch_type) or "6.11(b)",
    "h_ef": _f(h_ef),
    "l_incl": _f(l_incl),
    "x": _f(x),
})
