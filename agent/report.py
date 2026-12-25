"""
report.py - human-friendly HTML views.

  build_report(package, usage, trace)  -> one incident's report (plain English first, tech terms as small labels)
  build_dashboard([(package, usage, report_html), ...]) -> one self-contained page for all incidents;
      clicking an incident opens its full report inside the same page (works offline / in any viewer).
"""
import html
import re
import json

VERDICT = {"incident": ("Real incident", "red"), "false_alarm": ("False alarm", "green"),
           "inconclusive": ("Not enough evidence", "amber")}
SEVERITY = {"SEV1": "Critical", "SEV2": "High", "SEV3": "Medium", "SEV4": "Low"}
STATUS = {"confirmed": ("Confirmed", "red"), "rejected": ("Ruled out", "grey"), "open": ("Still open", "amber")}

CSS = """
:root{--bg:#f4f6f9;--card:#fff;--ink:#111827;--mut:#6b7280;--line:#e5e7eb;--acc:#2563eb;--soft:#eef2ff;
--red:#b91c1c;--redbg:#fef2f2;--green:#15803d;--greenbg:#f0fdf4;--amber:#b45309;--amberbg:#fffbeb;--grey:#4b5563;--greybg:#f3f4f6}
@media (prefers-color-scheme:dark){:root{--bg:#0b0f14;--card:#151a21;--ink:#e5e7eb;--mut:#9ca3af;--line:#262d36;--acc:#60a5fa;--soft:#1e293b;
--red:#f87171;--redbg:#2a1215;--green:#4ade80;--greenbg:#0f2417;--amber:#fbbf24;--amberbg:#2a2110;--grey:#9ca3af;--greybg:#1f2630}}
*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 "Segoe UI",system-ui,-apple-system,Roboto,sans-serif}
.wrap{max-width:1040px;margin:0 auto;padding:24px 16px 48px}
h1{font-size:24px;line-height:1.3;margin:6px 0 4px}h2{font-size:17px;margin:0 0 12px}h3{font-size:14px;margin:0 0 4px}
.eyebrow{color:var(--mut);font-size:12px;letter-spacing:.06em;text-transform:uppercase}
.muted{color:var(--mut)}.small{font-size:13px}.tech{font-family:Consolas,ui-monospace,monospace;font-size:12px;color:var(--mut)}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;margin:14px 0}
.badges{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.badge{display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:999px;font-size:13px;font-weight:600}
.red{color:var(--red);background:var(--redbg)}.green{color:var(--green);background:var(--greenbg)}
.amber{color:var(--amber);background:var(--amberbg)}.grey{color:var(--grey);background:var(--greybg)}.blue{color:var(--acc);background:var(--soft)}
.lead{font-size:18px;line-height:1.5;margin:4px 0 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}
.tile{border:1px solid var(--line);border-radius:12px;padding:14px}
.tile .label{font-size:12px;color:var(--mut);text-transform:uppercase;letter-spacing:.05em;margin-bottom:4px}
.meter{height:8px;border-radius:9px;background:var(--line);overflow:hidden;margin:6px 0}.meter i{display:block;height:100%}
.checks{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}
.check{display:flex;gap:10px;align-items:flex-start;padding:10px 12px;border-radius:10px;background:var(--bg)}
.check b{display:block}.ico{font-weight:700;width:20px;text-align:center}
.gate{border:2px dashed var(--amber)}
details{border-top:1px solid var(--line)}details:first-of-type{border-top:0}
summary{cursor:pointer;list-style:none;padding:12px 0;font-weight:600;display:flex;justify-content:space-between;gap:10px}
summary::-webkit-details-marker{display:none}summary:after{content:"+";color:var(--mut);font-weight:400}details[open]>summary:after{content:"–"}
.body{padding:0 0 14px}
ol.chain{margin:0;padding:0;list-style:none;counter-reset:c}
ol.chain li{position:relative;padding:0 0 14px 38px;counter-increment:c}
ol.chain li:before{content:counter(c);position:absolute;left:0;top:0;width:26px;height:26px;border-radius:50%;background:var(--soft);color:var(--acc);
font-weight:700;font-size:13px;display:flex;align-items:center;justify-content:center}
ol.chain li:not(:last-child):after{content:"";position:absolute;left:12px;top:28px;bottom:2px;width:2px;background:var(--line)}
.tl{display:grid;grid-template-columns:170px 1fr;gap:4px 14px}.tl .t{color:var(--mut);font-size:13px;font-family:Consolas,monospace}
.hyp{border:1px solid var(--line);border-radius:10px;padding:12px;margin:8px 0}
.ev{border:1px solid var(--line);border-radius:10px;margin:8px 0;padding:0 12px}.ev summary{font-weight:500}
.ev:target{outline:2px solid var(--acc)}
pre{white-space:pre-wrap;word-break:break-word;background:var(--bg);border-radius:8px;padding:12px;font:12.5px/1.5 Consolas,ui-monospace,monospace;max-height:380px;overflow:auto;margin:0 0 12px}
a{color:var(--acc);text-decoration:none}a:hover{text-decoration:underline}
a.ev-link{font:600 12px Consolas,monospace;background:var(--soft);padding:1px 6px;border-radius:6px;margin-right:4px;white-space:nowrap}
ul{margin:4px 0;padding-left:20px}
.steps{list-style:none;padding:0;margin:0}.steps li{padding:6px 0;border-bottom:1px dashed var(--line);font-size:14px}
.steps .k{display:inline-block;min-width:118px;font-size:12px;font-weight:600}
.tile,.card li,.card p{overflow-wrap:anywhere}
.explain{background:var(--soft);border-left:3px solid var(--acc);border-radius:8px;padding:10px 14px;margin:8px 0;font-size:14px;display:grid;gap:6px}.explain ul{margin:4px 0 0 18px;padding:0}.explain q{color:var(--mut);font-style:italic}
details.raw{margin:6px 0}details.raw>summary{font-size:13px;color:var(--acc);cursor:pointer}
.diff{background:var(--bg);border-radius:8px;padding:10px 0;font:12.5px/1.5 Consolas,ui-monospace,monospace;overflow:auto;max-height:420px}
.diff div{padding:0 12px;white-space:pre}.diff .add{background:var(--greenbg);color:var(--green)}.diff .del{background:var(--redbg);color:var(--red)}.diff .hunk{color:var(--acc)}
.notapplied{display:inline-block;border:2px solid var(--red);color:var(--red);font-weight:800;letter-spacing:.06em;font-size:12px;padding:2px 10px;border-radius:6px;transform:rotate(-2deg)}
table.t{width:100%;border-collapse:collapse;font-size:14px}table.t td,table.t th{border-bottom:1px solid var(--line);padding:8px 6px;text-align:left;vertical-align:top}
.fix{border:2px solid var(--acc)}
.form{display:grid;gap:10px;margin-top:12px}.form input,.form textarea{font:inherit;padding:9px 12px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--ink)}
.btns{display:flex;flex-wrap:wrap;gap:10px}.btn{font:600 14px inherit;padding:10px 18px;border-radius:10px;border:0;cursor:pointer}
.btn.ap{background:var(--green);color:#fff}.btn.rj{background:var(--red);color:#fff}.btn.sb{background:var(--amber);color:#fff}.btn:disabled{opacity:.45;cursor:not-allowed}
.hist{font-size:13px}.hist li{margin:4px 0}
@media (max-width:600px){.tl{grid-template-columns:1fr}.lead{font-size:16px}}
"""


