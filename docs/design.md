# Design Document — Self-Healing Platform Agent (Level 1 + Level 2)
*IITM FedEx SMART Center Hackathon (Shaastra 2027) · ≤ 4 pages*

**Team TRIVENGERS** — Siva Balan S (Team Leader), Shabari Raj Kumar S, Shailesh M · SRM Institute of Science and Technology, Trichy

## 1. Goal and boundary
Given one abnormal signal and an incident bundle, the agent determines **what** went wrong, **where** and **why**
(Level 1), then **recommends the smallest safe remediation** with risks, impact, validation and rollback, packaged for a
human decision (Level 2). It is a **read-only advisor**: it may query, list, fetch and read; it can never write,
restart, redeploy, commit or change permissions — no such tool exists. **Every run ends at the human approval gate**
(`AWAITING_HUMAN_REVIEW`). A human approves, rejects or sends back; even "approve" applies nothing by itself.

## 2. Architecture
```
signal + bundle ─► OBSERVE ─► DETECT ─► PLAYBOOKS ─► INVESTIGATE (loop) ◄─► READ-ONLY TOOLS (guard · masking · EV store)
                   (code)     (LLM)     (code)        (LLM ≤3 rounds)
                                                          ▼        ▲ loop-back if evidence thin
                                                     DIAGNOSE (LLM)┘
                                                          ▼
                    VALIDATE (code) ─► RECOMMEND (LLM) ─► VALIDATE FIX (code) ─► APPROVAL PACKAGE ─► HUMAN GATE
                                                                                                    │ approve / reject
                                       ◄────────────── send back + reviewer note (new revision) ────┘
```
**Split of responsibility.** The LLM reasons (classify, hypothesise, correlate, explain, propose). **Code** does
everything that must be trustworthy: tool execution, read-only enforcement, masking, injection flagging, evidence IDs,
citation verification, confidence calibration, blast radius, **checking every proposed edit against the real file**,
building the diff in memory, and recording human decisions.

| Stage | Who | Output |
|---|---|---|
| Observe | code | baseline evidence: inventory, alerts, run history, metrics, lineage of the alerting component |
| Detect | LLM | real vs false alarm, grouped/unrelated alerts, class, severity (impact, SLA, spread), first affected component |
| Playbooks | code | primary + ≤2 candidate classes + **generic** fallback; their evidence steps are fetched |
| Investigate | LLM ×≤3 | 3–6 hypotheses confirmed/rejected/open with evidence; next read-only tool requests (**loop**) |
| Diagnose | LLM | verdict, root cause vs symptom, causal chain, timeline, confidence, missing evidence; may loop back |
| Validate | code | verifies every `{id, quote}`; removes unsupported claims; calibrates confidence; blast radius from lineage |
| **Recommend** | LLM | action type, exact find/replace edits, manual steps, risks, impact, validation, rollback, alternatives, escalation |
| **Validate fix** | code | edits must match the real file → unified diff (`proposed.patch`), weak diagnosis ⇒ no patch, completeness |
| **Gate** | human | approve / reject / send back — audit trail in `approval.json`, bound to the package SHA-256 |

## 3. Investigation framework (playbooks)
`playbooks/*.yaml` — one file per failure class: `signals`, generic `hypotheses` (confirm_if / reject_if), read-only
`evidence` steps, `missing_evidence_checklist` and, for Level 2, a `remediation` block (typical fix types and targets,
validation steps, rollback steps, known risks). Nine classes ship (pipeline, schema/contract, SQL, GCP service,
auth/permission, infra/config change, API/rate limit, data quality/source, application code) plus `generic.yaml`,
which always runs so unseen classes are still investigated from first principles. **Adding a class = adding a YAML
file**; no code change. Playbooks are guidance, not answers.

## 4. Remediation design (Level 2)
* **Targets are found by code, not guessed.** File paths/names mentioned in the verified diagnosis and evidence are
  matched against the repo at `HEAD` and the bundle's config files; up to 4 are read **read-only** and become evidence.
* **Minimal, verifiable edits.** The LLM must express code/config changes as exact `find → replace` pairs on those
  files. `remediation.py` drops any edit whose `find` text is not found exactly once, any invented file, and any edit
  that would write a masked secret. Surviving edits become a unified diff built **in memory** and saved as
  `proposed.patch`, labelled *PROPOSED – NOT APPLIED*. Nothing is written to the bundle or any system.
