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

"""
NODEMaple Timber Shear Connector Definitions

Lists the shear connectors in the NODEMaple databases (Timber library),
as TimberFastenerDefinitions does for fasteners. The outputs feed value
lists for the inputs of TimberShearConnector. One Maple process reads all
three databases; the filtering happens here.

  Sharp Metal   (NODETimberFastenersSharpMetal)    producer -> product
  Split ring    (NODETimberSplitRing)              type -> diameter dc
  Toothed-plate (NODETimberToothedPlateConnectors) sides -> type -> dc

Inputs (all optional; each narrows the lists that depend on it):
  connector_type       : "Sharp Metal" | "Split ring" | "Toothed-plate";
                         optional, empty = details of all three
  sharpmetal_producer  : Sharp Metal producer; optional, narrows
                         sharpmetal_types
  splitring_type       : split ring type; optional, narrows
                         splitring_diameters
  toothedplate_sides   : "1" | "2"; optional, narrows toothedplate_types
                         and toothedplate_diameters
  toothedplate_type    : toothed-plate type, e.g. "C1"; optional, narrows
                         toothedplate_diameters
  maple_version        : Maple year, e.g. "2026"; optional, empty = NODEMaple
                         settings file, else newest Maple

Outputs (named after the TimberShearConnector input they feed):
  connector_types        : the three connector types
  sharpmetal_producers   : -> SharpMetalProducer
  sharpmetal_types       : -> SharpMetalType
  splitring_types        : -> SplitRingType
  splitring_diameters    : -> SplitRingDiameter [mm]
  toothedplate_sides_list: -> ToothedPlateSides
  toothedplate_types     : -> ToothedPlateType
  toothedplate_diameters : -> ToothedPlateDiameter [mm]
  details                : one line per connector of connector_type, narrowed
                           by the inputs above (dimensions in mm, R_v,k in kN)
  debug                  : row counts and the raw Maple output
"""

import os
import subprocess

TYPES = ["Sharp Metal", "Split ring", "Toothed-plate"]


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


# One line per connector (mm, kN, no units):
#   S|withscrew|producer|product|description|serviceclass|width
#   R|type|dc|producer|information|serviceclass|hc|t
#   T|sides|type|dc|producer|information|serviceclass|hc|t|Rvk
QUERY = "\n".join([
    "kernelopts(printbytes=false):",
    "interface(prettyprint=0):",
    "uf := e -> evalf(convert(e, 'unit_free')):",
    "one := e -> `if`(type(e, set), op(1, e), e):",
    "M := NODETimberFastenersSharpMetal:",
    "for k in [indices(M:-detailinformation)] do",
    '  printf("S|%s|%s|%s|%s|%a|%a\\n", k[1], k[2], k[3], one(M:-detailinformation[op(k)]),',
    "         uf(one(M:-serviceclass[op(k)])), uf(one(M:-width[op(k)])));",
    "end do:",
    "R := NODETimberSplitRing:",
    "for k in [indices(R:-producer)] do",
    '  printf("R|%s|%a|%s|%s|%a|%a|%a\\n", k[1], uf(k[2]), one(R:-producer[op(k)]),',
    "         one(R:-information[op(k)]), uf(one(R:-serviceclass[op(k)])),",
    "         uf(one(R:-hc[op(k)])), uf(one(R:-t[op(k)])));",
    "end do:",
    "T := NODETimberToothedPlateConnectors:",
    "for k in [indices(T:-producer)] do",
    '  printf("T|%s|%s|%a|%s|%s|%a|%a|%a|%a\\n", k[1], k[2], uf(k[3]), one(T:-producer[op(k)]),',
    "         one(T:-information[op(k)]), uf(one(T:-serviceclass[op(k)])),",
    "         uf(one(T:-hc[op(k)])), uf(one(T:-t[op(k)])), uf(one(T:-Rvk[op(k)])));",
    "end do:",
    "quit:", ""])


def _num(t):
    try:
        return float(t)
    except ValueError:
        return t


def _fmt(v):
    return "%g" % v if isinstance(v, float) else str(v)


def parse_connectors(raw):
    """Maple output -> {"S": [...], "R": [...], "T": [...]} of row dicts."""
    out = {"S": [], "R": [], "T": []}
    for line in raw.splitlines():
        p = line.strip().split("|")
        if p[0] == "S" and len(p) == 7:
            out["S"].append({"withscrew": p[1], "producer": p[2], "product": p[3],
                             "description": p[4], "serviceclass": _num(p[5]), "width": _num(p[6])})
        elif p[0] == "R" and len(p) == 8:
            out["R"].append({"type": p[1], "dc": _num(p[2]), "producer": p[3],
                             "information": p[4], "serviceclass": _num(p[5]),
                             "hc": _num(p[6]), "t": _num(p[7])})
        elif p[0] == "T" and len(p) == 10:
            out["T"].append({"sides": p[1], "type": p[2], "dc": _num(p[3]), "producer": p[4],
                             "information": p[5], "serviceclass": _num(p[6]),
                             "hc": _num(p[7]), "t": _num(p[8]), "Rvk": _num(p[9])})
    return out


