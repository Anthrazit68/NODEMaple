# NODEMaple Architecture Contract & Release Policy

**Status:** Adopted — supersedes ad-hoc patching practice
**Applies to:** All NODEMaple calculation libraries, sheets, and Grasshopper components
**Origin:** EC5-8 headless campaign, December 2026 — see "Case evidence" below

---

## 1. The Problem This Contract Kills

Every calculation library currently mixes computation with GUI access at
statement level. Symptoms observed in the EC5-8 campaign (all reproducible,
all cost at least one day each):

| Incident | Failure mode |
|---|---|
| `Main_EC5_8` bare `SetProperty` x3 | Headless run dies before any check |
| `calculate_t_total` GUI write mid-proc | Computed `t_total` discarded on headless crash — downstream cascade across 3 procs |
| `GetPointlist` pure GUI reader | Cannot run headlessly at all; needed a parallel branch |
| `calculate_a` returns `annotations` | **Essential distance computation lives inside a graphics routine**; skipping `PlotResults` starves `EC5_62net` |
| `calculate_F_axR` ~12 bare `WriteValueToComponent` calls | Headless crash masked by poisoned exception formatting |
| `EnableComponentsmaxF` | Fossil module-local served from stale `.mla`; no source, one caller — deleted |

**Root cause, one sentence:** presentation and computation are interleaved,
so the code works only in the exact environment it grew up in.

**The law, one sentence:** *computation libraries may never touch
DocumentTools, GUI components, or plotting; all GUI interaction lives in one
presentation layer.*

---

## 2. Layer Model

Four layers, strictly downward-calling:

```
┌─────────────────────────────────────────────┐
│ 4. TRANSPORT  (GHPython components)          │  XMLRunner, TimberDesignCheck,
│  fresh cmaple, REC protocol, GH data trees   │  TimberFastenerDesign
├─────────────────────────────────────────────┤
│ 3. BRIDGE     (NODEBridge, Utils)            │  headless session, XML import,
│  one fresh cmaple per run                    │  loadcase loop, REC output
├─────────────────────────────────────────────┤
│ 2. PRESENTATION (NODEPresentation — NEW)     │  ALL SetProperty/GetProperty/
│  renders state; reads user intent             │  ComponentExists/textplot/
│                                              │  PlotResults/alert rendering
├─────────────────────────────────────────────┤
│ 1. CORE       (NODETimberEN1995,             │  pure calculation on
│  NODEFastenerPattern, NODEXML,               │  WhateverYouNeed tables;
│  NODEFunctions, NODESteelEN1993 ...)          │  deterministic, headless-safe
└─────────────────────────────────────────────┘
```

### 2.1 Core rules (the "may not" list)

CORE code MAY NOT contain:

- `SetProperty`, `GetProperty` (DocumentTools in any form)
- `ComponentExists` (its presence means the layer boundary is wrong)
- `plots:-textplot`, `geometry:-segment(...'color'...)`, annotation building
- GUI naming knowledge (component name strings like `"TextArea_k_rho1"`)

CORE code MAY:

- read and write `WhateverYouNeed["calculatedvalues"]`,
  `["results"]`, `["structure"]` tables freely
- call `Alert(msg, warnings, level)` — **but** `Alert` writes to the
  warnings table only; the table is *rendered* later by PRESENTATION
- emit report *data* (values, used codes, descriptions) into
  `results["usedcode"]` / `["usedcodeDescription"]` / `["comments"]`,
  which PRESENTATION displays

### 2.2 Presentation rules (the "single owner" list)

NODEPresentation (new module) OWNS, and nothing else may call directly:

- `WriteValueToComponent`, `EnableComponents*`, `SetComponentsCriticalLoadcase`
- `HighlightResults`, `Write_eta`, `PrintAlert`, `PrintMinimumdistance`
- `SetCombo*`, `SetVisibility*` family (incl. `SetVisibilityTimberCut`)
- Annotation/textplot assembly, `Segment2Arrow`
- `PlotResults` (stays in NODEFastenerPattern? No — it is presentation;
  move it or register it as a presentation callback)

PRESENTATION reads **only** from `WhateverYouNeed` — never recomputes.

Every PRESENTATION proc must be safe in BOTH environments by construction:
top-of-proc guard `if suppress_gui or headless then return end if` —
one guard per proc, not per call site.

### 2.3 Compute/render split pattern

Any proc that currently computes AND draws becomes two procs:

```maple
# CORE: pure, headless-safe, writes calculatedvalues/results
calculate_a_compute := proc() ... end proc:

# PRESENTATION: consumes what compute produced
calculate_a_render := proc() ... end proc:
```

Interactive callers run both (compute → render). Headless/bridge callers
run compute only. **Storage order is law:** compute → persist to
WhateverYouNeed → render. No proc may persist AFTER a GUI call
(the `calculate_t_total` lesson: a crashed render must never discard
computed results).

---

### 2.4 Grasshopper component conventions

- Input and output variable names are snake_case (`washer_producer`,
  `maple_version`), never PascalCase. Eurocode symbols keep their notation
  (`F_axd`, `M_yd`, `f_814`), as on LoadDefinition. An input and an output
  of the same component may not share a name.
- The input documentation in the script header marks every optional input
  with "optional, default …" (or "optional, empty = …"); required inputs
  carry no mark. Required inputs are listed and placed on the component
  before the optional ones. A component may keep the input order of its
  Maple sheet block instead (TimberFastenerPattern); its header says so.
- Outputs of the runners (TimberDesignCheck, TimberFastenerDesign,
  TimberBeamOpeningDesign, XMLRunner) are listed and placed in three groups:
  results from overview to detail (`eta_max`, `governing_loadcase`,
  `governing_code`, `loadcase_list`, `etamax_tree`, `code_tree`, `eta_tree`,
  `check_tree`), additional information (`buildup`, `distance_...`), and the
  calculation itself (`error`, `warnings`, `saved`, `versions`, `debug`). A
  runner leaves out what it does not have. Outputs are found by name, so the
  order has no effect on the script.
- A missing required input stops the component with an error that names the
  input. Optional inputs fall back to their documented default.
- Connection loads (sheet, XML, Grasshopper) are the forces and the moment
  acting on the connection at the load centre, in global axes: x to the
  right, y up, M counterclockwise positive (`F_hd` > 0 to the right, `F_vd`
  > 0 upwards). They are not internal forces N(x), V(x), M(x): the two sides
  of a cut get the same internal force in opposite directions (NTNU C3
  left/right).

## 3. Enforcement (mechanical, in the build)

**Build gate (add to the library build script, e.g.
`NODELibrary.Timber.maple` runner):** grep the CORE sources; a hit fails
the build:

```
FORBIDDEN = SetProperty | GetProperty | DocumentTools |
            ComponentExists | textplot
FILES    = Timber/NODETimberEN1995.mm
           Timber/NODEFastenerPattern.mm
           Timber/NODEXML.mm        (already compliant)
           Common/NODEFunctions.mm  (after WriteValueToComponent moves out)
```

(Exact paths adjusted to tree layout. Exceptions require a dated comment
`# LAYER-DEBT: migration ticket #N` — visible debt, not silence.)

**Deployment ritual (never again debug source-vs-mla drift):**

1. patch source → 2. `savelib` rebuild → 3. `showstat` the patched proc
   (or behavioral probe for module-locals) → 4. probe → 5. runner.

**Fossil check (quarterly or after any library-tree surgery):** for each
library, `members(<Module>)` in a fresh cmaple vs. the source's proc list.
Any built member without a source home gets deleted and rebuilt, not
tolerated (the `EnableComponentsmaxF` lesson).

---

## 4. Migration Backlog

