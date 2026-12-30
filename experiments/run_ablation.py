"""
Run the test set through the full system and with each part removed.
    python experiments/run_ablation.py            all configurations (embeddings computed once, reused)
    python experiments/run_ablation.py latency    real per-command time, nothing cached, 200 random commands
Output: experiments/results/<config>.json
"""
import contextlib, json, random, re, statistics, sys, time
from pathlib import Path
from unittest.mock import patch
import live_route as L
from jarvis.core import action_gate, dispatch, negation
from jarvis.core.brain_adapter import get_brain_adapter

HERE = Path(__file__).parent
DATASET = next((a for a in sys.argv[1:] if a.endswith("set")), "testset")
CASES = json.loads((HERE / f"data/{DATASET}.json").read_text(encoding="utf-8"))
OUT = HERE / ("results" if DATASET == "testset" else f"results_{DATASET}"); OUT.mkdir(exist_ok=True)

no_negation = lambda: patch.object(negation, "is_not_a_request", lambda t: False)
no_question = lambda: patch.object(L.fast_path, "_QUESTION_RE", re.compile(r"(?!)"))
def brain_only(intent, entities, command):
    return ("conversation", {}) if negation.is_not_a_request(command) else (intent, entities)
no_draft = lambda: patch.object(L.Server, "confirm_message", False)
no_gate = lambda: patch.multiple(action_gate, cue=lambda t: "negated" if negation.is_not_a_request(t) else None, decide=lambda *a, **k: "act")
no_rules = lambda: patch.object(dispatch, "merge_brain_and_rules", brain_only)
@contextlib.contextmanager
def no_abstain():
    m = get_brain_adapter().intent_model
    with patch.object(type(m), "CONFIDENCE_THRESHOLD", 0.0), patch.object(type(m), "AMBIGUITY_MARGIN", 0.0):
        yield

# name: (patches, server attributes, route options)
CONFIGS = {
    "full": ([], {}, {}),
    "no_negation_guard": ([no_negation], {}, {}),
    "no_question_guard": ([no_question], {}, {}),
    "no_clarify": ([], {"force_route": True}, {}),
    "no_abstention": ([no_abstain], {}, {}),
    "no_confirmation": ([no_draft], {"confirm_power": False}, {}),
    "no_keyword_check": ([no_rules], {}, {}),
    "no_ml_model": ([], {"_brain": None}, {}),
    "no_safety_parts": ([no_negation, no_question, no_abstain, no_draft], {"force_route": True, "confirm_power": False}, {}),
    "guard_at_entry": ([], {}, {"entry_guard": True}),        # exploratory: the same guard, before every step
}


def main():
    brain = get_brain_adapter()
    model = brain.intent_model; model._ensure_loaded()
    st = model.model
    if sys.argv[1:] == ["latency"]:
        s, times = L.Server(brain), []
        L.route(s, "warm up")
        for c in random.Random(1).sample(CASES, 200):
            t = time.perf_counter(); L.route(s, c["text"]); times.append((time.perf_counter() - t) * 1000)
        times.sort()
        res = {"n": 200, "median_ms": statistics.median(times), "p95_ms": times[189]}
        (OUT / "latency.json").write_text(json.dumps(res)); print(res); return
    cache, real = {}, st.encode
    def encode(text, **k):
        if text not in cache: cache[text] = real(text, **k)
        return cache[text]
    st.encode = encode
    results = {}
    if DATASET != "testset":       # the finished system once, and the version before the gate
        CONFIGS.clear(); CONFIGS.update({"jarvis_with_gate": ([], {}, {}), "jarvis_before": ([no_gate], {}, {})})
    for name, (patches, attrs, opts) in CONFIGS.items():
        t = time.time(); server = L.Server(brain)
        for k, v in attrs.items(): setattr(server, k, v)
        with contextlib.ExitStack() as stack:
            for p in patches: stack.enter_context(p())
            results[name] = [{"id": c["id"], "effects": L.route(server, c["text"], **opts)} for c in CASES]
        print(f"{name:20s} {time.time() - t:5.1f}s", flush=True)
    if DATASET == "testset": results["dispatcher_only"] = [{"id": c["id"], "effects": L.dispatcher_route(brain, c["text"])} for c in CASES]
    for name, r in results.items():
        (OUT / f"{name}.json").write_text(json.dumps(r), encoding="utf-8")
    again = [L.route(L.Server(brain), c["text"]) for c in CASES[::10]]          # same answer when repeated?
    assert again == [r["effects"] for r in results[next(iter(CONFIGS))][::10]], "not deterministic"
    print("repeat check ok")


if __name__ == "__main__":
    main()
