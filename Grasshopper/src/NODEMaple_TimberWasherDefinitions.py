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
NODEMaple Timber Washer Definitions

Lists the washers in the NODEMaple washer database
(NODETimberFastenersWashers, Timber library), as TimberFastenerDefinitions
does for fasteners. The outputs feed value lists for the washer_producer and
washer_product inputs of TimberFastenerWasher. One Maple process reads the
whole database; the filtering happens here.

The database is keyed by bolt diameter -> producer -> product. The washer's
axial capacity N_ax,k (EN 1995-1-1, 8.5.2(3)) comes from the module's N_axk;
it is what a bolt's axial capacity is based on.

Inputs (all optional):
  diameter      : bolt diameter [mm]; optional, empty = all diameters
  producer      : washer producer, e.g. "ROTHOBLAAS"; optional, empty =
                  all producers (narrows products and details)
  maple_version : Maple year, e.g. "2026"; optional, empty = NODEMaple
                  settings file, else newest Maple

Outputs:
  diameters     : bolt diameters [mm] that have washers
  producers     : washer producers for diameter
  products      : washer products for diameter and producer
  details       : one line per washer for diameter and producer:
                  d / producer / product: description, d_int, d_ext, s [mm],
                  N_ax,k [kN], source of the values (ETA, standard or
                  data sheet) if the database has one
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


# One line per washer:
#   W|d|producer|product|description|d_int|d_ext|s|N_axk|source   (mm, kN, no units)
# source (backlog #53): empty with a NODEMaple library that does not have it yet
QUERY = "\n".join([
    "kernelopts(printbytes=false):",
    "interface(prettyprint=0):",
    "uf := e -> evalf(convert(e, 'unit_free')):",
    "one := e -> `if`(type(e, set), op(1, e), e):",
    "W := NODETimberFastenersWashers:",
    "for k in [indices(W:-detailinformation)] do",
    "  try n := uf(W:-N_axk(k[1], k[2], k[3])); catch: n := \"?\"; end try;",
    "  try src := W:-source[op(k)]; catch: src := \"\"; end try;",
    "  if not type(src, string) then src := \"\" end if;",
    '  printf("W|%a|%s|%s|%s|%a|%a|%a|%a|%s\\n", uf(k[1]), k[2], k[3],',
    "         one(W:-detailinformation[op(k)]), uf(one(W:-dint[op(k)])),",
    "         uf(one(W:-dext[op(k)])), uf(one(W:-s[op(k)])), n, src);",
    "end do:",
    "quit:", ""])


def _num(t):
    try:
        return float(t)
    except ValueError:
        return t


def _fmt(v):
    return "%g" % v if isinstance(v, float) else str(v)


def parse_washers(raw):
    """Maple output -> list of washer dicts."""
    rows = []
    for line in raw.splitlines():
        p = line.strip().split("|", 9)
        if p[0] == "W" and len(p) == 10:
            rows.append({"d": _num(p[1]), "producer": p[2], "product": p[3],
                         "description": p[4], "dint": _num(p[5]), "dext": _num(p[6]),
                         "s": _num(p[7]), "N_axk": _num(p[8]),
                         "source": p[9].strip()})
    return rows


def TimberWasherDefinitions(rows, diameter=None, producer=None):
    """Filter the washer rows; returns diameters, producers, products, details."""
    d = None
    if diameter is not None and str(diameter).strip():
        d = float(diameter)
    prod = str(producer).strip() if producer is not None and str(producer).strip() else None
    sel = [r for r in rows if d is None or abs(r["d"] - d) < 1e-6]
    diameters = sorted(set(r["d"] for r in rows))
    producers = sorted(set(r["producer"] for r in sel))
    sel = [r for r in sel if prod is None or r["producer"] == prod]
    products = sorted(set(r["product"] for r in sel))
    sel.sort(key=lambda r: (r["d"], r["producer"], r["product"]))
    details = ["d %s / %s / %s: %s, d_int %s, d_ext %s, s %s mm, N_ax,k %s kN%s"
               % (_fmt(r["d"]), r["producer"], r["product"], r["description"],
                  _fmt(r["dint"]), _fmt(r["dext"]), _fmt(r["s"]),
                  ("%.2f" % r["N_axk"]) if isinstance(r["N_axk"], float) else r["N_axk"],
                  (". Source: " + r["source"]) if r["source"] else "")
               for r in sel]
    return diameters, producers, products, details


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    raw = run_maple_script(QUERY, maple_version)
    washer_rows = parse_washers(raw)
    diameters, producers, products, details = TimberWasherDefinitions(
        washer_rows, diameter, producer)
    debug = "%d washers in the database\n%s" % (len(washer_rows), raw)
