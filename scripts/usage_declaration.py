"""usage_declaration.py - writes USAGE_DECLARATION.md from output/*/usage.json (real numbers)."""
import json
import os

import yaml

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
cfg = yaml.safe_load(open(os.path.join(ROOT, "config.yaml"), encoding="utf-8"))
out_dir = os.path.join(ROOT, "output")
U = []
for d in sorted(os.listdir(out_dir)):
    hist = os.path.join(out_dir, d, "history")
    for rev in sorted(os.listdir(hist)) if os.path.isdir(hist) else []:      # earlier revisions (send-back loop)
        f = os.path.join(hist, rev, "usage.json")
        if os.path.exists(f):
            u = json.load(open(f, encoding="utf-8"))
            u["incident_id"] += f" ({rev}, sent back)"
            U.append(u)
    if os.path.exists(os.path.join(out_dir, d, "usage.json")):
        u = json.load(open(os.path.join(out_dir, d, "usage.json"), encoding="utf-8"))
        rv = json.load(open(os.path.join(out_dir, d, "package.json"), encoding="utf-8")).get("revision", 1)
        if rv > 1:
            u["incident_id"] += f" (rev-{rv})"
        U.append(u)

rows = ["| Incident | Model version(s) | LLM calls | Input tok | Output tok | Thinking tok | Total tok | Tool calls | Rounds | Loops | LLM seconds (live) |",
        "|---|---|---|---|---|---|---|---|---|---|---|"]
for u in U:
    rows.append(f"| {u['incident_id']} | {', '.join(u['model_versions_used'])} | {u['llm_calls']} | {u['input_tokens']:,} | {u['output_tokens']:,} | "
                f"{u['thinking_tokens']:,} | {u['total_tokens']:,} | {u['tool_calls']} | {u['investigation_rounds']} | {u['loops']} | {u['llm_seconds_original']} |")
S = lambda k: sum(u[k] for u in U)
rows.append(f"| **TOTAL ({len(U)} runs)** | | **{S('llm_calls')}** | {S('input_tokens'):,} | {S('output_tokens'):,} | {S('thinking_tokens'):,} | **{S('total_tokens'):,}** | **{S('tool_calls')}** | | | |")
# seconds shown are from the original (non-cached) runs where available
prompts = U[0]["prompt_file_sha256"] if U else {}

md = f"""# Usage Declaration

**Team TRIVENGERS** — Siva Balan S (Team Leader), Shabari Raj Kumar S, Shailesh M · SRM Institute of Science and Technology, Trichy

## Models
| Item | Value |
|---|---|
| Provider | Google Gemini API (`generativelanguage.googleapis.com`, v1beta `generateContent`) |
| Primary model | `{cfg['llm']['gemini']['model']}` |
| Fallback model (only on HTTP 429/5xx overload) | `{', '.join(cfg['llm']['gemini']['fallback_models'])}` |
| Alternative provider supported (not used in these runs) | Anthropic Claude `{cfg['llm']['claude']['model']}` |
| Temperature / seed | {cfg['llm']['temperature']} / {cfg['llm']['seed']} |
| Max output tokens | {cfg['llm']['max_output_tokens']} |
| Exact `modelVersion` returned per call | recorded in each `output/<id>/usage.json` → `per_call` |

## Token and tool-call totals (practice incidents)
{chr(10).join(rows)}

Wall-clock seconds are per incident run; most time is LLM latency (preview model under high demand). A replay cache
(`.llm_cache/`) makes re-runs identical; cached calls are marked `"cached": true` in `usage.json` and still report the
tokens of the original call.

## Prompts, seeds, configuration
* Prompts: `prompts/system.txt`, `detect.txt`, `investigate.txt`, `diagnose.txt`, `recommend.txt` (Level 2). SHA-256 (first 16 hex): `{json.dumps(prompts)}`
* All settings: `config.yaml` (model, temperature, seed, rounds, tool budget, wall-clock limit, confidence thresholds,
  remediation limits). One LLM call per run is the Level 2 `recommend` step (`per_call[].step` in `usage.json`).
* Test data: `scripts/make_test_incidents.py` (deterministic).

## External services
* **Google Gemini API** — LLM inference only. Only masked text is sent (secrets/PII masked before any prompt).
* No other external service, database, telemetry or web access is used by the agent. Tools only read the local incident bundle.
* The review app (`serve.py`) is a local Python standard-library web server bound to 127.0.0.1; it calls no external service.

## Open-source libraries
| Library | Licence | Use |
|---|---|---|
| requests | Apache-2.0 | HTTP calls to the LLM API |
| PyYAML | MIT | config + playbooks |
| python-dotenv | BSD-3-Clause | load API key from `.env` |
| python-pptx (slides script only) | MIT | build `docs/TRIVENGERS_Self_Healing_Platform.pptx` |
| git (CLI) | GPL-2.0 (invoked as an external read-only tool, not linked) | read commit history in bundles |

## AI assistance declaration
An AI coding assistant (**Anthropic Claude Code, model Claude Opus 5.5**) was used during the hackathon to help write
code, playbooks, test incidents and documentation, under Team TRIVENGERS' direction and review. The runtime agent itself uses
only the Gemini model declared above.
"""
open(os.path.join(ROOT, "USAGE_DECLARATION.md"), "w", encoding="utf-8", newline="\n").write(md)
print("wrote USAGE_DECLARATION.md")
