# NODEMaple Developer Notes

Internal notes from the development of the Grasshopper integration. This file is **not** part of the user documentation — see `README.md` for download, installation and usage. It records the decisions and lessons learned while building and debugging the Grasshopper Python components and the Maple library glue, so they survive across development sessions.

Sections:
1. Architectural decisions (the "why" behind the current design)
2. Coding conventions (rules for writing/editing the components)
3. Troubleshooting table (concrete symptoms and fixes)
4. Open items (state at last session)

---

## 1. Architectural decisions

### 1.1 calculatingAllLoadcases flag: single owner

The flag `WhateverYouNeed["calculations"]["calculatingAllLoadcases"]` selects fast batch mode: geometry-dependent routines (`calculateMinimumdistances`, `calculate_n_ef`, plotting ...) are skipped per loadcase; the final full calculation of the active loadcase (`calculateAllLoadcasesCleanup`) repopulates everything.

History (Nov 2026): the flag was written by three independent callers (NODEFunctions.mm driver, NODEStatics.mm, Grasshopper script). An error mid-batch stranded the flag at `true`, which silently skipped the geometry routines even for single-loadcase calculations afterwards — producing empty `calculatedvalues["distance"]` tables and cryptic errors in `calculate_F_90R` ("cannot determine if ... is true or false", "numelems expects indexable").

Rule now: **Main owns the flag.**

- Set from the `action` argument on entry to `Main_EC5_6` (and siblings): `"CalculateAllLoadcases"` -> `true`, everything else -> `false`. Note: `"calculateAllLoadcasesCleanup"` intentionally gets `false`, because the cleanup pass runs the full geometry.
- Body wrapped in `try` / `catch` / `finally`: the `catch` reports and re-raises (alerts in the catch must not swallow errors for the caller), the `finally` resets the flag on every exit path.
- Remaining external writes (Grasshopper script, NODEStatics.mm) are legacy belt-and-braces for old library versions; remove once no deployed library lacks the fix.
- Diagnostic guard in `calculate_F_90R` (per part, inside the Timber loop): if the `distance` entries are unassigned, alert and skip that part. `EC5_814` mirrors this by skipping the utilisation for parts without `h_e` and skipping the NA DE branch — with a fallback so `eta` is never empty (`max(entries(eta))` would throw).

### 1.2 Headless refusal instead of silent defaults

The Grasshopper check component computes on a *fresh cmaple process per run* (no persistent session, no worksheet GUI). Silent fallbacks are therefore dangerous: there is no popup, and a default can change the result. Established rule: **when a loadcase actually triggers a check whose geometry input is unconnected, refuse to run.**

Verified cases that motivated this:

- 6.2.2 on section-height default: eta 0.91 (worksheet, user value) vs 0.36 (headless, default) on Limtreboka example 8.
- 6.3 with zero buckling lengths: k_crit = 1 / k_c = 1 — the only default that is *unconservative*.

Implementation, two layers:

- Pre-run validation with **dispatch-exact** trigger conditions mirrored from `Main_EC5_6`: 6.1.5 = (alpha = 90 deg, F_xd <= 0); 6.2.2 = (0 < alpha < 90 deg, F_xd <= 0, M_yd = M_zd = 0); 6.3 territory = (F_xd <= 0 or any moment).
- Post-run **tripwire**: if an eta record appears for a check whose input was unconnected (codes 615, 622, and the EC5_63-routed 614/616/619/623/624/633), raise. This catches drift between the mirror in the script and the library's actual dispatch.

Consequence: component defaults (Limtreboka example values) exist only as inert scaffolding for non-triggering loadcases and must never be advertised as fallbacks in component docstrings.

### 1.3 write_file semantics (XML export)

`write_file` (formerly `overwrite`, which did NOT control writing):

- `True`: export xml at the end of a successful run, overwriting an existing file of the same name. An existing file is deleted *before* the run, so a failed run cannot leave a stale file looking current.
- `False`: no export at all; `xml_path` optional and unvalidated.

### 1.4 Component naming

