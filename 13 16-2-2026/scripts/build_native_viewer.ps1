param(
    [string]$Config = "Release"
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$SrcDir = Join-Path $Root "viewer_native"
$BuildDir = Join-Path $Root "viewer_native\build"
$VenvScripts = Join-Path $Root ".venv\Scripts"
$PythonExe = Join-Path $VenvScripts "python.exe"
$CmakeExe = Join-Path $VenvScripts "cmake.exe"

if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}
if (-not (Test-Path $CmakeExe)) {
    $CmakeExe = "cmake"
}

# Keep build directory clean to avoid generator/cache mismatch.
if (Test-Path $BuildDir) {
    Remove-Item -Recurse -Force $BuildDir
}
New-Item -ItemType Directory -Path $BuildDir | Out-Null

Push-Location $BuildDir
try {
    & $PythonExe -m pip install --upgrade pybind11 cmake
    $pybindCmakeDir = (& $PythonExe -m pybind11 --cmakedir).Trim()
    & $CmakeExe -G "Visual Studio 17 2022" -A x64 -S $SrcDir -B $BuildDir -Dpybind11_DIR="$pybindCmakeDir"
    & $CmakeExe --build $BuildDir --config $Config
    $built = Get-ChildItem -Path $BuildDir -Recurse -Filter "native_viewer*.pyd" -ErrorAction SilentlyContinue
    if (-not $built) {
        throw "Build finished but native_viewer*.pyd was not found."
    }
    $latest = $built | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    $dst = Join-Path $Root $latest.Name
    Copy-Item -Path $latest.FullName -Destination $dst -Force
    Write-Host "Native viewer build finished:"
    $built | ForEach-Object { Write-Host "  $($_.FullName)" }
    Write-Host "Copied to runtime path:"
    Write-Host "  $dst"
}
finally {
    Pop-Location
}