def _natural(s):
    """Sort key: C2 before C10."""
    import re
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", str(s))]


def _txt(v):
    return str(v).strip() if v is not None and str(v).strip() else None


def TimberShearConnectorDefinitions(rows, connector_type=None, sharpmetal_producer=None,
                                    splitring_type=None, toothedplate_sides=None,
                                    toothedplate_type=None):
    """Filter the connector rows; returns a dict of the outputs."""
    ctype = _txt(connector_type)
    if ctype is not None and ctype not in TYPES and ctype != "-":
        raise ValueError("connector_type must be one of %s" % ", ".join(TYPES))
    smp, srt = _txt(sharpmetal_producer), _txt(splitring_type)
    tps, tpt = _txt(toothedplate_sides), _txt(toothedplate_type)
    if tps is not None and tps.endswith(".0"):
        tps = tps[:-2]                                   # 1.0 from a number input

    S = [r for r in rows["S"] if smp is None or r["producer"] == smp]
    R = [r for r in rows["R"] if srt is None or r["type"] == srt]
    T1 = [r for r in rows["T"] if tps is None or r["sides"] == tps]
    T2 = [r for r in T1 if tpt is None or r["type"] == tpt]

    o = {"connector_types": list(TYPES),
         "sharpmetal_producers": sorted(set(r["producer"] for r in rows["S"])),
         "sharpmetal_types": sorted(set(r["product"] for r in S)),
         "splitring_types": sorted(set(r["type"] for r in rows["R"])),
         "splitring_diameters": sorted(set(r["dc"] for r in R)),
         "toothedplate_sides_list": sorted(set(r["sides"] for r in rows["T"])),
         "toothedplate_types": sorted(set(r["type"] for r in T1), key=_natural),
         "toothedplate_diameters": sorted(set(r["dc"] for r in T2))}

    details = []
    if ctype in (None, "Sharp Metal"):
        seen = set()                                     # same product with and without screw
        for r in sorted(S, key=lambda r: (r["producer"], r["product"])):
            if (r["producer"], r["product"]) in seen:
                continue
            seen.add((r["producer"], r["product"]))
            details.append("Sharp Metal / %s / %s: %s, width %s mm, service class <= %s"
                           % (r["producer"], r["product"], r["description"],
                              _fmt(r["width"]), _fmt(r["serviceclass"])))
    if ctype in (None, "Split ring"):
        for r in sorted(R, key=lambda r: (r["type"], r["dc"])):
            details.append("Split ring / %s / dc %s: %s (%s), hc %s, t %s mm, service class <= %s"
                           % (r["type"], _fmt(r["dc"]), r["information"], r["producer"],
                              _fmt(r["hc"]), _fmt(r["t"]), _fmt(r["serviceclass"])))
    if ctype in (None, "Toothed-plate"):
        for r in sorted(T2, key=lambda r: (r["sides"], _natural(r["type"]), r["dc"])):
            details.append("Toothed-plate / %s-sided / %s / dc %s: %s (%s), hc %s, t %s mm, "
                           "R_v,k %s kN, service class <= %s"
                           % (r["sides"], r["type"], _fmt(r["dc"]), r["information"], r["producer"],
                              _fmt(r["hc"]), _fmt(r["t"]), _fmt(r["Rvk"]), _fmt(r["serviceclass"])))
    o["details"] = details
    return o


# --- Grasshopper: run the component (inputs/outputs named as above) ---
if "ghenv" in globals():
    raw = run_maple_script(QUERY, maple_version)
    connector_rows = parse_connectors(raw)
    _o = TimberShearConnectorDefinitions(connector_rows, connector_type, sharpmetal_producer,
                                         splitring_type, toothedplate_sides, toothedplate_type)
    connector_types = _o["connector_types"]
    sharpmetal_producers = _o["sharpmetal_producers"]
    sharpmetal_types = _o["sharpmetal_types"]
    splitring_types = _o["splitring_types"]
    splitring_diameters = _o["splitring_diameters"]
    toothedplate_sides_list = _o["toothedplate_sides_list"]
    toothedplate_types = _o["toothedplate_types"]
    toothedplate_diameters = _o["toothedplate_diameters"]
    details = _o["details"]
    debug = "rows: Sharp Metal %d, Split ring %d, Toothed-plate %d\n%s" % (
        len(connector_rows["S"]), len(connector_rows["R"]), len(connector_rows["T"]), raw)
