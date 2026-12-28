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
# 4. TimberFastenerInput  (block: Fasteners - core fastener only)
#    Input order as in the Maple sheet (type - diameter - producer - product -
#    length - head diameter), with the diameter after producer and product.
# Inputs:
#   fastener_type               : "Bolt" | "Dowel" | "Nail" | "Screw"
#   producer                    : fastener producer, as in the catalogue; may stay
#                                 empty when product is given as "producer@product"
#   product                     : fastener product, as in the catalogue, or the
#                                 "producer@product" text of the fastener value lists
#   diameter                    : fastener diameter d [mm]
#   length                      : total length of the fastener ls [mm]
#   head_diameter               : head diameter of the fastener dh [mm]; required
#                                 except for dowels (ignored there)
#   bolt_grade                  : bolt grade, e.g. "8.8" (list: BoltGradeDefinitions);
#                                 required for ISO 4014 bolts (their strength comes
#                                 from the grade), ignored for other fasteners;
#                                 optional otherwise, empty = none
#   nail_shape                  : nail shape; nails only, ignored otherwise;
#                                 optional, empty = none
#   nail_surface                : nail surface; nails only, ignored otherwise;
#                                 optional, empty = none
#   calculate_as_nail           : calculate the fastener as a nail (bool);
#                                 optional, default False
#   predrilled                  : predrilled holes (bool); dowels are always
#                                 predrilled; optional, default False
#   ignore_predrill_requirement : ignore the predrilling requirement (bool); not
#                                 used for dowels; optional, default False
#   staggered1                  : fasteners staggered in member 1 (bool);
#                                 optional, default False
#   staggered2                  : fasteners staggered in member 2 (bool);
#                                 optional, default False
#   alpha_screw                 : angle between screw axis and grain [deg];
#                                 optional, default 90
# Output:
#   fastener                    : fastener (JSON text)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberFastenerInput(fastener_type, producer, product, diameter, length,
                        head_diameter=None, bolt_grade=None,
                        nail_shape=None, nail_surface=None,
                        calculate_as_nail=None, predrilled=None,
                        ignore_predrill_requirement=None,
                        staggered1=None, staggered2=None, alpha_screw=None):
    def _text(v):                              # unconnected -> None, not "None"
        s = "" if v is None else str(v).strip()
        return s or None

    if _text(fastener_type) is None:
        _fail("fastener_type is required")
    if fastener_type not in ("Bolt", "Dowel", "Nail", "Screw"):
        _fail("fastener_type must be Bolt/Dowel/Nail/Screw, got %r" % fastener_type)
    producer, product_ = _text(producer), _text(product)
    if product_ is None:
        _fail("product is required")
    if "@" in product_:                        # "producer@product" from the value lists
        p_prod, product_ = product_.split("@", 1)
        if producer and producer != p_prod:
            _fail("product %r belongs to producer %r, not %r" % (product, p_prod, producer))
        producer = producer or p_prod
    if not producer:
        _fail("producer is required (or give product as \"producer@product\")")
    for name, v in (("diameter", diameter), ("length", length)):
        if v is None:
            _fail("%s is required" % name)
    if fastener_type == "Dowel":
        dh = None                              # a dowel has no head
    elif head_diameter is None:
        _fail("head_diameter is required for a %s" % fastener_type.lower())
    else:
        dh = float(head_diameter)
    is_nail, is_dowel = fastener_type == "Nail", fastener_type == "Dowel"
    return {
        "_type": "fastener",
        "type": fastener_type,
        "calculate_as_nail": bool(calculate_as_nail),
        # fields of other fastener types stay undefined, as in the sheet
        "shape": _text(nail_shape) if is_nail else None,
        "surface": _text(nail_surface) if is_nail else None,
        "bolt_grade": _text(bolt_grade) if fastener_type == "Bolt" else None,
        "producer": producer,
        "product": product_,
        "d": float(diameter),                      # mm
        "ls": float(length),                       # mm, total length
        "dh": dh,                                  # mm, head diameter; None for dowels
        "predrilled": True if is_dowel else bool(predrilled),          # dowels: drilled holes
        "ignore_predrill_req": False if is_dowel else bool(ignore_predrill_requirement),
        "staggered1": bool(staggered1),
        "staggered2": bool(staggered2),
        "alpha_screw": float(90.0 if alpha_screw is None else alpha_screw),  # deg
    }


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    fastener = TimberFastenerInput(fastener_type, producer, product, diameter, length,
                                   head_diameter, bolt_grade,
                                   nail_shape, nail_surface, calculate_as_nail,
                                   predrilled, ignore_predrill_requirement,
                                   staggered1, staggered2, alpha_screw)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    fastener = json.dumps(fastener)
