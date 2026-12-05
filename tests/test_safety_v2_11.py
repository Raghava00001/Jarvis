"""
v2.11: negations never act, risk levels + activity log, one user-data folder,
one task format.
"""

import json
import os

import pytest

from jarvis.core.negation import is_not_a_request
from jarvis.core import permissions, paths


# ── Negations and hypotheticals ──────────────────────────────────────────────

@pytest.mark.parametrize("text", [
    "don't open chrome", "do not shut down the computer", "never send that message",
    "I was just thinking about opening spotify", "what if I shut down the pc",
    "should I restart my laptop", "no need to set a timer",
])
def test_negations_are_not_requests(text):
    assert is_not_a_request(text)


@pytest.mark.parametrize("text", [
    "open chrome", "set a timer for 5 minutes", "stop", "shut down the computer",
    "what's the weather", "remind me to call mom",
])
def test_plain_commands_are_requests(text):
    assert not is_not_a_request(text)


def test_classifier_never_acts_on_negation():
    from jarvis.core.intent_classifier import classify_intent
    assert classify_intent("don't open chrome")[0] == "conversation"
    assert classify_intent("open chrome")[0] != "conversation"


def test_power_rule_ignores_negation():
    from jarvis.gui.command_rules import detect_pc_power_action
    assert detect_pc_power_action("don't shut down the computer") is None
    assert detect_pc_power_action("what if i restart the pc") is None


def test_shared_merge_never_acts_on_negation():
    from jarvis.core.dispatch import merge_brain_and_rules
    intent, _ = merge_brain_and_rules("open_app", {"app": "notepad"}, "do not open notepad")
    assert intent == "conversation"


# ── Risk levels and the activity log ─────────────────────────────────────────

def test_risk_levels():
    assert permissions.risk_of("shutdown") == permissions.CRITICAL
    assert permissions.risk_of("send_message") == permissions.HIGH
    assert permissions.risk_of("open_app") == permissions.MEDIUM
    assert permissions.risk_of("get_time") == permissions.LOW
    assert permissions.risk_of("") == permissions.LOW
    assert permissions.at_least(permissions.HIGH, permissions.MEDIUM)
    assert not permissions.at_least(permissions.LOW, permissions.MEDIUM)


def test_activity_log_records_only_actions(tmp_path, monkeypatch):
    log = tmp_path / "activity.log"
    monkeypatch.setenv("JARVIS_ACTIVITY_LOG", str(log))
    permissions.record("get_time", "what time is it", "hud", "It's 3 PM")
    assert not log.exists()
    permissions.record("open_app", "open chrome", "hud", "Opening Chrome")
    permissions.record("shutdown", "shutdown", "confirmed", "executing")
    entries = permissions.recent(10)
    assert [e["action"] for e in entries] == ["open_app", "shutdown"]
    assert entries[1]["risk"] == "critical" and entries[0]["source"] == "hud"
    for line in log.read_text(encoding="utf-8").splitlines():
        json.loads(line)


def test_activity_log_can_be_turned_off(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_ACTIVITY_LOG", "off")
    permissions.record("open_app", "open chrome", "hud", "ok")
    assert permissions.recent() == []


def test_activity_intent_reads_the_log(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_ACTIVITY_LOG", str(tmp_path / "a.log"))
    from jarvis.core.intent_classifier import classify_intent
    from jarvis.core.intent_handlers import HANDLER_MAP
    assert classify_intent("what have you done")[0] == "activity"
    assert "haven't taken any actions" in HANDLER_MAP["activity"]("what have you done", {}, {}).response
    permissions.record("volume", "volume up", "voice", "ok")
    assert "volume" in HANDLER_MAP["activity"]("activity log", {}, {}).response


# ── One user-data folder ─────────────────────────────────────────────────────

def test_tests_use_a_temporary_user_data_folder():
    assert os.environ.get("JARVIS_USER_DATA")
    assert paths.user_data_dir() != paths.PROJECT_ROOT / "jarvis_data"


def test_user_file_lives_in_user_data(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_USER_DATA", str(tmp_path / "ud"))
    f = paths.user_file("reminders.db")
    assert f.parent == tmp_path / "ud" and f.parent.is_dir()
    assert not any((tmp_path / "ud").iterdir())   # nothing copied into a relocated folder


def test_legacy_files_are_copied_not_moved(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "APP_DATA", tmp_path / "old")
    (tmp_path / "old").mkdir()
    (tmp_path / "old" / "alarms.json").write_text("[]")
    monkeypatch.delenv("JARVIS_USER_DATA", raising=False)
    new_root = tmp_path / "new"
    new_root.mkdir()
    paths._copy_legacy(new_root)
    assert (new_root / "alarms.json").read_text() == "[]"
    assert (tmp_path / "old" / "alarms.json").exists()


# ── One task format ──────────────────────────────────────────────────────────

def test_old_task_format_is_normalised(tmp_path):
    from jarvis.core.task_manager import load_task_data
    f = tmp_path / "tasks.json"
    f.write_text(json.dumps([{"task": "buy milk", "added": "2025-01-01T10:00:00"},
                             {"description": "file taxes", "created": "2025-02-01", "completed": True}]))
    data = load_task_data(f)
    assert data["reminders"] == []
    first, second = data["tasks"]
    assert first["description"] == "buy milk" and first["created"].startswith("2025-01-01")
    assert "task" not in first and "added" not in first and first["id"] and first["completed"] is False
    assert second["description"] == "file taxes" and second["completed"] is True
