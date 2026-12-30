# Get-SheetNames.ps1 : print the sheet names of an Excel file, one per line (backlog #38)
# Copyright (C) 2026  Andreas Zieritz
# License: GNU General Public License, version 3 or any later version
#
# Used by Tools/NODECollectSheets.mm. Maple's ExcelTools:-WorkbookData only works in the
# Maple window, not in a command line build. Works while the file is open in Excel.
param([Parameter(Mandatory = $true)][string]$Path)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$stream = [IO.File]::Open((Resolve-Path -LiteralPath $Path).ProviderPath, 'Open', 'Read', 'ReadWrite')
try {
    $zip = New-Object IO.Compression.ZipArchive($stream, [IO.Compression.ZipArchiveMode]::Read)
    $reader = New-Object IO.StreamReader($zip.GetEntry('xl/workbook.xml').Open())
    $xml = [xml]$reader.ReadToEnd()
    $xml.workbook.sheets.sheet | ForEach-Object { $_.name }
} finally {
    $stream.Close()
}
