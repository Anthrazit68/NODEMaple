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
# 1. TimberConnectionDefinition  (block: Connection)
# Inputs:
#   Material1Outside      : material of the outer member(s): "Timber" | "Steel"
#   Material2Inside       : material of the inner member: "Timber" | "Steel"
#   InsideLayers          : number of inner layers, >= 0 (0 = one shear plane,
#                           1 = one inner member, e.g. 13 for slotted-in plates);
#                           optional, default 0
#   LayerTolerance        : tolerance between the layers [mm]; optional, default 0
#   OuterLamellaThickness : thickness of the outermost lamella in multi-part
#                           connections [mm]; optional, unset = uniform outer members
# Output:
#   conn                  : connection (JSON text)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberConnectionDefinition(Material1Outside, Material2Inside,
                               InsideLayers=0, LayerTolerance=0.0,
                               OuterLamellaThickness=None):
    # unconnected inputs arrive as None
    InsideLayers = 0 if InsideLayers is None else InsideLayers
    LayerTolerance = 0.0 if LayerTolerance is None else LayerTolerance
    if Material1Outside not in ("Timber", "Steel"):
        _fail("Material1Outside must be Timber or Steel, got %r" % Material1Outside)
    if Material2Inside not in ("Timber", "Steel"):
        _fail("Material2Inside must be Timber or Steel, got %r" % Material2Inside)
    if int(InsideLayers) < 0:
        _fail("InsideLayers must be >= 0, got %r" % InsideLayers)
    # bout1: outermost lamella thickness in multi-part connections.
    # None => 'false' (uniform outer members, as in C1/C2/C3/C5).
    return {
        "_type": "connection",
        "material1": Material1Outside,
        "material2": Material2Inside,
        "inside_layers": int(InsideLayers),
        "layer_tolerance": float(LayerTolerance),                       # mm
        "bout1": float(OuterLamellaThickness) if OuterLamellaThickness is not None else None,  # mm
    }


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    conn = TimberConnectionDefinition(Material1Outside, Material2Inside, InsideLayers,
                                      LayerTolerance, OuterLamellaThickness)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    conn = json.dumps(conn)
