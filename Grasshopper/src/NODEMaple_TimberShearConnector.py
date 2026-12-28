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
# 4b. TimberShearConnector  (OPTIONAL addon - do not wire if unused)
#    Connect connector_type and the inputs of the chosen connector type; the
#    inputs of the other types are ignored. Value lists for all of them come
#    from TimberShearConnectorDefinitions.
# Inputs:
#   connector_type         : "Sharp Metal" | "Split ring" | "Toothed-plate";
#                            optional, empty or "-" = no shear connector
#   sharp_metal_producer   : sharp metal producer; required for Sharp Metal
#   sharp_metal_type       : sharp metal product; required for Sharp Metal
#   sharp_metal_stripes    : number of stripes; required for Sharp Metal
#   sharp_metal_length     : stripe length [mm]; required for Sharp Metal
#   split_ring_type        : split ring type; required for Split ring
#   split_ring_diameter    : split ring diameter dc [mm]; required for Split ring
#   toothed_plate_sides    : one- or two-sided toothed plate; required for
#                            Toothed-plate
#   toothed_plate_type     : toothed plate type; required for Toothed-plate
#   toothed_plate_diameter : toothed plate diameter dc [mm]; required for
#                            Toothed-plate
# Output:
#   shearconn              : shear connector (JSON text); nothing when
#                            connector_type is empty or "-", so the component
#                            can stay on the canvas unused
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberShearConnector(connector_type=None,
                         sharp_metal_producer=None, sharp_metal_type=None,
                         sharp_metal_stripes=None, sharp_metal_length=None,
                         split_ring_type=None, split_ring_diameter=None,
                         toothed_plate_sides=None, toothed_plate_type=None,
                         toothed_plate_diameter=None):
    ct = "" if connector_type is None else str(connector_type).strip()
    if not ct or ct == "-":
        return None                        # nothing connected: no shear connector

    def need(**kw):
        for name, v in sorted(kw.items()):
            if v is None or not str(v).strip():
                _fail("%s is required for a %s connector" % (name, ct))

    tc = {"_type": "shearconnector", "connector_type": ct}
    if ct == "Sharp Metal":
        need(sharp_metal_producer=sharp_metal_producer, sharp_metal_type=sharp_metal_type,
             sharp_metal_stripes=sharp_metal_stripes, sharp_metal_length=sharp_metal_length)
        tc.update({"product": sharp_metal_type, "producer": sharp_metal_producer,
                   "stripes": sharp_metal_stripes, "length": sharp_metal_length})    # mm
    elif ct == "Split ring":
        need(split_ring_type=split_ring_type, split_ring_diameter=split_ring_diameter)
        tc.update({"ring_type": split_ring_type, "dc": split_ring_diameter})        # mm
    elif ct == "Toothed-plate":
        need(toothed_plate_sides=toothed_plate_sides, toothed_plate_type=toothed_plate_type,
             toothed_plate_diameter=toothed_plate_diameter)
        tc.update({"sides": toothed_plate_sides, "plate_type": toothed_plate_type,
                   "dc": toothed_plate_diameter})                                 # mm
    else:
        _fail("connector_type must be Sharp Metal / Split ring / Toothed-plate, got %r"
              % connector_type)
    return tc


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    shearconn = TimberShearConnector(connector_type,
                                     sharp_metal_producer, sharp_metal_type,
                                     sharp_metal_stripes, sharp_metal_length,
                                     split_ring_type, split_ring_diameter,
                                     toothed_plate_sides, toothed_plate_type,
                                     toothed_plate_diameter)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    shearconn = json.dumps(shearconn) if shearconn is not None else None
