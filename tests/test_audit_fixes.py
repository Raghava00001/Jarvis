"""Fixes from the full-repository audit (v2.13 review-fixes)."""

import re
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_no_shell_true_or_os_system_in_jarvis():
    """Every process start goes through safe_exec (no shell, validated names)."""
    bad = []
    for path in (ROOT / "jarvis").rglob("*.py"):
        if "experimental" in path.parts:
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0]
            if re.search(r"[(,]\s*shell\s*=\s*True|\bos\.system\(", code):   # a call, not prose
                bad.append(f"{path.relative_to(ROOT)}:{n}")
    assert not bad, bad


@pytest.mark.parametrize("names", [("SMTP_EMAIL", "SMTP_PASSWORD"),
                                   ("JARVIS_EMAIL", "JARVIS_EMAIL_PASSWORD")])
def test_email_reads_both_documented_env_names(monkeypatch, names):
    from jarvis.core.email_handler import EmailHandler
    for v in ("SMTP_EMAIL", "SMTP_PASSWORD", "JARVIS_EMAIL", "JARVIS_EMAIL_PASSWORD"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv(names[0], "sender@example.com")
    monkeypatch.setenv(names[1], "app-password")
    h = EmailHandler(perception=None)
    assert h.smtp_email == "sender@example.com" and h.smtp_available


def test_email_has_no_built_in_sender(monkeypatch):
    from jarvis.core.email_handler import EmailHandler
    for v in ("SMTP_EMAIL", "SMTP_PASSWORD", "JARVIS_EMAIL", "JARVIS_EMAIL_PASSWORD"):
        monkeypatch.delenv(v, raising=False)
    h = EmailHandler(perception=None)
    assert h.smtp_email == "" and not h.smtp_available


def test_launch_routes_uris_names_and_rejects_the_rest():
    from jarvis.core import safe_exec
    with patch.object(safe_exec, "open_path") as op, patch.object(safe_exec, "start_app") as sa:
        safe_exec.launch("ms-settings:bluetooth")
        op.assert_called_once_with("ms-settings:bluetooth")
        safe_exec.launch("notepad")
        sa.assert_called_once_with("notepad")
        with pytest.raises(ValueError):
            safe_exec.launch("calc & del C:\\x")
        with pytest.raises(ValueError):
            safe_exec.launch("C:\\no\\such\\file.exe")   # a drive path is not a URI
    assert sa.call_count == 1 and op.call_count == 1


@pytest.mark.parametrize("text", ["how do I take a screenshot?",
                                  "what is a screenshot",
                                  "don't take a screenshot",
                                  "is the volume at 50"])
def test_fast_path_does_not_act_on_questions_or_negations(text):
    from jarvis.gui.fast_path import try_fast_path
    server = MagicMock()
    with patch("pyautogui.screenshot") as shot:
        assert try_fast_path(server, text) is None
    shot.assert_not_called()
    server.system_control.adjust.assert_not_called()


def test_fast_path_still_answers_the_time_question():
    from jarvis.gui.fast_path import try_fast_path
    assert try_fast_path(MagicMock(), "what time is it").startswith("It's ")


def _engine():
    from jarvis.core import gemini_live_engine as g
    eng = object.__new__(g.GeminiLiveEngine)
    eng.server, eng.perception = MagicMock(), None
    eng._push_to_chat = MagicMock()
    return eng


def test_voice_pc_shutdown_asks_to_confirm_and_never_quits_jarvis():
    eng = _engine()
    eng.server._get_pending_power_action.return_value = None
    eng.server.request_power_action.return_value = "Shut down the PC?"
    with patch.object(type(eng), "_tool_power") as quit_jarvis:
        out = eng._tool_computer_settings({"action": "shutdown"}, {}, "")
    quit_jarvis.assert_not_called()
    eng.server.request_power_action.assert_called_once_with("shutdown")
    eng.server._execute_power_action.assert_not_called()
    assert "confirm" in out


def test_voice_exit_jarvis_quits_jarvis_not_the_pc():
    eng = _engine()
    with patch.object(type(eng), "_tool_power", return_value="Shutting down.") as quit_jarvis:
        assert eng._tool_computer_settings({"action": "exit jarvis"}, {}, "") == "Shutting down."
    quit_jarvis.assert_called_once()
    eng.server.request_power_action.assert_not_called()


def test_learning_tracks_success_rate():
    from jarvis.core.learning import LearningLayer
    ls = object.__new__(LearningLayer)
    ls.data = {"command_history": [], "preferences": {},
               "stats": {"total_commands": 0, "successful_commands": 0, "accuracy": 0.0}}
    ls._save_data = MagicMock()
    for ok in (True, True, False, True):
        ls.log_command("open chrome", "open_app", 0.9, ok)
    assert ls.data["preferences"]["open_app"] == {"count": 4, "success_rate": 0.75}
