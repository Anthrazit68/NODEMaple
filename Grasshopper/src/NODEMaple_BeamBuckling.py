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
# BeamBuckling  (block: Buckling lengths)
# Inputs (item access):
#   l_ky  : buckling length, buckling about the y-axis (strong axis) [m]
#   l_kz  : buckling length, buckling about the z-axis (weak axis) [m]
#   l_efy : effective length, lateral torsional buckling, bending about
#           the y-axis (strong axis) [m]
#   l_efz : effective length, lateral torsional buckling, bending about
#           the z-axis (weak axis) [m]
# Output:
#   buckling : buckling lengths (JSON text)
# ----------------------------------------------------------------------------
"""
NODEMaple_BeamBuckling

Buckling and lateral torsional buckling lengths (worksheet page 1).
Optional input on the runner: if unconnected, all lengths default
to 0 and the runner debug says so.
"""
import json

def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0

buckling = json.dumps({
    "l_ky": _f(l_ky),
    "l_kz": _f(l_kz),
    "l_efy": _f(l_efy),
    "l_efz": _f(l_efz),
})
