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
# 7. TimberNetSectionCheck  (block 6.2) - SETTINGS ONLY.
#    Anet/Inet/ratios/F_xEd/eta are RESULTS from EC5_62net, not inputs.
#    Optional component; unconnected = tension check for both members.
# Inputs:
#   CheckValuePart1 : net section check of member 1: "ft,0,d" (tension) | "fc,0,d" (compression)
#   CheckValuePart2 : net section check of member 2: "ft,0,d" (tension) | "fc,0,d" (compression)
# Output:
#   netsection      : net section settings (JSON text)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberNetSectionCheck(CheckValuePart1="ft,0,d", CheckValuePart2="ft,0,d"):
    CheckValuePart1 = CheckValuePart1 or "ft,0,d"   # unconnected input arrives as None
    CheckValuePart2 = CheckValuePart2 or "ft,0,d"
    for v in (CheckValuePart1, CheckValuePart2):
        if v not in ("ft,0,d", "fc,0,d"):
            _fail("Check value must be 'ft,0,d' or 'fc,0,d', got %r" % v)
    return {"_type": "netsection",
            "check_part1": CheckValuePart1,
            "check_part2": CheckValuePart2}


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    netsection = TimberNetSectionCheck(CheckValuePart1, CheckValuePart2)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    netsection = json.dumps(netsection)
