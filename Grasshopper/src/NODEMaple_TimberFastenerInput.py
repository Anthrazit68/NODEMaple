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
# 4. TimberFastenerInput  (block: Fasteners - core fastener only)
# Inputs:
#   FastenerType              : "Bolt" | "Dowel" | "Nail" | "Screw"
#   CalculateAsNail           : calculate the fastener as a nail (bool)
#   Shape                     : nail shape (nails only)
#   Surface                   : nail surface (nails only)
#   BoltGrade                 : bolt grade (bolts only)
#   Producer                  : fastener producer, as in the catalogue
#   Product                   : fastener product, as in the catalogue
#   Diameter                  : fastener diameter d [mm]
#   Length                    : total length of the fastener ls [mm]
#   HeadDiameter              : head diameter of the fastener dh [mm]
#   Predrilled                : predrilled holes (bool)
#   IgnorePredrillRequirement : ignore the predrilling requirement (bool)
#   Staggered1                : fasteners staggered in member 1 (bool)
#   Staggered2                : fasteners staggered in member 2 (bool)
#   AlphaScrew                : angle between screw axis and grain [deg]
# Output:
#   fastener                  : fastener (JSON text)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberFastenerInput(FastenerType, CalculateAsNail, Shape, Surface,
                             BoltGrade, Producer, Product,
                             Diameter, Length, HeadDiameter,
                             Predrilled, IgnorePredrillRequirement,
                             Staggered1, Staggered2, AlphaScrew):
    if FastenerType not in ("Bolt", "Dowel", "Nail", "Screw"):
        _fail("FastenerType must be Bolt/Dowel/Nail/Screw, got %r" % FastenerType)
    return {
        "_type": "fastener",
        "type": FastenerType,
        "calculate_as_nail": bool(CalculateAsNail),
        "shape": str(Shape),
        "surface": str(Surface),
        "bolt_grade": str(BoltGrade),
        "producer": str(Producer),
        "product": str(Product),
        "d": float(Diameter),                      # mm
        "ls": float(Length),                       # mm, total length
        "dh": float(HeadDiameter),                 # mm, head diameter
        "predrilled": bool(Predrilled),
        "ignore_predrill_req": bool(IgnorePredrillRequirement),
        "staggered1": bool(Staggered1),
        "staggered2": bool(Staggered2),
        "alpha_screw": float(AlphaScrew),          # deg
    }


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    fastener = TimberFastenerInput(FastenerType, CalculateAsNail, Shape, Surface,
                                        BoltGrade, Producer, Product,
                                        Diameter, Length, HeadDiameter,
                                        Predrilled, IgnorePredrillRequirement,
                                        Staggered1, Staggered2, AlphaScrew)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    fastener = json.dumps(fastener)