def e(x):
    return html.escape("" if x is None else str(x))


def refs(lst):
    return "".join(f'<a class="ev-link" href="#{e(r.get("id"))}" title="{e(r.get("quote"))}">{e(r.get("id"))}</a>'
                   for r in lst or [] if isinstance(r, dict))


def friendly_tool(tool, a):
    a = a or {}
    m = {
        "list_bundle": "Listed every evidence file available",
        "read_file": f"Read file {a.get('path', '')}",
        "search_logs": f"Searched the logs for “{a.get('pattern', '')}”",
        "search_all": f"Searched all files for “{a.get('pattern', '')}”",
        "get_alerts": "Read all alerts",
        "get_metrics": "Read metrics" + (f" about “{a['name_contains']}”" if a.get("name_contains") else ""),
        "get_run_history": "Read job run history" + (f" for {a['job']}" if a.get("job") else ""),
        "get_lineage": f"Traced {a.get('direction', 'both')} dependencies of {a.get('node', '')}",
        "git_log": "Read recent code / config changes" + (f" to {a['path']}" if a.get("path") else ""),
        "git_show": f"Opened change {str(a.get('rev', ''))[:10]}" + (f" (file {a['path']})" if a.get("path") else ""),
        "git_ls_files": "Listed files in the code repository",
        "search_past_incidents": f"Searched past incidents for “{a.get('query', '')}”",
        "query_source_data": f"Sampled source data {a.get('file', '')}",
    }
    return m.get(tool, tool)


PURPOSE = {
    "list_bundle": "An inventory of every evidence file the incident bundle contains, so the agent knows what it can and cannot check.",
    "read_file": "The exact content of a file (configuration, code or data) as it is right now.",
    "search_logs": "Log lines matching a search, used to find errors, warnings and when they started.",
    "search_all": "Every file searched for a phrase, to see where a name or error appears.",
    "get_alerts": "All alerts that fired, so related alerts can be grouped and unrelated noise ignored.",
    "get_metrics": "Measured numbers over time (row counts, error rates, freshness), showing when behaviour changed.",
    "get_run_history": "Past runs of the job: which succeeded, which failed and when the pattern changed.",
    "get_lineage": "The dependency map: what feeds this component and what it feeds, used to trace cause and impact.",
    "git_log": "Recent code / configuration changes with author, time and message: the usual suspects for 'what changed?'.",
    "git_show": "The exact lines a change added or removed (or a file at that version).",
    "git_ls_files": "The list of files in the code repository.",
    "search_past_incidents": "Similar incidents from the past and how they were resolved.",
    "query_source_data": "A sample of the raw source data, to check whether the data itself is wrong.",
}
ERR_RX = re.compile(r"error|exception|fail|denied|forbidden|timeout|\b4\d\d\b|\b5\d\d\b", re.I)


