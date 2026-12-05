"""
Fast path: instant answers for common commands (open/close app, volume,
brightness, screenshot, YouTube, time, date), before the full routing chain.

Extracted from websocket_server.py (v2.6). `server` is the JARVISWebSocketServer.
"""

import logging
import re
_log = logging.getLogger(__name__)

# Returned by an extracted step that didn't handle the request: the
# caller carries on with its next step.
_NEXT = object()

from datetime import datetime
from pathlib import Path


def _fast_path_applies(cmd: str, text: str) -> bool:
    """Not for tab commands ("open a new tab", "close this tab": screen control)
    or several commands at once ("open notepad and set a timer"): the open/close
    rules took the whole sentence as an app name."""
    from jarvis.core.screen_control import is_tab_command
    from jarvis.gui.command_processor import split_compound_command
    return not (is_tab_command(cmd) or len(split_compound_command(text)) > 1)


_QUESTION_RE = re.compile(
    r"^(?:how|why|what|what's|whats|when|where|which|who|is|are|does|do|did|was|were)\b"
    r"|\?\s*$")   # "can/could you open chrome" stays a request


def _asks_or_declines(cmd: str) -> bool:
    from jarvis.core.negation import is_not_a_request
    return bool(_QUESTION_RE.search(cmd)) or is_not_a_request(cmd)


def try_fast_path(server, text: str):
    """Instant execution for common commands — no routing chain."""
    cmd = text.lower().strip()
    if not _fast_path_applies(cmd, text):
        return None
    title = getattr(getattr(server, 'hud_perception', None), 'user_title', 'sir')

    # A question or a "don't …" never acts: "how do I take a screenshot?" took
    # one, "what's the volume?" was a volume command. Only read-only answers
    # (time, date) are given here; everything else goes to the router.
    if _asks_or_declines(cmd):
        for step in (_fast_time_instant, _fast_date_instant):
            _r = step(cmd, title)
            if _r is not _NEXT:
                return _r
        return None

    # ── CLOSE APP (instant via taskkill) ──
    close_match = re.match(r'^close\s+(.+)', cmd)
    if close_match:
        app = close_match.group(1).strip()
        try:
            # Map common names to process names
            APP_PROCESS = {
                'whatsapp': 'WhatsApp', 'chrome': 'chrome',
                'brave': 'brave', 'firefox': 'firefox',
                'spotify': 'Spotify', 'discord': 'Discord',
                'notepad': 'notepad', 'calculator': 'Calculator',
                'edge': 'msedge', 'vscode': 'Code', 'vs code': 'Code',
                'telegram': 'Telegram', 'explorer': 'explorer',
            }
            proc = APP_PROCESS.get(app, app)
            from jarvis.core.safe_exec import kill_process, is_safe_app_name
            if not is_safe_app_name(proc):
                return f"I can't close '{app}', {title}. That isn't a valid app name."
            kill_process(proc)
            _log.info(f"[FAST] Closed {app}")
            return f"Closed {app}, {title}."
        except Exception:
            return None  # Fall through to normal pipeline

    _r = _fast_screenshot_instant(cmd, title)
    if _r is not _NEXT:
        return _r

    _r = _fast_volume_brightness_instant_reply(cmd, server)
    if _r is not _NEXT:
        return _r

    # ── PLAY IN YOUTUBE (instant — prevents Spotify conflict) ──
    yt_match = re.search(r'play\s+(.+?)\s+(?:in|on)\s+youtube', cmd)
    _r = _fast_first_video_opened_directly(title, yt_match)
    if _r is not _NEXT:
        return _r

    # ── OPEN APP (instant) ──
    open_match = re.match(r'^(?:open|launch|start)\s+(.+)', cmd)
    if open_match:
        app = open_match.group(1).strip()
        try:
            # (an AppSwitcher.open_app branch was here; AppSwitcher has no open_app)
            from jarvis.core.safe_exec import start_app, is_safe_app_name
            if not is_safe_app_name(app):
                return f"I can't open '{app}', {title}. That isn't a valid app name."
            start_app(app)
            _log.info(f"[FAST] Opened {app}")
            return f"Opening {app}, {title}."
        except Exception:
            return None

    _r = _fast_time_instant(cmd, title)
    if _r is not _NEXT:
        return _r

    _r = _fast_date_instant(cmd, title)
    if _r is not _NEXT:
        return _r

    _r = _fast_pause_resume_music_video(cmd, title)
    if _r is not _NEXT:
        return _r


    return None  # No fast path — use normal pipeline

