# Receta de PyInstaller. Se lanza desde build.ps1.
import re
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct,
                                                 StringTable, VarFileInfo, VarStruct,
                                                 VSVersionInfo)

ROOT = Path(SPECPATH)
VERSION = re.search(r'VERSION = "([\d.]+)"',
                    (ROOT / "ducktape" / "config.py").read_text(encoding="utf-8")).group(1)
NUMS = tuple(int(n) for n in VERSION.split(".")) + (0,)
AUTHOR = "ducktectif"

version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=NUMS, prodvers=NUMS),
    kids=[
        StringFileInfo([StringTable("0C0A04B0", [
            StringStruct("CompanyName", AUTHOR),
            StringStruct("FileDescription", "DuckTape"),
            StringStruct("FileVersion", VERSION),
            StringStruct("InternalName", "DuckTape"),
            StringStruct("LegalCopyright", AUTHOR),
            StringStruct("OriginalFilename", "DuckTape.exe"),
            StringStruct("ProductName", "DuckTape"),
            StringStruct("ProductVersion", VERSION),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0C0A, 1200])]),
    ],
)

a = Analysis(
    ["run.py"],
    pathex=[str(ROOT)],
    datas=[
        ("assets/icon.ico", "assets"),
        ("assets/icon-256.png", "assets"),
        ("assets/fonts", "assets/fonts"),
    ],
    excludes=["numpy", "matplotlib", "yt_dlp", "PySimpleGUI", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DuckTape",
    console=False,
    icon="assets/icon.ico",
    version=version_info,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="DuckTape", upx=False)
