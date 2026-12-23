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
#   NailShape                 : nail shape; nails only, ignored otherwise; optional
#   NailSurface               : nail surface; nails only, ignored otherwise; optional
#   BoltGrade                 : bolt grade, e.g. "8.8" (list: BoltGradeDefinitions);
#                               required for ISO 4014 bolts (their strength comes
#                               from the grade), ignored otherwise; optional
#   Producer                  : fastener producer, as in the catalogue
#   Product                   : fastener product, as in the catalogue; the
#                               "producer@product" text of the fastener value
#                               lists is accepted too
#   Diameter                  : fastener diameter d [mm]
#   Length                    : total length of the fastener ls [mm]
#   HeadDiameter              : head diameter of the fastener dh [mm]; not used
#                               for dowels (ignored, optional), required otherwise
#   Predrilled                : predrilled holes (bool); dowels are always predrilled
#   IgnorePredrillRequirement : ignore the predrilling requirement (bool); not
#                               used for dowels
#   Staggered1                : fasteners staggered in member 1 (bool)
#   Staggered2                : fasteners staggered in member 2 (bool)
#   AlphaScrew                : angle between screw axis and grain [deg]; optional, default 90
# Output:
#   fastener                  : fastener (JSON text)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberFastenerInput(FastenerType, CalculateAsNail, NailShape, NailSurface,
                             BoltGrade, Producer, Product,
                             Diameter, Length, HeadDiameter,
                             Predrilled, IgnorePredrillRequirement,
                             Staggered1, Staggered2, AlphaScrew):
    if FastenerType not in ("Bolt", "Dowel", "Nail", "Screw"):
        _fail("FastenerType must be Bolt/Dowel/Nail/Screw, got %r" % FastenerType)

    def _text(v):                              # unconnected -> None, not "None"
        s = "" if v is None else str(v).strip()
        return s or None

    producer, product = _text(Producer), _text(Product)
    if product and "@" in product:             # "producer@product" from the value lists
        p_prod, product = product.split("@", 1)
        if producer and producer != p_prod:
            _fail("Product %r belongs to producer %r, not %r" % (Product, p_prod, producer))
        producer = producer or p_prod
    if not producer or not product:
        _fail("Producer and Product are required")
    for name, v in (("Diameter", Diameter), ("Length", Length)):
        if v is None:
            _fail("%s is required" % name)
    if FastenerType == "Dowel":
        dh = None                              # a dowel has no head
    elif HeadDiameter is None:
        _fail("HeadDiameter is required for a %s" % FastenerType.lower())
    else:
        dh = float(HeadDiameter)
    is_nail, is_dowel = FastenerType == "Nail", FastenerType == "Dowel"
    return {
        "_type": "fastener",
        "type": FastenerType,
        "calculate_as_nail": bool(CalculateAsNail),
        # fields of other fastener types stay undefined, as in the sheet
        "shape": _text(NailShape) if is_nail else None,
        "surface": _text(NailSurface) if is_nail else None,
        "bolt_grade": _text(BoltGrade) if FastenerType == "Bolt" else None,
        "producer": producer,
        "product": product,
        "d": float(Diameter),                      # mm
        "ls": float(Length),                       # mm, total length
        "dh": dh,                                  # mm, head diameter; None for dowels
        "predrilled": True if is_dowel else bool(Predrilled),          # dowels: drilled holes
        "ignore_predrill_req": False if is_dowel else bool(IgnorePredrillRequirement),
        "staggered1": bool(Staggered1),
        "staggered2": bool(Staggered2),
        "alpha_screw": float(90.0 if AlphaScrew is None else AlphaScrew),  # deg
    }


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    fastener = TimberFastenerInput(FastenerType, CalculateAsNail, NailShape, NailSurface,
                                        BoltGrade, Producer, Product,
                                        Diameter, Length, HeadDiameter,
                                        Predrilled, IgnorePredrillRequirement,
                                        Staggered1, Staggered2, AlphaScrew)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    fastener = json.dumps(fastener)
