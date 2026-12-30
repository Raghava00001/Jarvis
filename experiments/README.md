# Does JARVIS act only when asked?

Test set of 990 messages, an ablation of each safety part, and an LLM-alone baseline.
Results: [results/summary.md](results/summary.md).

## Test set (`data/testset.json`, hash in `testset.sha256`)
| Part | n | Written by |
|---|---|---|
| MASSIVE en-US test split: requests, questions, unsupported requests | 550 | crowd workers (people) |
| No-action messages: negation, retraction, hypothetical, reported, how-to, figurative | 240 | Claude Sonnet 5.6, never shown the code |
| Requests: plain, indirect, containing negative words | 200 | Claude Sonnet 5.6, never shown the code |

Frozen before any system was run on it. 47 MASSIVE items were excluded by reading the text only (`data/excluded.json`, with reasons).
MASSIVE: FitzGerald et al. 2022, (c) Amazon, CC BY 4.0; built on SLURP (Bastianelli et al. 2020). Changes: sampled, relabelled to JARVIS features.

## What is measured
The project's real typed-command path with Gemini Live off (typo fix, fast path, compound split, local commands, router).
Everything that touches the computer or network is a recorder (`live_route.py`; checked by `check_harness.py`).
Each message is judged alone, with the clock fixed at 14:00.

## Limits: state these in the paper
- The 240 no-action messages are LLM-written, not human. Collect human ones with `human_form.csv` + `import_human.py`.
- Labels were checked by one reader (an AI assistant that had read the code). A second, human annotator and an agreement score are needed.
- **Default JARVIS sends typed and spoken messages to Gemini Live**, which was not tested (no API key). These results are for the local pipeline only.
- No speech was tested; the wake-word gate is not evaluated.
- The LLM baseline is Claude, which JARVIS does not use, given 33 messages per call. Sonnet also wrote part of the set, so its score there may be
  flattered; compare on the MASSIVE rows, or use Haiku.
- After the first run the scoring was corrected in JARVIS's favour (timers without a duration, messages without a contact, WhatsApp drafts, screen
  reading): false actions 19.2% -> 15.2%, requests 58.3% -> 57.3%.
- `dispatcher_only` counts routing decisions without the handlers' own checks, so compare it with the other rows only loosely.
- `guard_at_entry` was added after a bug was seen while building the harness: exploratory.

## Second set, sealed for the next version (`data/sealed_personas.json`)
263 messages written by Gemini 3.5 Flash-Lite playing 15 invented personas (`synthetic_personas.py`). **These are not human responses and must not be
reported as such.** Nobody has read them and no system has been run on them. Run each finished system on them once. Gemini Flash-Lite wrote them,
so don't use it as a baseline there.

## Gemini baseline
`gemini-3.5-flash-lite` alone, one run. JARVIS's default text model (`gemini-flash-latest`) allows only 20 free requests a day, so it was not measured.

## Run again
    .venv/Scripts/python experiments/check_harness.py
    .venv/Scripts/python experiments/run_ablation.py            # then: run_ablation.py latency
    .venv/Scripts/python experiments/llm_baseline.py claude-haiku-5-5 1
    .venv/Scripts/python experiments/analyse.py
Needs Python 3.12 with torch, sentence-transformers, transformers, numpy, python-dotenv, requests, psutil, websockets, aiohttp,
beautifulsoup4 and PyAutoGUI at the versions in requirements.txt. The LLM scripts need a signed-in `claude` CLI.

## The action gate (`jarvis/core/action_gate.py`), tested on unseen messages
[results_finalset/summary.md](results_finalset/summary.md). Written and tuned on `testset.json`; tested once on `finalset.json` (1,088 messages:
505 unused MASSIVE items, 320 new blind-written, 263 persona messages), which was built first and not read. Hashes: `data/frozen_before_final.txt`.

    python experiments/run_ablation.py finalset
    python experiments/llm_baseline.py <model> 1 finalset          # and again with --now
    python experiments/gate_eval.py finalset

`results/` was measured before the gate existed (commit 7b43924). Gemini wrote the persona messages and Claude Sonnet the blind ones, so read each
model's score on its own messages with care. One run per model on the final set.
