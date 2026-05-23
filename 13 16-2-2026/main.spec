# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

project_root = Path(__file__).resolve().parent

binaries = []
hiddenimports = []

font_datas = []
fonts_dir = project_root / "assets" / "fonts"
if fonts_dir.exists():
    for font in fonts_dir.glob("*.ttf"):
        font_datas.append((str(font), "assets/fonts"))
    for font in fonts_dir.glob("*.otf"):
        font_datas.append((str(font), "assets/fonts"))

all_datas = font_datas

viewer3d_datas = []
viewer3d_assets_dir = project_root / "assets" / "viewer3d"
if viewer3d_assets_dir.exists():
    for asset in viewer3d_assets_dir.rglob("*"):
        if not asset.is_file():
            continue
        rel_parent = asset.parent.relative_to(project_root / "assets")
        viewer3d_datas.append((str(asset), str(Path("assets") / rel_parent)))
all_datas.extend(viewer3d_datas)

native_bins = []
seen_names = set()
for pyd in project_root.rglob("native_viewer*.pyd"):
    if pyd.name in seen_names:
        continue
    seen_names.add(pyd.name)
    native_bins.append((str(pyd), "."))
binaries.extend(native_bins)

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=all_datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='main',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
