"""The action gate: naming a feature isn't asking for it (jarvis/core/action_gate.py)."""

import types
from unittest.mock import MagicMock

import pytest

from jarvis.core.action_gate import cue, decide


@pytest.mark.parametrize("text, why", [
    ("don't turn off bluetooth", "negated"),
    ("lock the screen, wait, no don't", "retracted"),
    ("take a screenshot, never mind", "retracted"),
    ("I wonder if I should close Chrome", "undecided"),
    ("how do I turn on Bluetooth?", "question"),
    ("Kevin shut down the computer without saving", "reported"),
])
def test_mentions_are_not_requests(text, why):
    assert cue(text) == why
    assert decide(text, "volume") == "none"


@pytest.mark.parametrize("text", [
    "open chrome", "don't forget to remind me at 6", "why don't you open spotify", "turn the volume up please",
    "remind me to call mom in 30 minutes", "jarvis, lock the screen", "can you close notepad for me",
])
def test_requests_pass(text):
    assert cue(text) is None
    assert decide(text, "open_app") == "act"


def test_a_router_can_never_skip_confirmation_for_risky_actions():
    for feature in ("send_message", "send_email", "shutdown", "restart", "power"):
        assert decide("do it now", feature, says_now=True) == "ask"


def test_one_objection_asks_and_two_stop():
    assert decide("open chrome", "open_app", says_now=False) == "ask"
    assert decide("don't open chrome", "open_app", says_now=True) == "ask"
    assert decide("don't open chrome", "open_app", says_now=False) == "none"


def test_read_only_features_always_run():
    assert decide("why is it so cold today", "weather", says_now=False) == "act"
    assert decide("what is this on my screen", "screen_question") == "act"


def _server():
    from jarvis.gui.server.commands import CommandsMixin

    class Server(CommandsMixin):
        hud_perception = types.SimpleNamespace(user_title="sir")
        chat_history = knowledge = habit_tracker = wellness_monitor = email_handler_obj = pdf_handler = jarvis = None
        reminder_manager = MagicMock()
        task_manager_obj = MagicMock()
    return Server()


@pytest.mark.parametrize("text", ["don't turn off bluetooth", "don't remind me to call mom in 30 minutes", "don't add a task buy milk"])
def test_local_commands_respect_the_gate(text, monkeypatch):
    from jarvis.gui.server import commands
    run = MagicMock()
    monkeypatch.setattr(commands.subprocess, "run", run)
    s = _server()
    s.reminder_manager.reset_mock(); s.task_manager_obj.reset_mock()
    assert s._local_command(text, text, "sir") is None
    run.assert_not_called()
    s.reminder_manager.set_reminder_from_command.assert_not_called()
    s.task_manager_obj.add_task.assert_not_called()


def test_live_tools_respect_the_gate():
    from jarvis.core.gemini_live_engine import GeminiLiveEngine
    check = GeminiLiveEngine._not_requested
    assert "NOT RUN" in check(types.SimpleNamespace(_raw_in="Jarvis, my brother closed Chrome on me"), "close_app")
    assert check(types.SimpleNamespace(_raw_in="Jarvis, close Chrome"), "close_app") is None
    assert check(types.SimpleNamespace(_raw_in="yes, do it"), "close_app") is None
    assert check(types.SimpleNamespace(_raw_in=""), "close_app") is None