- The check component is `NODEMaple_TimberDesignCheck` (formerly "BeamDesignRunner"): it checks all EC5 section 6 members (tension, compression, bending, shear, torsion, special constructions), not only beams.
- `NODEMaple_AngleCompression` (6.2.2) was retired: it was pure plumbing around one number. The check component now takes `h_load_area` directly as a scalar input.
- Component input ports are read **by name** in the scripts; renaming a port means renaming the input parameter on the canvas too.

---

## 2. Coding conventions

### 2.1 Maple script assembly: concatenation only

Script lines for the embedded Maple code are built with **string concatenation only**. Python %-formatting is banned inside the `A(...)` assembly lines: mixing Python format specifiers with Maple `printf` specifiers on one line caused three separate bugs. Every `%` written in a concatenated line reaches Maple exactly as written, single. Exception: lines with no `%` at all may use % formatting.

### 2.2 Headless hardening

- `run_maple_script` kills and reaps the cmaple child on timeout and surfaces the partial output tail in the error (no orphaned processes; diagnosable timeout message).
- Per-loadcase errors are caught inside the Maple batch loop and reported as `ERR|...` lines; a MASTERALARM breaks the loop. The flag `finally` still runs after a break.
- Python-side `finally` resets must themselves be protected: if the kernel died, the reset would raise a second exception masking the first.

### 2.3 Defensive checks where the library validates anyway

Component-level validation beyond what the library does (e.g. rejecting negative geometric values) was deliberately NOT added: the library validates its own input, and the headless run refuses outright when required inputs are missing. Keep validation where the knowledge lives; do not duplicate it into the plumbing.

### 2.4 ASCII-only protocol

The Maple->Python protocol lines (`DBG|`, `REC|`, `ERR|`) are ASCII-only; `mstr()` transliterates Norwegian characters as a safety net. Don't widen the alphabet without updating the parser.

---

## 3. Troubleshooting table (symptoms found during coding)

| Symptom | Cause | Solution |
|---|---|---|
| `format string expected` | Maple `printf` with single quotes | Use double quotes: `printf("VALUE=%a\n", ...)` |
| `string expected for string format` | Using `%s` with non-string values | Use `%a` for numbers/units, `%s` only for strings |
| `reserved word 'if' unexpected` | Missing statement terminator | Add `:` or `;` after every Maple statement |
| `undefined name 'Grasshopper'` | GH1 doesn't auto-inject | Add `import Grasshopper` at top |
| `GH_Path not found` | Wrong namespace | Use `Grasshopper.Kernel.Data.GH_Path` in GH1 |
| Tree outputs `<null>` | Port name mismatch | Ensure variable name = output port name |
| `support_check / buckling / h_load_area: MISSING ...` (run refuses to start) | Refusal by design: a loadcase dispatches to a check whose input is unconnected | Connect the named block/value; or adjust the loadcase so the check is not triggered |
| `dispatch mirror drift ...` (after the run, no outputs) | Tripwire: a check ran although its input was unconnected | Connect the named input; or if the library dispatch changed, update `_triggers_615` / `_triggers_622` / `_needs_buckling` |
| `cmaple did not finish within N s (batch aborted)` | Kernel timeout (default 180 s) or hung Maple process | Increase timeout in `run_maple_script()`; check `maple_version` / `MAPLE` environment variable |
| `ERR\|Main_EC5_6 failed for <lc>: ...` + `failed\|N` in summary | One loadcase errored, the rest ran | Read the error text and the force echo in debug; N loadcases produced no results |
| `saved` output False although the run succeeded | `write_file=False`: no export by design | Set `write_file=True` and connect `xml_path` |
| `name 'h_load_area'/'write_file' is not defined` (red component) | Definition predates the renames | Rename ports: `angle_compression` -> `h_load_area` (plain number); `overwrite` -> `write_file` (`True` now = write at all) |

---

## 4. Open items (state at last session, Nov 2026)

- Steps 3-5 of the flag cleanup landed (guard in calculate_F_90R / EC5_814, alerts, GH-side timeout hardening); external flag writes in NODEStatics.mm still pending removal (step 4).
- Catch-branch behaviour of Main should be exercised deliberately once (provoked MASTERALARM mid-batch) before relying on it in production.
- Post-run tripwire forbidden-code list (614/616/619/623/624/633) derived from Main_EC5_6 routing; verify against actual eta key names emitted by the library once.