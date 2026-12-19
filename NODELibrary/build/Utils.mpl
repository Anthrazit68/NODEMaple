# Build script for NODELibrary.Utils.maple - generated from the workbook "Create" script.
# Expects the variable `target` to be set before reading this file:
#   in the workbook:   target := "this://": read "build/Utils.mpl":
#   command line:      see build.ps1 (target = path to the .maple workbook)
# $include paths are relative to the NODELibrary folder.

$include "Tools/NODEFunctions.mm"
savelib('NODEFunctions', target):

$include "Tools/NODEPresentation.mm"
savelib('NODEPresentation', target):

$include "Tools/NODEXML.mm"
savelib('NODEXML', target):

$include "Tools/NODEDocumentCommon.mm"
savelib('NODEDocumentCommon', target):

$include "Tools/NODEBridge.mm"
savelib('NODEBridge', target):


# build stamp (library, Maple version, Git commit) - see build/BuildStamp.mpl
buildlib := "Utils":
$include "build/BuildStamp.mpl"
