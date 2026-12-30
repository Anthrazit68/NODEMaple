# Build script for NODELibrary.Steel.maple - generated from the workbook "Create" script.
# Expects the variable `target` to be set before reading this file:
#   in the workbook:   target := "this://": read "build/Steel.mpl":
#   command line:      see build.ps1 (target = path to the .maple workbook)
# $include paths are relative to the NODELibrary folder.

$include "Tools/NODESortedString.mm"   # deterministic Data_*.mm output
$include "Tools/NODEImportSheet.mm"    # reading Excel; no saving after an error (backlog #41)

$include "Tools/Create_NODENationalAnnex.mm"
CreateNationalAnnex(["EN 1993-1-1", "EN 1993-1-8"], [
	["EN 1993-1-1", "gamma_M0", "Buildings"],
	["EN 1993-1-1", "gamma_M1", "Buildings"],
	["EN 1993-1-1", "gamma_M2", "Buildings"],
	["EN 1993-1-8", "gamma_M2", "Bolts"]], "Steel/Data_NODESteelAnnex.mm"):
$include "Steel/NODESteelAnnex.mm"
savelib('NODESteelAnnex', target):

$include "Steel/Create_NODESteelBolts.mm"
$include "Steel/NODESteelbolts.mm"
savelib('NODESteelbolts', target):

$include "Steel/Create_NODESteelMaterial.mm"
$include "Steel/NODESteelMaterial.mm"
savelib('NODESteelMaterial', target):

$include "Steel/Create_NODESteelProfiles_CF_RHS.mm"
$include "Steel/NODESteelProfiles_CF_RHS.mm"
savelib('NODESteelProfiles_CF_RHS', target):

$include "Steel/Create_NODESteelProfiles_CF_SHS.mm"
$include "Steel/NODESteelProfiles_CF_SHS.mm"
savelib('NODESteelProfiles_CF_SHS', target):

$include "Steel/Create_NODESteelProfiles_H.mm"
$include "Steel/NODESteelProfiles_H.mm"
savelib('NODESteelProfiles_H', target):

$include "Steel/Create_NODESteelProfiles_HF_RHS.mm"
$include "Steel/NODESteelProfiles_HF_RHS.mm"
savelib('NODESteelProfiles_HF_RHS', target):

$include "Steel/Create_NODESteelProfiles_HF_SHS.mm"
$include "Steel/NODESteelProfiles_HF_SHS.mm"
savelib('NODESteelProfiles_HF_SHS', target):

$include "Steel/Create_NODESteelProfiles_I.mm"
$include "Steel/NODESteelProfiles_I.mm"
savelib('NODESteelProfiles_I', target):

$include "Steel/NODESteelProfiles.mm"
savelib('NODESteelProfiles', target):

$include "Steel/NODESteelEN1993.mm"
savelib('NODESteelEN1993', target):


# build stamp (library, Maple version, Git commit) - see build/BuildStamp.mpl
buildlib := "Steel":
$include "build/BuildStamp.mpl"
