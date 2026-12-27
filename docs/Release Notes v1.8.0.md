# NODEMaple v1.8.0

Main news: timber connections and beams with openings can be designed from Grasshopper, and several calculation errors are corrected. **Some results differ from v1.7.1.** Please read "Changed results" before you reuse older calculations.

## After updating

1. Run "Install NODELibrary.mw", then close Maple and start it again.
2. Copy the files in Grasshopper/userobjects to the Grasshopper UserObjects folder again.
3. In older Grasshopper files, replace the NODEMaple components with the new ones. Names of inputs and outputs have changed.

## Changed results

| Calculation | Change | Effect |
|---|---|---|
| Connections, net section (EC5 6.2) | Dowel holes in timber are deducted with the dowel diameter d, no longer d + 1 mm. Bolt holes keep d + 1 mm. | Slightly lower utilization with dowels |
| Connections, net section (EC5 6.2) | The moment is taken at the outermost fastener column of each member, not at the centre of the group. | Higher or lower utilization when moment and shear act together |
| Beams with openings, screws | The bond stress check was calculated the wrong way round. It applies to glued-in rods and is no longer used for screws. | Lower or higher utilization |
| Beams with openings, screws | All screws are counted in the withdrawal capacity. | Lower utilization with several screws |
| Beams with openings, screws | Screws are refused as reinforcement when the opening is higher than 0.3 h. | Message instead of a result |
| Splitting (EC5 8.1.4), German annex | The check is now also made when h_e/h is exactly 0.7. | A check that was missing is shown |
| Axially loaded screws (EC5 8.7.2) | The minimum distances 7d, 5d, 10d and 4d were never applied. | **Larger minimum distances: check older connections** |
| CLT | The partial factor γ_M is 1.15. It was missing, so utilizations were far too high. | Usable results, with a warning (see limitations) |
| Connections with more than two shear planes and equal lamellas | Can now be calculated. | Result instead of an error |
| Message "Fastener too long" | Is now only given for dowels. | Fewer messages |

Example NTNU C1 (loadcase 13): the net section utilization changes from 1.529 to 1.493. The governing utilization, 1.811, is unchanged.

## New

**Grasshopper**
- Design of timber connections with fasteners (EC5 section 8)
- Design of timber beams with openings
- Calculation of saved NODEMaple XML files. The design components can also read such a file directly through the input "xml_input".
- Minimum distances and warnings are shown as outputs of the fastener design.
- The Maple version can be chosen in a settings file (see README).

**Maple workbooks and library**
- Eurocode generation and national annex are stored with each calculation and shown in the timber, steel and concrete workbooks. Other choices than the supported one are refused.
- The nationally determined values are collected in the Excel files in NODELibrary/Data.
- The XML format is described in a schema. A warning appears when an imported file does not match it, and NODELibrary/Check-XML.ps1 checks files without Maple.

## Known limitations

- Only the 1st generation of the Eurocodes with the Norwegian annex is supported. The German annex is used only for splitting (8.1.4) and beams with openings.
- CLT is calculated as a solid section. Cross layers and rolling shear are not considered, which can be unconservative.
- Openings can be reinforced with screws only, not with glued plates.
- Radial fastener patterns are not available in Grasshopper.
- "xml_input" reads files with one position only.

## Checks

29 timber examples (Limtreboka and NTNU, among others) were recalculated with the libraries of this release and agree with the recorded results. The recorded results include the changes listed above.
