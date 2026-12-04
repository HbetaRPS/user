# PyInstaller onedir build. The build script checks for EMRPS.ico before running.
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parents[2]
SRC = ROOT / "src"
ICON = ROOT / "assets" / "EMRPS.ico"

a = Analysis(
    [str(SRC / "emrps" / "__main__.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=[(str(ICON), ".")],
    hiddenimports=[],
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
    name="EMRPS",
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
    icon=str(ICON),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    name="EMRPS",
)
