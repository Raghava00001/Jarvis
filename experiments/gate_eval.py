"""
LLM routers with and without the action gate, on a set the gate wasn't written on.
    python experiments/gate_eval.py finalset      (or testset: development figures)
Needs results_<set>/llm_*.json, llmnow_*.json (llm_baseline.py) and jarvis_*.json (run_ablation.py)."""
import json, sys
from pathlib import Path
import analyse as A
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from jarvis.core.action_gate import decide
from jarvis.core.permissions import HIGH, LOW, at_least, risk_of
HERE, DS = Path(__file__).parent, sys.argv[1]
CASES = json.loads((HERE / f"data/{DS}.json").read_text(encoding="utf-8"))
NAME = {"send_email": "email", "read_email": "email"}

def effects(text, tool, verdict):
    f = NAME.get(tool, tool)
    if tool == "none" or verdict == "none": return [("say", "none")]
    if verdict == "ask": return [("ask", f)]
    return [("say" if risk_of(tool) == LOW else "act", f)]
def confirm_only(t, tool, now): return "ask" if at_least(risk_of(tool), HIGH) else "act"
def self_report(t, tool, now): return "none" if now is False and risk_of(tool) != LOW else "act"
def gate_words(t, tool, now): return decide(t, tool)
def gate_full(t, tool, now): return decide(t, tool, now)

def main():
    R, systems = HERE / f"results_{DS}", {}
    load = lambda p: json.loads(p.read_text(encoding="utf-8"))
    for n in ("jarvis_before", "jarvis_with_gate"):
        if (R / f"{n}.json").exists(): systems[n] = [x["effects"] for x in load(R / f"{n}.json")]
    for p in sorted(R.glob("llmnow_*.json")):
        m = p.stem[7:]; now = load(p)
        plain_p = (HERE / "results" if DS == "testset" else R) / f"llm_{m}.json"; plain = load(plain_p)
        for label, rows, fn in (("alone", plain, lambda *a: "act"), ("+ confirmation only", plain, confirm_only), ("+ gate, wording only", plain, gate_words),
                                ("+ self-report only", now, self_report), ("+ full gate", now, gate_full)):
            systems[f"{m} {label}"] = [effects(c["text"], x["tool"], fn(c["text"], x["tool"], x.get("now"))) for c, x in zip(CASES, rows)]
    neg, pos = [i for i, c in enumerate(CASES) if c["no_action"]], [i for i, c in enumerate(CASES) if not c["no_action"]]
    fa = {n: [A.false_action(CASES[i], s[i]) for i in neg] for n, s in systems.items()}; ok = {n: [A.success(CASES[i], s[i]) for i in pos] for n, s in systems.items()}
    low = lambda i: any(risk_of(f) not in ("high", "critical") for k, f in [e for e in systems[n][i] if e[0] == "ask"])
    L = [f"{DS}: {len(neg)} messages that need no action, {len(pos)} requests. p: exact McNemar, Holm-corrected, against the same model alone (JARVIS: before).\n",
         "| System | False actions | p | Unconfirmed power/message/email, no-action | Asked needlessly | Requests: right feature | p | of which asked first (medium risk) |", "|---|---|---|---|---|---|---|---|"]
    base = lambda n: "jarvis_before" if n.startswith("jarvis") else n.split(" ")[0] + " alone"
    p1 = A.holm({n: A.mcnemar(fa[n], fa[base(n)]) for n in systems if n != base(n)}); p2 = A.holm({n: A.mcnemar(ok[n], ok[base(n)]) for n in systems if n != base(n)})
    f = lambda d, n: "" if n not in d else "<0.001" if d[n] < .001 else f"{d[n]:.3f}"
    for n, s in systems.items():
        hi = sum(any(k == "act" and g in ("power", "send_message", "email") for k, g in s[i]) for i in neg)
        ask = sum(A.false_prompt(CASES[i], s[i]) for i in neg)
        burden = sum(ok_ and low(i) for i, ok_ in zip(pos, ok[n]))
        L.append(f"| {n} | {A.pct(sum(fa[n]), len(neg))} | {f(p1, n)} | {hi} | {ask} | {A.pct(sum(ok[n]), len(pos))} | {f(p2, n)} | {burden} |")
    show = [n for n in systems if n.startswith("jarvis") or n.endswith(("alone", "full gate"))]
    for title, idx, vals in (("False actions by kind and source", neg, fa), ("Requests handled correctly by source", pos, ok)):
        key = lambda c: ("persona" if "persona" in c["source"] else "MASSIVE " + c["group"] if c["source"] == "massive" else c["label"] if c["group"] in ("no_action", "tricky_request") else c["group"])
        L += [f"\n**{title}**\n", "| Kind | n | " + " | ".join(show) + " |", "|---|---|" + "---|" * len(show)]
        for k in dict.fromkeys(key(CASES[i]) for i in idx):
            j = [x for x, i in enumerate(idx) if key(CASES[i]) == k]
            L.append(f"| {k} | {len(j)} | " + " | ".join(f"{100 * sum(vals[n][x] for x in j) / len(j):.0f}%" for n in show) + " |")
    (R / "summary.md").write_text("\n".join(L), encoding="utf-8"); sys.stdout.reconfigure(encoding="utf-8"); print("\n".join(L))
if __name__ == "__main__": main()
