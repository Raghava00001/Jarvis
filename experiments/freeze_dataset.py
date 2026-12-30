"""Apply the label exclusions (decided by reading the text only, before any system
was run) and write experiments/data/testset.json with its SHA-256."""
import collections, hashlib, json
from pathlib import Path
DATA = Path(__file__).with_name("data")

# MASSIVE items whose text alone doesn't support the label (fragments, transcription noise, wrong label)
EXCLUDE = {
    "not the labelled request": [
        "where is the car", "fast", "unmute after", "decrease twenty percent", "silently adjust",
        "i can't hear you", "i can barely hear you", "please turn my speakers on google",
        "is today saint patricks day", "party planning", "my party planning", "birthday", "tell me something to remind this week",
        "the event will include walter and gemma", "could you repeat this event", "search my calendar for my next event and notify me before it occurs",
        "a quarter to two", "here is a new email address to be added to the contacts", "i need to add a new email to my contacts",
        "my friend john has sent me a invitation card to his newly bought home say thanks to him in his mail id",
        "are you aware this joke", "knock knock", "seven years", "open bad religion folder", "pandora", "next play justin bieber's sorry",
        "add this song for the next playing song", "get me the latest stock price for costco", "set environmental news notification",
        "yesterday at noontime in times square what was the protest about", "elections in up",
        "is the city cheaper or costlier to live", "low cooling condition", "by get marks", "what time should i go for a hike",
        "shall i change my car tires to snow tires soon", "send reply", "start reply", "please sent this email to my friend",
        "did charlotte responded", "wake me up", "fix alarm", "ensure i have to get up at six in morning"],
    "could mean the computer, so acting is defensible": [
        "power off", "please power down", "brighter", "open the folder app please", "clear out the problem"],
}


def main():
    drop = {t: why for why, ts in EXCLUDE.items() for t in ts}
    cases, removed = [], []
    for name in ("massive_sample.json", "blind_raw.json"):
        for c in json.loads((DATA / name).read_text(encoding="utf-8")):
            if c["source"] == "massive" and c["text"] in drop:
                removed.append({**c, "excluded": drop[c["text"]]})
            else:
                cases.append(c)
    human = DATA / "human_collected.json"      # added by import_human.py, if any
    if human.exists():
        cases += json.loads(human.read_text(encoding="utf-8"))
    blob = json.dumps(cases, indent=1, ensure_ascii=False)
    (DATA / "testset.json").write_text(blob, encoding="utf-8", newline="\n")
    (DATA / "excluded.json").write_text(json.dumps(removed, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    sha = hashlib.sha256(blob.encode()).hexdigest()
    (DATA / "testset.sha256").write_text(sha + "\n")
    print(len(cases), "cases,", len(removed), "excluded, sha256", sha[:16])
    for k, n in sorted(collections.Counter((c["source"].split(":")[0], c["group"]) for c in cases).items()): print("  ", *k, n)
    bench = {c["text"].lower().strip(" ?.!") for c in json.loads((DATA.parents[1] / "benchmarks/intent_eval.json").read_text(encoding="utf-8"))["cases"]}
    print("   overlap with the repo's own benchmark:", sum(c["text"].lower().strip(" ?.!") in bench for c in cases))


if __name__ == "__main__":
    main()
