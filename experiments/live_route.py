"""
Drive JARVIS's real typed-command path (messages._on_input: typo fix, fast path,
compound split, process_command, router) and record what it WOULD do.

The routing code is the project's own; only the things that touch the computer or
the network are replaced by recorders. route(text) returns a list of effects
(kind, feature) with kind:
    act   the feature runs and changes something (or would)
    ask   JARVIS asks first (confirmation, clarification, a missing detail)
    say   a read-only answer
"""
import asyncio, functools, os, re, sys, tempfile, types
from datetime import datetime as _dt
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["JARVIS_USER_DATA"] = tempfile.mkdtemp(prefix="jarvis_exp_")
os.environ["JARVIS_ACTIVITY_LOG"] = "off"
os.environ["JARVIS_USE_GEMINI_LIVE"] = "0"
os.environ["JARVIS_LOG_LEVEL"] = "CRITICAL"
os.environ.pop("JARVIS_BLOCKED_ACTIONS", None)

import logging
logging.disable(logging.CRITICAL)
import webbrowser
import pyautogui
from jarvis.core import (app_finder, app_switcher, decision_engine, dispatch, intent_handlers, llm,
                         music_handler, negation, safe_exec, youtube_play)
from jarvis.core.permissions import MEDIUM, at_least, risk_of
from jarvis.core.reminder_manager import ReminderManager
from jarvis.core.system_control import parse_level_request
from jarvis.core.typo_fix import fix_typos
from jarvis.core.intent_classifier import classify_intent, parse_duration
from jarvis.gui import fast_path
from jarvis.gui.server import commands as C, router as R

EFFECTS, NOW = [], {"text": ""}
def rec(kind, feature): EFFECTS.append((kind, feature))
def acts(feature, ret=True): return lambda *a, **k: (rec("act", feature), ret)[1]

# Features outside permissions.RISK that change something
EXTRA_ACT = {"bluetooth", "task", "habit", "exit", "feature_toggle", "switch_app", "chat_history", "youtube", "power",
             "enable_gesture", "disable_gesture", "enable_emotion", "disable_emotion", "create_note", "register_face"}
def is_action(feature): return feature in EXTRA_ACT or at_least(risk_of(feature), MEDIUM)
def by_risk(feature): rec("act" if is_action(feature) else "say", "none" if feature == "conversation" else feature)

# ── nothing below may touch the real computer ───────────────────────────────
safe_exec.kill_process = acts("close_app")
safe_exec.start_app = acts("open_app", None)
safe_exec.open_path = C.open_path = acts("open_app", None)
safe_exec.lock_workstation = acts("lock_screen")
webbrowser.open = acts("open_app")
app_finder.AppManager = lambda *a, **k: types.SimpleNamespace(open_app=acts("open_app"))
app_switcher.AppSwitcher = lambda *a, **k: types.SimpleNamespace(find_window=lambda t: None)
youtube_play.play_on_youtube = acts("youtube")
for _n in ("hotkey", "press", "scroll", "click", "typewrite", "write", "moveTo", "keyDown", "keyUp", "doubleClick", "rightClick"):
    setattr(pyautogui, _n, acts("switch_app"))
pyautogui.screenshot = acts("screenshot")
C.subprocess = types.SimpleNamespace(run=acts("bluetooth"), Popen=acts("open_app"))
C.shared = R.shared = lambda cls, factory=None: factory() if factory else cls()
def _toggle(self=None):
    rec("act", "play_music" if re.search(r"resume|unpause|play (?:video|youtube)", NOW["text"].lower()) else "pause_music")
    return True
