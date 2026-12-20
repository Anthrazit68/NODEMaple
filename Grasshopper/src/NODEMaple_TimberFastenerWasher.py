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
# 4a. TimberFastenerWasher  (required for bolts - their axial capacity comes
#     from the washer, as in the Maple sheet; optional for screws)
# Inputs:
#   WasherProducer  : washer producer, e.g. "ROTHOBLAAS"
#   WasherProduct   : washer product, e.g. "ULS DIN 1052" | "HUS" | "HBS"
#   ScrewWithWasher : screw used with a washer (bool)
# Output:
#   washer          : washer (JSON text); nothing when no washer input is
#                     connected, so the component can stay on the canvas unused
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberFastenerWasher(WasherProducer, WasherProduct, ScrewWithWasher):
    if WasherProducer is None and WasherProduct is None:
        return None                        # nothing connected: no washer
    if WasherProducer is None or WasherProduct is None:
        _fail("WasherProducer and WasherProduct are both required")
    return {
        "_type": "washer",
        "producer": str(WasherProducer),   # e.g. 'ROTHOBLAAS'
        "product": str(WasherProduct),     # 'ULS DIN 1052' | 'HUS' | 'HBS'
        "screw_with_washer": bool(ScrewWithWasher),
    }


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    washer = TimberFastenerWasher(WasherProducer, WasherProduct, ScrewWithWasher)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    washer = json.dumps(washer) if washer is not None else None
