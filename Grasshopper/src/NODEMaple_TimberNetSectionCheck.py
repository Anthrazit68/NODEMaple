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
# 7. TimberNetSectionCheck  (block 6.2) - SETTINGS ONLY.
#    Anet/Inet/ratios/F_xEd/eta are RESULTS from EC5_62net, not inputs.
#    Optional component; unconnected = tension check for both members.
# Inputs:
#   check_value_part1 : net section check of member 1: "ft,0,d" (tension) |
#                       "fc,0,d" (compression); optional, default "ft,0,d"
#   check_value_part2 : net section check of member 2: "ft,0,d" (tension) |
#                       "fc,0,d" (compression); optional, default "ft,0,d"
# Output:
#   netsection        : net section settings (JSON text)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberNetSectionCheck(check_value_part1=None, check_value_part2=None):
    check_value_part1 = check_value_part1 or "ft,0,d"   # unconnected input arrives as None
    check_value_part2 = check_value_part2 or "ft,0,d"
    for name, v in (("check_value_part1", check_value_part1),
                    ("check_value_part2", check_value_part2)):
        if v not in ("ft,0,d", "fc,0,d"):
            _fail("%s must be 'ft,0,d' or 'fc,0,d', got %r" % (name, v))
    return {"_type": "netsection",
            "check_part1": check_value_part1,
            "check_part2": check_value_part2}


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    netsection = TimberNetSectionCheck(check_value_part1, check_value_part2)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    netsection = json.dumps(netsection)
