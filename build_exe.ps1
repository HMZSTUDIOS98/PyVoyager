# Build the PyVoyager onedir application with the project spec.
param([string]$DistPath)
$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$DistPath = if ($DistPath) { [System.IO.Path]::GetFullPath($DistPath) } else { Join-Path $projectRoot "dist" }
$specPath = Join-Path $projectRoot "PyVoyager.spec"
if (-not (Test-Path -LiteralPath $specPath -PathType Leaf)) { throw "PyInstaller spec not found: $specPath" }
$pyInstaller = Get-Command "pyinstaller" -ErrorAction SilentlyContinue
if (-not $pyInstaller) { throw "PyInstaller was not found. Activate the project's Python environment first." }
Push-Location $projectRoot
try {
    & $pyInstaller.Source --noconfirm --clean --distpath $DistPath $specPath
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE." }
} finally { Pop-Location }
