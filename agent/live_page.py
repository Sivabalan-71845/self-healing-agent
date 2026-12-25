"""live_page.py - the 'control room' page that shows an investigation as it happens (used by serve.py)."""
import html

e = lambda x: html.escape("" if x is None else str(x))

STAGES = [
    ("observe", "Observe", "👁️", "Collect the first read-only evidence: alerts, run history, metrics, dependency map."),
    ("detect", "Detect", "🚨", "Real incident or false alarm? How severe? Which component broke first?"),
    ("investigate", "Investigate", "🔎", "Form hypotheses and read logs, code changes and config to prove or rule out each one."),
    ("diagnose", "Diagnose", "🧠", "Separate symptom from root cause and build the cause → symptom chain."),
    ("validate", "Validate", "✅", "Plain code checks every citation against the real evidence and sets confidence."),
    ("recommend", "Recommend", "🛠️", "Propose the smallest safe fix with risks, validation and rollback — never applied."),
    ("approval gate", "Human gate", "👤", "The agent stops. A human approves, rejects or sends it back."),
]

CSS = """
*{box-sizing:border-box}body{margin:0;font:15px/1.5 'Segoe UI',system-ui,sans-serif;background:#0b1020;color:#e6eaf2;min-height:100vh}
a{color:inherit}.top{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:18px 32px;
background:linear-gradient(90deg,#111a35,#16224a);border-bottom:1px solid #22305c;position:sticky;top:0;z-index:5}
.brand{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:#8ea2d8;font-weight:700}
.inc{font-size:26px;font-weight:800;margin-top:2px}.inc span{font-weight:400;color:#9fb0d8;font-size:17px}
.pill{display:inline-flex;align-items:center;gap:8px;padding:8px 16px;border-radius:999px;font-weight:700;font-size:14px;background:#1d2a55}
.pill i{width:10px;height:10px;border-radius:50%;background:#3b82f6;box-shadow:0 0 0 0 #3b82f6;animation:pulse 1.4s infinite}
.pill.done{background:#0f3b2a;color:#4ade80}.pill.done i{background:#4ade80;animation:none}
.pill.err{background:#4a1520;color:#fca5a5}.pill.err i{background:#f87171;animation:none}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(59,130,246,.7)}70%{box-shadow:0 0 0 12px rgba(59,130,246,0)}100%{box-shadow:0 0 0 0 rgba(59,130,246,0)}}
.btn{padding:10px 18px;border-radius:10px;border:1px solid #2c3b6e;background:#16224a;color:#e6eaf2;text-decoration:none;font-weight:600}
.btn.primary{background:linear-gradient(90deg,#2563eb,#7c3aed);border:0}
.wrap{max-width:1500px;margin:0 auto;padding:24px 32px 60px}
.stepper{display:grid;grid-template-columns:repeat(7,1fr);gap:10px;margin-bottom:22px}
.st{background:#111831;border:1px solid #1f2a50;border-radius:16px;padding:14px;position:relative;transition:.3s;min-height:150px}
.st .ic{font-size:26px;width:48px;height:48px;border-radius:14px;display:grid;place-items:center;background:#18234a;margin-bottom:8px}
.st b{display:block;font-size:16px}.st p{margin:4px 0 0;font-size:12.5px;color:#93a3c8;line-height:1.4}
.st.on{border-color:#3b82f6;background:linear-gradient(180deg,#14234f,#111831);box-shadow:0 0 0 2px rgba(59,130,246,.35),0 10px 30px rgba(37,99,235,.25);transform:translateY(-3px)}
.st.on .ic{background:#2563eb;animation:glow 1.2s ease-in-out infinite alternate}
.st.ok{border-color:#1f6b4a}.st.ok .ic{background:#14532d}.st.ok:after{content:'✓';position:absolute;top:10px;right:14px;color:#4ade80;font-weight:900;font-size:18px}
@keyframes glow{from{box-shadow:0 0 0 rgba(59,130,246,.2)}to{box-shadow:0 0 22px rgba(59,130,246,.8)}}
.bar{height:6px;background:#1a2447;border-radius:9px;overflow:hidden;margin:-8px 0 22px}.bar i{display:block;height:100%;width:0;background:linear-gradient(90deg,#3b82f6,#a855f7,#22c55e);transition:width .5s}
.grid{display:grid;grid-template-columns:minmax(0,1.75fr) minmax(320px,1fr);gap:22px}
.panel{background:#0f1630;border:1px solid #1f2a50;border-radius:18px;padding:20px}
.panel h2{margin:0 0 4px;font-size:18px}.sub{color:#8ea2d8;font-size:13px;margin-bottom:14px}
#feed{max-height:calc(100vh - 430px);min-height:420px;overflow:auto;padding-right:6px;scroll-behavior:smooth}
.ev{display:grid;grid-template-columns:40px 1fr auto;gap:12px;align-items:start;padding:12px 14px;border-radius:12px;background:#121b38;margin-bottom:8px;border:1px solid #1b2650;animation:in .35s ease}
@keyframes in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
.ev .i{width:40px;height:40px;border-radius:10px;display:grid;place-items:center;font-size:19px;background:#1a2550}
.ev .h{font-weight:700}.ev .d{color:#a9b6d6;font-size:13.5px;margin-top:2px;overflow-wrap:anywhere}.ev .t{color:#6f80ab;font-size:12px;font-family:Consolas,monospace}
.ev.stage{background:linear-gradient(90deg,#1b2d66,#121b38);border-color:#2f4aa0}.ev.stage .i{background:#2563eb}
.ev.hyp{border-left:4px solid #f59e0b}.ev.conf{border-left:4px solid #ef4444}.ev.rej{border-left:4px solid #64748b;opacity:.85}
.ev.loop{border-left:4px solid #f59e0b;background:#2a2112}.ev.good{border-left:4px solid #22c55e;background:#0f2a1e}.ev.bad{border-left:4px solid #ef4444;background:#2a1216}
.tag{font-family:Consolas,monospace;font-size:12px;background:#1e2b5a;color:#9cc0ff;padding:2px 8px;border-radius:6px;white-space:nowrap}
.kpis{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:16px}
.kpi{background:#121b38;border:1px solid #1b2650;border-radius:14px;padding:12px 14px}.kpi b{font-size:30px;display:block;line-height:1.1}.kpi span{font-size:12.5px;color:#93a3c8}
.hy{padding:10px 12px;border-radius:10px;background:#121b38;margin-bottom:8px;font-size:13.5px;border-left:4px solid #f59e0b}
.hy.confirmed{border-color:#ef4444}.hy.rejected{border-color:#64748b;color:#94a3b8;text-decoration:line-through}
.hy small{display:block;font-weight:700;font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:#f59e0b;text-decoration:none}
.hy.confirmed small{color:#f87171}.hy.rejected small{color:#94a3b8}
.guard div{display:flex;gap:10px;align-items:center;padding:7px 0;border-bottom:1px dashed #1f2a50;font-size:14px}.guard div:last-child{border:0}
.result{display:none;margin-bottom:22px;padding:22px 26px;border-radius:18px;background:linear-gradient(120deg,#0f3b2a,#13284f);border:1px solid #1f6b4a;animation:in .5s}
.result h2{margin:0 0 6px;font-size:22px}.result .row{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:14px 0}
.result .row div{background:rgba(0,0,0,.25);border-radius:12px;padding:12px}.result .row span{font-size:12px;color:#9fb0d8;text-transform:uppercase;letter-spacing:.06em}
.na{display:inline-block;border:2px solid #f87171;color:#f87171;font-weight:800;font-size:12px;padding:2px 10px;border-radius:6px;letter-spacing:.06em}
@media(max-width:1100px){.stepper{grid-template-columns:repeat(4,1fr)}.grid{grid-template-columns:1fr}.result .row{grid-template-columns:1fr 1fr}}
"""


