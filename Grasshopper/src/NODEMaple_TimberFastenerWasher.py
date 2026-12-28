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
# 4a. TimberFastenerWasher  (required for bolts - their axial capacity comes
#     from the washer, as in the Maple sheet; optional for screws)
#     With washer_producer and washer_product both unconnected the component
#     gives no washer, so it can stay on the canvas unused.
# Inputs:
#   washer_producer   : washer producer, e.g. "ROTHOBLAAS"
#                       (list: TimberWasherDefinitions)
#   washer_product    : washer product, e.g. "ULS DIN 1052" | "HUS" | "HBS"
#   screw_with_washer : screw used with a washer (bool); optional, default False
# Output:
#   washer            : washer (JSON text); nothing when no washer is given
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberFastenerWasher(washer_producer, washer_product, screw_with_washer=None):
    def _text(v):                          # unconnected -> None, not "None"
        s = "" if v is None else str(v).strip()
        return s or None
    producer, product = _text(washer_producer), _text(washer_product)
    if producer is None and product is None:
        return None                        # nothing connected: no washer
    for name, v in (("washer_producer", producer), ("washer_product", product)):
        if v is None:
            _fail("%s is required when a washer is given" % name)
    return {
        "_type": "washer",
        "producer": producer,              # e.g. 'ROTHOBLAAS'
        "product": product,                # 'ULS DIN 1052' | 'HUS' | 'HBS'
        "screw_with_washer": bool(screw_with_washer),
    }


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    washer = TimberFastenerWasher(washer_producer, washer_product, screw_with_washer)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    washer = json.dumps(washer) if washer is not None else None
