# Build script for NODELibrary.Timber.maple - generated from the workbook "Create" script.
# Expects the variable `target` to be set before reading this file:
#   in the workbook:   target := "this://": read "build/Timber.mpl":
#   command line:      see build.ps1 (target = path to the .maple workbook)
# $include paths are relative to the NODELibrary folder.

$include "Tools/NODESortedString.mm"   # deterministic Data_*.mm output
$include "Tools/NODEImportSheet.mm"    # reading Excel; no saving after an error (backlog #41)
$include "Tools/NODECollectSheets.mm"  # rows of the source sheets <Type>_<name> (backlog #38)

$include "Tools/Create_NODENationalAnnex.mm"
CreateNationalAnnex(["EN 1995-1-1"], [
	["EN 1995-1-1", "gamma_M", "Solid timber"],
	["EN 1995-1-1", "gamma_M", "Glued laminated timber"],
	["EN 1995-1-1", "gamma_M", "CLT"],
	["EN 1995-1-1", "gamma_M", "Connections"],
	["EN 1995-1-1", "k_cr", "Solid timber"],
	["EN 1995-1-1", "k_cr", "Glued laminated timber"],
	["EN 1995-1-1", "k_cr", "CLT"]], "Timber/Data_NODETimberAnnex.mm"):
$include "Timber/NODETimberAnnex.mm"
savelib('NODETimberAnnex', target):

$include "Timber/Create_NODETimberFasteners.mm"
$include "Timber/NODETimberFasteners.mm"
savelib('NODETimberFasteners', target):

$include "Timber/Create_NODETimberFastenersSharpMetal.mm"
$include "Timber/NODETimberFastenersSharpMetal.mm"
savelib('NODETimberFastenersSharpMetal', target):

$include "Timber/Create_NODETimberFastenersWashers.mm"
$include "Timber/NODETimberFastenersWashers.mm"
savelib('NODETimberFastenersWashers', target):

$include "Timber/Create_NODETimberMaterial.mm"
$include "Timber/NODETimberMaterial.mm"
savelib('NODETimberMaterial', target):

$include "Timber/Create_NODETimberSections.mm"
$include "Timber/NODETimberSections.mm"
savelib('NODETimberSections', target):

$include "Timber/Create_NODETimberSplitRing.mm"
$include "Timber/NODETimberSplitRing.mm"
savelib('NODETimberSplitRing', target):

$include "Timber/Create_NODETimberToothedPlateConnectors.mm"
$include "Timber/NODETimberToothedPlateConnectors.mm"
savelib('NODETimberToothedPlateConnectors', target):

$include "Timber/NODETimberEN1995.mm"
savelib('NODETimberEN1995', target):

$include "Timber/NODETimberGUI.mm"
savelib('NODETimberGUI', target):



# build stamp (library, Maple version, Git commit) - see build/BuildStamp.mpl
buildlib := "Timber":
$include "build/BuildStamp.mpl"
