"""
Fixes from the v2.13 review: no module crashes when COM is refused, the
understanding layer survives a failed model load, the server files keep
headroom under their size limit.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

COM_DENIED = r'''
import importlib.abc, sys
class ComDenied(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in ("screen_brightness_control", "comtypes"):
            raise OSError("(-2147024891, 'Access is denied.')")   # like pywintypes.com_error
sys.meta_path.insert(0, ComDenied())
sys.path.insert(0, ROOT)
import jarvis.core.system_control as sc
sys.stdout.write(f"OK {sc.BRIGHTNESS_AVAILABLE} {sc.VOLUME_AVAILABLE}")
'''


def test_system_control_imports_when_com_is_refused():
    code = COM_DENIED.replace("sys.path.insert(0, ROOT)", f"sys.path.insert(0, {str(ROOT)!r})")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.stdout.strip().endswith("OK False False"), r.stderr[-1500:]


def test_understanding_survives_a_failed_model_load(monkeypatch):
    from jarvis.core import shared_embeddings, understanding
    if not understanding.SENTENCE_TRANSFORMERS_AVAILABLE:
        return   # already the degraded path
    monkeypatch.setattr(shared_embeddings, "get_shared_embedding_model", lambda *a, **k: None)
    layer = understanding.UnderstandingLayer()
    assert layer.model is None
    assert layer.classify("open chrome") == ("uncertain", 0.0)


def test_understanding_without_the_library(monkeypatch):
    from jarvis.core import understanding
    monkeypatch.setattr(understanding, "SENTENCE_TRANSFORMERS_AVAILABLE", False)
    assert understanding.UnderstandingLayer().classify("open chrome") == ("uncertain", 0.0)


def test_server_files_keep_headroom():
    """The limit is 550 lines; a file at 548 broke on its next edit."""
    from tests.test_code_quality import MAX_SERVER_FILE_LINES
    for f in (ROOT / "jarvis" / "gui" / "server").glob("*.py"):
        n = len(f.read_text(encoding="utf-8").splitlines())
        assert n <= MAX_SERVER_FILE_LINES - 25, f"{f.name}: {n} lines, split it before it hits the limit"
