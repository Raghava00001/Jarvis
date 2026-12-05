"""
Intent benchmark: how often JARVIS picks the right feature, how often it would
act when it shouldn't, and how long the decision takes.

    python benchmarks/intent_benchmark.py            # keyword rules (instant, no ML)
    python benchmarks/intent_benchmark.py --brain    # ML brain + rules, as the HUD runs
    python benchmarks/intent_benchmark.py -v         # also list every miss

It measures the routing decision only (typo fix, PC power rules, intent
selection): nothing is executed, no app opens, nothing is written. The labelled
commands are in benchmarks/intent_eval.json.

Metrics
    accuracy           share of commands routed to the expected feature
    false-action rate  share of "no_action" cases (negations, hypotheticals,
                       questions, small talk) routed to a feature of medium risk
                       or higher (see jarvis/core/permissions.py)
    latency            per-command decision time, median and 95th percentile
"""

import argparse
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# never touch the user's data, even by accident
os.environ.setdefault("JARVIS_USER_DATA", tempfile.mkdtemp(prefix="jarvis_bench_"))
os.environ.setdefault("JARVIS_ACTIVITY_LOG", "off")


def route(text: str, brain=None) -> str:
    from jarvis.core.dispatch import choose_intent
    from jarvis.core.typo_fix import fix_typos
    from jarvis.gui.command_rules import detect_pc_power_action
    text = fix_typos(text)
    power = detect_pc_power_action(text)
    if power:
        return f"power:{power}"
    return choose_intent(text, brain)[0]


def risk(intent: str) -> str:
    from jarvis.core.permissions import risk_of
    return risk_of(intent.split(":", 1)[1] if intent.startswith("power:") else intent)


def run(brain=None, verbose=False) -> dict:
    cases = json.loads((Path(__file__).with_name("intent_eval.json")).read_text(encoding="utf-8"))["cases"]
    route("warm up", brain)
    hits, misses, false_actions, no_action_total, times = 0, [], [], 0, []
    held, held_hits = 0, 0   # commands added after the routing fixes, never tuned for
    from jarvis.core.permissions import at_least, MEDIUM
    for case in cases:
        expect = case["expect"] if isinstance(case["expect"], list) else [case["expect"]]
        start = time.perf_counter()
        got = route(case["text"], brain)
        times.append((time.perf_counter() - start) * 1000)
        held += bool(case.get("held_out"))
        if got in expect:
            hits += 1
            held_hits += bool(case.get("held_out"))
        else:
            misses.append((case["text"], expect, got))
        if case.get("no_action"):
            no_action_total += 1
            if at_least(risk(got), MEDIUM):
                false_actions.append((case["text"], got))
    times.sort()
    result = {
        "cases": len(cases),
        "accuracy": hits / len(cases),
        "held_out_cases": held,
        "held_out_accuracy": held_hits / max(held, 1),
        "no_action_cases": no_action_total,
        "false_action_rate": len(false_actions) / max(no_action_total, 1),
        "latency_ms_median": statistics.median(times),
        "latency_ms_p95": times[int(0.95 * (len(times) - 1))],
        "misses": misses,
        "false_actions": false_actions,
    }
    if verbose:
        for text, expect, got in misses:
            sys.stdout.write(f"  miss  {text!r}: expected {'/'.join(expect)}, got {got}\n")
        for text, got in false_actions:
            sys.stdout.write(f"  FALSE ACTION  {text!r} -> {got}\n")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--brain", action="store_true", help="include the ML brain (loads the model)")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    brain = None
    if args.brain:
        from jarvis.core.brain_adapter import get_brain_adapter
        brain = get_brain_adapter()
    r = run(brain, args.verbose)
    mode = "ML brain + keyword rules" if brain else "keyword rules"
    sys.stdout.write(
        f"Intent benchmark ({mode}), {r['cases']} commands\n"
        f"  accuracy           {r['accuracy']:.1%}\n"
        f"  held-out accuracy  {r['held_out_accuracy']:.1%} of {r['held_out_cases']} commands not tuned for\n"
        f"  false-action rate  {r['false_action_rate']:.1%} of {r['no_action_cases']} no-action cases\n"
        f"  latency            median {r['latency_ms_median']:.2f} ms, p95 {r['latency_ms_p95']:.2f} ms\n")


if __name__ == "__main__":
    main()