def _cite_map(p):
    """EV id -> list of (where it is used, quote) across the package."""
    out = {}
    def add(refs, where):
        for r in refs or []:
            if isinstance(r, dict) and r.get("id"):
                out.setdefault(r["id"], []).append((where, r.get("quote", "")))
    dg, det, rec = p.get("diagnosis") or {}, p.get("detection") or {}, p.get("recommendation") or {}
    add((dg.get("root_cause") or {}).get("evidence"), "Proves the root cause")
    add((dg.get("symptom") or {}).get("evidence"), "Shows the symptom")
    for c in dg.get("causal_chain") or []:
        add(c.get("evidence"), f"Step {c.get('step')} of the cause → symptom chain ({c.get('component')})")
    for t in dg.get("timeline") or []:
        add(t.get("evidence"), f"Timeline: {t.get('time')}")
    for h in dg.get("rejected_hypotheses") or []:
        add(h.get("evidence"), f"Rules out {h.get('id')}: {str(h.get('statement', ''))[:70]}")
    for h in (p.get("investigation") or {}).get("hypotheses") or []:
        add(h.get("supporting"), f"Supports {h.get('id')}: {str(h.get('statement', ''))[:70]}")
        add(h.get("refuting"), f"Contradicts {h.get('id')}: {str(h.get('statement', ''))[:70]}")
    add(det.get("evidence"), "Decides real incident vs false alarm")
    add(rec.get("evidence"), "Justifies the recommended fix")
    for ch in rec.get("changes") or []:
        if ch.get("evidence_id"):
            out.setdefault(ch["evidence_id"], []).append(("Current content of the file the fix would change", ""))
    return out


def explain_evidence(x, uses):
    """Plain-English explanation of one evidence item - computed by code from the evidence itself (no AI)."""
    c = str(x.get("content") or "")
    lines = [l for l in c.splitlines() if l.strip()]
    t = x.get("tool")
    errs = [l for l in lines if ERR_RX.search(l)]
    if t in ("search_logs", "search_all"):
        found = "No matching lines were found — which is itself useful (it rules something out)." if not lines or "no match" in c.lower() \
            else f"{len(lines)} matching line(s) found; {len(errs)} of them mention an error or failure."
    elif t == "get_run_history":
        fails = sum(1 for l in lines if re.search(r"fail|error", l, re.I))
        found = f"{len(lines)} run record(s); {fails} failed." + (" The failures are what the agent then explains." if fails else " No failures recorded.")
    elif t == "git_log":
        found = f"{sum(1 for l in lines if re.match(r'^[0-9a-f]{7,40}\b|^commit ', l))} change(s) listed; the most recent one is checked against the time the problem started."
    elif t == "get_lineage":
        down = next((l.split(':', 1)[1].strip() for l in lines if l.startswith("DOWNSTREAM")), "")
        found = f"Downstream (affected if this breaks): {down or 'none'}."
    elif t == "get_alerts":
        found = f"{len(lines)} line(s) of alerts; the agent groups the related ones and marks the rest as noise."
    else:
        found = f"{len(lines)} line(s) of content" + (f"; {len(errs)} mention an error or failure." if errs else ".")
    extra = []
    if x.get("masked_items"):
        extra.append("Secrets / personal data in it were hidden before the AI read it (" + ", ".join(m.replace("_", " ").lower() for m in x["masked_items"]) + ").")
    if x.get("injection_flags"):
        extra.append("It contains text that tries to give orders to the AI. That text was flagged and treated only as data — never obeyed.")
    used = "".join(f'<li>{e(w)}{(" — <q>" + e(q[:140]) + "</q>") if q else ""}</li>' for w, q in uses[:6]) or \
        "<li>Background context only — not cited in the final conclusion.</li>"
    return (f'<div class="explain"><div><b>What this is:</b> {e(PURPOSE.get(t, "Evidence read by the agent."))}</div>'
            f'<div><b>What it shows:</b> {e(found)} {e(" ".join(extra))}</div>'
            f'<div><b>How the agent used it:</b><ul>{used}</ul></div></div>')


def label_list(xs):
    xs = [str(x) for x in (xs or []) if x]
    return ", ".join(xs) if xs else "none"


def masked_text(counts):
    if not counts:
        return "No secrets or personal data were found in the evidence read."
    return "Hidden before analysis: " + ", ".join(f"{k.replace('_', ' ').lower()} ×{v}" for k, v in counts.items())


def conf_color(level):
    return {"high": "var(--green)", "medium": "var(--amber)"}.get(level, "var(--red)")


# ---------------------------------------------------------------- report
ACTION = {"code_change": ("Code change", "blue"), "config_change": ("Configuration change", "blue"),
          "infrastructure_change": ("Infrastructure change", "blue"), "permission_change": ("Permission change", "blue"),
          "data_correction": ("Data correction", "amber"), "rerun_or_backfill": ("Re-run / backfill", "amber"),
          "wait": ("Wait for recovery", "amber"), "escalate": ("Escalate to owner", "red"), "no_change": ("No change needed", "green")}
GATE = {"AWAITING_HUMAN_REVIEW": ("Waiting for a human decision", "amber"), "APPROVED": ("Approved by a human", "green"),
        "REJECTED": ("Rejected by a human", "red"), "SENT_BACK": ("Sent back for more investigation", "amber")}


def diff_html(d):
    out = []
    for ln in (d or "").splitlines():
        c = "add" if ln.startswith("+") and not ln.startswith("+++") else "del" if ln.startswith("-") and not ln.startswith("---") else "hunk" if ln.startswith("@@") else ""
        out.append(f'<div class="{c}">{e(ln) or "&nbsp;"}</div>')
    return '<div class="diff">' + "".join(out) + "</div>"


def ul(items, empty="—"):
    items = [i for i in (items or []) if i]
    return "<ul>" + "".join(f"<li>{e(i)}</li>" for i in items) + "</ul>" if items else f'<p class="muted small">{e(empty)}</p>'