Priority = unblocks C1 first, then debt by blast radius. Acceptance for
EVERY item: probe v5 green + C1 headless baselines to the digit
(812 ≈ 1.8115, 62net ≈ 1.4927, loadcase 13 governing; 62net was 1.5291
before #23 and #25) + the other timber examples unchanged (29 in total).

**Order after the 2026-12-13 C1 probe:** 3 → 5 → 6 → 4, then the rest. Since items 3 and 5
(2026-12-13) the C1 baseline runs headless through the XML runner (`Main_EC5_8("calculation")`
per loadcase): 812 = 1.8115, 62net = 1.5291, loadcase 13 (62net is 1.4927 since #23 and #25). Since item 6 the geometry and
a-distances are calculated in CORE (`CalculateConnectionGeometry`), so direct callers get
them too; the probe (`docs/EC5-8 Headless Staged Probe.txt`, v5) is all green.

| # | Item | Action | Blocks | Status |
|---|---|---|---|---|
| 1 | `calculate_a` | Split compute/render; headless/bridge calls compute | **C1 / EC5_62net** | Done 2026-12-12 (`032a363`) |
| 2 | `WriteValueToComponent` | Move to NODEPresentation w/ environment guard; keep signature — all callers inherit safety at once | **C1 / calculate_F_axR** | Done 2026-12-13 (merged `42f938b`) |
| 3 | `fastenervalues` init + catalogue lookup | New CORE `LookupFastenervalues` / `InitFastenervalues` (split out of the GUI reader `ReadComponentsSpecific_fastener`); `Main_EC5_8` calls `InitFastenervalues`; storage order fixed in `calculate_t` and `calculate_F_axR`. Original item ("trace `calculate_F_axR` hazard"): root cause was the missing `fastenervalues` table headless, not GUI writes | **C1 / EC5_812** | Done 2026-12-13 (merged `b8e3a70`) |
| 4 | `EC5_62net` combo read | The guard + `"f t,0,d"` default already existed. Real gap: the tension/compression choice lived only in the sheet's ComboBox, so XML files and headless runs lost it. Now stored in `structure["connection"]["Anet_pargrain1/2"]` (sheet read and restore, XML attribute, bridge); `EC5_62net` reads it and records a warning when it falls back to tension | C1 | Done 2026-12-13 (`mig/4-62net-combo`) |
| 5 | GUI writes inside eta checks (`EC5_812` result loop, `HighlightResults` x6 in `Main_EC5_8`, similar in other checks) | Move to NODEPresentation / guard with `GuiActive()`; check returns eta first, renders after | **C1 / EC5_812** | Done 2026-12-13 (`mig/5-eta-check-gui`): `EC5_812` stores the critical fastener, `EC5_812_render` draws it; `HighlightResults` and `PrintMinimumdistance` colours guarded. C1 runs headless through `Main_EC5_8` |
| 6 | Headless geometry: `GetPointlist` + connection geometry built outside `PlotResults` | Promote headless table-reader to `ReadPattern(structure)` (CORE); build `graphicsElements` (fastener points, boundary lines) in CORE, so `calculate_a_compute` runs before `calculate_n_ef` without the plotting step. Since #5 the full single-loadcase run (`Main_EC5_8("calculation")`) is correct headless, because `PlotResults` runs `calculate_a_compute` and only skips drawing. Still wrong without #6: "Calculate all loadcases" (skips `PlotResults`) and direct callers such as the probe (EC5_812 = 1.278 instead of 1.8115) | batch mode, layering | Done 2026-12-13 (`mig/6-headless-geometry`): CORE `BuildConnectionGeometry` + exported `CalculateConnectionGeometry` (geometry, a-distances) run in `Main_EC5_8` for a single loadcase; `PlotResults(..., prebuilt = true)` only draws. "Calculate all loadcases" (and the Grasshopper bridge) keeps all geometry-dependent values of the last single calculation, as before (the geometry does not depend on the loadcase). Probe v5 green (812 = 1.8115, 62net = 1.5291) |
| 7 | `calculate_t_total` + kin | Move all stores above render blocks (law §2.3). Done for `calculate_t_total`, `calculate_F_90R`, `EC5_62net` (Anet/Inet), `calculate_F_vR`, `calculate_k_64`, `calculate_f_hk` and `CalculateForcesInConnection`; `calculate_t` and `calculate_F_axR` were done in #3 | robustness | Done |
| 8 | `Alert` | Confirm/ensure warnings-table-only; move rendering out. `Alert` now only records (levels 2-5 and negative levels, also with `suppress_gui`); popup and `TextArea_warnings` moved to `NODEPresentation:-RenderAlert` / `RenderWarnings`; `PrintAlert` is a forwarder | robustness | Done |
| 9 | `checkAnchorageLength` | Verify export home + qualify call in Main. It had no home: removed in bf7dfa9 (2024-09), its 8.3.1.2 checks live in `calculate_t`; the call in `Main_EC5_8` (a silent no-op) is removed. Same for `StoreSettings` after XML import (never defined). Two `Alert` calls with misplaced parentheses fixed (`calculate_t`, `calculate_F_vR`). The bridge hooks `CollectEtaAndCodes`, `RegisterMembers_EC5_8`, `BuildFastenerPatterns_EC5_8` are undefined but guarded by `RequireAssigned` (item 11) | hygiene | Done |
| 10 | EC5-6 equivalents | Audit Main_EC5_6 chain for same diseases (it works, but likely only by guards) | ULS robustness | Done: the 6.x checks were already guarded. Fixed: k_64 factors computed in Main_EC5_6 (before only in the GUI reader, missing headless and stale after a material change; runner workaround removed), the three envelope greyouts guarded, DEBUG() removed. Left as is: GUI-only SetComboBox* procedures in EC5_general (layering, not a bug) |
| 11 | `NODEBridge` consolidation | Merge fastener + future beam bridge into one Grasshopper-facing module | structure | 11a done: `NODEBridge` (Utils) with Session, ImportXML, RunLoadcases, ExportXML, RunXML; XML runner reduced to one RunXML call; governing check on equal etas = alphabetically first code. 11b done: TimberDesignCheck onto NODEBridge (Session, SetMember, RunLoadcases, ExportXML; 6.4 workaround removed; check codes now without Maple quotes). 11c done: the fastener runner writes the plain Grasshopper values as a NODEMaple XML file and runs it through NODEBridge:-RunXML (validated: C1 rebuilt from plain values = C1 file, 28 of 28 values); TimberMemberData takes the member outline (lengths, cuts, angles - calculation input); steel members refused until a steel example is validated; NODEFastenerBridge.mm and its three never-written hooks removed. Status: Done |
| 12 | Eurocode generation | All procedures are written for the 1st generation Eurocodes. Add a generation setting (1st / 2nd) to the sheets, the calculation data (`WhateverYouNeed`) and the XML files; files without it are read as 1st generation, so existing files stay valid. First step: inventory which procedures and data are generation-specific. CORE procedures receive the setting and refuse unsupported combinations with an `Alert` instead of calculating silently with 1st generation rules. Deferred to this item: exterior reinforcement of beam openings with glued plates (Limtreboka 18.2), see #26 | 2nd generation Eurocodes | In progress; design below. The setting exists since 2026-12-27 (XML, sheets, Grasshopper), only generation 1 is accepted. The `generation` setting comes in COP-9; the 2nd generation procedures are implemented in COP-10, after the merge with `main` |
| 13 | National annex | Procedures and data are implemented for the Norwegian annex (NA), mixed with general EN content. Add a national annex setting, as for item 12 (sheets, calculation data, XML; files without it are read as Norwegian). First step: classify procedures and data into EN-general and annex-specific (nationally determined parameters, NA-only clauses such as the `8.1.4 NA DE` option), then collect the annex-specific values in the sheet `national annex` of `Materialdata.xlsx`, sorted by Eurocode (decision 2026-12-27). Unsupported annexes are refused with an `Alert` | other national annexes | In progress; design below. Step 1 done 2026-12-27: the libraries read the values from the sheet. Step 2 done 2026-12-27: the settings, with refusal of unsupported combinations. Step 3 done 2026-12-27: shown in the sheets, in Grasshopper and in the results. Further annexes when needed |
| 14 | README download section | `README.md` (Download) still calls Codeberg the original and GitHub the mirror. Update to the setup in §5.1: GitHub = development (all branches), Codeberg = releases (`main` and tags); no mirror between them | user information | Done (`docs/14-readme-servers`); also: Grasshopper section uses the settings file from #17 instead of `MAPLE`, all four example files listed |
| 15 | Stale values of disabled fields | The sheet readers take values from fields that are disabled for the current choice, so the calculation data and the XML export keep values of an earlier calculation. Example: a dowel exports `fastener_dh = 5 mm`, left over from a previous screw (`ReadComponentsSpecific_fastener`, NODETimberLibrary.mm, reads `TextArea_fastener_dh` without checking `enabled`). Fix: read a value only when its field applies, otherwise leave it undefined (as `boltgrade` already does), and write undefined values as `false` in the XML. First step: inventory of all readers for the same pattern (fastener, washer, shear connector, connection, Section 6). Check that no calculation path uses such a value; the committed C1 example also carries a stale `fastener_dh = 16 mm` and is re-exported afterwards | data correctness | Done 2026-12-25: `fastener_dh` is read only when its field is enabled, disabled cut fields are written as `false`; the 5 affected example files (ECS Parallel 01, B23, NTNU C1, C2, C4) are corrected and give identical results. Not changed: 6.5.2 notch values, opening values and the steel grade/thickness class are read without a check, but they are used only when they apply |
| 16 | Geometry point named `O` | `PlotResults`/geometry build (NODEFastenerPattern.mm) assigns the connection origin to the global name `O`, which Maple protects (order term). Every Section 8 run prints "Warning, a geometry object has been assigned to the protected name O ... may break Maple functionality" - seen in Maple 2026.2 and 2027.0 Beta 1, results unaffected. Rename the point (e.g. `Origin`, 7 uses) | robustness | Done (`mig/16-point-O`): point renamed `BOrigin` in `BuildConnectionGeometry`; C1 on Maple 2027 unchanged (1.8115 / 13 / 812), warning gone |
| 17 | NODEMaple settings file for the Maple version | All 13 Grasshopper scripts that start Maple take the installation from the `MAPLE` environment variable and ignore their `maple_version` input; `build.ps1` takes the newest installed Maple. With `MAPLE` set to one version, cmaple of another version runs mixed (2026 kernel with the 2027 folder) or does not start (2027 with `MAPLE` = 2026: "No such feature exists. Feature: Maple2027"); the Maple shortcuts on Windows show the same behaviour. Add a NODEMaple settings file (e.g. `%APPDATA%\NODEMaple\settings.json`, `"maple_version"`) read by all scripts and `build.ps1`: order = connected `maple_version` input, then settings file, then default; `MAPLE` is no longer read, and each started cmaple gets a matching `MAPLE`. Afterwards the `MAPLE` user variable is no longer needed by NODEMaple and can be removed | robustness | Done (`mig/17-maple-settings`): settings file `%APPDATA%\NODEMaple\settings.json`, e.g. `{"maple_version": "2027"}`; order = `maple_version` input (Grasshopper) or `-MapleVersion` / `-Cmaple` (`build.ps1`), then settings file, then newest installed Maple; a named version that is not installed stops with a message; `MAPLE` is no longer read |
| 18 | Run all timber fastener examples | So far only NTNU C1 is a recorded baseline. Run all 13 XML files in `Examples/Timber/EC5-8 Fasteners` (NTNU C1–C5, Holzbau Taschenbuch A11 and B21–B24, Limtreboka 19, Eurotec ECS Parallel 01) through the XML runner; compare with the reference results (PDFs / book values) where available; record the results as baselines next to C1 and Limtreboka; differences and failures become their own backlog items. C4 has steel members (not yet supported by the Grasshopper fastener runner) | verification | Done (`mig/18-fastener-examples`): all 13 run on Maple 2027 (XML runner). Fixes: `PrepareEC5_8` skips members without timber material (steel plate in C4 and Limtreboka 19) and reads the steel plate with NODESteelEN1993; loadcase order separated by `|` (C4 names contain commas). Baselines (max η / loadcase / check): Eurotec ECS Parallel 01 0.5725 / 1 / 812 (ECS 0.644, ECS uses f_h,k 16.37 and the nail formula for F_ax); A11 2.3103 / Zug / 812; B21 2.1270; B21 modifiziert 1.1615; B22 1.1979; B23 0.9516; B24 0.6031 (all Zug / 812, no book values in the repository); Limtreboka 19 0.8221 / 1 / 812 (book 65/78 = 0.83; 814 0.534 vs book 0.81); C1 1.8115 / 13 / 812 (LC8 812 1.050, LC14 62net 1.021); C2 3.5159 / 24 / 812 (LC3/13 812 0.996, LC24 62net 1.009, LC20 814 0.960); C3 0.9233 / 1 / 812 (reference 0.81 load transfer, 62net 0.296 vs 0.29/0.33); C4 3.4738 / Fv,Rd / AnnexA (812 76 % and k_t rev. A2 as noted in the PDF; Anet 62net 1.029); C5 3.3745 / 3 / 812 (LC3 62net 0.999; 812 capacity 41.5 vs 37.9 kN). Deviations: #21-#23. Grasshopper fastener canvas (2026-12-20): 8 examples entered through the components give results identical to their reference XML: NTNU C1–C5, Limtreboka 19, Holzbau A11 and B22. B21 (both), B23, B24 and Eurotec were left out (no new case; they run headless above). Fixes found on the way: bolt washer and ISO 4014 bolt grade required (C3 gave 0.610 instead of 0.923 without grade), `EC5_83` on `NODESteelbolts` instead of the stale `NODEBolts`, steel members (C4, Limtreboka 19), steel grades as "grade@standard", load centre with unit (Limtreboka 19), `EC5_82` with more than 2 shear planes and equal lamellas (B22 without outer lamella). Inputs that matter and are easy to miss: ReactionForces (8.1.4 with load across the grain: Limtreboka 19, A11), washer product (C5), OuterLamellaThickness (B22) |
| 19 | Icons for the timber fastener components | The 9 fastener components on `NODEMaple TimberFastenerDesign.gh` (ConnectionDefinition, ConnectionMember, FastenerInput, FastenerWasher, ShearConnector, FastenerPattern, ConnectionLoads, NetSectionCheck, TimberFastenerDesign) have no icons, nor have the three catalogue components TimberWasherDefinitions, TimberShearConnectorDefinitions and BoltGradeDefinitions (added 2026-12-20). Draw them in the style of the existing icons (`Grasshopper/icons`, 24×24 and 48×48) | user information | Done 2026-12-22: 12 icons in `Grasshopper/icons/24x24` and `48x48` (48×48 = the 24×24 pixel art doubled, palette of the existing icons): Timber_Connection_Definition, Timber_Connection_Member, Timber_Fastener_Input, Timber_Fastener_Washer, Timber_Shear_Connector, Timber_Fastener_Pattern, Timber_Connection_Loads, Timber_NetSection_Check, Timber_Fastener_Design, Timber_Washer_Definitions, Timber_ShearConnector_Definitions, Bolt_Grade_Definitions. Assigned to the components with the user objects (#20) |
| 20 | Update the `Grasshopper/userobjects` folder | Create user objects for the 9 fastener components and the three catalogue components TimberWasherDefinitions, TimberShearConnectorDefinitions and BoltGradeDefinitions (with the icons from #19), in the NODEMaple ribbon; bring all existing user objects in line with `Grasshopper/src` (descriptions included); check that no `_1` duplicates remain. Afterwards the user objects in the repository are the reference for installing the components | user information | Done 2026-12-23: user objects for the 9 fastener components and the three catalogue components, with the #19 icons; all 32 user objects in `Grasshopper/userobjects` match `Grasshopper/src` and the installed copies, no `_1` duplicates |
| 21 | Section 8.1.2 deviations from the fastener references | Found in #18: NTNU C1 8.1.2 is 5 % conservative (η 1.050 at the reference 38.9 kN, splitting/n_ef p8); NTNU C3 gives 0.923 where the reference gives 0.81 for the most loaded fastener with rope effect (6554 / 8073 N, p18) and 0.69 for the row check (p24); NTNU C5 (bolts + toothed plates) gives a capacity of 41.5 kN where the reference gives 37.9 kN (9 % unconservative, p12, rope effect neglected). Find the cause per example (rope effect, angle per fastener, n_ef, toothed-plate k-factors) | verification | Done 2026-12-25, no calculation error (decisions: method kept, C1 input kept). C1: the example dowel AISI 316L has f_u,k 520 N/mm² in the database, NTNU uses 600; M_y,Rk 99.8 vs 115.1 Nm gives F_v,Rk(j) 6319 vs 6657 N (−5 %). C3: without n_ef the most loaded fastener gives 0.808 (NTNU 0.81, F_v,Rd 16206 vs 2·8073 N); NODEMaple checks each fastener against a capacity reduced by n_ef interpolated by force-to-grain angle (EC5 8.5.1.1(4), k 0.875 at 39°) instead of NTNU's separate row check (0.69), giving 0.923. C5: NODEMaple always adds the rope effect for bolts (F_ax,Rk/4 = 1.33 kN per shear plane from the washer, bolt part 8072 vs 6734 N); NTNU neglects it, without it the capacity is 37.8 kN (NTNU 37.9) |
| 22 | Section 8.1.4 splitting deviations | Found in #18: Limtreboka 19 gives 814 η 0.534 where the book gives 0.81 (F_v,Ed = 0.9·F_d, γM 1.15, p217); NTNU C2 LC21 (alternative method, 26.8 kN) gives 0.822, the reference value is not reproduced (check `calculate_814_NA_DE`). Check which shear force and γM NODEMaple uses | verification | Done 2026-12-25, no calculation error: with `calculate_814_NA_DE = 'true'` NODEMaple reports the smaller η of EC5 eq. 8.4 and the German NA method (decision: kept). Both methods reproduce the references: Limtreboka 19 EC5 F_90,Rd 72.6 kN → η 0.806 (book 0.81), NA 109.5 kN → 0.534 (reported); NTNU C2 LC21 member 1 EC5 30.6 kN → 0.822 (reported), NA 25.3 kN → 0.995 (NTNU 25.2 kN, governing there). γM for splitting is the material value (1.15 glulam, 1.25 solid timber) as Limtreboka recommends; NTNU uses 1.3 |
| 23 | Section 6.2 net section deviations | Found in #18: NTNU C4 6.2net η 1.029 at the reference A_net load (3 % conservative); NTNU C1 at the side-member reference load (67.1 kN) gives 1.529, so the side-member net section is not shown separately from the middle member; NTNU C3 gives 0.296 where the reference gives 0.29 (side) and 0.33 (middle member, GL30h) | verification | Done 2026-12-25: dowel holes in timber are now deducted with d instead of d + 1 mm (EC5 10.4.4; bolt holes and holes in steel plates keep d + 1 mm). C1 LC14 1.021 → 0.997, C2 LC24 1.009 → 0.992, C4 Anet 1.029 → 0.996 (references 1.0); B23 0.183 → 0.179; examples with bolts, nails and screws unchanged, no governing η changed. C1 side member: η is calculated per member, the summary shows the larger one (side members ≈ 1.0 at 67.1 kN). C3: net areas match NTNU; NODEMaple uses the group-centre moment M_CG for both members (kept, see #25) |
| 24 | Grasshopper input names for the fastener components | Apply §2.4 to the 8 fastener input components (TimberConnectionDefinition, TimberConnectionMember, TimberFastenerInput, TimberFastenerWasher, TimberShearConnector, TimberFastenerPattern, TimberConnectionLoads, TimberNetSectionCheck): PascalCase inputs become snake_case (`WasherProducer` → `washer_producer`, `FastenerType` → `fastener_type` …), optional inputs marked "optional, default …" and listed after the required ones, a missing required input stops the component with a message naming it. Update the runner, the catalogue outputs that refer to these inputs and `NODEMaple TimberFastenerDesign.gh`; do it together with #20 so the user objects get the new names | user information | Done 2026-12-23: the 8 fastener input components and TimberShearConnectorDefinitions use snake_case names; optional inputs marked, missing required inputs stop the component with their name. TimberFastenerPattern keeps the sheet order. New defaults: TimberConnectionLoads all optional (`loadcase_name` "loadcase 1", forces 0, `f_814` 1.0), TimberFastenerPattern `pattern_type` "grid", `alpha1`/`alpha2` 0. The runner stops on a repeated loadcase name |
| 25 | Net section moment at the outer fastener column | Found in #23: 6.2net uses the moment at the centre of the fastener group (M_CG) for both members. The critical net section lies at the outermost fastener column, where M = M_CG + V·e (NTNU C3: middle member 3.85 kNm instead of 3.72, side members 3.58 kNm). With large shear forces M_CG can be unconservative. Evaluate the moment per member at its outer fastener column | calculation correctness | Done 2026-12-25: `NetSectionMoment` (EC5_81.mm) takes each member's moment at its outermost fastener column towards the continuing member, M = M_CG + (CG − P) × F; the free end is the member end nearest the fasteners (from `lengthleft`/`lengthright` along the grain direction); with equal distances or unknown lengths the larger moment of both outer columns is used. Stored in `calculatedvalues["M_net"]`. Only moment-and-shear examples change: NTNU C3 is replaced by `C3 left` and `C3 right` (the old file gave F_v,d with the wrong sign: NODEMaple loads are forces on the connection in global axes, F_v positive upwards, not internal forces V(x)). C3 right: M_net 3.58 (C30 side members) / 3.85 kNm (GL30h), as NTNU; 6.2net 0.303 (NTNU 0.29/0.33 without k_h), 8.1.2 0.923; C3 left: 3.22 / 2.95 kNm, 6.2net 0.270, 8.1.2 0.824. All other examples unchanged |
| 26 | Timber beam with opening | The sheet calculation exists (`calculate_BeamWithOpening`, `checkOpeningGeometry` in EC5_Annex.mm; reader `ReadComponentsSpecific_Opening`), but it has no headless path: no entry in the NODEBridge registry, no XML example, no Grasshopper component. Scope to be defined: verification against a reference example, headless run (NODEBridge, XMLRunner), Grasshopper component; the reader takes the opening values without checking whether the fields are enabled (see #15) | new feature | Done. 2026-12-25: headless run and verification. NODEBridge registry entry "Timber beam with opening" (`PrepareOpening`), XMLRunner accepts the type, `Main_Opening` gets the `action` parameter (the sheet passed it, but it was ignored) and fills the screw values from the catalogue (`InitFastenervalues`). Limtreboka 18 (reference PDF renamed from the misnamed example 19.pdf): 18.1 circular hole F_t,90,d 15.4/15.0 kN (book 15), κ_max 1.75, τ_max 3.68 N/mm² → η 1.51 (book 3.7 > 2.4, ikke OK); screw F_ax,Rd 16.7 kN from the SPAX ETA values vs 15.4 kN with the generic EC5 formulas in the book (accepted). The glue line check τ_ef (Limtreboka 5-15) is for glued-in rods and is skipped for screws, as in the book; its ratio was inverted (f_k1,d/τ_ef) and is corrected. 18.2 rectangular hole: the book uses glued plywood plates, which NODEMaple does not have (deferred until Eurocode generation 2, #12); the file uses screws, only F_t,90,d is verified (15.8/13.9 kN, book 16/14). Loads in these files are the section forces V_d, M_d at the hole edges. 2026-12-26: Grasshopper components TimberBeamOpening (geometry, reinforcement) and TimberBeamOpeningDesign (runner; member, loadcases from TimberConnectionLoads with F_vd and M_yd or LoadDefinition with V_zd and M_yd, screw from TimberFastenerInput); 18.1 and 18.2 give the same η as the XML run. Corrected on the way: `eta["FaxR"]` divides F_t,90,d by the capacity of all screws on one side (one screw before, so a second screw raised η); V_d and M_d are taken by size; the reinforcement limit h_d > 0.3 h (screws not allowed) is checked last, it was never reached for such openings, so 18.2 now reports "Reinforcement necessary, type: exterior"; the load centre at the hole edge is also corrected when the stored value is too small |
| 27 | 8.1.4 NA DE limits h_e/h at the boundary | Found in #25: NTNU C3 has h_e/h = 140/200 = 0.7 exactly, but h_e is a hardware float and 140/200 evaluates to 0.700000000000000067, so the German NA check is skipped ("h_e/h > 0.7: not necessary") and η 0 replaces the EC5 8.4 result through the smaller-η rule (#22). Compare h_e/h with a tolerance at the 0.7 and 0.2 limits | calculation correctness | Done 2026-12-25: both limits are compared with a tolerance of 1e-9 (EC5_81.mm). NTNU C3 left and right: 8.1.4 0 → 0.028 (NA DE, 1.5 kN / 54.0 kN; EC5 8.4 gives 0.046/0.055); all other examples unchanged, no governing η changed |
| 28 | Show calculation warnings in the other runners | `NODEBridge:-RunLoadcases` prints the warnings of the calculation (`REC|warn|<lc>|<level>: <text>`, each text once). Only TimberBeamOpeningDesign shows them; TimberFastenerDesign, XMLRunner and the section 6 runner have them only in `debug`. Example: "Fastener too long" in most NTNU files | usability | Done 2026-12-27: TimberFastenerDesign, XMLRunner and TimberDesignCheck show each warning as an orange runtime message and list them in the new output `warnings`; the first "ERROR: …" also goes to `error` if the run reported none (as TimberBeamOpeningDesign). "Fastener too long" came for every bolt and dowel; now only for dowels longer than the connection (EC5_83.mm). Results unchanged |
| 29 | Partial factor of CLT | Found in #13: `gamma_M` (EC5_2.mm) compared the undefined name `timbertype` with "CLT" instead of its parameter `MatConntype`, so CLT got the 9999 meant for unknown materials and all its design strengths were almost zero | calculation correctness | Done 2026-12-27: CLT gets γM 1.15, as glulam (decision). Limtreboka 1 with CLT instead of GL 30c: η 1.3·10⁸ → 1.72; the 29 timber examples are unchanged |
| 30 | CLT calculation | Found in #29. (1) Connections with CLT stop with an error: `calculate_amin_max` (EC5_8_minimumdistance.mm) looks for the member size in `materialdataAll` instead of `sectiondataAll`, so width and height stay undefined. (2) Members are calculated as a solid section with C24-like strengths: the cross layers are not deducted and rolling shear is not checked (f_r,k is 0 in the material data), which can be unconservative. Decide whether CLT is supported (layer build-up, rolling shear) or refused with an `Alert` | calculation correctness | Done for COP-9 2026-12-27: (1) fixed, connections with CLT calculate again; (2) every calculation with a CLT member gives the warning "CLT: cross layers and rolling shear are not considered" (`checkCLT` in EC5_Annex.mm). The 29 timber examples are unchanged. After COP-9: a real CLT calculation (layer build-up, rolling shear); also check the CLT minimum distances, which are values for screws (Rothoblaas HBS) but are used for bolts and dowels too |
| 31 | Read an XML file directly in the design runners | TimberFastenerDesign, TimberDesignCheck and TimberBeamOpeningDesign only calculate from connected components; for an existing XML file there is only XMLRunner, which shows the utilization but no details such as the minimum distances. NODEBridge already returns the distances for an XML run (`REC\|dist` from `RunLoadcases`, also used by `RunXML`); XMLRunner ignores them. Proposal: optional input `xml_input` on the design runners (`xml_path` is already the export target); when connected, the file is calculated and the outputs are the same as for a normal run. To decide: the other design inputs are ignored with a warning, or refused. The file must have the calculation type of the runner, otherwise a clear error; the steel member for the distance trees must come from the file | usability | Done 2026-12-27: TimberFastenerDesign, TimberDesignCheck and TimberBeamOpeningDesign have the input `xml_input` (full path, or relative to the folder of the saved Grasshopper file). The file is calculated with all outputs of a normal run; connected design inputs are ignored with a warning (decision); `write_file` is ignored, so the input file can never be overwritten; wrong calculation type, several positions or an unreadable file stop with a clear error. All 29 timber examples (14 fasteners, 13 section 6, 2 openings) give the same results as XMLRunner |
| 32 | Schema (XSD) for the XML files | Done 2026-12-27: `NODELibrary/NODEMaple.xsd` rewritten from what the export writes, the choices in the sheets and the examples: sections 6 and 8, beam with opening, fastener group, several patterns and positions, `generation` and `national_annex`. It checks names, allowed choices, true/false, numbers and the kind of unit, that loadcase and pattern names are used once and that the active ones exist. `NODELibrary/Check-XML.ps1` checks files or folders without Maple (default: all examples). All 30 examples are valid; `Limtreboka example 19.xml` had six unused attributes with the old spelling (`Cutleft1` ...), removed, same results. Not checked: which loads belong to which calculation type, and whether materials and products exist. New attributes in the export must be added to the schema. Warning on import: `XMLTools:-Validate` ignores the schema, so the build of Utils translates `NODEMaple.xsd` to `Data_NODEXMLSchema.mm` (`Create_NODEXMLSchema.mm`) and `NODEXMLSchema:-Deviations` compares the file with it. The import gives one warning with the first five places, all are in the .log file; it never stops the import, so old files can still be read. If the import stops for another reason, `NODEBridge:-RunXML` adds the warning to the error. Names used twice and missing active names are only checked by `Check-XML.ps1`. Found with it: `NODEBridge:-ExportXML` after `ImportXML` writes unevaluated names (`materials[...]["f_mk"]`) for materials that are not the active one; no sheet or Grasshopper component does this today | interface | Done |
| 33 | Minimum distances: rules that are never used | Found in #30, EC5_8_minimumdistance.mm. (1) 8.7.2, axially loaded screws (a1 7d, a2 5d, a3 10d, a4 4d): `axiallyLoaded` is stored as `true` but compared with the text "true", so these minimum distances are never applied; too small distances may be shown as OK. `calculate_amin_max` also runs before `axiallyLoaded` is set. (2) 8.3.1.4, nails between steel and timber: `calculate_amin_max` tests connection of the same member twice instead of member 1 and 2, so the reduction to 70 % is missing in "min any angle" (conservative) | calculation correctness | Done 2026-12-27: (1) `axiallyLoaded` is compared as a boolean and set at the start of Main_EC5_8 for every loadcase, before the minimum distances; the 70 % of 8.3.1.4 does not reduce the 8.7.2 distances. (2) the reduction is used in "min any angle" when one member is steel. Checked with a 6.5 mm screw as nail, predrilled, as bolt and with a steel plate: a1 45.5, a2 32.5, a3 65, a4 26 mm = 7d, 5d, 10d, 4d. The 29 timber examples, including their distances, are unchanged (none has an axially loaded screw) |
| 34 | Bolt holes in the net moment of inertia | Found in the review for v1.8.0, EC5_81.mm (6.2 net section): the net area deducts bolt holes with d + 1 mm (10.4.3(1)), but the net moment of inertia `Inet` deducts them with d only, for timber and for steel plates. Slightly unconservative for the moment part with bolts; dowels in timber are correct (d, 10.4.4). Same in v1.7.1. Use the same hole diameter as the net area, then rerun the fastener examples: 6.2net is expected to change for examples with moment and holes deducted with d + 1 mm | calculation correctness | Done 2026-12-28: `Inet` deducts holes with the same diameter as the net area (`d_hole`: d + 1 mm, dowels in timber d). NTNU C3 right 6.2net 0.3032 → 0.3043 (hand calculation of the GL 30h member: the same values), C3 left 0.2703 → 0.2711; governing η unchanged. The other 27 timber examples are unchanged: dowels, or practically no moment in the net section |
| 35 | Installation of the Grasshopper components | The user objects had to be copied by hand. `Install Grasshopper components.cmd` (double-click) copies them to the UserObjects folder and saves replaced files (`Grasshopper/Install-Userobjects.ps1`) | user convenience | Done 2026-12-28. Later: a package for the Rhino package manager (Yak); its documentation does not mention user objects, so this needs a test first. When a component is saved the next time, paste the script with the LGPL header |
| 36 | Split rings in the net moment of inertia | Found with #34, EC5_81.mm (`EC5_62net`): the net area deducts the groove of split rings (`A_shearconnector`), but the net moment of inertia `Inet` only deducts the bolt holes. Possibly slightly unconservative for the moment part when a connection with split rings takes moment. Deduct the groove in `Inet` as well, at its position in the section, and check with a hand calculation | calculation correctness | Done 2026-12-30: `Inet` deducts the grooves (all shear planes, ring diameter dc) and the bolt hole outside them. Example B22 with an added moment of 2 kNm, moment part of 6.2net: 0.161 → 0.175; with two rows of rings d 65 mm 0.183 → 0.254; the hand calculation gives the same values. No example combines split rings with a moment, so all 29 examples are unchanged. Noted: the net area of a member with grooves on both faces subtracts only one groove depth from the length of the bolt hole, slightly conservative, unchanged |
| 37 | Governing clause changes between runs | Found when checking #34: when two section checks have exactly the same utilization, the governing clause and its description (`governingusedcode`, `governingdescription`) can change from run to run with the same library, e.g. "6.3.2" or "6.3 / 6.3.2" (3 of the 29 examples). The utilization is always the same. Use a fixed order for equal utilizations | reproducible reports | Done 2026-12-30: `NODEFunctions:-maxIndexTable` takes the alphabetically first of equal values (relative difference up to 1e-8); `GoverningCheck` of NODEBridge uses the same function. Five runs each of the three examples give the same clause |
| 38 | Generate the collected data sheets | The sheets `TimberFasteners` and `Washers` (TimberFasteners.xlsx) and `Timber` (TimberDimensions.xlsx) are copied by hand from the source sheets in the same file. Define names for source sheets and column headers, then generate the collected sheets automatically. Comparison 2026-12-29 (fasteners and sections, washers not compared): all values agree except `f_uk`, which is missing in the collected sheet for 145 Rothoblaas bolts and typed only there for 62 DIN 571 screws and 18 dowels; 21 Strongtie nails are not collected. Headers differ between sheets (`Type` is the product on most sheets) | data quality | Done 2026-12-30: the build collects the source sheets itself (`Tools/NODECollectSheets.mm`), the hand-copied sheets are deleted. Naming rules: sheet `<Type>_<name>` with the types Nail, Screw, Bolt, Dowel, Washer and Section (the name after `Section_` is the timber type); row 1 holds the headers, the column order is free; notes have their header in parentheses; a text in the optional column `Skip` leaves the row out; an unknown or missing header or a text in a number column stops the build. Also found: since 2026-11-09 the build did not read the fastener sheet at all (the import script had been overwritten); the library data was still current. Library data unchanged except `f_uk` of 145 Rothoblaas bolts and one empty value. Still open: five fasteners defined twice and four products with several values for one diameter, reported as warnings by the build; `H_complete` and `I_complete` in Steelprofiles.xlsx are not covered yet |
| 39 | Input from Rhino or IFC models | Main goal of COP-10. Geometry (section, length, axes, connection angles) from Rhino, VisualARQ or IFC; design forces from FEM-Design or other Grasshopper based software. Each source gets its own small adapter component, which writes the existing `member`, `members` and `loadcase` data, so the design runners stay unchanged. No structural analysis in NODEMaple | new capability | Open |
| 40 | Check the fastener data against the producers' documents | Compare every product with the current ETA or declaration of performance; where a newer ETA exists, its values apply. The column `(Source)` in the product sheets of TimberFasteners.xlsx names the document for each row, or says `not checked` or `open`. Values must refer to a characteristic density of 350 kg/m³, because the code scales from there. Rothoblaas (ETA-11/0030, 2024), Eurotec (ETA-11/0024, 2025) and Schmid (ETA-12/0373, 2025) screws compared 2026-12-30. ESSVE construction screws and ESSDRIVE d 6/8 (ETA-23/0747, 2025) compared 2026-12-30: ET-T 6.5, ESSDRIVE d 6 and WAF A4 d 10 had values above the ETA, 13 sizes added. SPAX (ETA-12/0114, 2024) compared 2026-12-30: A2 and A4 screws had the yield moment of carbon steel (50 % too high); head pull-through raised from 8 (wood-based panels) to the value for timber. Three WIROX screws added (159 sizes, without those marked as discontinued in the brochure): partial thread, washer head and cylinder head; the ETA gives no head pull-through for cylinder heads, so only their thread counts (value 0). Strongtie compared 2026-12-30: SSH, SSF, SWC, SWW, SWD, TTSFS, TTUFS, TTUFP and TTZNFP follow ETA-21/0670 (2021); the yield moments were 12–55 % too high (except TTSFS d 6), and most head and several thread values too high as well. The ETA gives no head pull-through for SSF and SWD (value 0). Service classes follow the Technical Guide 2023-4 (electro-galvanised and Impreg+ 2, stainless 3). 63 sizes added, with SWWZ and TTZNFS as new products. CSA (ETA-04/0013), FIRK/FIRKS and RSN nails agree with their documents. Motek compared 2026-12-30: withdrawal and head values of Treskrue montasje C4 (DoP 044, 2013) apply to 400 kg/m³ and are now converted to 350 with the rule of the declaration (ratio squared); they were 31 % too high. Treskrue bygg reduced in the same way, density assumed. Bolts checked 2026-12-30: Rothoblaas KOSA2 is A2-70 (f_uk 700, was 800; yield moment and tension 14 % too high), KOTA2 is A2-70 too (f_uk 700, was 400); KOS, KOT, EKS and MGS agree with their steel class; they are electro-galvanised and now have service class 2 (EN 1995-1-1, table 4.1; MGS had 3). LBA nails follow ETA-22/0002: the withdrawal parameter depends on the length, the value of the shortest nail is used (d 4: 5.96, was 6.43; d 6: 7.87, was 6.43). Dowels and washers checked 2026-12-31: STA, SBD (data sheets), STD and STDG (DoP-h10/0004-04) agree. Round bars AISI 304/316L now with f_uk 500 (was 520), S355 with 470 (was 490), yield moment 4 % lower. HUS10 is 30 mm wide, not 32 (capacity 15 % too high); the Schmid washers were a copy of HUS and now follow ETA-12/0373. DIN washers not compared with the standards. ISO 4014: width across flats of 117 sizes and thread length of 3 sizes corrected (not used in the calculation). Duplicates (KonstruX Duo 6.5×190, RSN) and fasteners without strength values (Strongtie, ESSVE, Rothoblaas concrete screws) removed 2026-12-30. Strongtie nails FIRKD and KNURC removed 2026-12-31, apparently no longer produced. Rothoblaas compared with ETA-11/0030 (2025-08-20) and the catalogue Timber screws, 2026-12-31: thread length of VGS, VGZ, VGZEVO, VGZHARDWOOD and LBS was the full screw length (120 rows, 4 to 20 mm too long), 156 sizes added, VGZ d 5.3/5.6 removed (only the EVO version is in the catalogue). Square nails FIRKSQG and FIRKSQU removed (in none of the documents; yield moments up to 49 % above the comparable FIRK), all 47 sizes of FIRK from DoP-h13/0009 added instead. KonstruX ST ZK d 6.5-10: withdrawal parameter of the tip type rBS DAG. RSNC divided into RSNCG (hot-dip galvanised, service class 3) and RSNCZ (service class 1). BASN checked with DoP-h19/0009, 7 sizes added. Motek Treskrue bygg removed (no declaration). Stainless screws VGS A4 and HBSPLATE A4 added (ETA-11/0030, 2025). Example B24 changed from FIRKSQG 4.2x125 to FIRK 4.3x125 (0.60 -> 0.69). ESSVE CY-FT, C-PT, H-PT and H-FT removed (65 rows): no declaration, same strength values as the Schmid screws RAPID FT CL, CS, DUAL and T-LIFT, which are in the database with ETA-12/0373; the tensile strength of C-PT was a copy of the yield moment. ESSVE products outside ETA-23/0747 removed (340 rows, no document). FIRKS 2.8x75 now with the declared diameter 2.7. Washers added to the sheet Washer_DIN: DIN 125 A for M33 to M39 and DIN 440 R for M6, M8, M14 and M24 to M39, dimensions from supplier tables, not from the standard itself. DIN 440 R is thinner than 0.3 d for M24 and larger, DIN 125 A also narrower than 3 d (EN 1995-1-1, 10.4.3); the program does not check this. Open: StarDrive GPR d 6–10 (compressor; the lower values without it are used until Schmid answers); new products and producers | data quality | Open |
| 41 | The build stops when a data sheet cannot be read | On 2026-12-30 Excel import failed once for one sheet. Maple printed the error, continued with the next statement and saved the library with the old data file | data quality | Done 2026-12-30: a sheet is read with up to three attempts (`NODEImportSheet`). Every data script runs inside `NODEGuarded` (both in `Tools/NODEImportSheet.mm`): after an error nothing more is saved, and each later `savelib` reports `BUILD STOPPED`. Modules saved before the error stay in the workbook, so the build must be repeated. New data scripts must use both procedures. The sheet names are sent twice and compared, because Maple lost a line break between two names once |
| 42 | Rope effect of screws according to the ETA | EN 1995-1-1, 8.2.2(2) limits the rope effect of screws to 100 % of the Johansen part (`calculate_alpha_rope` in EC5_82.mm). ETA-12/0373 (2025), A.6.2.1 allows the full F_ax,Rk/4 for Schmid screws without this limit; minimum thicknesses and distances of A.6.2.2 apply. It also allows the equations for thick steel plates in more cases (180° heads, notes 2 and 3). Needs a property per product, because other ETAs may not allow it. The present results are on the safe side | calculation | Implemented for the rope effect: optional column `Rope effect` in the screw sheets (`unlimited`), filled for the 10 Schmid products documented by ETA-12/0373; products known only from the Excel file of Schmid keep the limit. Applies for d ≤ 12 mm if the timber has the minimum thickness of table A6.15, otherwise the limit of EN 1995-1-1 applies and a message is recorded (`checkRopeEffect` in EC5_82.mm). The ETAs of Eurotec and SPAX give no exception from the limit. Open: thick plate equations for heads with a tight fit in the plate (note 3), effective number and embedment strength according to the ETA |
| 43 | Rope effect of nails | Found with #42: the limit was 25 % of the Johansen part for all nails (`calculate_alpha_rope` in EC5_82.mm). EN 1995-1-1, 8.2.2(2): round nails 15 %, square and grooved nails 25 %, other nails 50 %. For smooth round nails F_v,Rk was up to 9 % too high where the limit governs | calculation | Done 2026-12-30: the limit follows the settings nail form and nail surface: square / grooved 25 %, round and non smooth 50 %, otherwise 15 %. Checked with RSN 3.1x88 in B21 (F_v,Rk 1280 -> 1178 N as a smooth nail); the recorded examples do not change, their rope effect is below 15 % |
| 44 | Nail form and surface from the chosen product | Found with #43: both settings are chosen by hand and are not linked to the product. They control the rope effect, the withdrawal capacity and the required penetration depth. Examples A11 and both B21 use LBA nails as smooth, B24 uses FIRKSQG (square nail) as round. Proposal: columns for form and surface in the nail sheets, set when a product is chosen; correct the examples afterwards | usability | Done 2026-12-30: columns Form and Surface in the nail sheets, required for every nail (the build stops otherwise). Choosing a product sets both; missing settings (e.g. from Grasshopper) are taken from the product; a different setting is kept and gives a warning (`checkNailSettings`). LBA, LBAI, RSN, RSNC round / non smooth; FIRK, FIRKS, FIRKSQG, FIRKSQU square (name, and yield moments that fit the formula for square nails); BASN round / smooth (barbed, f_ax,k below 6 N/mm2). Examples A11, B21 (2) and B24 corrected, results unchanged |
| 45 | Axial capacity of ring shank nails | Found when checking LBA (#40). (1) EN 1995-1-1, 8.3.2(2): only the threaded part carries axial load, but the program uses the whole penetration depth (EC5_83.mm limits it for screws only; the nail sheets have no thread length). (2) The density factor for all nails is (rho_k/350)^2; ETA-22/0002 gives the exponent 0.8 for LBA. Both can give too high capacities. (3) The library keeps one withdrawal parameter per diameter; ETA-22/0002 has one per length. (4) ETA-22/0002 covers LBA only with steel plates, without predrilling, and has its own rope effect rule; examples A11 and B21 use LBA between timber members | calculation | Done 2026-12-30 for (1) and (2): column l1 (thread length) in the nail sheets for LBA, LBAI (Rothoblaas data sheet) and RSN, RSNC (DoP-h17/0018). A nail with l1 is calculated as a ring shank nail, independent of the setting nail surface; only the thread carries on both sides. Density exponent 0.8 above 350 kg/m3 for nails that are not smooth, 2 below. Checked with a steel plate: all LBA sizes equal f_ax,k d l_ef (rho_k/350)^0.8. Changed examples: A11 2.26 -> 2.41, B21 1.16 -> 1.07 and 2.14 -> 2.10. Remaining: (3) on the safe side, the lowest value is used; (4) open; the point is included when the thread is only partly in the point side (as in ETA-22/0002, EN 1995-1-1 excludes it); no thread length for BASN, it still uses the whole penetration depth on the point side |
| 46 | Tension capacity of bolts by grade | `F_tRk` in NODESteelbolts.mm had no factor k2 = 0.9 (EN 1993-1-8, table 3.4); the capacity of ISO 4014 bolts was 11 % too high where the bolt governs instead of the washer | calculation | Done 2026-12-30: factor added; the recorded examples do not change, the washer governs |
| 47 | Head side thread of screws calculated as nails | Found with #45: for screws calculated as nails (EC5_83.mm, `calculate_F_axR`, nail branch) the head side uses the full thickness of the timber part as thread length. For partially threaded screws there is less or no thread in that part, so F_ax,Rk can be too high where the head side governs. The branch for thicker screws already uses the real thread length | calculation | Done 2026-12-30: the head side uses the thread that is really in that part (l1, or l2 for double-threaded screws), as in the branch for thicker screws. Nine thin screws from five producers checked by hand in A11, F_ax,Rk was up to 2 times too high (Paneltwistec AG 4x70: 1548 -> 768 N); the recorded examples do not change |
| 48 | Washer ignored for screws thicker than 6 mm | Found with #47 by reading the code: the screw branch of `calculate_F_axR` (EC5_83.mm) compares `screwWithWasher = true`, but the setting is the text "true", so the washer capacity (e.g. HUS for HBS) is never used and the head pull-through capacity of the screw applies. The nail branch compares correctly. For HBS with HUS this is on the safe side | calculation | Done 2026-12-30: comparison corrected. HBS 8x100 with HUS in A11: F_ax,Rk 2.21 -> 3.26 kN; HBS 6 unchanged |
| 49 | Washers: choice and capacity | Found with #40. (1) HUS and the Schmid washers, made for countersunk screws, were offered for bolts, HUS first in the list (used in B22 and C5). (2) The capacity always used f_c,90,k = 2.5 N/mm2 (25 % too high for C14, 14 % for C16 and C18). (3) Washers under screws were calculated with the contact area instead of the head pull-through parameter of the ETA. (4) The Schmid washers could not be chosen with Schmid screws | calculation | Done 2026-12-31: columns Screws (products the washer fits, empty = washer for bolts) and fhead,k in the washer sheets. Bolts get washers for bolts only (sheet Washer_DIN added for M6); an unsuitable washer from a file is kept, calculated with the contact area and reported (`checkWasher`). Contact area: 3 f_c,90,k of the timber, the weaker member for bolts (`washerCapacity`). Washers under the screws they are made for: f_head,k d_ext^2 with the density factor of screws. B22 now with ULS DIN 1052, C5 with ULS DIN 440 R. Changed results: C1 1.81 -> 1.84 (f_uk 500), C5 3.37 -> 3.30. Also removed: false warning "Dropping units ... SplitRinghc" with split rings (B22); the value was right |
| 50 | Thread length limit ignored the tip | Found with #40: `calculate_t` (EC5_83.mm) compared the thread length with a penetration depth already reduced by the tip. When the thread was up to 10 mm shorter than the penetration, the limit was not applied and up to 10 mm too much thread was counted, e.g. fully threaded screws in thin steel plates. The thread length of the catalogues includes the tip, so the tip reduction stays | calculation | Done 2026-12-31: the smaller of penetration and thread length is used, both without the tip. VGS 9x200 with 4 mm steel plate: F_ax,Rk 21.36 -> 20.67 kN (thread length and limit corrected); the recorded examples do not change because of it |
| 51 | Cryptic error for fasteners that are no longer in the database | Found with #40: a file naming a removed product, size or washer stopped with a Maple error such as "cannot determine if this expression is true or false" | code quality | Done 2026-12-31: `missingInDatabase` (NODETimberLibrary.mm) checks product, diameter, length and washer before the calculation and says what is missing; used by the fastener calculation and by beams with interior reinforcement |
| 52 | Steel profiles read from the individual sheets | `H_complete` and `I_complete` (Steelprofiles.xlsx) repeat the sheets of the single profile types | data quality | Open. Compared 2026-12-31: the common sheets agree with the `(Ezzat)` sheets in every cell. The build now reads HE A, HE B, HE M, IPE and I directly. All profiles compared with the `(Dlubal)` sheets and recalculated from their geometry (areas, second moments of area, section moduli, mass, resistances, shear areas, buckling curves); IPN only compared with a parallel flange model. Corrected: HE B mass and weight (mass was the profile number, weight 100 times too high); warping constant of cold-formed SHS 1000 times too high; standard names counted up by Excel (e.g. EN 10210-2:2006-109). None of these values is used in a calculation. The bending class of hollow sections only considered the web; now the worse of web and compressed flange counts, for bending about the y-axis (155 values, e.g. SHS 200x4 S235: class 4 instead of 1). The common sheets are deleted. XML export: `N_pl_Rk_S235`, `V_pl_y_Rk_S235`, `V_pl_z_Rk_S235` and `I_t_0` were missing because of different names, and the buckling curves of H and I profiles were 0; both corrected |
| 53 | Show the source of fastener values | The sheets of TimberFasteners.xlsx have a column `(Source)` (ETA, declaration of performance, data sheet) | usability | The column is imported per size. Maple shows it with the description of the fastener and the washer, or in the text field `TextArea_source` if the worksheet has one; both are updated at every calculation. Grasshopper: value `source` of TimberFastenerProperties. The field is in NODETimber.maple since 2027-01-01. Nine DIN 571 rows without a length deleted. Washers: in the output `details` of TimberWasherDefinitions |

Items 12 and 13 share one mechanism (a "code context": generation + national annex) and should be
designed together, after the headless blockers (3, 5, 6) are done.

**Design of the code context (items 12 and 13), proposal 2026-12-27:**

1. Two settings, `generation` and `national_annex`, stored in `activesettings` and in the XML files.
   Files without them are read as 1st generation and Norwegian annex; their results do not change.
   Values are text: `generation` = "1" (or "2"), `national_annex` = "NO".
2. The nationally determined values are kept in one sheet, `national annex`, in
   `NODELibrary/Data/Materialdata.xlsx` (decision 2026-12-27): one row per value, sorted by Eurocode
   part and generation, and two columns per annex (value and clause). The values keep their
   connection to material and Eurocode: at build time each library takes only the rows of its own
   Eurocode parts into its data file. A new annex is two new columns; the 2nd generation gets its
   own rows when it is implemented. Calculation methods that differ between annexes stay in the code.
   The lookup `…Annex:-Value` takes annex and generation from the settings of the calculation. The
   earlier fixed switch `calculations["code"] := "norwegian"` is removed.
3. COP-9 supports 1st generation with the Norwegian annex only. Every other combination is refused
   with an `Alert`. Further annexes are added when needed, from the annex document itself.
   `NODEFunctions:-CheckCodeContext` holds the list of supported combinations and fills in missing
   settings. It is called when a calculation is initialised, by the XML import (before anything from
   the file's calculation is stored), before every calculation in a sheet (`MainCommon`) and before
   every headless run (`NODEBridge:-RunLoadcases`).
4. The German methods (8.1.4 NA DE, beam with opening) stay available as chosen methods under the
   Norwegian annex.
5. Sheets, the Grasshopper project component and the results show both settings. In the sheets:
   read-only text fields `TextArea_generation` and `TextArea_national_annex` in the first cell of
   the Project table; sheets without the fields work as before. In Grasshopper: optional inputs
   `generation` and `national_annex` on ProjectParameters (empty = 1 and NO), passed on by the three
   design runners; the output `versions` of all four runners shows the settings the calculation used
   (line `REC|env|code|<generation>|<annex>` of NODEBridge).
6. The 2nd generation procedures (EN 1995-1-1:2025) are postponed: not in COP-10, next main release at the earliest (§5.3).

Annex-specific content today. The values come from the code and its comments and must be checked
against the annex document. The single values are entered in the sheet `national annex`; "Where"
shows the place that uses them:

| Topic | Value or method in the code | Where |
|---|---|---|
| γM timber | 1.25 solid timber, 1.15 glulam and CLT, 1.3 connections | `gamma_M`, EC5_2.mm |
| k_cr | 0.67 solid timber, 0.8 glulam, 1.0 other | EC5_61.mm, EC5_64.mm and EC5_Annex.mm (beam with opening) |
| 6.1.5 compression perpendicular to the grain | smaller η of EN and the Norwegian method (NTI) | `EC5_615`, EC5_61.mm |
| Annex A block shear | factor k_t = 0.9 + 1.4·√(G/E) instead of 1.5 | `AnnexA`, EC5_Annex.mm |
| 8.1.4 splitting | EN eq. 8.4; German method with `calculate_814_NA_DE` | EC5_81.mm |
| Beam with opening | German annex | EC5_Annex.mm |
| γG, γQ | 1.35, 1.5 | `CalculateLoads`, NODEFunctions.mm |
| Steel γM0, γM1, γM2 | 1.05, 1.05, 1.25 (other annexes 1.00, 1.00, 1.25) | NODESteelEN1993.mm; γM2 also in NODESteelbolts.mm and EC5_81.mm |
| Concrete | γC 1.5, γS 1.15, α_cc and α_ct 0.85, durability classes M90–MF40 | NODEConcreteEN1992.mm |

How the libraries read the sheet: `CreateNationalAnnex` (Tools/Create_NODENationalAnnex.mm) runs in
every build and writes the rows of the library to its data file `Data_NODE…Annex.mm`. The modules
`NODELoadsAnnex` (Utils), `NODETimberAnnex`, `NODESteelAnnex` and `NODEConcreteAnnex` return them,
e.g. `NODETimberAnnex:-Value("EN 1995-1-1", "gamma_M", "Connections", WhateverYouNeed)`. The build stops if a value the
code needs is missing, is not a number or is defined twice. After a change in the sheet the libraries
concerned must be rebuilt. A new value in the code is a new row in the sheet and in the list of
required values in `build/<Lib>.mpl`.

Order of work: (1) the sheet, then the libraries read their values from it, without changed results
(done 2026-12-27);
(2) the settings `generation` and `national_annex`
(done 2026-12-27); (3) show them in the sheets, in Grasshopper and in
the results (done 2026-12-27). The schema (#32) follows after that.

Noted during the tests, not caused by this change: with `NODELibrary.Utils.maple` first in `libname`,
Section 8 stops headless with "DocumentTools is not supported in this interface". In alphabetical
order, as in the runner tests, it works. Cause not investigated.

Found in the inventory, to be corrected: the steel design strength f_ud is divided by
γM0 instead of γM2 (only written to the XML file, no check uses it).

**Out of scope (explicitly):** XML format changes (except the code-context settings of items 12
and 13, and the `Anet_pargrain1/2` connection attributes of item 4); new calculation features;
the GH-parameter fastener mode (runs AFTER the backlog, on clean layers —
it is the first customer of this architecture).

---

## 5. Release & Merge Policy

### 5.1 Branch model — trunk-based, short-lived branches

- `main` is always buildable and always passes the regression suite.
- Development happens on a **campaign branch** (since v1.8.1 `COP-10-Buenos-Aires`),
  branched from `main`. The campaign branch merges into `main` when the
  campaign's release is cut (§5.3).
- Work happens on short-lived feature/fix branches off the **active
  campaign branch**, and merges back into it:
  `fix/<ticket>-<slug>`, `mig/<n>-<procname>` (migration items) or
  `build/<slug>` / `docs/<slug>` (tooling and documentation).
- A branch lives **days, not weeks** — small migrations (one backlog item
  or one bugfix) merge quickly; long-lived branches are where merge hell
  and stale-mla drift breed (we have lived this).
- One migration backlog item per branch — sized so review is tractable.
- The merged branch is deleted; the campaign branch is pushed to the
  server after each merge (it is the backup).

**Servers (since 2026-12-13):**

| Remote | Server | Used for |
|---|---|---|
| `origin` | GitHub (`Anthrazit68/NODEMaple`) | Daily work: every push, all branches, the full workbook (LFS) history |
| `codeberg` | Codeberg (`Anthrazit68/NODEMaple`) | Releases only: `main` and its tags, pushed when a release is cut (§5.3) |

- There is no mirror between the two servers; each push goes to one
  server explicitly. A plain `git push` goes to GitHub.
- Codeberg only gets the workbook files of the releases; the complete
  history stays on GitHub. See §5.5 for the steps and the storage limits.

### 5.2 Definition of Merged

Applies to every merge into the campaign branch and into `main`.
A branch merges only when ALL hold:

1. **Clean build** of the library set with zero new warnings in touched
   procs: `NODELibrary\build.ps1` green (every library built and every
   module verified in a fresh cmaple session).
2. **Layer gate** (§3 grep) — no new forbidden symbols in CORE. The grep
   is not part of `build.ps1` yet and existing calls remain in CORE
   (known debt), so compare the number of hits with `main`: it must not
   rise.
3. **Regression baselines to the digit**, using the harness:
   - Limtreboka ULS examples via XMLRunner, zero errors, etas
     identical to the validated set (esp. curved example 8);
   - C1 fastener once the headless path is green: 812 ≈ 1.8115,
     62net ≈ 1.4927, governing loadcase 13, max ≈ 1.8115;
   - growing set, 29 timber examples at v1.8.0: also the other fastener
     examples and the beams with openings (Limtreboka 18.1, 18.2).
4. **Probe** (EC5-8 staged probe) all-green for any EC5-8-touching change.
5. **Interactive spot check** in the GUI sheet for anything touching
   PRESENTATION (headless suites can't catch render regressions).
6. **Post-deploy showstat/probe ritual** performed by the merger
   (§3) — the .mla actually deployed is what was reviewed.
7. **Independent check of calculation-logic changes.** Calculation code
   is maintained by a single engineer, so there is no second human
   reviewer. Instead, numbers carry engineering liability, and the check
   must be independent of the person (or tool) that wrote the change:
   - the baselines in point 3 are re-run *after* the change and the
     results are recorded in the merge commit message (values, not
     "passed");
   - any change in a recorded value must be explained in the commit
     message as an intended correction — otherwise the merge stops;
   - an AI-assisted code review of the diff (e.g. `/code-review`) is
     run for calculation-logic changes, and its findings are resolved
     or explicitly dismissed before merging.
   If a second engineer joins, peer review replaces the AI review.

### 5.3 When to cut a release (tag on main)

Releases are **capability- or milestone-based, not calendar-based**:

- Tag when a user-visible capability lands complete:
  `v1.7.0` — TimberDesignCheck GH runner;
  `v1.8.0` — fastener design, beam with opening and XML runner in
  Grasshopper, C1 baseline green (campaign COP-9);
  next: calculation input from Rhino or IFC models (campaign COP-10, see below).

**Milestones of campaign COP-10 (decided 2026-12-29):**

1. Bug fixing: always, before new capabilities.
2. Data sheets: the collected sheets for fasteners, washers and timber sections are generated from
   the source sheets in the same Excel file (item 38).
3. Main goal: geometry from Rhino or IFC models and forces from an analysis program become the input
   of the calculations (item 39). NODEMaple does no structural analysis.

Not in COP-10: 2nd generation Eurocodes; next main release at the earliest.
- Hotfix policy: a confirmed calculation *wrongness* (not crash) may skip
  the queue — fix branch → minimum baselines → tag `v1.x.n` immediately.
  Crashes and conveniences wait their turn.
- Never tag with an un-green baseline. A tag asserts: *these numbers were
  checked against the recorded baselines in this commit*.

### 5.4 Versioning

- Tags: `v<major>.<minor>.<patch>`: a new capability raises minor, a
  hotfix raises patch.
- The XML `database version` attribute (currently `'2024.11'` /
  `'2025-01'`) bumps ONLY on file-format changes, independently of code
  tags — format compat is its own ledger.
- Each tagged release ships release notes (`docs/Release Notes <tag>.md`,
  from v1.8.0; the tag message is a short version): what changed, which baselines
  were rerun, known limitations (e.g. multi-position XML files).

### 5.5 Publishing a release

1. Commit all sources, then rebuild the five libraries in the current
   Maple version. The `versions` output must show the commit without
   "uncommitted changes". Run the baselines (§5.2) with these libraries
   and commit them.
2. Merge the campaign branch into `main`, tag it, and push `main` and the
   tag to GitHub.
3. Codeberg: upload only the workbooks of the release, then `main` and
   the tag. A plain `git push codeberg main --tags` would send every
   workbook version since the last release:

   ```
   git lfs push --object-id codeberg <ids from: git lfs ls-files -l main>
   git push --no-verify codeberg main refs/tags/<tag>
   ```

   Then check that every workbook can be downloaded from Codeberg.
4. Build the package: `python NODELibrary/build/make_package.py <tag>`.
   Test it from a freshly unpacked copy.
5. Create the release page on GitHub and Codeberg with the release notes
   and attach the package. On Codeberg, tick "Hide automatically
   generated archives": they do not contain the workbooks.
6. Upload the package to Food4Rhino and update the version there.

Codeberg limits the storage to 1.5 GiB for workbooks and packages and
750 MiB for Git (675 MiB used at v1.8.0); a release adds about 360 MB. When
space runs out, remove the workbooks of old releases on the LFS settings
page. The number is only recalculated by a Git push; if "quota exceeded"
remains after deleting, push a temporary branch and delete it again.

---

## 6. Case Evidence Appendix (why each rule exists)

- **Guard placement law (§2.3):** `calculate_t_total` computed correct
  `t_total`, then crashed on its TextArea write, discarding three
  downstream-critical stores → 3 procs failed for one missing value.
- **Graphics/compute split (§2.3):** distance tables essential to
  `EC5_62net` are built inside a proc that returns plot annotations and
  is called only from `PlotResults` — skipping graphics headlessly
  silently skipped *the calculation*. Worst incident of the campaign:
  it fails silently, not loudly.
- **Single-owner presentation (§2.2):** one guard inside
  `WriteValueToComponent` immunizes ~a dozen call sites in
  `calculate_F_axR` alone; per-call guards would multiply the surface
  forever.
- **Deployment ritual (§3):** twice in the campaign, "edited source" and
  "running .mla" diverged (NODEXML restore; EnableComponentsmaxF fossil).
  `showstat`-after-rebuild is ten seconds; a probe-and-guess cycle is
  an afternoon.
- **Baselines-to-the-digit (§5.2):** the Limtreboka 12 + C1 numbers
  turned refactoring debates into measurements. Curved example 8 (real
  k_64 factors) is the canary for factor-dependent paths.

---

## 7. Amendments

| Date | Section | Change | Reason |
|---|---|---|---|
| 2026-12-12 | §5.1 | Branch from the active campaign branch, not `main`; push after each merge | Actual workflow: campaign branches (`COP-n-<city>`) collect work and merge to `main` at release |
| 2026-12-12 | §5.2.1 | Clean build = `build.ps1` green | Command-line build added (`NODELibrary/build/*.mpl`, `build.ps1`) |
| 2026-12-12 | §5.2.7 | Peer review replaced by recorded baselines + AI-assisted review | Single maintainer of calculation code; no second reviewer available |
| 2026-12-13 | §4 | Items 3, 5, 6 rewritten; order 3 → 5 → 6 → 4 | Headless C1 probe: missing `fastenervalues` table, GUI writes in EC5_812, a-distances only computed during plotting (silent wrong n_ef) |
| 2026-12-13 | §5.1 | GitHub = daily work (`origin`), Codeberg = releases only (`codeberg`); mirror removed | Codeberg refused LFS uploads ("quota exceeded"; 1.8 GB of workbook history); the two-URL push sent LFS files to one server only |
| 2026-12-13 | §4 | Items 12 (Eurocode generation), 13 (national annex) and 14 (README servers) added; XML out-of-scope rule narrowed for them | Upcoming 2nd generation Eurocodes; procedures and data currently assume the Norwegian annex |
| 2026-12-13 | §4 | #5 done; #6 no longer blocks the C1 baseline, rescoped to batch mode and direct callers | C1 runs headless through the runner after #5 and matches the interactive baseline |
| 2026-12-13 | §4 | #6 done; acceptance criterion now probe v5 | Geometry and a-distances calculated in CORE (single loadcase, as before); probe green with the C1 baseline |
| 2026-12-13 | §4 | #4 done; XML gets the `Anet_pargrain1/2` connection attributes | The 6.2net tension/compression choice was lost in XML files and headless runs (silently treated as tension); files without it still default to tension |
| 2026-12-17 | §4 | Items 15 (stale values of disabled fields) and 16 (geometry point `O`) added | A dowel exported the head diameter of an earlier screw calculation; every Section 8 run warns about the protected name `O` |
| 2026-12-17 | §4 | Item 17 (NODEMaple settings file for the Maple version) added | The `MAPLE` user variable overrides the version chosen in Grasshopper and mixes Maple versions |
| 2026-12-18 | §4 | #17 done | 12 catalogue/runner scripts, the fastener runner and `build.ps1` choose Maple via input → settings file → newest; tested: selection rules, a real cmaple start (settings 2026 with `MAPLE` = 2027 runs a clean 2026), Utils build with settings file and `-MapleVersion` |
| 2026-12-18 | §4 | #14 done | README: Codeberg = releases, GitHub = development, no mirror; Maple version via settings file instead of `MAPLE` |
| 2026-12-18 | §4 | #16 done | Geometry origin `O` (protected in Maple) renamed `BOrigin`; the "protected name O" warning on Maple 2027 no longer appears |
| 2026-12-18 | §4 | Items 18 (all fastener examples), 19 (fastener icons) and 20 (user objects folder) added | Only C1 is verified among the fastener examples; the new fastener components have no icons or user objects yet |
| 2026-12-19 | §5.2.1 | Build stamp and version report | Every library build saves `NODEBuildInfo_<Lib>` (build time, Maple used to build, Git commit, "+ uncommitted changes" flag; `build/BuildStamp.mpl`). `NODEBridge:-Session` prints `REC|env|maple|...` and `REC|env|library|<lib>|<built>|<Maple>|<commit>|<workbook>` first; TimberDesignCheck, TimberFastenerDesign and XMLRunner show them in a new `versions` output and at the top of `debug`. Tested: all 5 libraries built with the stamp, C1 via XMLRunner unchanged (1.8115 / 13 / 812) |
| 2026-12-20 | §2.4, §4 | Grasshopper naming rule (snake_case inputs and outputs, optional inputs marked and listed last, missing required inputs named); item 24 added for the fastener input components | The fastener input components used PascalCase, everything else snake_case; whether an input was optional was not visible from the component |
| 2026-12-20 | §4 | Steel members in the Grasshopper fastener path | The member whose connection material is "Steel" is written to the sheet's steel fields (`activematerialsteel` "standard / grade / thickness class", `activesectionsteel`, `*steel` geometry; its own member fields `false`), as the sheet does. The thickness class follows from the plate thickness when SubClass is empty and is checked against it. Tested: NTNU C4 built through the components gives the reference XML (apart from #15 `fastener_dh`) and identical results for all checks and loadcases (3.4738 / Fv,Rd / AnnexA); timber–timber XML unchanged |
| 2026-12-20 | §2.3 | Connection build-up in headless runs | `calculate_t_total` stores the sheet's build-up text ("14 shearplanes: 2*40mm timber + … = 569.0mm") in `calculatedvalues["connectionBuildup"]`; `NODEBridge:-RunLoadcases` prints it as `REC|info|buildup|<text>`; TimberFastenerDesign shows it in a new `buildup` output, XMLRunner in `debug`. A washer on a dowel or nail is ignored with a warning instead of an error, as in the sheet. Tested: NTNU C1–C4 give the sheet's text, results unchanged |
| 2026-12-20 | §4 | EC5_82: timber–timber connections with more than 2 shear planes and equal lamellas | `calculate_F_vR` uses the single-shear-plane modes (`F_vRkmin["1ta"/"1tb"]`, fig. 8.2 a–f) for the two outer shear planes when there are more than 2, but computed them only for 1 shear plane or a separate outer lamella (`bout1`); with equal lamellas the run stopped in a comparison with unassigned values. Now also computed for more than 2 shear planes. Found with Holzbau B.2.2 entered without its 36 mm outer lamella: now 0.9583 instead of an error. Tested: all 13 fastener examples unchanged |
| 2026-12-22 | §4 | #18: Grasshopper canvas results recorded | 8 of 13 fastener examples reproduced on the Grasshopper canvas; the other 5 add no new case and are covered by the XML runner baselines |
| 2026-12-23 | §2.4 | Grasshopper input names of the fastener components (#24) | snake_case for all fastener inputs and the shear connector catalogue; Eurocode symbols (`F_axd`, `M_yd`, `f_814`) keep their notation; a component may keep the input order of its Maple sheet block (TimberFastenerPattern). Outputs of the components are unchanged, so XML files and results do not change |
| 2026-12-25 | §2.3 | Fastener distances in headless runs | `NODEBridge:-RunLoadcases` prints `REC|dist|<lc>|<member>|<name>|<actual>|<min>|<min any angle>|<status>` per Section 8 loadcase, from `calculatedvalues["distance"]` and checked as `PrintMinimumdistance` colours the sheet (values rounded to mm before the comparison). TimberFastenerDesign gets `distance_tree` (per loadcase) and `distance_names`, `distance_actual`, `distance_min` (largest over all loadcases), `distance_min_any`, `distance_margin`, `distance_margin_any` (branch per member). Results unchanged |
| 2026-12-25 | §2.3 | Stale values of disabled fields (#15) | The Timber sheet readers write `false` for a disabled head diameter and disabled cut fields instead of an earlier value; the XML import disables such a field again. Results do not change |
| 2026-12-25 | §4 | 8.1.4 splitting deviations explained (#22) | No change: with the German NA check on, the smaller η of EC5 8.4 and the German NA method is reported; both methods match Limtreboka 19 and NTNU C2 when compared separately |
| 2026-12-25 | §4 | 8.1.2 deviations explained (#21) | No change: C1 differs by the dowel steel in the database (f_u,k 520 vs 600), C3 by NODEMaple's per-fastener check with angle-interpolated n_ef (kept), C5 by the rope effect NODEMaple always includes for bolts |
| 2026-12-25 | §4 | 6.2 net section with dowels (#23) | Dowel holes in timber are deducted with d instead of d + 1 mm (EC5 10.4.4); NTNU C1, C2 and C4 now match the reference net section; new backlog #25 for the moment at the outer fastener column |
| 2026-12-25 | §4 | 6.2 net section moment at the outer fastener column (#25) | 6.2net uses per member the moment at its outermost fastener column instead of the group-centre moment; NTNU C3 replaced by C3 left/right with F_v,d positive upwards; only C3 changes (6.2net 0.296 → 0.303) |
| 2026-12-25 | §4 | 8.1.4 NA DE limits h_e/h at the boundary (#27) | h_e/h is compared with a tolerance at 0.7 and 0.2; at h_e/h = 0.7 exactly the German NA check now runs instead of giving η 0; only NTNU C3 changes (8.1.4 0 → 0.028) |
| 2026-12-25 | §2.4 | Load directions | Connection loads are forces on the connection in global axes (F_v positive upwards), not internal forces; written in §2.4, the TimberConnectionLoads header and the sheet's load information |
| 2026-12-25 | §4 | Beam with opening headless (#26) | NODEBridge and XMLRunner run "Timber beam with opening"; Limtreboka 18.1 reproduces the book (τ_max η 1.51); τ_ef is skipped for screws and its inverted ratio is corrected |
| 2026-12-26 | §2.3 | Warnings in headless runs | `NODEBridge:-RunLoadcases` prints `REC|warn|…` lines for all calculation types; results unchanged; new backlog #28 to show them in the other runners |
| 2026-12-26 | §4 | Beam with opening in Grasshopper (#26) | New components TimberBeamOpening and TimberBeamOpeningDesign; screw capacity counts all screws on one side, V_d and M_d by size, screws refused as sufficient reinforcement for h_d > 0.3 h. η of Limtreboka 18.1 and 18.2 unchanged |
| 2026-12-27 | §2.4 | Calculation warnings on the runners (#28) | TimberFastenerDesign, XMLRunner and TimberDesignCheck get the output `warnings` and orange runtime messages; "Fastener too long" only for dowels longer than the connection, not for bolts; results unchanged |
| 2026-12-27 | §2.4 | Output order of the runners | Results, additional information, calculation; same order on the component and in the script header |
| 2026-12-27 | §4 | Partial factor of CLT (#29) | CLT gets γM 1.15 instead of 9999; new backlog #30 for CLT connections and the CLT section |
| 2026-12-27 | §4 | Design of the code context (#12, #13) | Inventory of the annex-specific content and proposal: settings `generation` and `national_annex`, one table per annex; 2nd generation procedures in COP-10 |
| 2026-12-27 | §4 | New backlog items #31 and #32 | XML file as input of the design runners; schema for the XML files (the existing NODEMaple.xsd is outdated and unused) |
| 2026-12-27 | §4 | CLT connections and warning (#30) | Connections with CLT no longer stop with an error; warning on every CLT calculation; new backlog #33 for minimum distance rules that are never used |
| 2026-12-27 | §4 | Minimum distances of axially loaded screws (#33) | 8.7.2 distances are applied when F_ax,d > 0; 70 % reduction for nails between steel and timber also in "min any angle" |
| 2026-12-27 | §2.4 | XML file as input of the three design runners (#31) | New optional input `xml_input`; components without this input work as before |
| 2026-12-27 | §4 | Annex values in one Excel sheet, sorted by Eurocode (#13) | New sheet `national annex` in Materialdata.xlsx with the Norwegian values; the libraries still use the values in the code, reading the sheet is the next step |
| 2026-12-27 | §4 | Libraries read the national annex values from the sheet (#13) | New modules NODELoadsAnnex, NODETimberAnnex, NODESteelAnnex and NODEConcreteAnnex; results unchanged (29 examples, material and bolt values); Utils, Timber, Steel and Concrete must be rebuilt together |
| 2026-12-27 | §4 | Settings `generation` and `national_annex` (#12, #13) | Stored in `activesettings` and in the XML files; missing = 1st generation, Norwegian annex; other combinations are refused on import and before every calculation; results unchanged |
| 2026-12-27 | §4 | Settings shown in the sheets, Grasshopper and the results (#12, #13) | Two read-only fields in the sheets; optional inputs on ProjectParameters; line in the output `versions` of the runners |
| 2026-12-27 | §4 | Schema for the XML files (#32) | `NODEMaple.xsd` rewritten, `Check-XML.ps1` checks files against it without Maple; run it when the export or the examples change. Six unused attributes removed from Limtreboka example 19 |
| 2026-12-27 | §4 | Warning on import of XML files that do not match the schema (#32) | New module `NODEXMLSchema` in Utils, rules read from `NODEMaple.xsd` at build time; rebuild Utils after a change of the schema |
| 2026-12-27 | §4, §5.2–5.4 | Tag scheme `v1.x.y` instead of `v<year>.x`; 62net baseline 1.4927; 29 timber examples as baselines; layer gate compared with `main`; release notes as a file | Preparation of v1.8.0: the tags never followed the year scheme, and the baselines still had the values from before #23 and #25 |
| 2026-12-27 | §4 | Item 34 (bolt holes in the net moment of inertia) added | Review of the calculation changes for v1.8.0 |
| 2026-12-28 | §4, §5.1, §5.5 | Steps for publishing a release; item 35 (installation of the Grasshopper components); folder Grasshopper under the LGPL, the rest stays GPL | v1.8.0: Codeberg refused the upload (storage), and its automatic archives do not contain the workbooks. Food4Rhino does not accept the GPL for Rhino and Grasshopper content |
| 2026-12-28 | §4, §5.1 | #34 done; items 36 (split rings in the net moment of inertia) and 37 (governing clause changes between runs); new campaign branch `COP-10-Buenos-Aires` from v1.8.1 | Bolt holes were deducted with different diameters in net area and net moment of inertia |
| 2026-12-29 | §4, §5.3 | Milestones of COP-10; items 38 (generated data sheets) and 39 (input from Rhino or IFC models); 2nd generation Eurocodes postponed | Priorities for the campaign |
| 2026-12-30 | §4 | #36 (split rings in the net moment of inertia) and #37 (fixed governing clause) done | Bug fixes of COP-10 |
| 2026-12-30 | §4 | #38 done: source sheets collected by the build, naming rules for sheets and headers | Copying by hand; the fastener import had been missing from the build |
| 2026-12-30 | §4 | #41 done: a data sheet that cannot be read stops the build | One failed Excel import had left old data in a library without stopping the build |

---

*This contract lives in the repository (suggested:
`docs/ARCHITECTURE_CONTRACT.md`) and is enforced by the build gate in §3.
Amendments require a PR citing the incident or case that motivates them.*
