"""
Portability: JARVIS's system control is Windows-only, but nothing else should
be. Every module must import without the Windows-only libraries (as on Linux
or macOS), so the rest of JARVIS (routing, handlers, memory, reminders, the
offline model, the benchmark) still loads there.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PROBE = r'''
import importlib, importlib.abc, pkgutil, sys, traceback
WINDOWS_ONLY = ("winreg", "_winreg", "win32", "pywintypes", "pythoncom", "pycaw", "comtypes",
                "wmi", "winsound", "win10toast", "winrt")
# (msvcrt stays: the standard library itself uses it to detect Windows)

class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0].startswith(WINDOWS_ONLY):
            raise ModuleNotFoundError(f"No module named {name!r} (blocked: Windows-only)")
        return None

for mod in list(sys.modules):
    if mod.split(".")[0].startswith(WINDOWS_ONLY):
        del sys.modules[mod]
sys.meta_path.insert(0, Block())
sys.path.insert(0, ROOT)
import jarvis
failed = []
for info in pkgutil.walk_packages(jarvis.__path__, "jarvis."):
    if ".experimental" in info.name or info.name.endswith("__main__"):
        continue
    try:
        importlib.import_module(info.name)
    except BaseException as e:   # SystemExit included: a module may not exit on import
        # Where the failing import was written: a library that picks its own
        # backend by sys.platform (customtkinter -> darkdetect -> winreg) would
        # pick another one on Linux/macOS, so only JARVIS's own imports count.
        frames = [f for f in traceback.extract_tb(e.__traceback__) if not f.filename.startswith("<")]
        origin = frames[-1].filename if frames else ""
        if "site-packages" in origin:
            continue
        failed.append(f"FAIL {info.name}: {type(e).__name__}: {str(e)[:150]} ({origin})")
sys.stdout.write("\n" + "\n".join(failed) + "\n")
'''


def test_every_module_imports_without_windows_libraries():
    code = PROBE.replace("sys.path.insert(0, ROOT)", f"sys.path.insert(0, {str(ROOT)!r})")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                       timeout=600, encoding="utf-8", errors="replace")
    failures = [l for l in r.stdout.splitlines() if l.startswith("FAIL ")]
    assert not failures, "\n".join(failures)