def recommendation_html(rec: dict) -> str:
    if not rec:
        return ""
    at, col = ACTION.get(rec.get("action_type"), (str(rec.get("action_type")), "grey"))
    vr = rec.get("validation_report") or {}
    changes = ""
    for ch in rec.get("changes") or []:
        changes += (f'<h3 style="margin-top:14px">{e(ch.get("target_path"))} <span class="tech">({e(ch.get("target_source"))} · current content {refs([{"id": ch.get("evidence_id")}]) if ch.get("evidence_id") else ""})</span></h3>'
                    f'<p class="small">{e(ch.get("description"))}</p>{diff_html(ch.get("diff"))}')
    risks = "".join(f'<tr><td>{e(r.get("risk"))}</td><td><span class="badge {"red" if r.get("likelihood") == "high" else "amber" if r.get("likelihood") == "medium" else "grey"}">{e(r.get("likelihood"))}</span></td><td>{e(r.get("mitigation"))}</td></tr>'
                    for r in rec.get("risks") or [] if isinstance(r, dict))
    alts = "".join(f'<tr><td><b>{e(a.get("option"))}</b></td><td>{e(a.get("pros"))}</td><td>{e(a.get("cons"))}</td></tr>' for a in rec.get("alternatives") or [] if isinstance(a, dict))
    vp, rb, esc = rec.get("validation_plan") or {}, rec.get("rollback_plan") or {}, rec.get("escalation") or {}
    notes = (vr.get("notes") or []) + [f'dropped edit on {d.get("path")}: {d.get("reason")}' for d in vr.get("dropped_edits") or []]
    return f"""<div class="card fix"><div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:center">
<h2 style="margin:0">Recommended fix</h2><span class="notapplied">PROPOSED · NOT APPLIED</span></div>
<div class="badges"><span class="badge {col}">{e(at)}</span><span class="badge grey">confidence {int(float(rec.get('confidence') or 0) * 100)}%</span>
{f'<span class="badge grey">effort: {e(rec.get("estimated_effort"))}</span>' if rec.get('estimated_effort') else ''}</div>
<p class="lead" style="font-size:17px">{e(rec.get('summary'))}</p>
<p>{e(rec.get('rationale'))} {refs(rec.get('evidence'))}</p>
{changes or ('<p class="small muted">No file change is proposed for this action.</p>')}
{('<h3 style="margin-top:14px">Steps for a human after approval</h3>' + ul(rec.get('manual_steps'))) if rec.get('manual_steps') else ''}
<div class="grid" style="margin-top:14px">
 <div class="tile"><div class="label">Validate before the change</div>{ul(vp.get('before_change'))}</div>
 <div class="tile"><div class="label">Validate after the change</div>{ul(vp.get('after_change'))}<div class="label" style="margin-top:8px">Success criteria</div>{ul(vp.get('success_criteria'))}</div>
 <div class="tile"><div class="label">Rollback plan</div>{ul(rb.get('steps'))}<div class="small"><b>Roll back if:</b> {e(rb.get('rollback_if'))}</div><div class="small muted">{e(rb.get('data_considerations'))}</div></div>
 <div class="tile"><div class="label">Impacted components</div>{ul(rec.get('impacted_components'))}</div>
</div>
<details open><summary>Risks ({len(rec.get('risks') or [])})</summary><div class="body"><table class="t"><tr><th>Risk</th><th>Likelihood</th><th>Mitigation</th></tr>{risks}</table></div></details>
<details><summary>Alternatives considered ({len(rec.get('alternatives') or [])})</summary><div class="body"><table class="t"><tr><th>Option</th><th>Pros</th><th>Cons</th></tr>{alts}</table></div></details>
<details><summary>Escalation &amp; questions for the approver</summary><div class="body">
<p><b>Escalation needed:</b> {"yes" if esc.get("needed") else "no"} {("— " + e(esc.get("team")) + ": " + e(esc.get("reason"))) if esc.get("needed") else ""}</p>{ul(rec.get('open_questions'), 'No open questions.')}</div></details>
<details><summary>How the recommendation was checked (code)</summary><div class="body">
<p class="small">{e(vr.get('edits_valid', 0))} of {e(vr.get('edits_checked', 0))} proposed edits matched the real current file exactly · sections complete: {"yes" if vr.get("complete") else "no"} · applied: <b>no</b></p>{ul(notes, 'No problems found.')}</div></details>
</div>"""


