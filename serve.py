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
from agent.report import CSS  # noqa: E402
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
        jid = uuid.uuid4().hex[:10]
        JOBS[jid] = {"id": jid, "incident": inc, "steps": [], "done": False, "error": None, "started": time.time()}

    def work():
        job = JOBS[jid]
        try:
            def on_step(st):
                job["steps"].append(_slim(st))
                if PACE:
                    time.sleep(PACE)
            investigate(IncidentAgent(CFG), CFG, path, on_step=on_step, feedback=feedback)
        except Exception as ex:
            job["error"] = f"{ex}"
            traceback.print_exc()
        job["done"] = True

    threading.Thread(target=work, daemon=True).start()
    return jid


def _slim(st):
    if st["kind"] == "tool_call":
        return {"t": st["t_s"], "k": "tool", "m": f"{st.get('tool')} {json.dumps(st.get('args') or {})} → {st.get('evidence_id')}"}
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


def home():
    rows, n = "", {"AWAITING_HUMAN_REVIEW": 0, "APPROVED": 0, "REJECTED": 0, "SENT_BACK": 0}
    for inc, path in bundles().items():
        od = os.path.join(CFG["paths"]["output"], inc)
        st = approval.load(od) if os.path.isdir(od) else None
        pkg = json.load(open(os.path.join(od, "package.json"), encoding="utf-8")) if os.path.exists(os.path.join(od, "package.json")) else None
        alert = Bundle(path).trigger_alert()
        if st:
            n[st["status"]] = n.get(st["status"], 0) + 1
        gtxt, gcol = GATE.get((st or {}).get("status"), ("Not investigated yet", "grey"))
        if pkg:
            s, rec = pkg["summary"], pkg.get("recommendation") or {}
            info = (f'<b>{e(s.get("one_line"))}</b><div class="small muted" style="margin-top:4px">Fix (not applied): '
                    f'<b>{e(rec.get("action_type"))}</b> — {e(rec.get("summary"))}</div>')
            meta = (f'<span class="badge {"red" if s.get("severity") in ("SEV1", "SEV2") else "amber"}">{e(s.get("severity"))}</span> '
                    f'<span class="badge grey">{e(s["confidence"]["level"])} {int(float(s["confidence"]["score"]) * 100)}%</span><br>'
                    f'<span class="badge {gcol}" style="margin-top:6px">{e(gtxt)}</span> <span class="tech">rev {e(pkg.get("revision", 1))}</span>')
            act = f'<a class="btn b1" href="/report/{e(inc)}">Review package</a> <a class="btn b2" href="/run/{e(inc)}" onclick="return go(this)">Run live</a>'
        else:
            info = f'<span class="muted">{e(alert.get("message") or alert.get("name"))}</span>'
            meta = f'<span class="badge grey">{e(gtxt)}</span>'
            act = f'<a class="btn b1" href="/run/{e(inc)}" onclick="return go(this)">Run live</a>'
        rows += f'<div class="row"><div><b>{e(inc)}</b><div class="small muted">{e(alert.get("name"))}<br>{e(alert.get("component"))}</div></div><div>{info}</div><div>{meta}</div><div>{act}</div></div>'
    tiles = "".join(f'<div class="tile"><div class="label">{e(GATE[k][0])}</div><div style="font-size:28px;font-weight:800">{v}</div></div>' for k, v in n.items())
    body = f"""<div class="top"><div><div class="eyebrow">Team TRIVENGERS · Self-Healing Platform · Level 2</div>
<h1 style="margin:4px 0">Incident review desk</h1><p class="muted" style="margin:0">The agent investigates read-only, proposes a fix, and <b>stops at the human approval gate</b>. Nothing is ever applied by the agent.</p></div></div>
<div class="grid" style="margin-top:16px">{tiles}</div>{rows}
<p class="small muted">Live runs call the LLM (a fresh run takes 2–4 minutes; repeated identical prompts are replayed from the reproducibility cache).</p>
<script>function go(a){{fetch(a.getAttribute('href').replace('/run/','/api/run/'),{{method:'POST',headers:{{'Content-Type':'application/json'}},body:'{{}}'}}).then(r=>r.json()).then(j=>{{if(j.error)alert(j.error);else location.href='/live/'+j.job}});return false;}}</script>"""
    return page("Incident review desk", body)


def live(jid):
    job = JOBS.get(jid)
    if not job:
        return None
    inc = e(job["incident"])
    body = f"""<div class="top"><div><div class="eyebrow">Live investigation · read-only</div><h1 style="margin:4px 0">{inc}</h1></div>
<a class="btn b2" href="/">← All incidents</a></div>
<div class="steps" id="steps">{''.join(f'<span data-s="{s}">{s.title()}</span>' for s in ["observe", "detect", "investigate", "diagnose", "validate", "recommend", "approval gate"])}</div>
<div class="card"><div id="status" class="small muted">Starting…</div><div class="log" id="log"></div></div>
<script>
var since=0,stages=["observe","detect","investigate","diagnose","validate","recommend","approval gate"];
function mark(m){{var l=m.toLowerCase(),i=stages.findIndex(function(s){{return l.indexOf(s)===0}});if(i<0)return;
document.querySelectorAll('#steps span').forEach(function(x,j){{x.className=j<i?'ok':j==i?'on':'';}});}}
function poll(){{fetch('/api/job/{jid}?since='+since).then(r=>r.json()).then(function(j){{var log=document.getElementById('log');
j.steps.forEach(function(s){{var d=document.createElement('div');d.className=s.k;d.textContent=(s.t.toFixed?s.t.toFixed(1):s.t)+'s  '+(s.k=='stage'?'▶ ':s.k=='tool'?'   read · ':'['+s.k.replace('_',' ')+'] ')+s.m;log.appendChild(d);if(s.k=='stage')mark(s.m);}});
since=j.total;log.scrollTop=log.scrollHeight;
if(j.error){{document.getElementById('status').innerHTML='<b style="color:var(--red)">Failed: '+j.error.replace(/</g,'&lt;')+'</b>';return;}}
if(j.done){{document.querySelectorAll('#steps span').forEach(function(x){{x.className='ok'}});document.getElementById('status').innerHTML='<b style="color:var(--green)">Done — the agent stopped at the approval gate. Opening the package…</b>';setTimeout(function(){{location.href='/report/{inc}'}},3500);return;}}
document.getElementById('status').textContent='Running… '+j.total+' steps so far ('+j.elapsed+'s)';setTimeout(poll,1000);}});}}
poll();</script>"""
    return page(f"Live · {job['incident']}", body)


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
    ap.add_argument("--port", type=int, default=8765)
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