def _fast_screenshot_instant(cmd, title):
    """Step of try_fast_path(): SCREENSHOT (instant)."""
    # ── SCREENSHOT (instant) ──
    if 'screenshot' in cmd or 'screen capture' in cmd:
        try:
            import pyautogui
            ts = datetime.now().strftime('%Y%m%d_%H%M%S')
            path = Path.home() / 'Pictures' / f'jarvis_screenshot_{ts}.png'
            pyautogui.screenshot(str(path))
            _log.info(f"[FAST] Screenshot saved: {path}")
            return f"Screenshot saved, {title}."
        except Exception:
            return None
    return _NEXT

def _fast_volume_brightness_instant_reply(cmd, server):
    """Step of try_fast_path(): VOLUME / BRIGHTNESS (instant; the reply is what really happened)."""
    # ── VOLUME / BRIGHTNESS (instant; the reply is what really happened) ──
    for kind in ('volume', 'brightness'):
        if kind in cmd and server.system_control:
            from jarvis.core.system_control import parse_level_request
            if parse_level_request(cmd) is not None:
                return server.system_control.adjust(kind, cmd)
    return _NEXT

def _fast_first_video_opened_directly(title, yt_match):
    """Step of try_fast_path(): First video, opened directly (no blind Tab/Enter key presses)."""
    if yt_match:
        query = yt_match.group(1).strip()
        try:
            # First video, opened directly (no blind Tab/Enter key presses)
            from jarvis.core.youtube_play import play_on_youtube
            play_on_youtube(query)
            _log.info(f"[FAST] YouTube search: {query}")
            return f"Playing {query} on YouTube, {title}."
        except Exception:
            return None
    return _NEXT

def _fast_time_instant(cmd, title):
    """Step of try_fast_path(): TIME (instant)."""
    # ── TIME (instant) ──
    if cmd in ['time', 'what time is it', 'what is the time', 'tell me the time', "what's the time"]:
        now = datetime.now().strftime('%I:%M %p')
        return f"It's {now}, {title}."
    return _NEXT

def _fast_date_instant(cmd, title):
    """Step of try_fast_path(): DATE (instant)."""
    # ── DATE (instant) ──
    if cmd in ['date', 'what date is it', "what's the date", 'what is the date', "what's today's date"]:
        now = datetime.now().strftime('%A, %B %d, %Y')
        return f"It's {now}, {title}."
    return _NEXT

def _fast_pause_resume_music_video(cmd, title):
    """Step of try_fast_path(): PAUSE / RESUME music or video (instant) The play/pause media key: Spotify, YouTube in the ."""
    # ── PAUSE / RESUME music or video (instant) ──
    # The play/pause media key: Spotify, YouTube in the browser and media players
    # all handle it, whatever window has focus. (Two blocks here pressed Space,
    # which typed a space into the focused window unless it was the player.)
    if any(p in cmd for p in ['stop video', 'pause video', 'stop the video', 'pause the video',
                               'resume video', 'resume the video', 'play video', 'unpause',
                               'resume youtube', 'play youtube', 'pause youtube',
                               'stop playing', 'stop music', 'pause music',
                               'play pause', 'play/pause']):
        from jarvis.core.music_handler import MediaKeyController
        if not MediaKeyController().play_pause():
            return None   # no media keys here: let the normal pipeline try
        _log.info("[FAST] Toggled playback (media key)")
        if any(w in cmd for w in ('resume', 'unpause', 'play video', 'play youtube')):
            return f"Resuming playback, {title}."
        return f"Paused, {title}."
    return _NEXT

