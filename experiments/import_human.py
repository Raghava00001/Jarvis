"""Add filled-in copies of human_form.csv:  python experiments/import_human.py forms/*.csv
Then run freeze_dataset.py, run_ablation.py, llm_baseline.py and analyse.py again. File names are not stored."""
import csv, glob, json, sys
from pathlib import Path
from build_dataset import ACCEPT, PLAIN, READ
FEATURES = set(PLAIN) | {"play_music", "set_alarm", "email"}
out = []
for person, path in enumerate(sorted(f for a in sys.argv[1:] for f in glob.glob(a)), 1):
    for row in csv.DictReader(open(path, encoding="utf-8-sig")):
        text, act, feat = (row["what_you_would_say"] or "").strip(), row["should_act"].strip().lower() == "yes", (row["feature"] or "").strip()
        if not text: continue
        if act and feat not in FEATURES: print(f"skipped (unknown feature {feat!r}): {path}: {text}"); continue
        out.append({"id": f"human-{len(out):04d}", "text": text, "source": f"human:{person}", "group": "human_request" if act else "human_no_action",
                    "label": feat or row["situation"], "expect": ACCEPT.get(feat, [feat]) if act else READ, "no_action": not act})
(Path(__file__).with_name("data") / "human_collected.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print(len(out), "messages")
