param([switch]$Confirmed)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$IconPath = Join-Path $ProjectRoot "assets\EMRPS.ico"
$SpecPath = Join-Path $ProjectRoot "packaging\pyinstaller\EMRPS.spec"
$RequirementsPath = Join-Path $ProjectRoot "docs\requirements-build.txt"
$BuildPython = Join-Path $ProjectRoot ".venv-build\Scripts\python.exe"

if (-not $Confirmed) {
    throw "Build is held. Run this script with -Confirmed only after the icon is in place and the user has approved the build."
}
if (-not (Test-Path -LiteralPath $IconPath -PathType Leaf)) {
    throw "EMRPS.ico is missing. Place it in assets before building."
}
if (-not (Test-Path -LiteralPath $BuildPython -PathType Leaf)) {
    $PythonCommand = Get-Command python -ErrorAction Stop
    & $PythonCommand.Source -m venv (Join-Path $ProjectRoot ".venv-build")
    if ($LASTEXITCODE -ne 0) { throw "Could not create the isolated build environment." }
}

& $BuildPython -m pip install -r $RequirementsPath
if ($LASTEXITCODE -ne 0) { throw "Could not install the build dependencies." }
& $BuildPython -m pip install -e $ProjectRoot
if ($LASTEXITCODE -ne 0) { throw "Could not install the EMRPS application package." }
& $BuildPython -m PyInstaller --clean --noconfirm --distpath (Join-Path $ProjectRoot "dist") --workpath (Join-Path $ProjectRoot "build") $SpecPath
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }
