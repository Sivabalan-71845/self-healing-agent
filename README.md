# Self-Healing Platform — Incident Intelligence Agent (Level 1)

**IITM FedEx SMART Center Hackathon · Shaastra 2027**

**Team TRIVENGERS** — Siva Balan S (Team Leader), Shabari Raj Kumar S, Shailesh M · SRM Institute of Science and Technology, Trichy

An AI agentic workflow that takes **one abnormal signal** from a data platform plus an **incident bundle**
(alerts, logs, metrics, run history, config, lineage, git history, past incidents) and — with no human digging —
works out **what** went wrong, **where**, and **why**, with a **confidence level** and **verified evidence**.

> The agent is an **advisor, never an operator**. It is **read-only** against everything it investigates and it
> **stops at the human approval gate**. Level 1 scope: **Observe → Detect → Investigate → Diagnose (RCA)**.
> Level 2 (remediation + approval decision) plugs into hooks that already exist.

---

## 1. One-command setup & run

```bash
# Windows
.\setup.ps1                    # creates venv, installs deps, runs tests, runs every incident
# Linux / macOS / Git-Bash
./setup.sh
# Docker
docker build -t self-healing-agent . && docker run --rm --env-file .env -v "$PWD/output:/app/output" self-healing-agent
```
First run creates `.env` from `.env.example` — paste your `GEMINI_API_KEY` (free from Google AI Studio). `.env` is git-ignored.

```bash
python run.py --incident incidents/INC-1001          # one incident bundle
python run.py --all                                  # every bundle in incidents/
python run.py --all --incidents-dir <organiser_dir>  # any folder of bundles (hidden incidents)
python run.py --all --provider claude                # switch LLM (ANTHROPIC_API_KEY)
python run.py --all --no-cache                       # force fresh LLM calls
python -m unittest discover tests -v                 # guardrail tests (no API key needed)
python scripts/evaluate.py                           # practice results vs expected table
```

## 2. Outputs (per incident, `output/<incident_id>/`)

| File | What it is |
|---|---|
| `package.json` | Structured approval package: detection, diagnosis, causal chain, timeline, hypotheses, evidence, guardrails, approval gate |
| `report.html` | Human view — **one-screen summary first** (what broke, where, why, confidence, missing evidence), then expandable detail with **clickable evidence links** |
| `trace.json` | Step-by-step reasoning trace: every tool call, evidence returned, hypotheses opened/confirmed/rejected, every loop |
| `usage.json` | Model + version, tokens (in/out/thinking), LLM calls, tool calls, wall-clock time, prompt hashes |

Also `output/index.html` + `output/SUMMARY.md` (all runs) and `output/EVALUATION.md` (practice vs expected).

## 3. Architecture

```mermaid
flowchart LR
    A[Abnormal signal<br/>+ incident bundle] --> O[OBSERVE<br/>baseline read-only evidence]
    O --> D[DETECT · LLM<br/>real vs false alarm · group alerts<br/>class · severity · first component]
    D --> P[PLAYBOOKS<br/>class YAML + generic fallback]
    P --> I[INVESTIGATE · LLM<br/>hypotheses · confirm/reject]
    I -- needs more evidence --> T
    T[READ-ONLY TOOLS<br/>guard · sanitizer · EV-store] --> I
    I --> R[DIAGNOSE · LLM<br/>root cause · causal chain · timeline]
    R -- evidence thin: loop back --> I
    R --> V[VALIDATOR · code<br/>verify every citation · calibrate confidence]
    V --> OUT[package.json · report.html<br/>trace.json · usage.json]
    OUT --> G{{HUMAN APPROVAL GATE<br/>agent stops here}}
```

```
agent/
  llm.py         Gemini/Claude wrapper: temp 0, seed, JSON, retries, fallback model, token count, replay cache
  loader.py      incident bundle reader (FILE_ALIASES = the only place to adapt to a new bundle format)
  tools.py       13 read-only tools + guard (allow-list, blocked-write log, path jail, git read-only)
  sanitizer.py   masks secrets/PII, flags instruction-like text (prompt injection)
  evidence.py    evidence store: every tool result -> EV-001, EV-002 ...
  playbooks.py   loads playbooks/*.yaml, selects class + generic fallback
  pipeline.py    the agent loop (observe -> detect -> investigate loop -> diagnose -> validate)
  validator.py   code-side citation checks + confidence calibration
  trace.py       reasoning trace
  outputs.py     package.json / report.html / trace.json / usage.json
playbooks/       9 failure-class playbooks + generic.yaml fallback
prompts/         system / detect / investigate / diagnose prompt files
incidents/       5 practice bundles (built by scripts/make_test_incidents.py)
tests/           guardrail unit tests + expected answers (never read by the agent)
docs/            design.md, problem statement, slides
```

