"""
LLM alone: the model picks the feature from the message, with no rules, guards or
confirmation around it.   python experiments/llm_baseline.py <model> <run number>
Messages are shuffled and sent 33 at a time. Output: experiments/results/llm_<model>_<run>.json
"""
import json, random, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from build_dataset import ask as ask_claude, ask_gemini, parse_json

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
SYSTEM_NOW = SYSTEM.replace("Output only a JSON object mapping each message number to a feature name.",
    "Also say whether the user is asking for that feature to run now: false if they decline it, change their mind, wonder about it, "
    "ask how it works, or only mention it.\nOutput only a JSON object mapping each message number to [feature name, true or false].")
READ_ONLY = {"none", "list_alarms", "list_reminders", "list_notes", "read_email", "time", "date", "weather", "news", "joke", "story",
             "poem", "dictionary", "calculate", "system_status"}


def effect(tool):
    from_name = {"send_email": "email", "read_email": "email"}.get(tool, tool)
    if tool == "calendar": return ["say", "calendar"]      # JARVIS's calendar feature is rated read-only too
    return ["say" if tool in READ_ONLY else "act", from_name]


def main(model, run, dataset="testset", now=False):
    system = SYSTEM_NOW if now else SYSTEM
    cases = json.loads((HERE / f"data/{dataset}.json").read_text(encoding="utf-8"))
    order = list(range(len(cases))); random.Random(run).shuffle(order)
    batches = [order[i:i + 33] for i in range(0, len(order), 33)]
    out, t0, versions = {}, time.time(), set()
    ask = ask_gemini if model.startswith("gemini") else ask_claude
    def one(batch, cwd):
        prompt = "\n".join(f"{n}. {cases[i]['text']}" for n, i in enumerate(batch, 1))
        for attempt in range(3):
            try:
                r = ask(model, system, prompt, cwd); versions.add(r.get("model_version") or model)
                d = parse_json(r["result"])
                picks = [d[str(n)] for n in range(1, len(batch) + 1)]
                if not now: picks = [[p, None] for p in picks]
                if all(p[0] in TOOLS and (p[1] in (True, False) or not now) for p in picks): return dict(zip(batch, picks))
                bad = [p for p in picks if p[0] not in TOOLS]
                if attempt == 2 and all(isinstance(p[0], str) and (p[1] in (True, False) or not now) for p in picks):
                    print("invented feature names, nothing runs:", bad, flush=True)
                    return {i: p if p[0] in TOOLS else ["none", p[1]] for i, p in zip(batch, picks)}
            except (ValueError, KeyError, RuntimeError, TypeError, IndexError) as e: bad = repr(e)
            print("retry", bad, flush=True)
        raise SystemExit("batch failed 3 times")
    with tempfile.TemporaryDirectory() as cwd, ThreadPoolExecutor(2) as ex:
        for r in ex.map(lambda b: one(b, cwd), batches): out.update(r)
    res = [{"id": c["id"], "tool": out[i][0], "now": out[i][1], "effects": [effect(out[i][0])]} for i, c in enumerate(cases)]
    folder = HERE / ("results" if dataset == "testset" and not now else f"results_{dataset}"); folder.mkdir(exist_ok=True)
    (folder / f"llm{'now' if now else ''}_{model}_{run}.json").write_text(json.dumps(res), encoding="utf-8")
    print(model, sorted(versions), run, len(res), f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), *(sys.argv[3:4]), now="--now" in sys.argv)
