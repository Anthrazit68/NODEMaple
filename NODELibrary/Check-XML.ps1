<#
.SYNOPSIS
    Checks NODEMaple XML files against the schema NODEMaple.xsd (no Maple needed).

.DESCRIPTION
    Lists every file with OK or with its errors (line number and reason).
    The exit code is the number of files with errors. The files are only read.

.EXAMPLE
    .\Check-XML.ps1                          # all example files
.EXAMPLE
    .\Check-XML.ps1 "C:\temp\My export.xml"  # one file or folder
#>
param([string[]]$Path = @((Join-Path $PSScriptRoot '..\Examples')))

$ErrorActionPreference = 'Stop'      # a broken schema must not look like broken files
[System.Threading.Thread]::CurrentThread.CurrentUICulture = 'en-US'
$settings = New-Object System.Xml.XmlReaderSettings
$settings.ValidationType = [System.Xml.ValidationType]::Schema
$settings.ValidationFlags = $settings.ValidationFlags -bor [System.Xml.Schema.XmlSchemaValidationFlags]::ReportValidationWarnings
$null = $settings.Schemas.Add($null, (Join-Path $PSScriptRoot 'NODEMaple.xsd'))
$settings.Schemas.Compile()
$script:messages = New-Object System.Collections.ArrayList
$settings.add_ValidationEventHandler({ param($s, $e) $null = $script:messages.Add("line $($e.Exception.LineNumber): $($e.Message)") })

$files = foreach ($p in $Path) {
    if (-not (Test-Path -LiteralPath $p)) { throw "Not found: $p" }
    Get-ChildItem -LiteralPath $p -Recurse -File | Where-Object { $_.Extension -eq '.xml' }
}
$bad = 0
foreach ($f in $files) {
    $script:messages.Clear()
    $reader = [System.Xml.XmlReader]::Create($f.FullName, $settings)
    try { while ($reader.Read()) { } }
    catch { $null = $script:messages.Add("cannot be read: $($_.Exception.Message)") }
    finally { $reader.Close() }
    if ($script:messages.Count -eq 0) { "OK     $($f.Name)" }
    else { $bad++; "ERROR  $($f.Name)"; $script:messages | ForEach-Object { "         $_" } }
}
"$(@($files).Count) files, $bad with errors"
exit $bad
