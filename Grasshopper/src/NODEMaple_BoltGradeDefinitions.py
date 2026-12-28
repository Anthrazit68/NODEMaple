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

"""
NODEMaple Bolt Grade Definitions

Lists the bolt grades in the NODEMaple bolt database (NODESteelbolts, Steel
library), as TimberFastenerDefinitions does for fasteners. The bolt_grades
output feeds a value list for the bolt_grade input of TimberFastenerInput,
which ISO 4014 bolts need, as the "bolt grade" box in the Maple sheet: the
fastener database holds no strength for them, f_u,k comes from the grade.

Per grade: f_u,b (the f_u,k of EN 1995-1-1, 8.5.1.1(2)), and with a diameter
the tensile capacity F_t,Rk = f_u,b * A_s of that bolt size.

Inputs (all optional):
  diameter      : bolt diameter [mm]; optional, empty = no F_t,Rk in details
  maple_version : Maple year, e.g. "2026"; optional, empty = NODEMaple
                  settings file, else newest Maple

Outputs:
  bolt_grades   : bolt grades, e.g. "4.6", "8.8", "10.9" (stainless "50",
                  "70", "80", "100")
  details       : one line per grade: f_u,b [N/mm2], with a diameter also
                  A_s [mm2] and F_t,Rk [kN] of bolt size M<diameter>
  debug         : row count and the raw Maple output
"""

import os
import subprocess


def _maple_root(maple_version):
    """Maple installation to start (backlog #17): the maple_version input if
    connected, else "maple_version" in the NODEMaple settings file
    %APPDATA%\\NODEMaple\\settings.json, else the newest installed Maple.
    The MAPLE environment variable is not used: set to another version it
    mixes Maple versions. The started cmaple gets a matching MAPLE."""
    import glob, json
    v = "" if maple_version is None else str(maple_version).strip()
    src = "maple_version input"
    if not v:
        path = os.path.join(os.environ.get("APPDATA", ""), "NODEMaple", "settings.json")
        try:
            with open(path, encoding="utf-8-sig") as fh:
                v = str(json.load(fh).get("maple_version", "")).strip()
            src = "settings file " + path
        except (OSError, ValueError, AttributeError):
            v = ""
    if v:
        root = os.path.join(r"C:\Program Files", "Maple %s" % v)
        if not os.path.isfile(os.path.join(root, "bin.X86_64_WINDOWS", "cmaple.exe")):
            raise RuntimeError("Maple %s (from %s) is not installed: %s" % (v, src, root))
        return root
    found = sorted(glob.glob(r"C:\Program Files\Maple *\bin.X86_64_WINDOWS\cmaple.exe"))
    if not found:
        raise RuntimeError("No Maple installation found under C:\\Program Files")
    return os.path.dirname(os.path.dirname(found[-1]))


def run_maple_script(script, maple_version=None, timeout=60):
    """Run a Maple script in a fresh cmaple process and return its output."""
    root = _maple_root(maple_version)
    bindir = os.path.join(root, "bin.X86_64_WINDOWS")
    env = dict(os.environ)
    env["MAPLE"] = root
    env["PATH"] = bindir + os.pathsep + env.get("PATH", "")
    proc = subprocess.Popen([os.path.join(bindir, "cmaple.exe"), "-q"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, cwd=bindir, env=env,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        out, _ = proc.communicate(input=script, timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, _ = proc.communicate()
        raise RuntimeError("cmaple did not finish within %s s" % timeout)
    return out


# One line per grade and per bolt size (N/mm2, mm2, no units):
#   G|grade|f_ub      A|size|A_s
QUERY = "\n".join([
    "kernelopts(printbytes=false):",
    "interface(prettyprint=0):",
    "uf := e -> evalf(convert(e, 'unit_free')):",
    "B := NODESteelbolts:",
    "for g in B:-boltgrades do",
    '  printf("G|%s|%a\\n", g, uf(B:-f_ub[g]));',
    "end do:",
    "for m in [indices(B:-As_nom, 'nolist')] do",
    '  printf("A|%s|%a\\n", m, uf(B:-As_nom[m]));',
    "end do:",
    "quit:", ""])


def _num(t):
    try:
        return float(t)
    except ValueError:
        return t


def _fmt(v):
    return "%g" % v if isinstance(v, float) else str(v)


def parse_bolts(raw):
    """Maple output -> (grades: [(grade, f_ub)], sizes: {"M12": A_s})."""
    grades, sizes = [], {}
    for line in raw.splitlines():
        p = line.strip().split("|")
        if p[0] == "G" and len(p) == 3:
            grades.append((p[1], _num(p[2])))
        elif p[0] == "A" and len(p) == 3:
            sizes[p[1]] = _num(p[2])
    return grades, sizes


def BoltGradeDefinitions(grades, sizes, diameter=None):
    """Returns bolt_grades and details; F_t,Rk only with a diameter."""
    size = None
    if diameter is not None and str(diameter).strip():
        size = "M%d" % round(float(diameter))
        if size not in sizes:
            raise ValueError("no bolt size %s in the bolt database (sizes: %s)"
                             % (size, ", ".join(sorted(sizes, key=lambda s: float(s[1:])))))
    bolt_grades = [g for g, _ in grades]
    details = []
    for g, fub in grades:
        line = "%s: f_u,b %s N/mm2" % (g, _fmt(fub))
        if size is not None:
            As = sizes[size]
            line += ", %s A_s %s mm2, F_t,Rk %.2f kN" % (size, _fmt(As), fub * As / 1000.0)
        details.append(line)
    return bolt_grades, details


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    raw = run_maple_script(QUERY, maple_version)
    bolt_rows, bolt_sizes = parse_bolts(raw)
    bolt_grades, details = BoltGradeDefinitions(bolt_rows, bolt_sizes, diameter)
    debug = "%d bolt grades, %d bolt sizes in the database\n%s" % (
        len(bolt_rows), len(bolt_sizes), raw)
