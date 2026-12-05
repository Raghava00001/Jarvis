"""The intent benchmark (benchmarks/intent_benchmark.py) never regresses."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))


def test_keyword_routing_benchmark():
    import intent_benchmark
    r = intent_benchmark.run()
    assert r["false_action_rate"] == 0, r["false_actions"]
    assert r["accuracy"] >= 0.95, r["misses"]
