<#
.SYNOPSIS
    Builds the NODELibrary workbooks from source with cmaple (no Maple GUI needed).

.DESCRIPTION
    For each library (Utils, Structure, Timber, Steel, Concrete - in this order,
    because later libraries use the earlier ones) this script:
      1. runs build\<Library>.mpl in a fresh cmaple, saving every module into
         NODELibrary.<Library>.maple (savelib into the existing workbook),
      2. starts another fresh cmaple and checks that every module listed in the
         build file loads from the workbook (the "rebuild, then verify" step of
         the Architecture Contract, section 3).

    IMPORTANT: close the workbooks in the Maple window before building.
    cmaple cannot create a new workbook; the .maple files must already exist.

.EXAMPLE
    .\build.ps1                      # build all libraries
.EXAMPLE
    .\build.ps1 -Lib Structure       # build only NODELibrary.Structure.maple
.EXAMPLE
    .\build.ps1 -OutDir C:\temp\nb   # build into copies in another folder
#>
param(
    [ValidateSet('Utils', 'Structure', 'Timber', 'Steel', 'Concrete')]
    [string[]]$Lib = @('Utils', 'Structure', 'Timber', 'Steel', 'Concrete'),

    # Folder holding the NODELibrary.*.maple workbooks to build into. Default: this folder.
    [string]$OutDir = $PSScriptRoot,

    # Path to cmaple.exe. Default: newest Maple under Program Files.
    [string]$Cmaple = ''
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$order = @('Utils', 'Structure', 'Timber', 'Steel', 'Concrete')

if ($Cmaple -eq '') {
    $found = Get-ChildItem 'C:\Program Files\Maple *\bin.X86_64_WINDOWS\cmaple.exe' -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -First 1
    if ($null -eq $found) { throw 'cmaple.exe not found - pass -Cmaple <path>' }
    $Cmaple = $found.FullName
}

function ConvertTo-MaplePath([string]$p) { return ((Resolve-Path $p).Path -replace '\\', '/') }

function Invoke-Cmaple([string]$code) {
    $tmp = Join-Path $env:TEMP ("nodebuild_" + [guid]::NewGuid().ToString('N') + '.mpl')
    Set-Content -Path $tmp -Value $code -Encoding ascii
    try {
        Push-Location $root    # Create_*.mm scripts use paths relative to NODELibrary
        $out = & $Cmaple -q -I $root $tmp 2>&1 | Out-String
    } finally {
        Pop-Location
        Remove-Item $tmp -ErrorAction SilentlyContinue
    }
    return $out
}

# libname: all target workbooks, so a library builds against the freshly built ones
$libnames = ($order | ForEach-Object {
    $wb = Join-Path $OutDir "NODELibrary.$_.maple"
    if (Test-Path $wb) { '"' + (ConvertTo-MaplePath $wb) + '"' }
}) -join ', '

$failed = @()
foreach ($l in ($order | Where-Object { $Lib -contains $_ })) {
    $wb = Join-Path $OutDir "NODELibrary.$l.maple"
    if (-not (Test-Path $wb)) { throw "Workbook not found: $wb (cmaple cannot create workbooks)" }
    $target = ConvertTo-MaplePath $wb
    $buildFile = "build/$l.mpl"
    $modules = Select-String -Path (Join-Path $root $buildFile) -Pattern "savelib\('([^']+)'" |
        ForEach-Object { $_.Matches[0].Groups[1].Value }

    Write-Host "=== $l -> $target" -ForegroundColor Cyan

    # 1. build
    $out = Invoke-Cmaple @"
libname := $libnames, libname:
target := "$target":
read "$buildFile":
printf("NODEBUILD-DONE\n");
"@
    if ($out -match 'Error,' -or $out -notmatch 'NODEBUILD-DONE') {
        Write-Host $out
        Write-Host "BUILD FAILED: $l" -ForegroundColor Red
        $failed += $l
        continue
    }

    # 2. verify in a fresh session that each module loads from the workbook
    $checks = ($modules | ForEach-Object {
        "try printf(`"%-36s %d exports\n`", `"$_`", nops([exports($_)])) catch: printf(`"%-36s NOT A MODULE\n`", `"$_`") end try;"
    }) -join "`n"
    $out = Invoke-Cmaple @"
libname := $libnames, libname:
$checks
"@
    Write-Host $out
    if ($out -match 'NOT A MODULE' -or $out -match 'Error,') {
        Write-Host "VERIFY FAILED: $l" -ForegroundColor Red
        $failed += $l
    }
}

if ($failed.Count -gt 0) {
    Write-Host ("Failed: " + ($failed -join ', ')) -ForegroundColor Red
    exit 1
}
Write-Host 'All requested libraries built and verified.' -ForegroundColor Green
