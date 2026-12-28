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
# ProjectParameters  (block: Project)
# Inputs (item access, text):
#   project_number  : project number
#   project_title   : project title
#   client          : client
#   position_number : position number of the calculation
#   position_text   : position title of the calculation
#   generation      : Eurocode generation, optional; empty = 1 (1st generation)
#   national_annex  : national annex, optional; empty = NO (Norway)
#                     (NODEMaple 1st generation supports only 1 / NO; other
#                     combinations are refused by the calculation)
# Output:
#   project         : project data (JSON text)
# Also used by NODEMaple_TimberFastenerDesign. Norwegian and German letters
# are transliterated to ASCII for the Maple pipe protocol.
# ----------------------------------------------------------------------------
"""
NODEMaple_ProjectParameters

Project/position metadata -> JSON for the runner input "project".
"""
import json

TRANSLATE = {
    "å": "a", "ø": "o", "æ": "ae", "Å": "A", "Ø": "O", "Æ": "AE",
    "ä": "a", "ö": "o", "ü": "u", "Ä": "A", "Ö": "O", "Ü": "U",
    "é": "e", "è": "e", "ê": "e", "É": "E",
    "ñ": "n", "Ñ": "N", "ç": "c", "Ç": "C",
}

def ascii_safe(s):
    return "".join(TRANSLATE.get(ch, ch) for ch in s)

def _s(v):
    return "" if v is None else ascii_safe(str(v).strip())

def _generation(v):
    """1, 1.0 or "1" -> "1"."""
    s = _s(v)
    return s[:-2] if s.endswith(".0") else s

project = json.dumps({
    "project_number": _s(project_number),
    "project_title": _s(project_title),
    "client": _s(client),
    "position_number": _s(position_number),
    "position_text": _s(position_text),
    # inputs may be missing on components made before they existed
    "generation": _generation(globals().get("generation")) or "1",
    "national_annex": _s(globals().get("national_annex")).upper() or "NO",
})
