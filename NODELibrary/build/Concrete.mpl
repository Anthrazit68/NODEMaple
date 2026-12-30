# Build script for NODELibrary.Concrete.maple - generated from the workbook "Create" script.
# Expects the variable `target` to be set before reading this file:
#   in the workbook:   target := "this://": read "build/Concrete.mpl":
#   command line:      see build.ps1 (target = path to the .maple workbook)
# $include paths are relative to the NODELibrary folder.

$include "Tools/NODESortedString.mm"   # deterministic Data_*.mm output
$include "Tools/NODEImportSheet.mm"    # reading Excel; no saving after an error (backlog #41)

$include "Tools/Create_NODENationalAnnex.mm"
CreateNationalAnnex(["EN 1992-1-1"], [
	["EN 1992-1-1", "gamma_C", "Concrete"],
	["EN 1992-1-1", "gamma_S", "Reinforcement"],
	["EN 1992-1-1", "alpha_cc", "Concrete"],
	["EN 1992-1-1", "alpha_ct", "Concrete"]], "Concrete/Data_NODEConcreteAnnex.mm"):
$include "Concrete/NODEConcreteAnnex.mm"
savelib('NODEConcreteAnnex', target):

$include "Concrete/Create_NODEConcreteMaterial.mm"
$include "Concrete/NODEConcreteMaterial.mm"
savelib('NODEConcreteMaterial', target):

$include "Concrete/NODEConcreteEN1992.mm"
savelib('NODEConcreteEN1992', target):


# build stamp (library, Maple version, Git commit) - see build/BuildStamp.mpl
buildlib := "Concrete":
$include "build/BuildStamp.mpl"
