"""
How much each action can affect, and a record of what JARVIS actually did.

Every feature (HANDLER_MAP intent) and Gemini voice tool has a risk level:

    low       answers only: time, weather, news, jokes, definitions ...
    medium    changes something on this PC that is easy to undo: open/close an
              app, keys, volume, notes, alarms, reminders ...
    high      reaches other people or leaves the PC: WhatsApp, email
    critical  can lose work: shutdown, restart, sleep

How each level is protected (the code that enforces it is named):

    high      WhatsApp types a visible draft and sends only on a spoken "send"
              (whatsapp_handler); a thumbs-up never sends. Email without an
              address asks for one.
    critical  always asks first and needs "confirm" within 30 s, including when
              Gemini requests it (request_power_action, command_rules).
    all       "don't ...", "I was thinking about ...", "what if I ..." never act
              (core/negation.py).

Every action of medium risk or higher is appended to jarvis_data/activity.log
(time, risk, intent, where it came from, the command, the outcome), so there is
always an answer to "what did JARVIS do?". Set JARVIS_ACTIVITY_LOG to another
path, or to "off".
"""

import json
import logging
import os
import threading
from datetime import datetime
from pathlib import Path

_log = logging.getLogger(__name__)
from jarvis.core.paths import user_file

LOW, MEDIUM, HIGH, CRITICAL = "low", "medium", "high", "critical"
_ORDER = {LOW: 0, MEDIUM: 1, HIGH: 2, CRITICAL: 3}

RISK = {
    # high: reaches other people
    "send_message": HIGH, "email": HIGH, "send_email": HIGH,
    # critical: can lose work
    "shutdown": CRITICAL, "restart": CRITICAL, "sleep": CRITICAL, "power": CRITICAL,
    # medium: changes this PC, easy to undo
    "open_app": MEDIUM, "close_app": MEDIUM, "switch_to_app": MEDIUM, "screen_control": MEDIUM,
    "screen_action": MEDIUM, "type_text": MEDIUM, "volume": MEDIUM, "brightness": MEDIUM,
    "brightness_control": MEDIUM, "computer_settings": MEDIUM, "lock_screen": MEDIUM,
    "play_music": MEDIUM, "pause_music": MEDIUM, "next_track": MEDIUM, "previous_track": MEDIUM,
    "music_control": MEDIUM, "youtube_video": MEDIUM, "search": MEDIUM, "web_search": MEDIUM,
    "set_alarm": MEDIUM, "set_timer": MEDIUM, "set_reminder": MEDIUM, "take_note": MEDIUM,
    "remember": MEDIUM, "remember_this": MEDIUM, "habit": MEDIUM, "habit_tracker": MEDIUM,
    "screenshot": MEDIUM, "take_screenshot": MEDIUM, "enable_gesture": MEDIUM,
    "gesture_control": MEDIUM, "run_workflow": MEDIUM, "switch_to_friday": MEDIUM,
    "switch_to_jarvis": MEDIUM, "mute_jarvis": MEDIUM, "unmute_jarvis": MEDIUM,
    # screen reading sends a screenshot to Gemini: worth a record
    "screen_question": MEDIUM, "read_screen": MEDIUM, "ocr": MEDIUM, "read_screen_text": MEDIUM,
}


def risk_of(name: str) -> str:
    """Risk level of an intent or a voice tool; anything not listed only answers."""
    return RISK.get(name or "", LOW)


def at_least(level: str, minimum: str) -> bool:
    return _ORDER[level] >= _ORDER[minimum]


_lock = threading.Lock()


def _log_path():
    setting = os.getenv("JARVIS_ACTIVITY_LOG", "")
    if setting.lower() in ("off", "0", "false", "none"):
        return None
    if setting:
        return Path(setting)
    return user_file("activity.log")


MAX_BYTES = 1_000_000   # then the log rolls over to activity.log.1


def record(name: str, command: str, source: str, outcome: str) -> None:
    """Append an action of medium risk or higher to the activity log (never raises)."""
    level = risk_of(name)
    if not at_least(level, MEDIUM):
        return
    path = _log_path()
    if path is None:
        return
    entry = {"time": datetime.now().isoformat(timespec="seconds"), "risk": level, "action": name,
             "source": source, "command": (command or "")[:200], "outcome": (outcome or "")[:200]}
    try:
        with _lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() and path.stat().st_size > MAX_BYTES:
                path.replace(path.with_suffix(path.suffix + ".1"))
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as e:
        _log.warning(f"[ACTIVITY] Couldn't write the activity log: {e}")


def recent(limit: int = 20) -> list:
    """The latest recorded actions, newest last."""
    path = _log_path()
    if path is None or not path.exists():
        return []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()[-limit:]
        return [json.loads(l) for l in lines if l.strip()]
    except (OSError, ValueError) as e:
        _log.warning(f"[ACTIVITY] Couldn't read the activity log: {e}")
        return []
