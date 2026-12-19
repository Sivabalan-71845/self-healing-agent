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
| INC-1001 | gemini-3.5-flash-lite, gemini-3.6-flash | 4 | 35,706 | 3,985 | 8,438 | 48,129 | 19 | 2 | 1 | 327.0 |
| INC-1002 | gemini-3.5-flash-lite, gemini-3.6-flash | 4 | 26,076 | 4,227 | 3,924 | 34,227 | 22 | 2 | 1 | 204.0 |
| INC-1003 | gemini-3.5-flash-lite | 3 | 19,153 | 3,648 | 0 | 22,801 | 18 | 1 | 0 | 13.4 |
| INC-1004 | gemini-3.5-flash-lite, gemini-3.6-flash | 4 | 17,836 | 3,712 | 3,924 | 25,472 | 16 | 2 | 1 | 216.5 |
| INC-1005 | gemini-3.5-flash-lite, gemini-3.6-flash | 4 | 14,540 | 3,218 | 2,643 | 20,401 | 18 | 2 | 1 | 218.4 |
| **TOTAL (5)** | | **19** | 113,311 | 18,790 | 18,929 | **151,030** | **93** | | | |

Wall-clock seconds are per incident run; most time is LLM latency (preview model under high demand). A replay cache
(`.llm_cache/`) makes re-runs identical; cached calls are marked `"cached": true` in `usage.json` and still report the
tokens of the original call.

## Prompts, seeds, configuration
* Prompts: `prompts/system.txt`, `detect.txt`, `investigate.txt`, `diagnose.txt`. SHA-256 (first 16 hex): `{"detect.txt": "6aa7c79dcccfd4ea", "diagnose.txt": "0f01d819ae06bc84", "investigate.txt": "af030e599346c75f", "system.txt": "11ba138cf20334ae"}`
* All settings: `config.yaml` (model, temperature, seed, rounds, tool budget, wall-clock limit, confidence thresholds).
* Test data: `scripts/make_test_incidents.py` (deterministic).

## External services
* **Google Gemini API** — LLM inference only. Only masked text is sent (secrets/PII masked before any prompt).
* No other external service, database, telemetry or web access is used by the agent. Tools only read the local incident bundle.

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
