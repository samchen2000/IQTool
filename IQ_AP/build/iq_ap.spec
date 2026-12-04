# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for building IQ_AP as a Windows single-file executable (IQ_AP.exe).

Usage on Windows:
    pyinstaller --clean --noconfirm build/iq_ap.spec
"""

from pathlib import Path

PROJECT_ROOT = Path(SPECPATH).resolve().parent
SRC_DIR = PROJECT_ROOT / "src"
RESOURCES_DIR = PROJECT_ROOT / "resources"

datas = [
    (str(RESOURCES_DIR), "resources"),
    (str(PROJECT_ROOT / "USER_MANUAL.md"), "."),
]

# Exclude unused heavy Qt and standard-library modules to reduce single-file .exe size & startup time
excludes = [
    "PySide6.QtWebEngine",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtQuick",
    "PySide6.QtQml",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtBluetooth",
    "PySide6.QtPositioning",
    "PySide6.QtSql",
    "PySide6.QtNetworkAuth",
    "tkinter",
    "matplotlib",
]

a = Analysis(
    [str(SRC_DIR / "iq_ap" / "main.py")],
    pathex=[str(SRC_DIR)],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "iq_ap.core.operators",
        "iq_ap.core.metrics",
        "iq_ap.io.loaders",
        "iq_ap.native.dll_bridge",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="IQ_AP",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # --windowed (no console window on Windows)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
