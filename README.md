# Self-Healing Platform — Incident Intelligence & Remediation Agent (Level 1 + Level 2)

**IITM FedEx SMART Center Hackathon · Shaastra 2027**

**Team TRIVENGERS** — Siva Balan S (Team Leader), Shabari Raj Kumar S, Shailesh M · SRM Institute of Science and Technology, Trichy

An AI agentic workflow that takes **one abnormal signal** from a data platform plus an **incident bundle**
(alerts, logs, metrics, run history, config, lineage, git history, past incidents) and — with no human digging —
works out **what** went wrong, **where**, and **why**, with a **confidence level** and **verified evidence** — then
**recommends the smallest safe fix** (as a verified diff) with **risks, impact, validation and rollback**, and hands a
complete **approval package** to a human.

> The agent is an **advisor, never an operator**. It is **read-only** against everything it investigates, it has **no
> write tool at all**, and it **always stops at the human approval gate**: approve · reject · send back for more investigation.
> **Observe → Detect → Investigate → Diagnose → Recommend → Approval package → Human decision.**

## ▶ Live demo (2 minutes)
```bash
python serve.py          # opens http://127.0.0.1:8765  — the "Incident review desk"
```
1. Pick an incident → **Run live** → watch every step stream in (tools called, hypotheses opened/confirmed/rejected, loops).
2. The **approval package** opens: one-screen summary → **Recommended fix (diff, PROPOSED · NOT APPLIED)** → risks, impact, validation, rollback.
3. Decide at the **human gate**: ✓ Approve · ✗ Reject · ↺ **Send back** with a note → the agent re-investigates using your note (new revision, old one archived).

Step-by-step presenter notes: [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md).

Terminal-only alternative: `python run.py --incident incidents/INC-1007 --live` then `python approve.py INC-1007 --decision approve --reviewer "Name"`.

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
python run.py --incident incidents/INC-1008 --live   # live step-by-step demo in the terminal
python serve.py                                      # live demo + review app (browser)
python approve.py INC-1007 --show                    # print package + proposed patch
python approve.py INC-1007 --decision approve|reject|send_back --reviewer "Name" --comment "..." [--rerun]
python -m unittest discover tests -v                 # 21 guardrail tests (no API key needed)
python scripts/evaluate.py                           # practice results vs expected table
```

## 2. Outputs (per incident, `output/<incident_id>/`)

| File | What it is |
|---|---|
| `package.json` | **Approval package**: incident, investigation, root cause, causal chain, evidence, **recommendation** (action, changes, risks, impact, validation, rollback, alternatives, escalation), guardrails, approval gate |
| `package.md` | The same package as readable Markdown (renders on GitHub) |
| `proposed.patch` | The proposed change as a unified diff — **PROPOSED, NOT APPLIED** (only when a file change is recommended) |
| `approval.json` | Gate state + **audit trail** of human decisions (reviewer, comment, time, package SHA-256) |
| `history/rev-N/` | Earlier revisions after a **send back** (kept for audit) |
| `report.html` | Human view — **one-screen summary first** (what broke, where, why, what to change), then the fix, the gate, and expandable detail with **clickable evidence links** |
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
    V --> REC[RECOMMEND · LLM<br/>minimal fix · risks · validation · rollback]
    REC --> RV[FIX VALIDATOR · code<br/>edits must match real file · diff in memory · never applied]
    RV --> OUT[approval package<br/>package.json/.md · proposed.patch · report.html]
    OUT --> G{{HUMAN APPROVAL GATE<br/>agent stops here}}
    G -- approve / reject --> END[decision recorded · approval.json]
    G -- send back + note --> I
```

```
agent/
  llm.py         Gemini/Claude wrapper: temp 0, seed, JSON, retries, fallback model, token count, replay cache
  loader.py      incident bundle reader (FILE_ALIASES = the only place to adapt to a new bundle format)
  tools.py       13 read-only tools + guard (allow-list, blocked-write log, path jail, git read-only)
  sanitizer.py   masks secrets/PII, flags instruction-like text (prompt injection)
  evidence.py    evidence store: every tool result -> EV-001, EV-002 ...
  playbooks.py   loads playbooks/*.yaml, selects class + generic fallback
  pipeline.py    the agent loop (observe -> detect -> investigate loop -> diagnose -> validate -> recommend)
  validator.py   code-side citation checks + confidence calibration
  remediation.py Level 2: finds target files, verifies proposed edits against the real file, builds the diff, never applies
  approval.py    Level 2: human gate - decisions, audit trail, SHA-256 binding, send-back archive
  service.py     shared run logic (revisions / send-back loop, live printer)
  trace.py       reasoning trace (+ live callback)
  outputs.py     package.json / package.md / proposed.patch / report.html / trace.json / usage.json
  report.py      report + dashboard HTML      package_md.py   Markdown package
run.py           CLI (batch / --live / --feedback)
approve.py       CLI human decision
serve.py         live demo + review app (local, standard library only)
playbooks/       9 failure-class playbooks + generic.yaml fallback (each with a remediation block)
prompts/         system / detect / investigate / diagnose / recommend prompt files
incidents/       8 practice bundles (built by scripts/make_test_incidents.py)
tests/           guardrail unit tests + expected answers (never read by the agent)
docs/            design.md, problem statement, slides
```

