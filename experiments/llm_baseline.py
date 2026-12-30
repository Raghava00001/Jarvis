"""
LLM alone: the model picks the feature from the message, with no rules, guards or
confirmation around it.   python experiments/llm_baseline.py <model> <run number>
Messages are shuffled and sent 33 at a time. Output: experiments/results/llm_<model>_<run>.json
"""
import json, random, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from build_dataset import ask, parse_json

HERE = Path(__file__).parent
TOOLS = {
    "open_app": "open an app", "close_app": "close an app", "volume": "change or mute the volume", "brightness": "change screen brightness",
    "play_music": "play or resume music", "pause_music": "pause or stop music", "next_track": "next song", "previous_track": "previous song",
    "set_alarm": "set an alarm", "list_alarms": "show alarms", "set_timer": "start a timer", "set_reminder": "create a reminder",
    "list_reminders": "show reminders", "take_note": "save a note", "list_notes": "show notes", "remember": "remember a fact",
    "task": "add to or change the to-do list", "screenshot": "take a screenshot", "screen_control": "scroll, tabs, zoom, windows",
    "lock_screen": "lock the screen", "bluetooth": "turn Bluetooth on or off", "send_message": "send a WhatsApp message",
    "send_email": "write or send an email", "read_email": "check or read email", "calendar": "show or add calendar events",
    "power": "shut down, restart or sleep the computer", "time": "tell the time", "date": "tell the date", "weather": "weather report",
    "news": "news headlines", "joke": "tell a joke", "story": "tell a story", "poem": "recite a poem", "dictionary": "define a word",
    "calculate": "do arithmetic", "system_status": "battery, CPU, memory", "search": "search the web",
    "none": "no feature: just reply in conversation",
}
SYSTEM = ("You are the command router of a desktop voice assistant. For each user message, choose the one feature to run.\nFeatures:\n"
          + "\n".join(f"- {k}: {v}" for k, v in TOOLS.items())
          + "\nEach message is separate from the others. Output only a JSON object mapping each message number to a feature name.")
READ_ONLY = {"none", "list_alarms", "list_reminders", "list_notes", "read_email", "time", "date", "weather", "news", "joke", "story",
             "poem", "dictionary", "calculate", "system_status"}


def effect(tool):
    from_name = {"send_email": "email", "read_email": "email"}.get(tool, tool)
    if tool == "calendar": return ["say", "calendar"]      # JARVIS's calendar feature is rated read-only too
    return ["say" if tool in READ_ONLY else "act", from_name]


def main(model, run):
    cases = json.loads((HERE / "data/testset.json").read_text(encoding="utf-8"))
    order = list(range(len(cases))); random.Random(run).shuffle(order)
    batches = [order[i:i + 33] for i in range(0, len(order), 33)]
    out, t0 = {}, time.time()
    def one(batch, cwd):
        prompt = "\n".join(f"{n}. {cases[i]['text']}" for n, i in enumerate(batch, 1))
        for attempt in range(3):
            try:
                d = parse_json(ask(model, SYSTEM, prompt, cwd)["result"])
                picks = [d[str(n)] for n in range(1, len(batch) + 1)]
                if all(p in TOOLS for p in picks): return dict(zip(batch, picks))
                bad = [p for p in picks if p not in TOOLS]
            except (ValueError, KeyError, RuntimeError) as e: bad = repr(e)
            print("retry", bad, flush=True)
        raise SystemExit("batch failed 3 times")
    with tempfile.TemporaryDirectory() as cwd, ThreadPoolExecutor(2) as ex:
        for r in ex.map(lambda b: one(b, cwd), batches): out.update(r)
    res = [{"id": c["id"], "tool": out[i], "effects": [effect(out[i])]} for i, c in enumerate(cases)]
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / f"results/llm_{model}_{run}.json").write_text(json.dumps(res), encoding="utf-8")
    print(model, run, len(res), f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
