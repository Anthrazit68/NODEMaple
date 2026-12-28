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

# Part of the Grasshopper timber design, NS-EN 1995-1-1 Section 6 (see
# NODEMaple_TimberDesignCheck.py for the overview and the runner).
# Paste the whole file into one GHPython component; name its inputs and
# outputs as listed below.

# ----------------------------------------------------------------------------
# TimberMemberData  (block: Section and material data)
# Any timber member (beam or column): material, section and environment
# (service class, load duration).
# Inputs (item access):
#   grade         : strength class, e.g. "GL 30c", or the full library material
#                   name ("GL 30c / Service class 1 / Short-term")
#   service_class : service class "1" | "2" | "3"
#   load_duration : load duration class "Permanent" ... "Instantaneous"
#   section_name  : section, e.g. "Rectangular / 140x585"
# Output:
#   member        : material and section of the member (JSON text)
# ----------------------------------------------------------------------------
"""
NODEMaple_TimberMemberData

Section and material data block (worksheet page 1):
strength class + service class + load duration compose the library
material name; section name selects the profile.

Value Lists from MaterialDefinitions / TimberClasses /
TimberSections keep the library as single authority.
If grade already contains "/" it is used as the full name.
"""
import json

def _s(v):
    return "" if v is None else str(v).strip()

grade = _s(grade)
service_class = _s(service_class)
load_duration = _s(load_duration)
if "/" in grade or not (grade and service_class and load_duration):
    material_name = grade               # assume full name given
else:
    material_name = "%s / Service class %s / %s" % (
        grade, service_class, load_duration)

member = json.dumps({
    "material_name": material_name,
    "section_name": _s(section_name),
})
