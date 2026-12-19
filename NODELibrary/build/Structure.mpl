# Build script for NODELibrary.Structure.maple - generated from the workbook "Create" script.
# Expects the variable `target` to be set before reading this file:
#   in the workbook:   target := "this://": read "build/Structure.mpl":
#   command line:      see build.ps1 (target = path to the .maple workbook)
# $include paths are relative to the NODELibrary folder.

$include "Structure/NODEFastenerPattern.mm"
savelib('NODEFastenerPattern', target):

$include "Structure/NODEStatics.mm"
savelib('NODEStatics', target):


# build stamp (library, Maple version, Git commit) - see build/BuildStamp.mpl
buildlib := "Structure":
$include "build/BuildStamp.mpl"