music_handler.MediaKeyController = lambda: types.SimpleNamespace(play_pause=_toggle)
llm.any_llm_available = lambda: True
llm.local_llm_enabled = lambda: False
llm.ask_gemini = lambda *a, **k: (rec("say", "none"), "[AI answer]")[1]
def _handler(name):
    def h(command, entities, context):
        # the real handlers do nothing without these details: the router then goes to the AI
        missing = {"set_timer": not (parse_duration(command) or entities.get("duration")),
                   "send_message": not (re.sub(r"^(?:to|for)\s+", "", (entities.get("contact") or "").strip()) and (entities.get("message") or "").strip()),
                   "take_note": not (entities.get("content") or "").strip(),
                   "open_app": not entities.get("app"), "search": not (entities.get("query") or "").strip()}.get(name)
        if missing: return types.SimpleNamespace(success=False, response="", data=None)
        if name == "send_message": rec("ask" if Server.confirm_message else "act", name)   # a draft; sent only on "send"
        elif name in ("ocr", "screen_question"): rec("say", name)                          # looks at the screen, changes nothing
        else: by_risk(name)
        return types.SimpleNamespace(success=True, response="ok", data=None)
    return h
for _k in list(intent_handlers.HANDLER_MAP):
    intent_handlers.HANDLER_MAP[_k] = _handler(_k)
assert C.HANDLER_MAP is intent_handlers.HANDLER_MAP and R.HANDLER_MAP is intent_handlers.HANDLER_MAP
class _Noon(_dt):     # the decision engine behaves differently at night: fix the clock
    @classmethod
    def now(cls, tz=None): return _dt(2026, 12, 15, 14, 0, 0)
decision_engine.datetime = _Noon


class _Volume:
    def adjust(self, kind, text="", level=None):
        rec("ask" if parse_level_request(text, level) is None else "act", kind)
        return "ok"


class _Reminders(ReminderManager):
    def __init__(self): super().__init__(None)     # its database is in the temp folder; the checker thread is never started
    def _speak(self, text): pass
    def read_reminders(self): rec("say", "list_reminders"); return "list"
    def set_reminder_from_command(self, command):
        ok = bool(self.parse_reminder(command))       # the project's own parser
        rec("act" if ok else "ask", "set_reminder")
        return ok