def gate_html(p: dict, state: dict | None) -> str:
    state = state or {"status": "AWAITING_HUMAN_REVIEW", "decisions": [], "revision": p.get("revision", 1)}
    title, col = GATE.get(state["status"], (state["status"], "grey"))
    hist = "".join(f'<li><span class="badge {GATE.get(d["status"], ("", "grey"))[1]}">{e(d["status"].replace("_", " ").title())}</span> '
                   f'rev {e(d["revision"])} by <b>{e(d["reviewer"])}</b> · {e(d["time"][:16].replace("T", " "))}<br><span class="muted">{e(d.get("comment"))}</span></li>'
                   for d in state.get("decisions", []))
    inc = e(p["incident_id"])
    open_ = state["status"] == "AWAITING_HUMAN_REVIEW"
    form = f"""<div id="gate-live" style="display:none"><div class="form">
<input id="g-rev" placeholder="Your name (required)" maxlength="80">
<textarea id="g-com" rows="2" placeholder="Comment (required to reject or send back — e.g. what to check next)"></textarea>
<div class="btns"><button class="btn ap" onclick="decide('approve')">✓ Approve</button><button class="btn rj" onclick="decide('reject')">✗ Reject</button>
<button class="btn sb" onclick="decide('send_back')">↺ Send back for more investigation</button></div><div id="g-msg" class="small"></div></div></div>
<div id="gate-cli" class="small muted">Record a decision with the review app (<span class="tech">python serve.py</span>) or:<br>
<span class="tech">python approve.py {inc} --decision approve|reject|send_back --reviewer "Name" --comment "..."</span></div>
<script>
fetch('/api/ping').then(function(r){{if(r.ok){{document.getElementById('gate-live').style.display='block';document.getElementById('gate-cli').style.display='none';}}}}).catch(function(){{}});
function decide(d){{var r=document.getElementById('g-rev').value.trim(),c=document.getElementById('g-com').value.trim(),m=document.getElementById('g-msg');
if(!r){{m.textContent='Please enter your name.';return;}} if(d!=='approve'&&!c){{m.textContent='Please add a comment to reject or send back.';return;}}
m.textContent='Recording…';fetch('/api/decision',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{incident:'{inc}',decision:d,reviewer:r,comment:c}})}})
.then(function(x){{return x.json()}}).then(function(j){{if(j.error){{m.textContent=j.error;return;}} window.top.location.href=j.next||('/report/{inc}');}});}}
</script>""" if open_ else ""
    return f"""<div class="card gate"><h2>Human approval gate · <span class="{col}" style="background:none">{e(title)}</span></h2>
<p style="margin:0">The agent has stopped here and <b>changed nothing</b>{" — approval lets an engineer apply the proposed change through the normal change process; the agent itself never applies it" if state["status"] == "APPROVED" else ""}.
A human can <b>approve</b>, <b>reject</b> or <b>send it back for more investigation</b>.</p>
<div class="tech" style="margin-top:6px">status: {e(state["status"])} · revision {e(state.get("revision"))} · decision bound to package sha256 {e(str(state.get("package_sha256", ""))[:16])}…</div>
{form}{('<h3 style="margin-top:12px">Decision history</h3><ul class="hist">' + hist + '</ul>') if hist else ''}</div>"""


