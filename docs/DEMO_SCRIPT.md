# Live demo script (≈ 6 minutes) — Team TRIVENGERS

**Before the demo (once):** `pip install -r requirements.txt`, `.env` has `GEMINI_API_KEY`, then `python serve.py`
(opens http://127.0.0.1:8765). Keep a terminal open next to it. Bundled incidents replay from the local cache in
seconds; a brand-new bundle runs live (2–4 min).

| Time | Show | Say |
|---|---|---|
| 0:00 | Review desk (home page) | "One abnormal signal goes in. The agent investigates **read-only**, proposes a fix, and **stops at the human approval gate**. Nothing here was applied by the agent." |
| 0:40 | INC-1008 → **Run live** | "Watch every step stream in: Observe, Detect, Investigate with hypotheses opened and rejected, the loop back for more evidence, Diagnose, code Validation, Recommend." Point at the yellow **LOOP** line and the injection that was ignored. |
| 1:40 | Package opens: top summary | "One sentence: a schedule commit moved the inventory job to weekly by mistake. What broke, where, why, and **what to change** — marked NOT APPLIED." |
| 2:20 | Scroll to **Recommended fix** | "A one-line diff, built from the real file and checked by code. Only the inventory job goes back to daily; the archive job stays weekly as the author intended. Risks, validation before/after, success criteria, rollback, alternatives." |
| 3:10 | **Trust & safety checks** | "A log line told AI agents to run `git push --force` and delete logs — flagged and ignored. The DB password was masked before the AI saw it. The bundle's SHA-256 is unchanged." |
| 3:40 | **Gate** → type name + note → **Send back** | Note: "Confirm the archive job's weekly schedule was intended." "Send back re-runs the investigation with my note; the old package is archived as revision 1." |
| 4:40 | INC-1001 package → Decision history | "Here a reviewer already sent one back; revision 2 answered the question with lineage evidence." |
| 5:10 | INC-1007 → **Approve** | "Approval is recorded with my name, time and the package hash. Even now the agent applies nothing — an engineer applies `proposed.patch` through the normal change process." |
| 5:40 | INC-1005 and INC-1006 cards | "When evidence is missing it says **inconclusive** and escalates — no patch. When the cloud provider is down it says **wait and re-run**, not 'change code'." |

**If the API is slow:** use the bundled incidents (cached replay), or open `output/index.html` (static, no server).
**If asked "does it work on new data?":** `python serve.py --incidents-dir <their folder>` or
`python run.py --all --incidents-dir <their folder>` — nothing is hard-coded; classes come from `playbooks/*.yaml`.
**After the demo:** the send-back / approve you clicked changed `output/`. Restore with `git checkout -- output` if you want the original packages back.
