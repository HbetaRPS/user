param(
    [switch]$Confirmed,
    [string]$CompilerPath
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$IconPath = Join-Path $ProjectRoot "assets\EMRPS.ico"
$AppPath = Join-Path $ProjectRoot "dist\EMRPS\EMRPS.exe"
$ScriptPath = Join-Path $ProjectRoot "packaging\inno\EMRPS.iss"

if (-not $Confirmed) {
    throw "Installer compilation is held until the icon is in place and the user has approved it."
}
if (-not (Test-Path -LiteralPath $IconPath -PathType Leaf)) {
    throw "EMRPS.ico is missing. Place it in assets before compiling the installer."
}
if (-not (Test-Path -LiteralPath $AppPath -PathType Leaf)) {
    throw "The EMRPS application build is missing. Build the executable first."
}
if (-not $CompilerPath) {
    $Compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($Compiler) { $CompilerPath = $Compiler.Source }
}
if (-not $CompilerPath) {
    foreach ($Candidate in @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe")) {
        if (Test-Path -LiteralPath $Candidate -PathType Leaf) { $CompilerPath = $Candidate; break }
    }
}
if (-not $CompilerPath -or -not (Test-Path -LiteralPath $CompilerPath -PathType Leaf)) {
    throw "Inno Setup 6 compiler (ISCC.exe) was not found. Install it or pass -CompilerPath."
}

& $CompilerPath $ScriptPath
if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed." }
