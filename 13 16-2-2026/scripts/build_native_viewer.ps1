param(
    [string]$Config = "Release"
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$SrcDir = Join-Path $Root "viewer_native"
$BuildDir = Join-Path $Root "viewer_native\build"

# Keep build directory clean to avoid generator/cache mismatch.
if (Test-Path $BuildDir) {
    Remove-Item -Recurse -Force $BuildDir
}
New-Item -ItemType Directory -Path $BuildDir | Out-Null

Push-Location $BuildDir
try {
    python -m pip install --upgrade pybind11 cmake
    $pybindCmakeDir = python -m pybind11 --cmakedir
    cmake -G "Visual Studio 17 2022" -A x64 -S $SrcDir -B $BuildDir -Dpybind11_DIR="$pybindCmakeDir"
    cmake --build $BuildDir --config $Config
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
