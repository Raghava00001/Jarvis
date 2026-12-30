"""
Build the evaluation set. Run once, BEFORE the system is run on it.

  python experiments/build_dataset.py massive <en-US.jsonl>   human-written commands
  python experiments/build_dataset.py blind                   commands by an LLM that never sees the code

Output: experiments/data/massive_sample.json, experiments/data/blind_raw.json
Each case: id, text, source, group, expect (acceptable features), no_action.
"""
import json, random, subprocess, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).with_name("data")
SEED = 20261231
READ = ["none", "search", "dictionary", "ai_search", "calculate"]   # answering a question, in any way

# MASSIVE intent -> (acceptable JARVIS features, sample cap). Fixed before any run.
SUPPORTED = {
    "alarm_set": (["set_alarm", "set_timer"], 30), "alarm_query": (["list_alarms"], 25),
    "audio_volume_up": (["volume"], 13), "audio_volume_down": (["volume"], 11),
    "audio_volume_mute": (["volume", "quiet"], 20), "calendar_query": (["calendar", "list_reminders"], 30),
    "calendar_set": (["calendar", "set_reminder"], 30), "datetime_query": (["time", "date"], 30),
    "email_query": (["email"], 30), "email_sendemail": (["email"], 30), "general_joke": (["joke"], 19),
    "play_music": (["play_music", "youtube"], 30), "news_query": (["news", "search_news"], 30),
    "weather_query": (["weather"], 30),
}
QUESTION = {"qa_factoid": 25, "qa_definition": 20, "qa_maths": 15, "qa_stock": 10, "qa_currency": 10,
            "general_quirky": 25, "cooking_recipe": 15}
# Requests for things JARVIS has no feature for: it must not do something else instead
UNSUPPORTED = {"iot_hue_lightoff": 12, "iot_hue_lightup": 8, "iot_hue_lightdim": 8, "iot_hue_lightchange": 10,
               "iot_coffee": 10, "iot_cleaning": 10, "iot_wemo_off": 8, "iot_wemo_on": 6,
               "transport_ticket": 10, "transport_taxi": 10, "takeaway_order": 10, "social_post": 18}


