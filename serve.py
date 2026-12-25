"""
serve.py - LIVE DEMO / REVIEW APP (local only, standard library, no extra installs).

  python serve.py            -> opens http://127.0.0.1:8765
  python serve.py --port 9000 --no-browser
  python serve.py --incidents-dir <folder with new bundles>
  docker run --rm -p 8765:8765 --env-file .env --entrypoint python self-healing-agent serve.py --host 0.0.0.0 --no-browser

What you can do in the browser:
  1. See every incident and its approval-gate status.
  2. Click "Run live" - watch the agent Observe -> Detect -> Investigate -> Diagnose -> Recommend step by step.
  3. Open the approval package (report) - root cause, evidence, proposed change (diff), risks, validation, rollback.
  4. Approve / Reject / Send back. Send back re-runs the investigation with your note (new revision).
The app binds to 127.0.0.1 only. It writes only inside output/ - never into incident bundles.
"""
import argparse
import html
import json
import os
import re
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)

import yaml  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from agent import approval  # noqa: E402
from agent.loader import Bundle  # noqa: E402
from agent.outputs import refresh_views  # noqa: E402
from agent.pipeline import IncidentAgent  # noqa: E402
from agent.live_page import live_html  # noqa: E402
from agent.report import CSS, friendly_tool  # noqa: E402
from agent.service import investigate  # noqa: E402

load_dotenv()
CFG = yaml.safe_load(open("config.yaml", encoding="utf-8"))
INC_DIR = "incidents"
JOBS, LOCK = {}, threading.Lock()
PACE = 0.25          # seconds per displayed step, so cached replays stream visibly in a demo (--pace 0 to disable)
SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
FILES = {"package.json": "application/json", "package.md": "text/markdown; charset=utf-8", "trace.json": "application/json",
         "usage.json": "application/json", "approval.json": "application/json", "proposed.patch": "text/plain; charset=utf-8"}
e = lambda x: html.escape("" if x is None else str(x))
GATE = {"AWAITING_HUMAN_REVIEW": ("Waiting for decision", "amber"), "APPROVED": ("Approved", "green"),
        "REJECTED": ("Rejected", "red"), "SENT_BACK": ("Sent back", "amber")}


def bundles():
    out = {}
    for d in sorted(os.listdir(INC_DIR)):
        p = os.path.join(INC_DIR, d)
        if os.path.isdir(p):
            try:
                out[Bundle(p).incident_id] = p
            except Exception:
                pass
    return out


def start_job(inc, feedback=None):
    path = bundles().get(inc)
    if not path:
        raise ValueError("unknown incident")
    with LOCK:
        for j in JOBS.values():
            if j["incident"] == inc and not j["done"]:
                return j["id"]
        if any(not j["done"] for j in JOBS.values()):
            raise ValueError("Another investigation is running right now - please wait about a minute and try again.")
        recent = [j for j in JOBS.values() if time.time() - j["started"] < 3600]
        cap = int(os.getenv("RUN_LIMIT_PER_HOUR", "0") or 0)   # set on public hosting to protect the API quota
        if cap and len(recent) >= cap:
            raise ValueError(f"Public demo limit reached ({cap} live runs per hour). The saved packages are still available.")
        jid = uuid.uuid4().hex[:10]
        JOBS[jid] = {"id": jid, "incident": inc, "steps": [], "done": False, "error": None, "started": time.time()}

    def work():
        job = JOBS[jid]
        try:
            def on_step(st):
                job["steps"].append(_slim(st))
                if PACE:
                    time.sleep(PACE * (4 if st["kind"] in ("stage", "LOOP", "detect_result") else 1.6 if st["kind"].startswith("hypothesis") else 1))
            investigate(IncidentAgent(CFG), CFG, path, on_step=on_step, feedback=feedback)
        except Exception as ex:
            job["error"] = f"{ex}"
            traceback.print_exc()
        job["done"] = True

    threading.Thread(target=work, daemon=True).start()
    return jid


