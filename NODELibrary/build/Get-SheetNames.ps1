# Get-SheetNames.ps1 : print the sheet names of an Excel file (backlog #38)
# Copyright (C) 2026  Andreas Zieritz
# License: GNU General Public License, version 3 or any later version
#
# Used by Tools/NODECollectSheets.mm. Maple's ExcelTools:-WorkbookData only works in the
# Maple window, not in a command line build. Works while the file is open in Excel.
#
# Output: name/name/.../name//name/name/.../name//  = the list twice, written in one piece.
# Maple has lost a line break between two names once (2026-12-30). The reader therefore
# compares both copies. "/" is not allowed in sheet names.
param([Parameter(Mandatory = $true)][string]$Path)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$stream = [IO.File]::Open((Resolve-Path -LiteralPath $Path).ProviderPath, 'Open', 'Read', 'ReadWrite')
try {
    $zip = New-Object IO.Compression.ZipArchive($stream, [IO.Compression.ZipArchiveMode]::Read)
    $reader = New-Object IO.StreamReader($zip.GetEntry('xl/workbook.xml').Open())
    $xml = [xml]$reader.ReadToEnd()
    $list = @($xml.workbook.sheets.sheet | ForEach-Object { $_.name }) -join '/'
    [Console]::Out.Write($list + '//' + $list + '//')
} finally {
    $stream.Close()
}
