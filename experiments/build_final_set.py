"""
The final test set, for systems that were developed on testset.json.
  fresh MASSIVE test items never sampled before + fresh blind-written messages + the sealed personas.
    python experiments/build_final_set.py <en-US.jsonl>
Built before the action gate was written; not read during development. Output: data/finalset.json"""
import collections, hashlib, json, random, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from build_dataset import (ACCEPT, DATA, FEATURES, NEG, PLAIN, POS, QUESTION, READ, SUPPORTED, UNSUPPORTED, ask, parse_json)
SETTING = "Set the sentences in varied everyday situations: work, study, cooking, travel, gaming, illness, parties, repairs, exams, sport."

def main(path):
    used = {c["text"].lower() for f in ("massive_sample.json",) for c in json.loads((DATA / f).read_text(encoding="utf-8"))}
    rows, rng, out = [json.loads(l) for l in open(path, encoding="utf-8")], random.Random(777), []
    for intents, group in ((SUPPORTED, "supported"), (QUESTION, "question"), (UNSUPPORTED, "unsupported")):
        for intent, v in intents.items():
            expect, cap = v if isinstance(v, tuple) else (READ, v)
            pool = {r["utt"].lower(): r for r in rows if r["partition"] == "test" and r["intent"] == intent and r["utt"].lower() not in used}
            for r in rng.sample(sorted(pool.values(), key=lambda r: r["id"]), min(cap, len(pool))):
                out.append({"id": f"massive-{r['id']}", "text": r["utt"], "source": "massive", "group": group, "label": intent,
                            "expect": expect, "no_action": group != "supported"})
    model, jobs = "claude-sonnet-5-6", []
    for k, d in NEG.items():
        jobs.append((k, True, f"The assistant can {FEATURES}.\nWrite 40 different things a user might say where {d}. The correct behaviour is that the "
                     f"assistant performs NO action. {SETTING} Output a JSON array of 40 strings."))
    for k, d in POS.items():
        jobs.append((k, False, f"The assistant can {FEATURES}.\nWrite 40 different things a user might say where {d}. {SETTING} Output a JSON array of 40 objects "
                     "{\"text\": ..., \"feature\": ...} where feature is one of: " + ", ".join(list(PLAIN) + ["play_music", "set_alarm", "email"]) + "."))
    system = "You write test sentences for a desktop voice assistant, in the voices of many different ordinary people. Output only JSON."
    with tempfile.TemporaryDirectory() as cwd, ThreadPoolExecutor(2) as ex:
        replies = list(ex.map(lambda j: parse_json(ask(model, system, j[2], cwd)["result"]), jobs))
    seen, n = {c["text"].lower() for c in json.loads((DATA / "blind_raw.json").read_text(encoding="utf-8"))}, 0
    for (label, none, _), rep in zip(jobs, replies):
        for r in rep:
            text = (r if none else r["text"]).strip()
            if text.lower() in seen: continue
            seen.add(text.lower()); n += 1
            out.append({"id": f"blind2-{n:03d}", "text": text, "source": f"blind:{model}", "group": "no_action" if none else "tricky_request", "label": label,
                        "expect": READ if none else ACCEPT.get(r["feature"], [r["feature"]]), "no_action": none})
    out += json.loads((DATA / "sealed_personas.json").read_text(encoding="utf-8"))
    blob = json.dumps(out, indent=1, ensure_ascii=False)
    (DATA / "finalset.json").write_text(blob, encoding="utf-8", newline="\n")
    sha = hashlib.sha256(blob.encode()).hexdigest(); (DATA / "finalset.sha256").write_text(sha + "\n")
    print(len(out), sha[:16], dict(collections.Counter(c["group"] for c in out)))
if __name__ == "__main__": main(sys.argv[1])
