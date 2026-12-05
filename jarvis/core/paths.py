"""
Where JARVIS keeps things: one definition for every module.

    APP_DATA   jarvis/data/   what ships with JARVIS: ML models, the intent
                              embedding cache, the built-in dictionary
    USER_DATA  jarvis_data/   everything about you: chat history, reminders,
                              alarms, tasks, notes, memory, habits, faces,
                              settings, the activity log

User data used to be split between both folders (each module built its own
path). It now lives in USER_DATA only. The first time a file is needed, a copy
left in jarvis/data/ by an older version is copied over (never moved or
deleted: the old file stays as a backup).

JARVIS_USER_DATA in the environment moves all user data elsewhere (tests point
it at a temporary folder).
"""

import logging
import os
import shutil
import threading
from pathlib import Path

_log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
APP_DATA = PROJECT_ROOT / "jarvis" / "data"

# Files older versions kept in jarvis/data/ (APP_DATA); now user data
LEGACY_USER_FILES = (
    "alarms.json", "chat_history.db", "long_term_memory.db", "preferences.json", "faces",
    "music_state.json", "voice_prefs.json", "patterns.json", "reminders.db", "settings.json",
    "jarvis_memory.db", "wellness_data.json", "app_cache.json", "user_habits.json", "memory",
    ".spotify_cache", "tasks.json",
)

_lock = threading.Lock()
_migrated = set()


def user_data_dir() -> Path:
    """The user-data folder (created if missing), with legacy files copied in once."""
    root = Path(os.getenv("JARVIS_USER_DATA") or PROJECT_ROOT / "jarvis_data")
    with _lock:
        if root not in _migrated:
            root.mkdir(parents=True, exist_ok=True)
            _copy_legacy(root)
            _migrated.add(root)
    return root


def user_file(name: str) -> Path:
    """A file (or folder) in the user-data folder."""
    return user_data_dir() / name


def _copy_legacy(root: Path) -> None:
    if os.getenv("JARVIS_USER_DATA"):
        return   # a relocated folder (tests): never copy real data into it
    for name in LEGACY_USER_FILES:
        old, new = APP_DATA / name, root / name
        if not old.exists() or new.exists():
            continue
        try:
            if old.is_dir():
                shutil.copytree(old, new)
            else:
                shutil.copy2(old, new)
            _log.info(f"[DATA] Copied {name} from jarvis/data to {root.name}/ (the old copy is kept)")
        except OSError as e:
            _log.warning(f"[DATA] Couldn't copy {name} to {root.name}/: {e}")
