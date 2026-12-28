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

# Part of the Grasshopper beam-with-opening design (see
# NODEMaple_TimberBeamOpeningDesign.py for the overview and the runner).
# Paste the whole file into one GHPython component; name its inputs and
# outputs as listed below (all Item Access).

# ----------------------------------------------------------------------------
# TimberBeamOpening  (block: Opening) - geometry and reinforcement
#    Distances are clear distances from the edge of the opening.
# Inputs:
#   opening_type       : "circular" | "rectangular"
#   width              : width of the opening a along the grain [mm];
#                        circular: the diameter
#   height             : height of the opening h_d [mm]; required for
#                        rectangular, ignored for circular (= width)
#   distance_end       : l_v, distance to the end of the beam [mm]
#   distance_support   : l_A, distance to the centre of the support [mm]
#   corner_radius      : corner radius r [mm], at least 15; required for
#                        rectangular, ignored for circular
#   distance_next      : l_z, distance to the next opening [mm]; optional,
#                        default 0 (= no other opening)
#   eccentricity       : e, offset of the opening centre from the beam axis,
#                        positive upwards [mm]; optional, default 0
#   reinforcement      : "-" (none) | "interior" (screws); optional, default "-"
#   screw_position     : side the screws are driven from: "Bottom / Top" |
#                        "Bottom" | "Top"; optional, default "Bottom / Top";
#                        ignored without reinforcement
#   number_of_screws   : screws side by side across the beam width, on each
#                        side of the opening; optional, default 1; ignored
#                        without reinforcement
# Output:
#   opening            : opening (JSON text)
# ----------------------------------------------------------------------------
def _fail(msg):
    import Grasshopper as gh
    ghenv.Component.AddRuntimeMessage(gh.Kernel.GH_RuntimeMessageLevel.Error, msg)
    raise ValueError(msg)


def TimberBeamOpening(opening_type, width, height, distance_end, distance_support,
                      corner_radius=None, distance_next=None, eccentricity=None,
                      reinforcement=None, screw_position=None, number_of_screws=None):
    def text(v, default=""):                   # unconnected arrives as None
        s = "" if v is None else str(v).strip()
        return s or default

    def number(name, v, default=None):
        if v is None:
            if default is None:
                _fail("%s is required" % name)
            return default
        return float(v)

    kind = text(opening_type).lower()
    if not kind:
        _fail("opening_type is required")
    if kind not in ("circular", "rectangular"):
        _fail("opening_type must be circular or rectangular, got %r" % opening_type)
    a = number("width", width)
    if kind == "circular":
        hd, r = a, 0.0
    else:
        hd = number("height (rectangular opening)", height)
        r = number("corner_radius (rectangular opening)", corner_radius)
    if a <= 0 or hd <= 0:
        _fail("width and height of the opening must be positive")
    reinf = text(reinforcement, "-").lower()
    if reinf not in ("-", "interior"):
        _fail("reinforcement must be \"-\" or \"interior\" (screws), got %r; "
              "exterior plates are not implemented" % reinforcement)
    pos = text(screw_position, "Bottom / Top")
    if pos not in ("Bottom / Top", "Bottom", "Top"):
        _fail("screw_position must be Bottom / Top, Bottom or Top, got %r" % screw_position)
    n = number("number_of_screws", number_of_screws, 1.0)
    if n != int(n) or n < 1:
        _fail("number_of_screws must be a whole number of at least 1, got %r" % number_of_screws)
    return {
        "_type": "opening",
        "openingtype": kind,
        "a": a, "hd": hd, "r": r,                                      # mm
        "e": number("eccentricity", eccentricity, 0.0),                # mm
        "lv": number("distance_end", distance_end),                    # mm
        "lA": number("distance_support", distance_support),            # mm
        "lz": number("distance_next", distance_next, 0.0),             # mm
        "reinforcement": reinf,
        "screwposition": pos,
        "number_of_screws": int(n),
    }


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    opening = TimberBeamOpening(opening_type, width, height, distance_end,
                                distance_support, corner_radius, distance_next,
                                eccentricity, reinforcement, screw_position,
                                number_of_screws)
    # JSON text: Grasshopper would show a Python dict as its keys only
    import json
    opening = json.dumps(opening)
