# Build PyVoyager and compile its Inno Setup installer.
$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$exeScript = Join-Path $projectRoot "build_exe.ps1"
$issPath = Join-Path $projectRoot "installer\setup.iss"
if (-not (Test-Path -LiteralPath $issPath -PathType Leaf)) { throw "Inno Setup script not found: $issPath" }
& $exeScript
if ($LASTEXITCODE -ne 0) { throw "PyVoyager build failed with exit code $LASTEXITCODE." }
$isccCommand = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
$candidates = @(
    "C:\Program Files (x86)\Inno Setup 7\ISCC.exe",
    "C:\Program Files\Inno Setup 7\ISCC.exe",
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe"
)
$isccPath = if ($isccCommand) { $isccCommand.Source } else { $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1 }
if (-not $isccPath) { throw "Inno Setup 6/7 compiler (ISCC.exe) was not found." }
& $isccPath $issPath
if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed with exit code $LASTEXITCODE." }