def live_html(jid, inc, alert):
    import json
    stages_js = json.dumps([[k, n, ic, d] for k, n, ic, d in STAGES])
    steps = "".join(f'<div class="st" data-s="{k}"><div class="ic">{ic}</div><b>{e(n)}</b><p>{e(d)}</p></div>' for k, n, ic, d in STAGES)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Live · {e(inc)}</title><style>{CSS}</style></head><body>
<div class="top"><div><div class="brand">Team TRIVENGERS · Self-Healing Platform · Live investigation (read-only)</div>
<div class="inc">{e(inc)} <span>— {e(alert.get('name'))} on {e(alert.get('component'))}</span></div></div>
<div style="display:flex;gap:12px;align-items:center"><span class="pill" id="pill"><i></i><span id="ptxt">Starting…</span></span>
<span class="pill" style="background:#16224a">⏱ <span id="clock">0s</span></span><a class="btn" href="/">← All incidents</a></div></div>
<div class="wrap">
<div class="stepper">{steps}</div><div class="bar"><i id="prog"></i></div>
<div class="result" id="result"></div>
<div class="grid">
 <div class="panel"><h2>What the agent is doing — step by step</h2><div class="sub">Every action is read-only. Each piece of evidence gets an ID (EV-…) that the final report links back to.</div><div id="feed"></div></div>
 <div>
  <div class="kpis">
   <div class="kpi"><b id="k-ev">0</b><span>evidence items read</span></div>
   <div class="kpi"><b id="k-hy">0</b><span>hypotheses tested</span></div>
   <div class="kpi"><b id="k-lp">0</b><span>loops back for more evidence</span></div>
   <div class="kpi"><b id="k-cv">—</b><span>citations verified by code</span></div>
  </div>
  <div class="panel" style="margin-bottom:16px"><h2>Hypotheses board</h2><div class="sub">Possible causes — confirmed or ruled out with evidence</div><div id="hyps"><div class="sub">Waiting for the investigation…</div></div></div>
  <div class="panel guard"><h2>Guardrails (live)</h2>
   <div>🔒 <span><b>Read-only</b> — only 13 read tools exist; no write tool</span></div>
   <div>🙈 <span><b>Secrets masked</b> before the AI sees any text</span></div>
   <div>🛡️ <span><b>Injected instructions</b> in logs/commits are treated as data</span></div>
   <div>🧾 <span><b>Evidence checked by code</b> — fake citations are dropped</span></div>
   <div>👤 <span><b>Stops at the human gate</b> — nothing is applied</span></div>
  </div>
 </div>