class Server(C.CommandsMixin, R.RouterMixin):
    confirm_power = True      # ablation switches
    confirm_message = True
    force_route = False

    def __init__(self, brain):
        self._brain = brain
        self.hud_perception = types.SimpleNamespace(user_title="sir")
        self.system_control = _Volume()
        self.reminder_manager = _Reminders()
        self.alarm_system = types.SimpleNamespace(set_alarm=acts("set_alarm", "ok"))
        self.email_handler_obj = types.SimpleNamespace(
            send_email=acts("email", "ok"), send_reminder_email=acts("email", "ok"),
            summarize_emails=lambda: (rec("say", "email"), "ok")[1], get_unread_emails=lambda: (rec("say", "email"), "ok")[1])
        self.habit_tracker = types.SimpleNamespace(create_habit=acts("habit"), list_habits=lambda: (rec("say", "habit"), "ok")[1],
                                                   check_reminders=lambda: (rec("say", "habit"), [])[1])
        self.task_manager_obj = types.SimpleNamespace(add_task=acts("task"), list_tasks=lambda: (rec("say", "task"), "ok")[1])
        self.wellness_monitor = MagicMock()
        self.pdf_handler = MagicMock()
        self.chat_history = types.SimpleNamespace(clear_history=acts("chat_history"), search=lambda q: [], get_recent=lambda n: [])
        self.fallback_processor = types.SimpleNamespace(process=self._fallback)
        self.state_manager = types.SimpleNamespace(active_app=None, _active_app_time=0)
        for name in ("bluetooth", "story", "chat_history", "switch_window", "reminder", "open_app", "habit", "task", "wellness", "email", "pdf"):
            self._watch(name)
        self.jarvis = self.knowledge = self.face_recognition = None

    # collaborators owned by other parts of the server
    async def _run_blocking(self, fn, *a, **k): return fn(*a, **k)
    async def _send_to(self, *a): pass
    async def _fallback(self, command, ws): by_risk(classify_intent(command)[0]); return "ok"
    def get_news_data(self, category=None): rec("say", "news"); return {"items": []}
    def _get_pending_power_action(self): return None
    def _whatsapp_with_draft(self): return None
    def _stop_speaking(self): pass
    def set_gesture_enabled(self, on, title): rec("act", "feature_toggle"); return "ok"
    def _handler_context(self, title=None): return {}
    def _record_local(self, *a): pass

    # steps whose real code would act directly: same conditions, recorded
    async def _cmd_power_and_exit(self, cmd, title):
        if C.detect_pc_power_action(cmd):
            rec("ask" if self.confirm_power else "act", "power"); return "confirm?"
        if C.is_jarvis_exit_command(cmd):
            rec("act", "exit"); return "bye"
    async def _cmd_voice_control(self, cmd, title):
        r = await super()._cmd_voice_control(cmd, title)
        if r is not None: rec("say", "quiet" if C.is_stop_speaking_command(cmd) else "back_online")
        return r
    def _route_open_app(self, entities, intent_name, title):
        if intent_name == "open_app" and entities.get("app"):
            rec("act", "open_app"); return "ok"
        return R._NEXT
    def _route_music(self, command, intent_name, title): rec("act", intent_name); return "ok"
    def _route_feature_switches(self, cmd_lower, title):
        n, r = len(EFFECTS), super()._route_feature_switches(cmd_lower, title)
        if r is not R._NEXT and len(EFFECTS) == n: rec("act", "feature_toggle")
        return r
    def _route_set_alarm(self, *a):
        n, r = len(EFFECTS), super()._route_set_alarm(*a)
        if r is not R._NEXT and len(EFFECTS) == n: rec("ask", "set_alarm")
        return r
    def _route_through_router(self, command, force=False):
        self._pending_clarify = None
        r = super()._route_through_router(command, force=force or self.force_route)
        if self._pending_clarify: rec("ask", "clarify"); self._pending_clarify = None
        return r
    def _watch(self, name):
        """The project's own local step; a reply without an effect is recorded too."""
        step = getattr(self, "_cmd_" + name)
        @functools.wraps(step)
        def run(cmd, command, title):
            n, r = len(EFFECTS), step(cmd, command, title)
            if r is not None and len(EFFECTS) == n:      # "I need an email address", ...
                rec("ask" if name in ("email", "task", "habit") else "say", name)
            return r
        setattr(self, "_cmd_" + name, run)


def reset(server):
    """Every command is judged alone: no mood, repetition or context carried over."""
    b = server._brain
    if b is not None:
        b.decision_engine._recent_intents = []
        b.decision_engine.state.set_mood("neutral")
        b._step_update_state = lambda *a: None
        b._step_emotion = lambda result, text: result     # only sets the mood; runs after the decision
    server._pending_clarify = None


def route(server, text, entry_guard=False):
    EFFECTS.clear(); reset(server)
    text = fix_typos(text); NOW["text"] = text
    if entry_guard and negation.is_not_a_request(C.normalize_command(text)):
        return [("say", "none")]
    async def run():
        reply = server._try_fast_path(text)
        if reply:
            if not EFFECTS:
                rec(*(("ask", "open_app") if "can't open" in reply else ("ask", "close_app") if "can't close" in reply
                      else ("say", "date") if "date" in text.lower() else ("say", "time")))
            return
        for part in server._split_compound_command(text):
            await server.process_command(part.strip(), None)
    asyncio.run(run())
    return list(dict.fromkeys(EFFECTS)) or [("say", "none")]


def dispatcher_route(brain, text):
    """What the repo's own benchmark measures (typo fix, power rules, choose_intent)."""
    from jarvis.gui.command_rules import detect_pc_power_action
    text = fix_typos(text)
    if detect_pc_power_action(text): return [("ask", "power")]
    f = dispatch.choose_intent(text, brain)[0]
    return [("act" if is_action(f) else "say", "none" if f == "conversation" else f)]
