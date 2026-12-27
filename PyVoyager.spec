# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
import imageio_ffmpeg


project_dir = Path(SPECPATH)
binaries = [(imageio_ffmpeg.get_ffmpeg_exe(), "imageio_ffmpeg/binaries")]
wv2_loader = project_dir / "pyvoyager" / "bin" / "WebView2Loader.dll"
if wv2_loader.is_file():
    binaries.append((str(wv2_loader), "."))

datas = [(str(project_dir / "pyvoyager" / "assets"), "pyvoyager/assets")]
for secret_file in sorted((project_dir / "pyvoyager" / "login").glob("client_secret_*.json")):
    datas.append((str(secret_file), "pyvoyager/login"))

a = Analysis(
    [str(project_dir / "pyvoyager" / "__main__.py")],
    pathex=[str(project_dir)],
    binaries=binaries,
    datas=datas,
    hiddenimports=[
        "PyQt6.QtMultimedia",
        "PyQt6.QtPrintSupport",
        "PyQt6.QtSvg",
        "pyvoyager.core.default_browser",
        "pyvoyager.core.engine",
        "pyvoyager.core.spectre",
        "pyvoyager.core.webview2",
        "pyvoyager.login.google_auth",
        "pyvoyager.ui.internal_pages",
        "pyvoyager.ui.quick_tools",
    ],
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
