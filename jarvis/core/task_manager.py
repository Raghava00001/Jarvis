"""
Task Manager - Tasks & Reminders
"""

import logging
_log = logging.getLogger(__name__)
from jarvis.core.paths import user_data_dir

import json
import datetime
import uuid
import re


def normalize_task(task: dict) -> dict:
    """One task format: {id, description, created, completed}.

    Older versions saved {"task": ..., "added": ...} (or "title"); those are
    converted on load, so every reader sees the same keys.
    """
    out = dict(task)
    desc = out.pop("task", None) or out.pop("title", None)
    if not out.get("description"):
        out["description"] = desc or "Untitled task"
    added = out.pop("added", None)
    if not out.get("created"):
        out["created"] = added or datetime.datetime.now().isoformat()
    out.setdefault("id", str(uuid.uuid4()))
    out.setdefault("completed", False)
    return out


def load_task_data(path) -> dict:
    """tasks.json as {"tasks": [...], "reminders": [...]}, every task normalised."""
    with open(path, "r", encoding="utf-8") as f:
        loaded = json.load(f)
    if isinstance(loaded, list):            # oldest format: a bare list of tasks
        loaded = {"tasks": loaded}
    if not isinstance(loaded, dict):
        loaded = {}
    loaded["tasks"] = [normalize_task(t) for t in loaded.get("tasks", []) if isinstance(t, dict)]
    loaded.setdefault("reminders", [])
    return loaded


class TaskManager:
    """Manages tasks and basic reminders"""

    def __init__(self, perception):
        _log.info("[TASK MANAGER] Initializing Task Manager...")
        self.perception = perception

        self.data_dir = user_data_dir()
        self.data_dir.mkdir(exist_ok=True)

        self.tasks_file = self.data_dir / "tasks.json"
        self._load_tasks()

        _log.info("[TASK MANAGER] Ready")

    def _get_title(self):
        return getattr(self.perception, 'user_title', 'sir')

    def _default_data(self):
        return {
            "tasks": [],
            "reminders": []
        }

    def _load_tasks(self):
        if self.tasks_file.exists():
            try:
                self.data = load_task_data(self.tasks_file)
            except (OSError, ValueError) as e:
                _log.warning(f"ERROR: Failed to load tasks: {e}")
                self.data = self._default_data()
        else:
            self.data = self._default_data()

    def _save(self):
        with open(self.tasks_file, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)

    def add_task(self, description: str):
        title = self._get_title()
        if not description or len(description.strip()) < 3:
            self.perception.speak(f"Task description is too short, {title}.")
            return False

        task = {
            "id": str(uuid.uuid4()),
            "description": description.strip(),
            "created": datetime.datetime.now().isoformat(),
            "completed": False
        }

        self.data["tasks"].append(task)
        self._save()
        self.perception.speak(f"Task added: {description}, {title}.")
        return True

    def set_reminder(self, description: str, when: str):
        reminder_time = self._parse_time(when)

        reminder = {
            "id": str(uuid.uuid4()),
            "description": description,
            "time": reminder_time.isoformat(),
            "triggered": False
        }

        self.data["reminders"].append(reminder)
        self._save()
        self.perception.speak(
            f"Reminder set for {reminder_time.strftime('%I:%M %p')}, {self._get_title()}."
        )
        return True

    def _parse_time(self, text: str):
        now = datetime.datetime.now()

        if "tomorrow" in text:
            time_match = re.search(r'(\d{1,2})\s*(am|pm)', text.lower())
            hour = 9
            if time_match:
                hour = int(time_match.group(1))
                if time_match.group(2) == "pm" and hour != 12:
                    hour += 12
            return (now + datetime.timedelta(days=1)).replace(hour=hour, minute=0, second=0)

        hours_match = re.search(r'in\s+(\d+)\s+hour', text.lower())
        if hours_match:
            return now + datetime.timedelta(hours=int(hours_match.group(1)))

        return now + datetime.timedelta(hours=1)

    def check_reminders(self):
        """Call periodically from main loop"""
        try:
            # Ensure data structure is correct
            if not isinstance(self.data, dict):
                self.data = self._default_data()
            
            if "reminders" not in self.data:
                self.data["reminders"] = []
            
            now = datetime.datetime.now()
            reminders_to_save = False

            for reminder in self.data["reminders"]:
                if not isinstance(reminder, dict):
                    continue
                    
                if reminder.get("triggered", False):
                    continue

                try:
                    trigger_time = datetime.datetime.fromisoformat(reminder["time"])
                    if now >= trigger_time:
                        self.perception.speak(
                            f"Reminder: {reminder.get('description', 'Reminder')}, {self._get_title()}."
                        )
                        reminder["triggered"] = True
                        reminders_to_save = True
                except (KeyError, ValueError) as e:
                    # Skip invalid reminders
                    _log.warning(f"ERROR: Invalid reminder format: {e}")
                    continue

            if reminders_to_save:
                self._save()
        except Exception:
            # Silently handle errors to prevent spam
            _log.debug("Ignored error", exc_info=True)

    def list_tasks(self):
        title = self._get_title()
        # Filter to valid task dicts that aren't completed
        pending = [t for t in self.data["tasks"] 
                   if isinstance(t, dict) and not t.get("completed", False)]

        if not pending:
            self.perception.speak(f"No pending tasks, {title}.")
            return f"No pending tasks, {title}."

        self.perception.speak(f"You have {len(pending)} pending tasks, {title}.")
        lines = [f"You have {len(pending)} pending tasks, {title}."]
        for i, task in enumerate(pending[:5], 1):
            # Older entries use 'task', newer ones 'description' (two formats in one file)
            desc = task.get('description') or task.get('task') or task.get('title') or f'Task {i}'
            self.perception.speak(f"Task {i}: {desc}")
            lines.append(f"  {i}. {desc}")

        return "\n".join(lines)

    def complete_task_by_index(self, index: int):
        title = self._get_title()
        # BUG FIX: Add isinstance guard to prevent TypeError on corrupted entries
        pending = [t for t in self.data["tasks"] 
                   if isinstance(t, dict) and not t.get("completed", False)]

        if index < 1 or index > len(pending):
            self.perception.speak(f"Invalid task number, {title}.")
            return False

        task = pending[index - 1]
        task["completed"] = True
        task["completed_at"] = datetime.datetime.now().isoformat()
        self._save()
        self.perception.speak(f"Task completed, {title}.")
        return True