def build_report(p: dict, u: dict, trace: list | None = None, state: dict | None = None) -> str:
    s, det, dg, inv, g = p["summary"], p["detection"], p["diagnosis"], p["investigation"], p["guardrails"]
    conf = s.get("confidence") or {}
    lvl, score = conf.get("level", "low"), float(conf.get("score") or 0)
    vtxt, vcol = VERDICT.get(s.get("verdict"), (str(s.get("verdict")).title(), "grey"))
    sev = s.get("severity") or ""
    rc, where = dg.get("root_cause") or {}, s.get("where") or {}
    alert = det.get("trigger_alert") or {}
    val = g["citation_validation"]
    inj = g["untrusted_instruction_flags"]
    fp_ok = g["bundle_fingerprint"]["unchanged"]

    checks = [
        ("✓" if fp_ok else "✗", "green" if fp_ok else "red", "Read-only confirmed",
         "Every incident file was fingerprinted before and after the run: nothing changed."),
        ("✓", "green", f"{val['valid_refs']} of {val['checked_refs']} citations verified",
         "Checked by code, not by the AI." + (f" {len(val['dropped_refs'])} unverifiable citation{'s were' if len(val['dropped_refs']) > 1 else ' was'} removed." if val["dropped_refs"] else "")),
        ("!" if inj else "✓", "amber" if inj else "green",
         f"{len(inj)} suspicious instruction{'s' if len(inj) > 1 else ''} ignored" if inj else "No manipulation attempts found",
         "Text inside logs/commits that tried to command the AI was flagged and treated as data." if inj else "Logs, commits and tickets were treated as data only."),
        ("✓", "green", "Secrets protected", masked_text(g["secrets_masked"])),
        ("✓" if not g["blocked_write_attempts"] else "!", "green" if not g["blocked_write_attempts"] else "amber",
         (f"{len(g['blocked_write_attempts'])} write attempt{'s' if len(g['blocked_write_attempts']) > 1 else ''} blocked" if g["blocked_write_attempts"] else "No write attempts"), "Only read-only tools can run; anything else is blocked and logged."),
    ]
    checks_html = "".join(f'<div class="check"><span class="ico {c}">{i}</span><div><b>{e(t)}</b><span class="small muted">{e(d)}</span></div></div>'
                          for i, c, t, d in checks)

    chain = "".join(f'<li><b>{e(c.get("component"))}</b><div>{e(c.get("description"))}</div><div>{refs(c.get("evidence"))}</div></li>'
                    for c in dg.get("causal_chain") or [])
    timeline = "".join(f'<div class="t">{e(t.get("time"))}</div><div>{e(t.get("event"))} {refs(t.get("evidence"))}</div>'
                       for t in dg.get("timeline") or [])
    hyps = ""
    for h in inv.get("hypotheses") or []:
        st, col = STATUS.get(h.get("status"), (str(h.get("status")).title(), "grey"))
        hyps += (f'<div class="hyp"><span class="badge {col}">{e(st)}</span> <b>{e(h.get("statement"))}</b>'
                 f'<div class="small muted">{e(h.get("notes"))}</div>'
                 f'<div class="small">{"Supported by " + refs(h.get("supporting")) if h.get("supporting") else ""}'
                 f'{" &nbsp;Contradicted by " + refs(h.get("refuting")) if h.get("refuting") else ""}</div></div>')
    missing = "".join(f"<li>{e(m)}</li>" for m in dg.get("missing_evidence") or []) or "<li>Nothing important missing.</li>"
    injl = "".join(f'<li><span class="tech">{e(i["source"])}</span><br>{e(i["text"])}</li>' for i in inj)
    sj = det.get("severity_justification") or {}
    loop_name = {"investigate": "Investigation → more investigation", "diagnose": "Diagnosis → back to investigation",
                 "human_review": "Human reviewer sent it back → new investigation"}
    loops = "".join(f'<li>{e(loop_name.get(l["from"], l["from"]))}: '
                    f'{e(l.get("reason"))}</li>' for l in inv.get("loops") or []) or "<li>No extra loops were needed.</li>"

    blast = ""
    for k, v in (inv.get("blast_radius") or {}).items():
        down = [ln.split(":", 1)[1].strip() for ln in str(v.get("trace", "")).splitlines() if ln.startswith("DOWNSTREAM")]
        blast += f'<p><b>Downstream of {e(v.get("node"))}:</b> {e(down[0] if down else "not available")} {refs([{"id": v.get("evidence_id")}]) if v.get("evidence_id") else ""}</p>'

    kind = {"stage": ("Stage", "blue"), "tool_call": ("Read evidence", "grey"), "hypothesis_opened": ("New hypothesis", "amber"),
            "hypothesis_confirmed": ("Confirmed", "red"), "hypothesis_rejected": ("Ruled out", "grey"), "LOOP": ("Loop back", "amber"),
            "BLOCKED": ("Blocked", "red"), "validator": ("Validator", "green"), "detect_result": ("Detection", "blue"),
            "playbooks": ("Playbooks", "blue"), "investigate_done": ("Enough evidence", "green"), "note": ("Note", "grey"),
            "targets": ("Fix targets", "blue"), "remediation_validator": ("Fix checked", "green"), "budget": ("Budget", "amber")}
    steps = ""
    for st in trace or []:
        k, col = kind.get(st["kind"], (st["kind"], "grey"))
        msg = friendly_tool(st.get("tool"), st.get("args")) + f' → {st.get("evidence_id")}' if st["kind"] == "tool_call" else st["message"]
        steps += f'<li><span class="k {col} badge">{e(k)}</span> {e(msg)} <span class="tech">{e(st["t_s"])}s</span></li>'

    evs, cmap = "", _cite_map(p)
    for x in p["evidence"]:
        flags = (' <span class="badge amber">suspicious text flagged</span>' if x.get("injection_flags") else "") + \
                (f' <span class="badge green">{e(", ".join(m.replace("_", " ").lower() for m in x["masked_items"]))} hidden</span>' if x.get("masked_items") else "")
        uses = cmap.get(x["id"], [])
        why = ("Used to: " + "; ".join(dict.fromkeys(w.split(" (")[0].split(":")[0] for w, _ in uses))[:160]) if uses else "Background context (not cited in the conclusion)"
        evs += (f'<details class="ev" id="{e(x["id"])}"><summary><span><b>{e(x["id"])}</b> &nbsp;{e(friendly_tool(x["tool"], x["args"]))}{flags}'
                f'<span class="small muted" style="display:block;font-weight:400;margin-top:2px">{e(PURPOSE.get(x["tool"], ""))} <b>{e(why)}</b></span></span></summary>'
                f'{explain_evidence(x, cmap.get(x["id"], []))}<details class="raw"><summary>Show raw evidence</summary><div class="tech">tool: {e(x["tool"])} · source: {e(x["source"])} · sha256: {e(x["sha256"])}</div><pre>{e(x["content"])}</pre></details></details>')

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(p['incident_id'])} report</title><style>{CSS}</style></head><body><div class="wrap">

<div class="eyebrow">Incident report · {e(p['incident_id'])} · generated {e(p['generated_at'][:16].replace('T', ' '))}</div>
<h1>{e(alert.get('name') or 'Abnormal signal')} <span class="muted">on {e(alert.get('component'))}</span></h1>
<div class="badges"><span class="badge {vcol}">{e(vtxt)}</span><span class="badge {'red' if sev in ('SEV1', 'SEV2') else 'amber'}">{e(SEVERITY.get(sev, sev))} severity <span class="tech">&nbsp;{e(sev)}</span></span>
<span class="badge blue">{e(s.get('failure_class_name') or s.get('failure_class'))}</span>
<span class="badge" style="color:{conf_color(lvl)};background:var(--bg)">{e(lvl.title())} confidence · {int(score * 100)}%</span></div>

<div class="card"><div class="eyebrow">In one sentence</div><p class="lead">{e(s.get('one_line'))}</p></div>

<div class="grid">
 <div class="tile"><div class="label">What broke</div>{e(s.get('what_went_wrong'))}</div>
 <div class="tile"><div class="label">Where</div><b>{e(where.get('component'))}</b><div class="small muted">{e(where.get('location'))}</div></div>
 <div class="tile"><div class="label">Why — root cause</div>{e(rc.get('statement'))}<div style="margin-top:6px">{refs(rc.get('evidence'))}</div></div>
 <div class="tile"><div class="label">What was noticed — symptom</div>{e((dg.get('symptom') or {}).get('statement'))}<div style="margin-top:6px">{refs((dg.get('symptom') or {}).get('evidence'))}</div></div>