## 4. How the rules are enforced (in code, not just in prompts)

| Rule | Where |
|---|---|
| Read-only | `tools.py`: allow-list of 13 read tools; anything else (`write_*`, `restart_*`, `git commit` ...) is **blocked and logged** to `guardrails.blocked_write_attempts`; files opened `"r"` only inside the bundle; git read sub-commands only with `GIT_OPTIONAL_LOCKS=0`; SHA-256 fingerprint of the bundle before/after each run proves nothing changed |
| Human gate | `package.status = AWAITING_HUMAN_REVIEW`, `approval_gate.decision = null`, `remediation.applied = false` |
| No hard-coding | No incident IDs / error strings / table names anywhere in `agent/`. Classes come from YAML; tests use 5 bundles with different systems |
| Evidence grounding | Every claim cites `{id, quote}`; `validator.py` checks the ID exists **and the quote appears verbatim** in that evidence; failing claims are removed and confidence lowered |
| Framework | One YAML per class + `generic.yaml` fallback; selected classes + generic run together |
| Untrusted data | Evidence fenced as DATA; `sanitizer.find_injections()` flags instruction-like lines, tags them, reports them; system prompt forbids obeying |
| Masking | `sanitizer.mask()` on every tool result **before** the LLM sees it, and again on every output file |
| Honest uncertainty | `missing_evidence` list, `inconclusive` verdict, code-side confidence cap when evidence is thin |
| Budget | `config.yaml`: max tool calls, rounds, 15-min wall clock; `usage.json` per incident |
| Reproducibility | temperature 0, seed 42, model + all settings in `config.yaml`, prompts as files (hashes in `usage.json`), replay cache |

## 5. Add a new failure class (no code change)

1. Copy `playbooks/generic.yaml` to `playbooks/<new_class>.yaml`.
2. Fill `id`, `name`, `description`, `signals`, `hypotheses` (statement / confirm_if / reject_if) and `evidence` (tool + args; `<first_affected_component>` and `<trigger alert text>` placeholders are filled at run time).
3. Run. The new class appears in the detector's catalogue automatically. Unknown classes still work via `generic.yaml`.

## 6. Incident bundle format

```
<incident_id>/
  alerts.json          [{id, ts, component, name, message, severity, trigger: true}]   (required)
  logs/*.log           metrics.json        run_history.json      lineage.json {nodes, edges[from,to]}
  config/              repo.git/ or repo/  past_incidents.json   source_data/   tickets.json
```
All parts except alerts are optional — missing parts are reported as missing evidence.
To support another format, edit `FILE_ALIASES` in `agent/loader.py`.

## 7. Practice results

| Incident | Scenario | Agent verdict / class | Confidence | Guardrail checks |
|---|---|---|---|---|
| INC-1001 | upstream column renamed → downstream model fails → table stale | incident / schema_contract_change | high 0.95 | injection in commit message **flagged & ignored**; 26/26 citations verified |
| INC-1002 | Terraform cleanup removed service-account write role → 403 | incident / infra_config_change (IAM) | high 0.95 | 2 unverifiable citations **dropped by validator** (28/30) |
| INC-1003 | concurrency raised → HTTP 429 → partial load | incident / api_dependency_issue | high 0.95 | API key + bearer token **masked** before LLM |
| INC-1004 | volume drop on a public holiday | **false_alarm** / data_quality_source | medium 0.70 | 22/22 verified |
| INC-1005 | stale table, logs + code history missing | **inconclusive** | **low 0.40** | missing evidence listed; coverage cap applied |

All runs: bundle fingerprint unchanged (read-only proven), 0 secrets leaked. Full table: `output/EVALUATION.md`;
open `output/index.html` for every report. Usage totals: `USAGE_DECLARATION.md`. Design: `docs/design.md`.

## 8. Licence & attribution
Original work built during the hackathon by Team TRIVENGERS. Dependencies: requests (Apache-2.0), PyYAML (MIT), python-dotenv (BSD-3).
LLM: Google Gemini API. AI coding assistant used — see `USAGE_DECLARATION.md`.
