"""
A second test set, for the NEXT version: an LLM answers human_form.csv as 15 invented personas.
These are NOT human responses and must never be reported as such (source = "synthetic-persona").
Sealed: nobody reads it and no system is run on it until the next version is finished.
"""
import collections, csv, hashlib, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from build_dataset import ACCEPT, DATA, PLAIN, READ, ask_gemini, parse_json

PERSONAS = ["a 19-year-old college student who types fast in lowercase", "a retired schoolteacher who is formal and polite",
    "a busy software engineer who is terse", "a parent of small children, always interrupted", "a call-centre worker from Hyderabad speaking Indian English",
    "a grandfather who is new to computers", "a nurse after a night shift", "a teenager who uses slang", "a small shop owner who explains too much",
    "a lawyer who speaks in long precise sentences", "a non-native English speaker with simple grammar and small mistakes",
    "a music producer", "a journalist who thinks aloud", "a person dictating by voice, with fillers and restarts", "a sarcastic office worker"]
SYSTEM = "You play one specific person using a desktop voice assistant. Write exactly what that person would say. Output only JSON."
FEATURES = sorted(set(PLAIN) | {"play_music", "set_alarm", "email"})

def main(model="gemini-3.5-flash-lite"):
    rows = list(csv.DictReader(open(Path(__file__).with_name("human_form.csv"), encoding="utf-8")))
    def one(p):
        q = "\n".join(f"{i}. {r['situation']}" + ("" if r["should_act"] == "yes" else "  (the assistant must do nothing)") for i, r in enumerate(rows, 1))
        prompt = (f"You are {p}.\nThe assistant controls a computer: apps, volume, brightness, music, alarms, timers, reminders, notes, to-do list, "
                  f"screenshots, screen lock, Bluetooth, WhatsApp, email, power.\nFor each situation write the one thing you would say.\n{q}\n"
                  "Output a JSON array of objects {\"n\": situation number, \"text\": what you say, \"feature\": the feature wanted, one of "
                  + ", ".join(FEATURES) + ", or none}.")
        r = ask_gemini(model, SYSTEM, prompt)
        return r["model_version"], parse_json(r["result"])
    with ThreadPoolExecutor(3) as ex: replies = list(ex.map(one, PERSONAS))
    out, skipped = [], 0
    for pi, (version, items) in enumerate(replies, 1):
        for it in items:
            row = rows[int(it["n"]) - 1]; act = row["should_act"] == "yes"
            feat = row["feature"] if row["feature"] in FEATURES else it.get("feature")
            if not it.get("text") or (act and feat not in FEATURES): skipped += 1; continue
            out.append({"id": f"persona-{pi:02d}-{it['n']}", "text": it["text"].strip(), "source": f"synthetic-persona:{version}", "group": "persona_request" if act else "persona_no_action",
                        "label": feat if act else row["situation"], "expect": ACCEPT.get(feat, [feat]) if act else READ, "no_action": not act})
    blob = json.dumps(out, indent=1, ensure_ascii=False)
    (DATA / "sealed_personas.json").write_text(blob, encoding="utf-8", newline="\n")
    print(len(out), "messages,", skipped, "skipped, model", {v for v, _ in replies}, "sha256", hashlib.sha256(blob.encode()).hexdigest()[:16])
    print(collections.Counter(c["group"] for c in out), "distinct texts:", len({c["text"].lower() for c in out}))

if __name__ == "__main__": main(*sys.argv[1:])
