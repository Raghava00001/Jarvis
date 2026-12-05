"""
Voice tools run the same features as typed commands.

Every Gemini voice tool either runs a HANDLER_MAP feature through the shared
dispatcher (core/dispatch.py, via gemini_live_engine.FEATURES) or is listed in
VOICE_ONLY with the reason it has no shared feature. A new tool that calls a
handler directly, or quietly re-implements a feature, fails here.
"""

import ast
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

import jarvis.core.gemini_live_engine as g
from jarvis.core import intent_handlers

SRC = Path(g.__file__).read_text(encoding="utf-8")
METHODS = {n.name: ast.get_source_segment(SRC, n) for n in ast.walk(ast.parse(SRC))
           if isinstance(n, ast.FunctionDef)}
TOOLS = dict(re.findall(r'"(\w+)": (?:lambda [^:]*: )?self\.(_tool_\w+)', METHODS["_tools"]))


def _runs_a_feature(method, seen=()):
    body = METHODS.get(method, "")
    if "FEATURES.get(" in body:
        return True
    return any(_runs_a_feature(c, seen + (method,))
               for c in re.findall(r"self\.(_tool_\w+)\(", body) if c not in seen)


def test_every_tool_is_listed():
    declared = set(re.findall(r'"name":\s*"(\w+)"', SRC))
    assert set(TOOLS) == declared, "a declared tool has no entry in _tools(), or the reverse"


def test_every_tool_runs_a_shared_feature_or_says_why_not():
    unexplained = [t for t, m in TOOLS.items() if not _runs_a_feature(m) and t not in g.VOICE_ONLY]
    assert not unexplained, f"voice tools re-implementing a feature (route via FEATURES or add to VOICE_ONLY): {unexplained}"
    stale = [t for t in g.VOICE_ONLY if t not in TOOLS or _runs_a_feature(TOOLS[t])]
    assert not stale, f"VOICE_ONLY lists tools that now run a shared feature, or don't exist: {stale}"


def test_no_tool_calls_a_handler_directly():
    code = "\n".join(line.split("#")[0] for line in SRC.splitlines())   # comments may mention it
    assert not re.search(r"HANDLER_MAP\s*[.\[]|import HANDLER_MAP", code)


def test_most_tools_share_the_feature():
    shared = [t for t, m in TOOLS.items() if _runs_a_feature(m)]
    assert len(shared) >= 27, shared


# ── Behaviour through the gateway ────────────────────────────────────────────

def _engine(server=None):
    eng = object.__new__(g.GeminiLiveEngine)
    eng.server, eng.perception = server, None
    eng._push_to_chat = MagicMock()
    eng.audio_in_queue = None
    return eng


def _call(eng, name, args):
    resp = eng._execute_tool(SimpleNamespace(name=name, args=args, id="t"))
    out = getattr(resp, "response", resp)
    return out.get("result", out) if isinstance(out, dict) else out


def test_voice_tool_runs_the_shared_handler_with_speech_captured():
    spoken = []

    def fake_time(cmd, entities, context):
        context["perception"].speak("It's noon.")   # captured, not played twice
        return SimpleNamespace(success=True, response="")

    perception = SimpleNamespace(speak=lambda t, *a, **k: spoken.append(t), user_title="sir")
    with patch.dict(intent_handlers.HANDLER_MAP, {"time": fake_time}):
        res = g.FEATURES.get("time")(cmd="", entities={}, context={"perception": perception})
    assert res.response == "It's noon." and spoken == []


def test_a_crashing_feature_does_not_crash_the_voice_tool():
    def boom(cmd, entities, context):
        raise RuntimeError("boom")
    with patch.dict(intent_handlers.HANDLER_MAP, {"joke": boom}):
        assert g.FEATURES.get("joke")(cmd="", entities={}, context={}) is None
        assert _call(_engine(), "tell_joke", {})   # the tool still answers something


def test_switched_off_feature_is_refused_by_voice_under_its_own_name(monkeypatch):
    """'recall' off also blocks the recall_memory voice tool, though the names differ."""
    monkeypatch.setenv("JARVIS_BLOCKED_ACTIONS", "recall")
    called = []
    with patch.dict(intent_handlers.HANDLER_MAP, {"recall": lambda *a: called.append(a)}):
        out = _call(_engine(), "recall_memory", {"query": "my car"})
    assert "switched off" in out and not called


def test_send_email_voice_tool_uses_the_email_feature():
    sent = []
    mailer = SimpleNamespace(send_email=lambda to, subject, body: sent.append((to, subject, body)) or "Email sent.")
    server = SimpleNamespace(email_handler_obj=mailer)
    out = _call(_engine(server), "send_email", {"to": "a@example.com", "subject": "Hi", "body": "Test"})
    assert sent == [("a@example.com", "Hi", "Test")] and out == "Email sent."


def test_send_email_without_recipient_asks():
    assert "who" in _call(_engine(), "send_email", {"subject": "Hi"}).lower()


def test_gesture_feature_really_toggles():
    """It used to answer 'Gesture control toggled' and change nothing."""
    calls = []
    server = SimpleNamespace(set_gesture_enabled=lambda on, title: calls.append(on) or f"Gestures {'on' if on else 'off'}.")
    on = intent_handlers.handle_enable_gesture("enable gesture control", {}, {"server": server})
    off = intent_handlers.handle_enable_gesture("turn off gestures", {}, {"server": server})
    assert calls == [True, False] and on.response == "Gestures on." and off.response == "Gestures off."


def test_gesture_voice_tool_goes_through_the_feature():
    calls = []
    server = SimpleNamespace(set_gesture_enabled=lambda on, title: calls.append(on) or "ok")
    ctx = {"server": server, "title": "sir"}
    res = g.FEATURES.get("enable_gesture")(cmd="disable gesture control", entities={"enabled": False}, context=ctx)
    assert calls == [False] and res.response == "ok"


@pytest.fixture(autouse=True)
def _no_blocks(monkeypatch):
    monkeypatch.delenv("JARVIS_BLOCKED_ACTIONS", raising=False)