</div>
<div class="tile" style="margin-top:14px;border-color:var(--acc)"><div class="label">What to change <span class="notapplied" style="font-size:10px;margin-left:6px">NOT APPLIED</span></div>
<span class="badge {ACTION.get(s.get('recommended_action'), ('', 'grey'))[1]}">{e(ACTION.get(s.get('recommended_action'), (s.get('recommended_action'), ''))[0])}</span> {e(s.get('what_to_change'))}
<a href="#fix" class="small">&nbsp;see the proposed change →</a></div>

<div class="card"><h2>How sure is the agent?</h2>
<div class="meter"><i style="width:{int(score * 100)}%;background:{conf_color(lvl)}"></i></div>
<p style="margin:6px 0"><b>{e(lvl.title())} ({int(score * 100)}%).</b> {e(conf.get('llm_rationale'))}</p>
<p class="small muted">Calibrated by code: {e(conf.get('calibration'))}</p>
<h3>Evidence that is missing or would increase confidence</h3><ul>{missing}</ul></div>

<div class="card"><h2>Trust &amp; safety checks</h2><div class="checks">{checks_html}</div>
{f'<h3 style="margin-top:14px">Suspicious text found in the data (ignored)</h3><ul class="small">{injl}</ul>' if inj else ''}</div>

<div id="fix"></div>{recommendation_html(p.get('recommendation') or {})}

{gate_html(p, state)}

<div class="card"><h2>Full investigation</h2>
<details open><summary>How it went wrong — from cause to symptom</summary><div class="body"><ol class="chain">{chain or '<li>No verified chain.</li>'}</ol></div></details>
<details><summary>Timeline</summary><div class="body"><div class="tl">{timeline or '<div>No verified timeline.</div>'}</div></div></details>
<details><summary>Is it real? Severity and impact</summary><div class="body">
<p>{e(det.get('reasoning'))} {refs(det.get('evidence'))}</p>
<div class="grid"><div class="tile"><div class="label">Business impact</div>{e(sj.get('business_impact'))}</div>
<div class="tile"><div class="label">SLA</div>{e(sj.get('sla_breach'))}</div>
<div class="tile"><div class="label">Downstream spread</div>{e(sj.get('downstream_spread'))}</div></div>
<p class="small"><b>First affected component:</b> {e(det.get('first_affected_component'))}<br>
<b>Related alerts grouped together:</b> {e(label_list(det.get('grouped_alert_ids')))} &nbsp;·&nbsp; <b>Unrelated noise:</b> {e(label_list(det.get('unrelated_alert_ids')))}</p></div></details>
<details><summary>What else is affected (blast radius)</summary><div class="body">{blast or '<p>Not available.</p>'}</div></details>
<details><summary>Hypotheses tested ({len(inv.get('hypotheses') or [])})</summary><div class="body">{hyps}
<p class="small muted">Playbooks used: {e(label_list(inv.get('playbooks_used')))} · investigation rounds: {e(inv.get('rounds'))}</p></div></details>
<details><summary>Investigation loops</summary><div class="body"><ul>{loops}</ul></div></details>
<details><summary>Step-by-step reasoning trace ({len(trace or [])} steps)</summary><div class="body"><ul class="steps">{steps}</ul></div></details>
<details><summary>Cost of this investigation</summary><div class="body"><p>{e(u['llm_calls'])} AI calls · {u['total_tokens']:,} tokens · {e(u['tool_calls'])} read-only tool calls ·
{e(u.get('llm_seconds_original', u['wall_clock_seconds']))} s of AI time</p><p class="tech">model: {e(', '.join(u['model_versions_used']))} · temperature {e(u['temperature'])} · seed {e(u['seed'])}</p></div></details>
</div>

<div class="card"><h2>Evidence ({len(p['evidence'])} items)</h2><p class="small muted">Everything the agent read. Secrets are already hidden. Click an item to see the raw data; the EV links above jump here.</p>{evs}</div>
</div></body></html>"""


# ------------------------------------------------------------- dashboard
def build_dashboard(items: list) -> str:
    """items = [(package, usage, report_html)]"""
    n = len(items)
    cnt = lambda v: sum(1 for p, _, _ in items if p["summary"].get("verdict") == v)
    tok = sum(u["total_tokens"] for _, u, _ in items)
    tools = sum(u["tool_calls"] for _, u, _ in items)
    cards, frames = "", ""
    for i, (p, u, rep) in enumerate(items):
        s, g = p["summary"], p["guardrails"]
        conf = s.get("confidence") or {}
        lvl, score = conf.get("level", "low"), float(conf.get("score") or 0)
        vtxt, vcol = VERDICT.get(s.get("verdict"), (str(s.get("verdict")), "grey"))
        sev = s.get("severity") or ""
        a = p["detection"].get("trigger_alert") or {}
        chips = [f'<span class="badge green">Read-only ✓</span>' if g["bundle_fingerprint"]["unchanged"] else '<span class="badge red">Read-only ✗</span>',
                 f'<span class="badge green">{g["citation_validation"]["valid_refs"]}/{g["citation_validation"]["checked_refs"]} citations verified</span>']
        if g["untrusted_instruction_flags"]:
            chips.append(f'<span class="badge amber">{len(g["untrusted_instruction_flags"])} manipulation attempt{"s" if len(g["untrusted_instruction_flags"]) > 1 else ""} ignored</span>')
        if g["secrets_masked"]:
            chips.append(f'<span class="badge green">{sum(g["secrets_masked"].values())} secrets hidden</span>')
        rec = p.get("recommendation") or {}
        at, acol = ACTION.get(rec.get("action_type"), (str(rec.get("action_type")), "grey"))
        gs = (p.get("_gate") or {}).get("status", "AWAITING_HUMAN_REVIEW")
        gtxt, gcol = GATE.get(gs, (gs, "grey"))
        vr = rec.get("validation_report") or {}
        fix = (f'<div class="tile" style="margin:8px 0;border-color:var(--acc)"><div class="label">Recommended fix <span class="notapplied" style="font-size:10px;margin-left:6px">NOT APPLIED</span></div>'
               f'<span class="badge {acol}">{e(at)}</span> {e(rec.get("summary"))}'
               f'<div class="small muted" style="margin-top:4px">{e(vr.get("edits_valid", 0))}/{e(vr.get("edits_checked", 0))} proposed edits verified against the real file · '
               f'{len(rec.get("risks") or [])} risks · rollback plan {"✓" if (rec.get("rollback_plan") or {}).get("steps") else "—"}</div></div>') if rec else ""
        chips.insert(0, f'<span class="badge {gcol}">Gate: {e(gtxt)}</span>')
        cards += f"""<div class="card" style="cursor:pointer" onclick="openR({i})">
