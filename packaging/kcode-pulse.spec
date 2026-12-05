# PyInstaller: gera dist/KCode Pulse/KCode Pulse.exe (pasta, abre mais rápido que arquivo único).
# Rodar a partir da raiz do projeto:  pyinstaller packaging/kcode-pulse.spec --noconfirm
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT / "src"))

datas = collect_data_files("kcode_pulse", subdir="ui") + collect_data_files("kcode_pulse", subdir="assets")
binaries = []
hiddenimports = ["kcode_pulse.__main__", "pystray._win32", "webview.platforms.winforms", "webview.platforms.edgechromium"]
for pkg in ("webview", "clr_loader", "pythonnet", "HardwareMonitor", "bleak", "winrt"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest", "ruff"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="KCode Pulse",
    icon=str(ROOT / "packaging" / "kcode-pulse.ico"),
    console=False,
    version=None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="KCode Pulse")