</div></div>
<script>
var since=0,start=Date.now(),stages={[k for k, *_ in STAGES]!r},cur=-1,ev=0,hy={{}},lp=0,done=false;
function $(i){{return document.getElementById(i)}}
function esc(s){{return String(s==null?'':s).replace(/[&<>"]/g,function(c){{return{{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]}})}}
setInterval(function(){{if(!done)$('clock').textContent=Math.round((Date.now()-start)/1000)+'s'}},500);
function stage(m){{var l=m.toLowerCase(),i=stages.findIndex(function(s){{return l.indexOf(s)===0}});if(i<0)return null;cur=Math.max(cur,i);
 document.querySelectorAll('.st').forEach(function(x,j){{x.className='st'+(j<cur?' ok':j==cur?' on':'')}});
 $('prog').style.width=((cur+1)/stages.length*100)+'%';$('ptxt').textContent=document.querySelectorAll('.st')[cur].querySelector('b').textContent+'…';return i}}
function card(cls,icon,h,d,tag,t){{var f=$('feed'),x=document.createElement('div');x.className='ev '+cls;
 x.innerHTML='<div class="i">'+icon+'</div><div><div class="h">'+h+'</div>'+(d?'<div class="d">'+d+'</div>':'')+'</div><div style="text-align:right">'+(tag?'<span class="tag">'+esc(tag)+'</span><br>':'')+'<span class="t">'+t+'s</span></div>';
 f.appendChild(x);f.scrollTop=f.scrollHeight}}
function hyps(){{var h='';Object.keys(hy).forEach(function(k){{var o=hy[k];h+='<div class="hy '+o.s+'"><small>'+k+' · '+(o.s=='open'?'testing':o.s)+'</small>'+esc(o.t)+'</div>'}});$('hyps').innerHTML=h||'<div class="sub">None yet</div>';$('k-hy').textContent=Object.keys(hy).length}}
var lastT=0;function show(s){{var t=(+s.t).toFixed(1),m=s.m||'';lastT=t;
 if(s.k=='stage'){{var i=stage(m);var S={stages_js};card('stage',i!=null?S[i][2]:'▶','<span style="font-size:16px">'+esc(i!=null?S[i][1]:m)+'</span>',esc(i!=null?S[i][3]:m),'',t);return}}
 if(s.k=='tool'){{ev++;$('k-ev').textContent=ev;card('', '📄','Reading evidence: '+esc(s.f),'',s.ev,t);return}}
 if(s.k=='hypothesis_opened'){{var id=m.split(':')[0];hy[id]={{t:m.slice(id.length+1).trim(),s:'open'}};hyps();card('hyp','💡','New hypothesis '+esc(id),esc(hy[id].t),'',t);return}}
 if(s.k=='hypothesis_confirmed'||s.k=='hypothesis_rejected'){{var id2=m.split(' ')[0],c=s.k=='hypothesis_confirmed';if(hy[id2])hy[id2].s=c?'confirmed':'rejected';hyps();
   card(c?'conf':'rej',c?'🎯':'🚫',(c?'Confirmed ':'Ruled out ')+esc(id2),esc(m.slice(m.indexOf(':')+1).trim()),'',t);return}}
 if(s.k=='LOOP'){{lp++;$('k-lp').textContent=lp;card('loop','↺','Going back for more evidence',esc(m.replace(/^[^:]*:\\s*/,'')),'',t);return}}
 if(s.k=='validator'){{var mm=m.match(/(\\d+)\\/(\\d+)/);if(mm)$('k-cv').textContent=mm[1]+'/'+mm[2];card('good','🧾','Evidence check (code): '+esc(m),'','',t);return}}
 if(s.k=='remediation_validator'){{card('good','🔍','Fix checked against the real file',esc(m),'',t);return}}
 if(s.k=='detect_result'){{card('stage','🚨','Detection result',esc(m.replace('incident=True','real incident').replace('incident=False','false alarm')),'',t);return}}
 if(s.k=='playbooks'){{card('','📚','Playbooks chosen',esc(m.replace('selected playbooks: ','')),'',t);return}}
 if(s.k=='targets'){{card('','🎯','Files the fix may touch (read-only)',esc(m.replace('remediation target files: ','')),'',t);return}}
 if(s.k=='investigate_done'){{card('good','✔️','Enough evidence collected',esc(m.replace(/^[^:]*:\\s*/,'')),'',t);return}}
 if(s.k=='BLOCKED'||s.k=='ALERT'){{card('bad','⛔',esc(s.k=='BLOCKED'?'Blocked a non-read action':'Alert'),esc(m),'',t);return}}
 card('','ℹ️',esc(m),'','',t)}}
function finish(){{done=true;$('clock').textContent=Math.round(lastT)+'s';document.querySelectorAll('.st').forEach(function(x){{x.className='st ok'}});$('prog').style.width='100%';
 $('pill').className='pill done';$('ptxt').textContent='Stopped at human gate';
 fetch('/files/{e(inc)}/package.json').then(function(r){{return r.json()}}).then(function(p){{var s=p.summary,r=p.recommendation||{{}};
  var V={{incident:'Real incident',false_alarm:'False alarm',inconclusive:'Not enough evidence'}};
  $('result').innerHTML='<h2>✅ Investigation complete — waiting for a human decision</h2><div>'+esc(s.one_line)+'</div><div class="row">'+
  '<div><span>Verdict</span><br><b>'+esc(V[s.verdict]||s.verdict)+'</b></div><div><span>Severity</span><br><b>'+esc(s.severity)+'</b></div>'+
  '<div><span>Confidence</span><br><b>'+esc(s.confidence.level)+' · '+Math.round(s.confidence.score*100)+'%</b></div><div><span>Root-cause class</span><br><b>'+esc(s.failure_class_name)+'</b></div></div>'+
  '<div style="margin-bottom:14px"><span class="na">PROPOSED · NOT APPLIED</span> &nbsp;<b>'+esc(r.action_type)+'</b> — '+esc(r.summary)+'</div>'+
  '<a class="btn primary" href="/report/{e(inc)}">Open the approval package →</a>';$('result').style.display='block';window.scrollTo({{top:0,behavior:'smooth'}})}})}}
function poll(){{fetch('/api/job/{e(jid)}?since='+since).then(function(r){{return r.json()}}).then(function(j){{j.steps.forEach(show);since=j.total;
 if(j.error){{done=true;$('pill').className='pill err';$('ptxt').textContent='Failed: '+j.error;return}}
 if(j.done){{finish();return}}setTimeout(poll,700)}})}}
poll();
</script></body></html>"""
