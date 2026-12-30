# Build script for NODELibrary.Utils.maple - generated from the workbook "Create" script.
# Expects the variable `target` to be set before reading this file:
#   in the workbook:   target := "this://": read "build/Utils.mpl":
#   command line:      see build.ps1 (target = path to the .maple workbook)
# $include paths are relative to the NODELibrary folder.

$include "Tools/NODESortedString.mm"   # deterministic Data_*.mm output
$include "Tools/NODEImportSheet.mm"    # reading Excel; no saving after an error (backlog #41)

$include "Tools/Create_NODENationalAnnex.mm"
CreateNationalAnnex(["EN 1990"], [
	["EN 1990", "gamma_G", "Loads"],
	["EN 1990", "gamma_Q", "Loads"]], "Tools/Data_NODELoadsAnnex.mm"):
$include "Tools/NODELoadsAnnex.mm"
savelib('NODELoadsAnnex', target):

$include "Tools/NODEFunctions.mm"
savelib('NODEFunctions', target):

$include "Tools/NODEPresentation.mm"
savelib('NODEPresentation', target):

$include "Tools/Create_NODEXMLSchema.mm"
CreateXMLSchema("NODEMaple.xsd", "Tools/Data_NODEXMLSchema.mm"):
$include "Tools/NODEXMLSchema.mm"
savelib('NODEXMLSchema', target):

$include "Tools/NODEXML.mm"
savelib('NODEXML', target):

$include "Tools/NODEDocumentCommon.mm"
savelib('NODEDocumentCommon', target):

$include "Tools/NODEBridge.mm"
savelib('NODEBridge', target):


# build stamp (library, Maple version, Git commit) - see build/BuildStamp.mpl
buildlib := "Utils":
$include "build/BuildStamp.mpl"
