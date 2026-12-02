param(
    [string]$DistDir = "dist_clean",
    [string]$WorkDir = "build_clean",
    [switch]$SkipNativeBuild
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$PyInstaller = Join-Path $Root ".venv\Scripts\pyinstaller.exe"
$SpecPath = Join-Path $Root "main.spec"
$DistPath = Join-Path $Root $DistDir
$BuildPath = Join-Path $Root $WorkDir
$NativeModule = Get-ChildItem -Path $Root -Filter "native_viewer*.pyd" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1

if (-not (Test-Path $PyInstaller)) {
    throw "PyInstaller was not found in the project virtualenv: $PyInstaller"
}

if (Test-Path $DistPath) {
    Remove-Item -Recurse -Force $DistPath
}
if (Test-Path $BuildPath) {
    Remove-Item -Recurse -Force $BuildPath
}

if ($SkipNativeBuild) {
    if (-not $NativeModule) {
        throw "SkipNativeBuild was requested but native_viewer*.pyd is missing."
    }
    Write-Host "Skipping native viewer rebuild and reusing:"
    Write-Host "  $($NativeModule.FullName)"
}
else {
    Write-Host "Building native viewer..."
    & (Join-Path $Root "scripts\build_native_viewer.ps1") -Config Release
}

Write-Host "Building packaged app..."
& $VenvPython -m PyInstaller --noconfirm --distpath $DistPath --workpath $BuildPath $SpecPath

Write-Host "Build complete:"
Write-Host "  $DistPath"
