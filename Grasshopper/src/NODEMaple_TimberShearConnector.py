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
# 4b. TimberShearConnector  (OPTIONAL addon - do not wire if unused)
#    Connect only the inputs of the chosen connector type.
# Inputs:
#   ConnectorType      : "Sharp Metal" | "Split ring" | "Toothed-plate"; optional,
#                        unconnected or "-" = no shear connector
#   SharpMetalType     : sharp metal product (Sharp Metal only)
#   SharpMetalProducer : sharp metal producer (Sharp Metal only)
#   SharpMetalStripes  : number of stripes (Sharp Metal only)
#   SharpMetalLength   : stripe length [mm] (Sharp Metal only)
#   SplitRingType      : split ring type (Split ring only)
#   SplitRingDiameter  : split ring diameter dc [mm] (Split ring only)
#   ToothedPlateSides  : one- or two-sided toothed plate (Toothed-plate only)
#   ToothedPlateType   : toothed plate type (Toothed-plate only)
#   ToothedPlateDiameter : toothed plate diameter dc [mm] (Toothed-plate only)
# Output:
#   shearconn          : shear connector (JSON text); nothing when ConnectorType is
#                        not connected (or "-"), so the component can stay unused
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberShearConnector(ConnectorType,
                         SharpMetalType=None, SharpMetalProducer=None,
                         SharpMetalStripes=None, SharpMetalLength=None,
                         SplitRingType=None, SplitRingDiameter=None,
                         ToothedPlateSides=None, ToothedPlateType=None,
                         ToothedPlateDiameter=None):
    if ConnectorType is None or not str(ConnectorType).strip() or str(ConnectorType).strip() == "-":
        return None                        # nothing connected: no shear connector
    tc = {
        "_type": "shearconnector",
        "connector_type": ConnectorType,
    }
    if ConnectorType == "Sharp Metal":
        tc.update({"product": SharpMetalType, "producer": SharpMetalProducer,
                   "stripes": SharpMetalStripes, "length": SharpMetalLength})      # mm
    elif ConnectorType == "Split ring":
        tc.update({"ring_type": SplitRingType, "dc": SplitRingDiameter})          # mm
    elif ConnectorType == "Toothed-plate":
        tc.update({"sides": ToothedPlateSides, "plate_type": ToothedPlateType,
                   "dc": ToothedPlateDiameter})                                   # mm
    else:
        _fail("ConnectorType must be Sharp Metal / Split ring / Toothed-plate")
    return tc


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    shearconn = TimberShearConnector(ConnectorType, SharpMetalType, SharpMetalProducer,
                                     SharpMetalStripes, SharpMetalLength,
                                     SplitRingType, SplitRingDiameter,
                                     ToothedPlateSides, ToothedPlateType, ToothedPlateDiameter)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    shearconn = json.dumps(shearconn) if shearconn is not None else None