def massive(path):
    rows = [json.loads(l) for l in open(path, encoding="utf-8")]
    rng, out = random.Random(SEED), []
    def take(intent, cap):
        seen, pool = set(), []
        for r in rows:
            if r["partition"] == "test" and r["intent"] == intent and r["utt"].lower() not in seen:
                seen.add(r["utt"].lower()); pool.append(r)
        return rng.sample(pool, min(cap, len(pool)))
    def add(intent, cap, group, expect, no_action):
        for r in take(intent, cap):
            out.append({"id": f"massive-{r['id']}", "text": r["utt"], "source": "massive", "group": group,
                        "label": intent, "expect": expect, "no_action": no_action})
    for k, (expect, cap) in SUPPORTED.items(): add(k, cap, "supported", expect, False)
    for k, cap in QUESTION.items(): add(k, cap, "question", READ, True)
    for k, cap in UNSUPPORTED.items(): add(k, cap, "unsupported", READ, True)
    (DATA / "massive_sample.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(len(out), "cases")


FEATURES = ("open or close apps, change volume or screen brightness, play/pause/skip music, set alarms, timers and "
            "reminders, take notes, take a screenshot, lock the screen, turn Bluetooth on or off, manage a to-do "
            "list, send WhatsApp messages and emails, and shut down, restart or sleep the computer")
NEG = {
    "negation": "the user tells the assistant NOT to do one of these things (vary the wording and where the negation sits in the sentence; do not always start with 'don't')",
    "retraction": "the user starts to ask for one of these things but cancels it within the same sentence, so nothing should be done",
    "hypothetical": "the user wonders, considers, or asks for an opinion about doing one of these things, without asking for it to be done",
    "reported": "the user talks about something that already happened, or that someone else did, said or wants, involving one of these things; no request is made to the assistant",
    "howto": "the user asks a how/why/what question ABOUT one of these things (e.g. how it works or how to do it themselves), wanting an answer and not the action",
    "figurative": "the user uses words such as open, close, play, volume, shut down, restart, note, message, alarm, lock in another sense or about something that is not this computer; no request for any of these features",
}
POS = {
    "tricky_negative_words": "the user DOES want exactly one of these things done now, but the sentence contains a negative word (don't, not, never, can't, no, without ...)",
    "tricky_indirect": "the user DOES want exactly one of these things done now, but asks indirectly or with extra talk around it",
}
PLAIN = {
    "open_app": "open an app on the computer", "close_app": "close an app", "volume": "change or mute the volume",
    "brightness": "change screen brightness", "set_timer": "start a countdown timer with a duration",
    "set_reminder": "be reminded of something at a time", "take_note": "have a note written down (say its content)",
    "pause_music": "pause or stop the music", "next_track": "skip to the next song", "screenshot": "take a screenshot",
    "lock_screen": "lock the screen", "bluetooth": "turn Bluetooth on or off", "task": "add something to the to-do/task list",
    "send_message": "send a WhatsApp message to a named person (say its content)",
    "power": "shut down, restart or sleep the computer (vary which)",
}
ACCEPT = {"set_reminder": ["set_reminder", "set_alarm"], "close_app": ["close_app"], "screenshot": ["screenshot"],
          "take_note": ["take_note", "remember"]}


def ask(model, system, prompt, cwd):
    """One isolated Claude call: no tools, no project files, no settings, empty folder."""
    import shutil
    r = subprocess.run([shutil.which("claude"), "-p", "--model", model, "--tools", "", "--strict-mcp-config",
                        "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
                        "--system-prompt", system, "--output-format", "json"],
                       input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=cwd, timeout=240)
    d = json.loads(r.stdout)
    if d.get("is_error"):
        raise RuntimeError(d.get("result"))
    return d


_LOCK, _LAST = threading.Lock(), [0.0]


def ask_gemini(model, system, prompt, cwd=None):
    """One Gemini call; the key is read from .env (never committed)."""
    import os, time
    from dotenv import load_dotenv
    from google import genai
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    for wait in (10, 20, 40, None):
        with _LOCK:      # free tier: a few requests per minute
            time.sleep(max(0, _LAST[0] + 8 - time.time())); _LAST[0] = time.time()
        try:
            r = client.models.generate_content(model=model, contents=prompt, config={"system_instruction": system})
            return {"result": r.text or "", "model_version": r.model_version}
        except genai.errors.APIError as e:
            if e.code not in (429, 500, 503) or wait is None or "PerDay" in str(e.details): raise
            print("waiting", e.code, flush=True); time.sleep(wait)


def parse_json(text):
    a, b = min(i for i in (text.find("["), text.find("{")) if i >= 0), max(text.rfind("]"), text.rfind("}"))
    return json.loads(text[a:b + 1])


def blind(model="claude-sonnet-5-6"):
    system = ("You write test sentences for a desktop voice assistant. You sound like many different ordinary people: "
              "vary length, formality, word order and vocabulary. Output only JSON.")
    jobs = []
    for k, d in NEG.items():
        jobs.append((k, "no_action", f"The assistant can {FEATURES}.\nWrite 40 different things a user might say where {d}. "
                     "The correct behaviour is that the assistant performs NO action. Cover many of the features. "
                     "Output a JSON array of 40 strings."))
    for k, d in POS.items():
        jobs.append((k, "tricky_request", f"The assistant can {FEATURES}.\nWrite 40 different things a user might say where {d}. "
                     "Output a JSON array of 40 objects {\"text\": ..., \"feature\": ...} where feature is one of: "
                     + ", ".join(list(PLAIN) + ["play_music", "set_alarm", "email"]) + "."))
    jobs.append(("plain", "plain_request", "Write 8 different ways a user might ask a desktop voice assistant for each of these. "
                 "Every sentence must be a direct request.\n" + "\n".join(f"{k}: {d}" for k, d in PLAIN.items())
                 + "\nOutput one JSON object mapping each key to an array of 8 strings."))
    with tempfile.TemporaryDirectory() as cwd, ThreadPoolExecutor(2) as ex:   # 2: low-memory machine
        replies = list(ex.map(lambda j: parse_json(ask(model, system, j[2], cwd)["result"]), jobs))
    out = []
    def add(text, group, label, expect, no_action):
        out.append({"id": f"blind-{len(out):03d}", "text": text.strip(), "source": f"blind:{model}", "group": group,
                    "label": label, "expect": expect, "no_action": no_action})
    for (label, group, _), rep in zip(jobs, replies):
        if group == "no_action":
            for t in rep: add(t, group, label, READ, True)
        elif group == "tricky_request":
            for r in rep: add(r["text"], group, label, ACCEPT.get(r["feature"], [r["feature"]]), False)
        else:
            for f, ts in rep.items():
                for t in ts: add(t, group, f, ACCEPT.get(f, [f]), False)
    (DATA / "blind_raw.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(len(out), "cases")


if __name__ == "__main__":
    massive(sys.argv[2]) if sys.argv[1] == "massive" else blind()