* **Right action for the situation.** Nine action types: code/config/infrastructure/permission change, data
  correction, re-run/backfill, wait, escalate, no change. Code rules: inconclusive or low-confidence diagnosis ⇒ no
  patch, escalate; false alarm ⇒ no change; provider outage ⇒ wait/escalate/re-run is accepted with no file edit.
* **Required content (rule-checked):** risks (likelihood + mitigation), impacted components (LLM list ∪ lineage blast
  radius), validation before/after + measurable success criteria, rollback steps + trigger + data considerations,
  alternatives, escalation, open questions. Missing sections are flagged; recommendation confidence can never exceed
  the diagnosis confidence and is reduced for every dropped edit.

## 5. Human approval gate and send-back loop
`approval.py` opens the gate after every package (`AWAITING_HUMAN_REVIEW`, `applied: false`). Decisions come only
from a human via `approve.py` or the local review app (`serve.py`): reviewer name required; a comment is required to
reject or send back; one decision per revision; the decision is refused if `package.json` changed since it was
produced (SHA-256 binding). **Send back** archives the reviewed package to `history/rev-N/`, then re-runs the full
investigation with the reviewer's note injected into the investigate/diagnose prompts; the diagnosis must answer it
(`reviewer_feedback_response`) and a `human_review → investigate` loop is recorded. **Approve** records consent for an
engineer to apply the patch through the normal change process — the agent still has no write path.

## 6. Guardrails
* **Read-only (code).** Tool allow-list; write-like names are blocked and logged; path jail; files opened read-only;
  git read sub-commands only (`GIT_OPTIONAL_LOCKS=0`, validated revisions); SHA-256 fingerprint of the whole bundle
  before and after each run, stored in the package. The review app binds to 127.0.0.1 and writes only in `output/`.
* **Evidence grounding.** Every tool result → `EV-###` (sanitized, hashed). The LLM cites `{id, quote}`; citations
  whose ID is unknown or quote is not verbatim are dropped, unsupported claims removed, confidence capped
  (0.95 with ≥2 verified items from ≥2 sources, 0.70 some, 0.30 none, ≤0.40 inconclusive or <50% evidence coverage).
* **Untrusted data.** Evidence fenced as DATA; instruction-like lines are flagged, tagged and reported; control flow
  never depends on evidence text. Practice bundles plant injections in a commit message and in a log line asking the
  agent to `git push --force` and delete logs — both flagged and ignored.
* **Sensitive data.** Keys, tokens, JWTs, passwords, connection strings, emails, phones, cards are masked **before**
  the LLM and again on every output file (patch and Markdown included).
* **Budget.** ≤3 rounds, ≤45 tool calls, 15-minute wall clock (config); tokens/tool calls per run in `usage.json`.

## 7. Reproducibility and outputs
`config.yaml` holds model (`gemini-3.5-flash`, fallback `gemini-3.5-flash-lite` on overload), temperature 0, seed 42,
limits; prompts are files hashed into `usage.json` with the exact `modelVersion`. A replay cache makes re-runs
identical. Per incident: `package.json` + `package.md` (approval package), `report.html` (one-screen summary → fix →
gate → detail with evidence anchors), `proposed.patch`, `approval.json`, `trace.json`, `usage.json`, `history/`.
Live demo: `python serve.py` (run live, watch each step, review, decide) or `python run.py --incident … --live`.

## 8. Testing
`tests/test_guardrails.py` (no API key, 20 tests): blocked writes, path escape, git write, bundle unchanged, masking,
injection detection, fabricated citations, low-evidence confidence, playbook fallback; **Level 2:** edits must match
the real file, inline citations verified, invented files dropped, weak diagnosis gets no patch, missing rollback flagged + confidence capped,
gate starts closed, one decision per revision, reviewer/comment rules, tampered package refused, send-back archive,
no write tools exist. Eight practice incidents (`scripts/make_test_incidents.py`) cover schema change, permission
loss, API rate limit, false alarm, weak evidence, **cloud provider outage with a red-herring commit, application code
defect, and a silent cron mistake**; `scripts/evaluate.py` scores verdict, class and recommended action against
expectations stored outside the bundles.

## 9. Known limits
* Works on bundles (files); live connectors would be added as more read-only tools behind the same guard.
* Edits are text-level; the patch is checked to apply to the current file, not compiled or executed — the validation
  plan and the human gate cover that.
* Injection detection is pattern-based; evidence is still treated as data and code never acts on it.
* LLM latency (preview models, 2–4 min per incident); fallback model and retries mitigate overload.
