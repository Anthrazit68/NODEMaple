<#
.SYNOPSIS
    Copies the NODEMaple components to the UserObjects folder of Grasshopper.

.DESCRIPTION
    Started by "Install Grasshopper components.cmd". Copies the files in
    Grasshopper\userobjects to %APPDATA%\Grasshopper\UserObjects. Files with
    the same name but other content are saved in %APPDATA%\NODEMaple\backup
    before they are replaced. Other files in the folder are not touched.
#>
param(
    [string]$Target = (Join-Path $env:APPDATA 'Grasshopper\UserObjects'),
    [string]$BackupRoot = (Join-Path $env:APPDATA 'NODEMaple\backup'),
    [string]$MapleToolbox = (Join-Path $env:USERPROFILE 'maple\toolbox')
)
$ErrorActionPreference = 'Stop'
try {
    $source = Join-Path $PSScriptRoot 'userobjects'
    $files = @(Get-ChildItem -LiteralPath $source -Filter '*.ghuser' -File)
    if ($files.Count -eq 0) { throw "No components found in $source" }
    if (-not (Test-Path -LiteralPath $Target)) { $null = New-Item -ItemType Directory -Path $Target -Force }

    $backup = Join-Path $BackupRoot (Get-Date -Format 'yyyy-MM-dd HHmmss')
    $new = 0; $replaced = 0; $same = 0
    foreach ($f in $files) {
        $dest = Join-Path $Target $f.Name
        if (Test-Path -LiteralPath $dest) {
            if ((Get-FileHash -LiteralPath $dest).Hash -eq (Get-FileHash -LiteralPath $f.FullName).Hash) { $same++; continue }
            if (-not (Test-Path -LiteralPath $backup)) { $null = New-Item -ItemType Directory -Path $backup -Force }
            Copy-Item -LiteralPath $dest -Destination $backup
            $replaced++
        } else { $new++ }
        Copy-Item -LiteralPath $f.FullName -Destination $dest -Force
        Unblock-File -LiteralPath $dest      # files from a downloaded ZIP are marked as blocked
    }

    Write-Host "NODEMaple components: $new new, $replaced updated, $same already up to date."
    Write-Host "Folder: $Target"
    if ($replaced -gt 0) { Write-Host "The replaced files were saved in: $backup" }
    if (-not (Test-Path -Path (Join-Path $MapleToolbox 'NODELibrary.Utils'))) {
        Write-Host ''
        Write-Host 'NOTE: NODELibrary was not found in Maple. Open "Install NODELibrary.mw" in Maple and run it once.' -ForegroundColor Yellow
    }
    Write-Host ''
    if (Get-Process -Name 'Rhino' -ErrorAction SilentlyContinue) {
        Write-Host 'Rhino is running: close it and start it again to see the components.' -ForegroundColor Yellow
    } else { Write-Host 'Done. Start Rhino and Grasshopper: NODEMaple shows in the list.' }
    exit 0
}
catch {
    Write-Host "Installation failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'You can also copy the files in Grasshopper\userobjects to the UserObjects folder yourself'
    Write-Host '(in Grasshopper: File - Special Folders - User Object Folder).'
    exit 1
}
