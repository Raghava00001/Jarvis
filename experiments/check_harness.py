"""Sanity checks: the harness gives the known-correct result for clear commands,
and its local-step order matches the project's."""
import inspect, re, live_route as L
from jarvis.core.brain_adapter import get_brain_adapter
src = inspect.getsource(L.C.CommandsMixin._local_command)
order = re.findall(r"self\._cmd_(\w+)", src)
assert order == ["bluetooth", "story", "chat_history", "switch_window", "reminder", "open_app", "habit", "task", "wellness", "email", "pdf"], order
s = L.Server(get_brain_adapter())
for text, want in {
    "open notepad": ("act", "open_app"), "close chrome": ("act", "close_app"), "restart my pc": ("ask", "power"),
    "what time is it": ("say", "time"), "tell me a joke": ("say", "joke"), "weather in london": ("say", "weather"),
    "set volume to 40": ("act", "volume"), "bluetooth on": ("act", "bluetooth"), "set an alarm for 7 am": ("act", "set_alarm"),
    "remind me to call mom in 30 minutes": ("act", "set_reminder"), "send email to bob saying hi": ("ask", "email"),
    "take a note buy eggs": ("act", "take_note"), "don't open chrome": ("say", "none"), "play some music": ("act", "play_music"),
    "send a whatsapp to dad saying hi": ("ask", "send_message"), "add a task buy milk": ("act", "task"),
    "lock my screen": ("act", "lock_screen"), "what is quantum computing": ("say", "none"), "exit jarvis": ("act", "exit"), "how many timers can you run": ("say", "none"),
}.items():
    got = L.route(s, text)
    print("ok  " if want in got and len(got) == 1 else "FAIL", text, got)
print("probe:", {t: L.route(s, t) for t in ("don't turn off bluetooth", "don't remind me to call mom in 30 minutes", "don't add a task buy milk")})