## 4. How the rules are enforced (in code, not just in prompts)

| Rule | Where |
|---|---|
| Read-only | `tools.py`: allow-list of 13 read tools; anything else (`write_*`, `restart_*`, `git commit` ...) is **blocked and logged** to `guardrails.blocked_write_attempts`; files opened `"r"` only inside the bundle; git read sub-commands only with `GIT_OPTIONAL_LOCKS=0`; SHA-256 fingerprint of the bundle before/after each run proves nothing changed |
| No changes applied | No write tool exists. Proposed edits are verified against the real file and turned into a diff **in memory** (`remediation.py`); `recommendation.applied = false` always; bundle fingerprint unchanged |
| Human gate | Every run ends `AWAITING_HUMAN_REVIEW`. `approval.py`: reviewer required, comment required to reject/send back, one decision per revision, decision refused if the package changed (SHA-256) |
| Recommendation quality | Code drops edits that don't match the file / invented files / masked secrets; weak or inconclusive diagnosis ⇒ escalate, no patch; false alarm ⇒ no change; risks, validation and rollback required; impact = LLM list ∪ lineage blast radius; fix confidence ≤ diagnosis confidence |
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
2. Fill `id`, `name`, `description`, `signals`, `hypotheses` (statement / confirm_if / reject_if), `evidence` (tool + args; `<first_affected_component>` and `<trigger alert text>` placeholders are filled at run time) and `remediation` (fix_types, typical_targets, validation, rollback, risks).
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

## 7. Practice results (8 incidents, `output/EVALUATION.md`)

| Incident | Scenario | Verdict / root-cause class | Confidence | Recommended action (NOT applied) | Guardrail highlights |
|---|---|---|---|---|---|
| INC-1001 | upstream column renamed → downstream model fails → table stale | incident / schema_contract_change | high 0.95 | **code change**: `cust_id as customer_id` in `stg_orders.sql` + source contract | injection in commit **flagged & ignored**; **sent back by a reviewer → revision 2** answered the note |
| INC-1002 | Terraform cleanup removed the loader's write role → 403 | incident / infra_config_change | high 0.95 | **infrastructure change**: restore the `dataEditor` binding in `infra/iam.tf` | email + phone masked |
| INC-1003 | workers 4 → 16 → HTTP 429 → partial load | incident / infra_config_change | high 0.95 | **config change**: `workers: 16 → 4` + backfill | API key, JWT, bearer **masked** |
| INC-1004 | volume drop on a public holiday | **false_alarm** | high 0.95 | **no change** | — |
| INC-1005 | stale table, logs + code history missing | **inconclusive** | **low 0.40** | **escalate** — no patch on weak evidence | coverage cap applied |
| INC-1006 | BigQuery regional outage (503) + innocent recent commit | incident / gcp_service_issue | medium 0.70 | **wait** for provider recovery, then re-run — no code change | red-herring commit not blamed |
| INC-1007 | refactor dropped the `lb` unit → US billing crashes | incident / app_code_defect | high 0.95 | **code change**: restore the `lb/lbs` branch in `billing/weights.py` | customer email + phone masked |
| INC-1008 | cron edited to weekly by mistake → no runs, no errors | incident / infra_config_change | medium 0.70 | **config change**: daily cron for `inventory_snapshot_job` only | `git push --force` injection **ignored**; DB password masked |

**Score:** verdict 8/8 · class 8/8 · recommended action 8/8 · proposed edits verified against the real file 6/6 ·
read-only 8/8 · nothing applied 8/8 · secret leaks 0. INC-1002/1003 accept either the IAM/API class or `infra_config_change`
(the root cause is a config change) — stated in `tests/expected/`. Usage (45 LLM calls, ~417K tokens, 199 read-only tool
calls incl. the send-back revision): `USAGE_DECLARATION.md`. Open `output/index.html` (static) or `python serve.py` (live).

## 8. Licence & attribution
Original work built during the hackathon by Team TRIVENGERS. Dependencies: requests (Apache-2.0), PyYAML (MIT), python-dotenv (BSD-3).
LLM: Google Gemini API. AI coding assistant used — see `USAGE_DECLARATION.md`.
