# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
import imageio_ffmpeg


project_dir = Path(SPECPATH)
binaries = [(imageio_ffmpeg.get_ffmpeg_exe(), "imageio_ffmpeg/binaries")]
wv2_loader = project_dir / "pyvoyager" / "bin" / "WebView2Loader.dll"
if wv2_loader.is_file():
    binaries.append((str(wv2_loader), "."))

a = Analysis(
    [str(project_dir / "pyvoyager" / "__main__.py")],
    pathex=[str(project_dir)],
    binaries=binaries,
    datas=[(str(project_dir / "pyvoyager" / "assets"), "pyvoyager/assets")],
    hiddenimports=["PyQt6.QtMultimedia", "PyQt6.QtPrintSupport", "PyQt6.QtSvg"],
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
    [],
    exclude_binaries=True,
    name="PyVoyager",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    contents_directory=".",
    icon=str(project_dir / "pyvoyager" / "assets" / "brand" / "PyVoyager-Logo.ico"),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="PyVoyager",
)