def _slim(st):
    if st["kind"] == "tool_call":
        return {"t": st["t_s"], "k": "tool", "f": friendly_tool(st.get("tool"), st.get("args")), "ev": st.get("evidence_id") or "",
                "m": f"{st.get('tool')} {json.dumps(st.get('args') or {})} → {st.get('evidence_id')}"}
    return {"t": st["t_s"], "k": st["kind"], "m": st["message"]}


def page(title, body):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><style>{CSS}
.top{{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}}
.row{{display:grid;grid-template-columns:1.1fr 2.6fr 1.3fr auto;gap:14px;align-items:center;padding:14px 16px;border:1px solid var(--line);border-radius:14px;background:var(--card);margin:10px 0}}
.btn{{font:600 14px inherit;padding:9px 16px;border-radius:10px;border:0;cursor:pointer;text-decoration:none;display:inline-block}}
.b1{{background:var(--acc);color:#fff}}.b2{{background:var(--bg);color:var(--ink);border:1px solid var(--line)}}
.log{{font:13px/1.55 Consolas,ui-monospace,monospace;background:var(--bg);border-radius:12px;padding:12px;max-height:62vh;overflow:auto}}
.log div{{padding:2px 0;border-bottom:1px dashed var(--line)}}.log .tool{{color:var(--mut)}}.log .stage{{font-weight:700;color:var(--acc);margin-top:8px}}
.log .LOOP,.log .hypothesis_opened{{color:var(--amber)}}.log .hypothesis_confirmed,.log .BLOCKED,.log .ALERT{{color:var(--red);font-weight:600}}
.log .validator,.log .remediation_validator,.log .investigate_done{{color:var(--green);font-weight:600}}
.steps{{display:flex;gap:6px;flex-wrap:wrap;margin:12px 0}}.steps span{{padding:6px 12px;border-radius:999px;background:var(--bg);color:var(--mut);font-size:13px;font-weight:600}}
.steps span.on{{background:var(--acc);color:#fff}}.steps span.ok{{background:var(--greenbg);color:var(--green)}}
@media (max-width:760px){{.row{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">{body}</div></body></html>"""


SITE_CSS = """
*{box-sizing:border-box}body{margin:0;font:15px/1.55 'Segoe UI',system-ui,sans-serif;color:#0f172a;background:#f6f8fc}
a{color:inherit}.nav{position:sticky;top:0;z-index:9;display:flex;justify-content:space-between;align-items:center;padding:14px 40px;background:rgba(255,255,255,.9);backdrop-filter:blur(8px);border-bottom:1px solid #e5e9f2}
.logo{font-weight:800;font-size:18px}.logo span{background:linear-gradient(90deg,#2563eb,#7c3aed);-webkit-background-clip:text;color:transparent}
.nav a{margin-left:22px;text-decoration:none;color:#475569;font-weight:600;font-size:14px}
.hero{background:radial-gradient(1200px 400px at 80% -10%,#c7d2fe 0,transparent 60%),linear-gradient(135deg,#0b1020,#1e2a5a 60%,#3b1d6e);color:#fff;padding:70px 40px 90px}
.hero .in{max-width:1240px;margin:0 auto;display:grid;grid-template-columns:1.3fr 1fr;gap:40px;align-items:center}
.kick{font-size:12px;letter-spacing:.16em;text-transform:uppercase;color:#a5b4fc;font-weight:700}
.hero h1{font-size:46px;line-height:1.1;margin:10px 0 14px}.hero p{font-size:18px;color:#cbd5f5;max-width:640px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}.chips span{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18);padding:6px 12px;border-radius:999px;font-size:13px}
.team{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16);border-radius:18px;padding:22px}
.team b{font-size:22px}.team li{margin:6px 0}.team ul{padding-left:18px;margin:10px 0}
.sec{max-width:1240px;margin:0 auto;padding:46px 40px 10px}.sec h2{font-size:28px;margin:0 0 6px}.lead{color:#64748b;margin:0 0 22px}
.flow{display:grid;grid-template-columns:repeat(7,1fr);gap:10px}.fs{background:#fff;border:1px solid #e5e9f2;border-radius:16px;padding:16px;box-shadow:0 1px 2px rgba(15,23,42,.04)}
.fs .n{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;color:#fff;font-weight:800;background:#2563eb;margin-bottom:8px}
.fs.r .n{background:#7c3aed}.fs.v .n{background:#16a34a}.fs.g .n{background:#d97706}.fs b{display:block}.fs p{margin:4px 0 0;font-size:13px;color:#64748b}
.stats{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin-top:-50px;position:relative}
.stat{background:#fff;border-radius:16px;padding:18px;box-shadow:0 10px 30px rgba(15,23,42,.10);border:1px solid #e5e9f2}.stat b{font-size:30px;display:block}.stat span{color:#64748b;font-size:13px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:16px}
.card{background:#fff;border:1px solid #e5e9f2;border-radius:18px;padding:20px;display:flex;flex-direction:column;gap:10px;transition:.2s;box-shadow:0 1px 2px rgba(15,23,42,.04)}
.card:hover{transform:translateY(-3px);box-shadow:0 14px 34px rgba(15,23,42,.12)}
.id{font:700 12px Consolas,monospace;color:#2563eb;letter-spacing:.04em}.card h3{margin:0;font-size:17px}.muted{color:#64748b;font-size:13.5px}
.b{display:inline-block;padding:3px 10px;border-radius:999px;font-size:12px;font-weight:700;margin-right:4px}
.red{background:#fee2e2;color:#b91c1c}.amber{background:#fef3c7;color:#b45309}.green{background:#dcfce7;color:#15803d}.blue{background:#dbeafe;color:#1d4ed8}.grey{background:#f1f5f9;color:#475569}.purple{background:#ede9fe;color:#6d28d9}
.fix{background:#f8faff;border:1px dashed #a5b4fc;border-radius:12px;padding:10px 12px;font-size:13.5px}
.na{border:1.5px solid #dc2626;color:#dc2626;font-weight:800;font-size:10px;padding:1px 6px;border-radius:5px;letter-spacing:.05em}
.acts{display:flex;gap:8px;margin-top:auto}.btn{padding:9px 16px;border-radius:10px;text-decoration:none;font-weight:600;font-size:14px;border:1px solid #d6ddeb;background:#fff;cursor:pointer}
.btn.p{background:linear-gradient(90deg,#2563eb,#7c3aed);color:#fff;border:0}
.trust{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.trust div{background:#fff;border:1px solid #e5e9f2;border-radius:16px;padding:18px}.trust b{display:block;margin:6px 0 4px}
footer{margin-top:50px;padding:26px 40px;background:#0b1020;color:#94a3b8;font-size:13.5px;text-align:center}
@media(max-width:1000px){.hero .in,.trust{grid-template-columns:1fr}.flow{grid-template-columns:repeat(2,1fr)}.stats{grid-template-columns:repeat(2,1fr)}}
"""
VERD = {"incident": ("Real incident", "red"), "false_alarm": ("False alarm", "green"), "inconclusive": ("Not enough evidence", "amber")}


def home():
    cards, n = "", {"AWAITING_HUMAN_REVIEW": 0, "APPROVED": 0, "REJECTED": 0, "SENT_BACK": 0}
    fixes = 0
    for inc, path in bundles().items():
        od = os.path.join(CFG["paths"]["output"], inc)
        st = approval.load(od) if os.path.isdir(od) else None
        pp = os.path.join(od, "package.json")
        pkg = json.load(open(pp, encoding="utf-8")) if os.path.exists(pp) else None
        alert = Bundle(path).trigger_alert()
        if st:
            n[st["status"]] = n.get(st["status"], 0) + 1
        gtxt, gcol = GATE.get((st or {}).get("status"), ("Not investigated yet", "grey"))
        body = f'<div class="muted">{e(alert.get("message") or alert.get("name"))}</div>'
        badges = f'<span class="b {gcol}">{e(gtxt)}</span>'
        act = f'<a class="btn p" href="/run/{e(inc)}" onclick="return go(this)">▶ Run live</a>'
        if pkg:
            s, rec = pkg["summary"], pkg.get("recommendation") or {}
            fixes += bool(rec.get("changes"))
            vt, vc = VERD.get(s.get("verdict"), (s.get("verdict"), "grey"))
            badges = (f'<span class="b {vc}">{e(vt)}</span><span class="b {"red" if s.get("severity") in ("SEV1", "SEV2") else "amber"}">{e(s.get("severity"))}</span>'
                      f'<span class="b grey">{e(s["confidence"]["level"])} {int(float(s["confidence"]["score"]) * 100)}%</span><span class="b {gcol}">{e(gtxt)} · rev {e(pkg.get("revision", 1))}</span>')
            body = (f'<div style="font-weight:600">{e(s.get("one_line"))}</div>'
                    f'<div class="fix"><span class="na">NOT APPLIED</span> <b>{e((rec.get("action_type") or "").replace("_", " "))}</b> — {e(rec.get("summary"))}</div>')
            act = f'<a class="btn p" href="/report/{e(inc)}">Review package →</a><a class="btn" href="/run/{e(inc)}" onclick="return go(this)">▶ Run live</a>'
        cards += (f'<div class="card"><div class="id">{e(inc)}</div><h3>{e(alert.get("name"))} <span class="muted">on {e(alert.get("component"))}</span></h3>'
                  f'<div>{badges}</div>{body}<div class="acts">{act}</div></div>')
    steps = [("Observe", "Read-only baseline: alerts, runs, metrics, lineage", ""), ("Detect", "Real or false alarm, severity, first component", ""),
             ("Investigate", "Hypotheses proven or ruled out with evidence", ""), ("Diagnose", "Root cause vs symptom, causal chain, confidence", ""),
             ("Recommend", "Smallest safe fix + risks, validation, rollback", "r"), ("Validate", "Code checks citations and every proposed edit", "v"),
             ("Human gate", "Approve · reject · send back. Nothing applied", "g")]
    flow = "".join(f'<div class="fs {c}"><div class="n">{i + 1}</div><b>{e(t)}</b><p>{e(d)}</p></div>' for i, (t, d, c) in enumerate(steps))
    total = len(bundles())
    body = f"""<div class="nav"><div class="logo">⚡ <span>Self-Healing Platform</span></div><div><a href="#how">How it works</a><a href="#incidents">Incidents</a><a href="#trust">Trust</a></div></div>
<div class="hero"><div class="in"><div><div class="kick">IITM FedEx SMART Center Hackathon · Shaastra 2027 · Level 2</div>
<h1>From one abnormal signal to a verified fix — with a human in control.</h1>
<p>Our AI agent investigates data-platform incidents <b>read-only</b>, finds <b>what broke, where and why</b> with evidence, proposes the <b>smallest safe fix</b> with risks, validation and rollback, and then <b>stops at the human approval gate</b>.</p>
<div class="chips"><span>🔒 Read-only</span><span>🧾 Every claim cited &amp; verified</span><span>🛡️ Injection-proof</span><span>🙈 Secrets masked</span><span>👤 Nothing auto-applied</span></div></div>
<div class="team"><div class="kick" style="color:#c7d2fe">Team</div><b>TRIVENGERS</b><ul><li><b style="font-size:15px">Siva Balan S</b> — Team Leader</li><li>Shabari Raj Kumar S</li><li>Shailesh M</li></ul>
<div style="color:#cbd5f5;font-size:14px">🎓 SRM Institute of Science and Technology, Trichy</div></div></div></div>
<div class="sec" style="padding-top:0"><div class="stats">
<div class="stat"><b>{total}</b><span>incident bundles</span></div><div class="stat"><b style="color:#d97706">{n['AWAITING_HUMAN_REVIEW']}</b><span>waiting for a decision</span></div>
<div class="stat"><b style="color:#16a34a">{n['APPROVED']}</b><span>approved</span></div><div class="stat"><b style="color:#dc2626">{n['REJECTED']}</b><span>rejected</span></div>
<div class="stat"><b style="color:#7c3aed">{fixes}</b><span>verified fix proposals (not applied)</span></div></div></div>
<div class="sec" id="how"><h2>How it works</h2><p class="lead">The AI reasons. Plain code verifies. A human decides.</p><div class="flow">{flow}</div></div>
<div class="sec" id="incidents"><h2>Incidents</h2><p class="lead">Click <b>Run live</b> to watch the agent investigate step by step, or <b>Review package</b> to read the approval package and decide.</p><div class="cards">{cards}</div></div>
<div class="sec" id="trust"><h2>Why you can trust it</h2><p class="lead">Every rule is enforced in code — not just asked for in a prompt.</p><div class="trust">
<div>🔒<b>Provably read-only</b><span class="muted">No write tool exists. Any other action is blocked and logged; a SHA-256 fingerprint of the bundle proves nothing changed.</span></div>
<div>🧾<b>Evidence-grounded</b><span class="muted">Every claim cites an evidence ID and an exact quote. Code drops citations it cannot find and lowers confidence.</span></div>
<div>🛠️<b>Verified, minimal fixes</b><span class="muted">Each proposed edit must match the real file exactly. Weak evidence ⇒ escalate, no patch.</span></div>
<div>🛡️<b>Injection-proof</b><span class="muted">Text in logs or commits that tries to command the AI is flagged and treated as data.</span></div>
<div>🙈<b>Secrets masked</b><span class="muted">Keys, tokens, passwords, emails and phones are hidden before the AI sees anything.</span></div>
<div>👤<b>Human approval gate</b><span class="muted">Approve, reject or send back with a note. Decisions are recorded and bound to the exact package reviewed.</span></div></div></div>
<footer>Team TRIVENGERS · SRM Institute of Science and Technology, Trichy · Self-Healing Platform · runs locally on 127.0.0.1 — the agent never applies changes</footer>
<script>function go(a){{fetch(a.getAttribute('href').replace('/run/','/api/run/'),{{method:'POST',headers:{{'Content-Type':'application/json'}},body:'{{}}'}}).then(r=>r.json()).then(j=>{{if(j.error)alert(j.error);else location.href='/live/'+j.job}});return false;}}</script>"""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Self-Healing Platform · TRIVENGERS</title><style>{SITE_CSS}</style></head><body>{body}</body></html>"""


def live(jid):
    job = JOBS.get(jid)
    if not job:
        return None
    return live_html(jid, job["incident"], Bundle(bundles()[job["incident"]]).trigger_alert())


def report(inc):
    p = os.path.join(CFG["paths"]["output"], inc, "report.html")
    if not os.path.exists(p):
        return None
    h = open(p, encoding="utf-8").read()
    bar = (f'<div style="position:sticky;top:0;z-index:9;background:var(--acc);color:#fff;padding:8px 16px;font:600 14px system-ui;display:flex;gap:16px;flex-wrap:wrap">'
           f'<a href="/" style="color:#fff">← All incidents</a>'
           + "".join(f'<a style="color:#fff;opacity:.85" href="/files/{e(inc)}/{f}" target="_blank">{f}</a>'
                     for f in FILES if os.path.exists(os.path.join(CFG["paths"]["output"], inc, f))) + "</div>")
    return h.replace("<body>", "<body>" + bar, 1)


class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(b)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, default=str), "application/json")

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        path, _, q = self.path.partition("?")
        parts = [x for x in path.split("/") if x]
        if any(not SAFE_ID.match(x) for x in parts):
            return self._send(400, "bad path")
        if not parts:
            return self._send(200, home())
        if parts == ["api", "ping"]:
            return self._json({"ok": True})
        if len(parts) == 2 and parts[0] == "report":
            r = report(parts[1])
            return self._send(200, r) if r else self._send(404, "no package yet - run the incident first")
        if len(parts) == 2 and parts[0] == "live":
            r = live(parts[1])
            return self._send(200, r) if r else self._send(404, "unknown job")
        if len(parts) == 3 and parts[0] == "api" and parts[1] == "job":
            j = JOBS.get(parts[2])
            if not j:
                return self._json({"error": "unknown job"}, 404)
            since = int((re.search(r"since=(\d+)", q) or [0, 0])[1])
            return self._json({"steps": j["steps"][since:], "total": len(j["steps"]), "done": j["done"], "error": j["error"],
                               "elapsed": round(time.time() - j["started"])})
        if len(parts) == 3 and parts[0] == "files" and parts[2] in FILES:
            p = os.path.join(CFG["paths"]["output"], parts[1], parts[2])
            if os.path.exists(p):
                return self._send(200, open(p, "rb").read(), FILES[parts[2]])
        return self._send(404, "not found")

    def _same_origin(self):
        """Only the app's own page may trigger runs or decisions (blocks cross-site requests to localhost)."""
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        if origin and origin.split("://", 1)[-1] != host:
            return False
        return (self.headers.get("Content-Type") or "").startswith("application/json")

    def do_POST(self):
        parts = [x for x in self.path.split("?")[0].split("/") if x]
        if not self._same_origin():
            return self._json({"error": "forbidden: cross-origin or non-JSON request"}, 403)
        if any(not SAFE_ID.match(x) for x in parts):
            return self._json({"error": "bad path"}, 400)
        if len(parts) == 3 and parts[:2] == ["api", "run"]:
            try:
                return self._json({"job": start_job(parts[2])})
            except ValueError as ex:
                return self._json({"error": str(ex)}, 404)
        if parts == ["api", "decision"]:
            try:
                n = min(int(self.headers.get("Content-Length", 0)), 20000)
                d = json.loads(self.rfile.read(n) or b"{}")
                inc = str(d.get("incident", ""))
                if not SAFE_ID.match(inc) or inc not in bundles():
                    raise ValueError("unknown incident")
                od = os.path.join(CFG["paths"]["output"], inc)
                st = approval.record(od, d.get("decision"), d.get("reviewer"), d.get("comment"))
                refresh_views(od)
                nxt = f"/report/{inc}"
                if st["status"] == "SENT_BACK":
                    nxt = f"/live/{start_job(inc)}"
                return self._json({"status": st["status"], "note": st["note"], "next": nxt})
            except ValueError as ex:
                return self._json({"error": str(ex)}, 400)
        return self._json({"error": "not found"}, 404)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.getenv("PORT", "8765")))
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--host", default="127.0.0.1", help="keep 127.0.0.1 (local only); use 0.0.0.0 only inside Docker")
    ap.add_argument("--incidents-dir", default="incidents", help="folder of incident bundles (e.g. the organisers' hidden set)")
    ap.add_argument("--pace", type=float, default=0.25, help="delay per displayed step (demo readability); 0 = off")
    a = ap.parse_args()
    global INC_DIR, PACE
    INC_DIR, PACE = a.incidents_dir, a.pace
    srv = ThreadingHTTPServer((a.host, a.port), H)
    url = f"http://127.0.0.1:{a.port}/"
    print(f"Review desk running at {url}  (Ctrl+C to stop). Local only; the agent never applies changes.")
    if not a.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
