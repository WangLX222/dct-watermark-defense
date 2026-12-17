# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：把 dctwm CLI 打成单文件可执行程序 dctwm.exe。

用法（在仓库根目录）::

    pip install pyinstaller
    pyinstaller packaging/dctwm.spec --noconfirm
    dist\dctwm.exe info
"""
from pathlib import Path

ROOT = Path(SPECPATH).parent  # noqa: F821 - SPECPATH 由 PyInstaller 注入

datas = [
    (str(ROOT / "backend" / "code" / "defense-backend.py"), "backend/code"),
    (str(ROOT / "backend" / "code" / "dataset.py"), "backend/code"),
    (str(ROOT / "backend" / "code" / "data" / "training.npz"), "backend/code/data"),
    (str(ROOT / "submission" / "blank.py"), "submission"),
    (str(ROOT / "judge_runtime.py"), "."),
]

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="dctwm",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)