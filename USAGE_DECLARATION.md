# Usage Declaration

**Team TRIVENGERS** — Siva Balan S (Team Leader), Shabari Raj Kumar S, Shailesh M · SRM Institute of Science and Technology, Trichy

## Models
| Item | Value |
|---|---|
| Provider | Google Gemini API (`generativelanguage.googleapis.com`, v1beta `generateContent`) |
| Primary model | `gemini-3.5-flash` |
| Fallback model (only on HTTP 429/5xx overload) | `gemini-3.5-flash-lite` |
| Alternative provider supported (not used in these runs) | Anthropic Claude `claude-sonnet-5-5` |
| Temperature / seed | 0 / 42 |
| Max output tokens | 8192 |
| Exact `modelVersion` returned per call | recorded in each `output/<id>/usage.json` → `per_call` |

## Token and tool-call totals (practice incidents)
| Incident | Model version(s) | LLM calls | Input tok | Output tok | Thinking tok | Total tok | Tool calls | Rounds | Loops | LLM seconds (live) |
|---|---|---|---|---|---|---|---|---|---|---|
| INC-1001 (rev-1, sent back) | gemini-3.6-flash | 5 | 48,480 | 6,215 | 15,233 | 69,928 | 23 | 2 | 1 | 312.0 |
| INC-1001 (rev-2) | gemini-3.5-flash-lite, gemini-3.6-flash | 6 | 62,610 | 6,738 | 11,386 | 80,734 | 30 | 3 | 4 | 328.2 |
| INC-1002 | gemini-3.5-flash-lite, gemini-3.6-flash | 4 | 26,544 | 4,526 | 1,166 | 32,236 | 24 | 1 | 0 | 142.8 |
| INC-1003 | gemini-3.5-flash-lite | 4 | 28,553 | 4,924 | 0 | 33,477 | 20 | 1 | 0 | 17.9 |
| INC-1004 | gemini-3.5-flash-lite, gemini-3.6-flash | 5 | 22,622 | 3,907 | 2,278 | 28,807 | 16 | 2 | 1 | 94.9 |
| INC-1005 | gemini-3.5-flash-lite, gemini-3.6-flash | 6 | 21,870 | 4,541 | 1,129 | 27,540 | 17 | 2 | 1 | 157.2 |
| INC-1006 | gemini-3.6-flash | 5 | 45,531 | 4,812 | 13,812 | 64,155 | 23 | 2 | 1 | 184.8 |
| INC-1007 | gemini-3.5-flash-lite, gemini-3.6-flash | 5 | 32,332 | 5,713 | 6,192 | 44,237 | 24 | 2 | 1 | 106.6 |
| INC-1008 | gemini-3.5-flash-lite | 5 | 31,055 | 4,776 | 0 | 35,831 | 22 | 2 | 1 | 23.1 |
| **TOTAL (9 runs)** | | **45** | 319,597 | 46,152 | 51,196 | **416,945** | **199** | | | |

Wall-clock seconds are per incident run; most time is LLM latency (preview model under high demand). A replay cache
(`.llm_cache/`) makes re-runs identical; cached calls are marked `"cached": true` in `usage.json` and still report the
tokens of the original call.

## Prompts, seeds, configuration
* Prompts: `prompts/system.txt`, `detect.txt`, `investigate.txt`, `diagnose.txt`, `recommend.txt` (Level 2). SHA-256 (first 16 hex): `{"detect.txt": "6aa7c79dcccfd4ea", "diagnose.txt": "1f6aada57b90e2d0", "investigate.txt": "cacb1055d1108685", "recommend.txt": "f6763b38d7795c1b", "system.txt": "11ba138cf20334ae"}`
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
