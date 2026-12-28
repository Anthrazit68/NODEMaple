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
# 1. TimberConnectionDefinition  (block: Connection)
# Inputs:
#   material1_outside       : material of the outer member(s): "Timber" | "Steel"
#   material2_inside        : material of the inner member: "Timber" | "Steel"
#   inside_layers           : number of inner layers, >= 0 (0 = one shear plane,
#                             1 = one inner member, e.g. 13 for slotted-in plates);
#                             optional, default 0
#   layer_tolerance         : tolerance between the layers [mm]; optional, default 0
#   outer_lamella_thickness : thickness of the outermost lamella in multi-part
#                             connections [mm]; optional, empty = uniform outer
#                             members
# Output:
#   conn                    : connection (JSON text)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberConnectionDefinition(material1_outside, material2_inside,
                               inside_layers=None, layer_tolerance=None,
                               outer_lamella_thickness=None):
    for name, v in (("material1_outside", material1_outside),
                    ("material2_inside", material2_inside)):
        if v is None or not str(v).strip():
            _fail("%s is required" % name)
        if v not in ("Timber", "Steel"):
            _fail("%s must be Timber or Steel, got %r" % (name, v))
    # unconnected optional inputs arrive as None
    inside_layers = 0 if inside_layers is None else inside_layers
    layer_tolerance = 0.0 if layer_tolerance is None else layer_tolerance
    if int(inside_layers) < 0:
        _fail("inside_layers must be >= 0, got %r" % inside_layers)
    # bout1: outermost lamella thickness in multi-part connections.
    # None => 'false' (uniform outer members, as in C1/C2/C3/C5).
    return {
        "_type": "connection",
        "material1": material1_outside,
        "material2": material2_inside,
        "inside_layers": int(inside_layers),
        "layer_tolerance": float(layer_tolerance),                       # mm
        "bout1": float(outer_lamella_thickness) if outer_lamella_thickness is not None else None,  # mm
    }


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    conn = TimberConnectionDefinition(material1_outside, material2_inside, inside_layers,
                                      layer_tolerance, outer_lamella_thickness)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    conn = json.dumps(conn)