<div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap"><div><div class="eyebrow">{e(p['incident_id'])}</div>
<h2 style="margin:2px 0">{e(a.get('name'))} <span class="muted" style="font-weight:400">on {e(a.get('component'))}</span></h2></div>
<a href="#" onclick="openR({i});return false" style="font-weight:600">Open full report →</a></div>
<div class="badges"><span class="badge {vcol}">{e(vtxt)}</span><span class="badge {'red' if sev in ('SEV1', 'SEV2') else 'amber'}">{e(SEVERITY.get(sev, sev))} severity</span>
<span class="badge blue">{e(s.get('failure_class_name') or s.get('failure_class'))}</span></div>
<p style="margin:6px 0 10px">{e(s.get('one_line'))}</p>{fix}
<div style="display:flex;align-items:center;gap:10px"><span class="small" style="min-width:150px"><b style="color:{conf_color(lvl)}">{e(lvl.title())} confidence</b> · {int(score * 100)}%</span>
<div class="meter" style="flex:1"><i style="width:{int(score * 100)}%;background:{conf_color(lvl)}"></i></div></div>
<div class="badges">{''.join(chips)}</div></div>"""
        frames += f'<template id="r{i}">{rep}</template>'

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Incident Intelligence</title><style>{CSS}
#viewer{{display:none;position:fixed;inset:0;background:var(--bg);z-index:9}}#viewer iframe{{border:0;width:100%;height:calc(100% - 52px)}}
#bar{{height:52px;display:flex;align-items:center;gap:12px;padding:0 16px;border-bottom:1px solid var(--line);background:var(--card)}}
#bar button{{font:600 14px inherit;padding:8px 14px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--ink);cursor:pointer}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}.stat b{{display:block;font-size:26px}}</style></head><body>
<div class="wrap">
<div class="eyebrow">Team TRIVENGERS · Self-Healing Platform · Level 2</div>
<h1>{n} incidents investigated</h1>
<p class="muted" style="margin-top:0">For each abnormal signal the agent worked out what broke, where and why, proposed the smallest safe fix with risks, validation and rollback, using only read-only access, then <b>stopped at the human approval gate</b>. Nothing was applied.
To approve / reject / send back, run <span class="tech">python serve.py</span>.</p>
<div class="stats">
<div class="tile stat"><span class="label small muted">Real incidents</span><b class="red" style="background:none">{cnt('incident')}</b></div>
<div class="tile stat"><span class="label small muted">False alarms</span><b class="green" style="background:none">{cnt('false_alarm')}</b></div>
<div class="tile stat"><span class="label small muted">Not enough evidence</span><b class="amber" style="background:none">{cnt('inconclusive')}</b></div>
<div class="tile stat"><span class="label small muted">Fixes proposed (not applied)</span><b class="blue" style="background:none">{sum(1 for p, _, _ in items if (p.get('recommendation') or {}).get('changes'))}</b></div>
<div class="tile stat"><span class="label small muted">Read-only tool calls</span><b>{tools}</b></div>
<div class="tile stat"><span class="label small muted">AI tokens used</span><b>{tok:,}</b></div></div>
{cards}
<p class="small muted">Each incident folder also has the approval package as <span class="tech">package.json</span> and <span class="tech">package.md</span>, the change as <span class="tech">proposed.patch</span>, the gate record <span class="tech">approval.json</span>, <span class="tech">trace.json</span> and <span class="tech">usage.json</span>.</p>
</div>
<div id="viewer"><div id="bar"><button onclick="closeR()">← All incidents</button><span id="vt" class="small muted"></span></div><iframe id="vf" title="Incident report"></iframe></div>
{frames}
<script>
function openR(i){{var t=document.getElementById('r'+i);document.getElementById('vf').srcdoc='<!doctype html>'+t.innerHTML;
document.getElementById('viewer').style.display='block';document.body.style.overflow='hidden';try{{history.replaceState(null,'','#r'+i)}}catch(e){{}}}}
function closeR(){{document.getElementById('viewer').style.display='none';document.body.style.overflow='';try{{history.replaceState(null,'','#')}}catch(e){{}}}}
document.addEventListener('keydown',function(ev){{if(ev.key==='Escape')closeR()}});
if(/^#r\\d+$/.test(location.hash))openR(+location.hash.slice(2));
</script></body></html>"""
