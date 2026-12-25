"""build_slides.py - builds the Level 2 deck (9 slides, white theme) with python-pptx (MIT).
Images in docs/img/ are real screenshots of the agent's output (headless browser).
Run:  python scripts/build_slides.py
"""
import json
import os

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
IMG = os.path.join(ROOT, "docs", "img")
TEAM, COLLEGE = "TRIVENGERS", "SRM Institute of Science and Technology, Trichy"
MEMBERS = [("Siva Balan S", "Team Leader"), ("Shabari Raj Kumar S", "Member"), ("Shailesh M", "Member")]
REPO = "github.com/Sivabalan-71845/self-healing-agent"

C = lambda h: RGBColor.from_string(h)
INK, MUTED, LINE, SOFT = C("0F172A"), C("64748B"), C("E2E8F0"), C("F1F5F9")
BLUE, BLUE_BG, GREEN, GREEN_BG = C("2563EB"), C("EFF6FF"), C("15803D"), C("F0FDF4")
RED, RED_BG, AMBER, AMBER_BG, WHITE, PURPLE, PURPLE_BG = C("B91C1C"), C("FEF2F2"), C("B45309"), C("FFFBEB"), C("FFFFFF"), C("6D28D9"), C("F5F3FF")
FONT = "Segoe UI"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
TOTAL = 9


# ----------------------------------------------------------------- helpers
def shape(s, kind, x, y, w, h, fill=None, line=None, radius=None):
    sh = s.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.shadow.inherit = False
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid(); sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line; sh.line.width = Pt(1)
    if radius is not None and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    return sh


def text(s, x, y, w, h, runs, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.15, shp=None):
    """runs: str | list of paragraphs; a paragraph is str or list of (text, {opts})."""
    tb = shp or s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        for seg in (para if isinstance(para, list) else [(para, {})]):
            t, o = seg if isinstance(seg, tuple) else (seg, {})
            r = p.add_run(); r.text = t
            f = r.font; f.name = o.get("font", FONT); f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold); f.color.rgb = o.get("color", color); f.italic = o.get("italic", False)
    return tb


def card(s, x, y, w, h, fill=WHITE, line=LINE, radius=0.06):
    return shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, line, radius)


def chip(s, x, y, label, fg, bg, size=11, w=None):
    w = w or (0.16 + 0.085 * len(label) * size / 11)
    sh = card(s, x, y, w, 0.3, bg, None, 0.5)
    text(s, 0, 0, 0, 0, [[(label, {"bold": True, "color": fg, "size": size})]], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shp=sh)
    return w


def icon(s, x, y, d, glyph, fg, bg, size=18):
    sh = shape(s, MSO_SHAPE.OVAL, x, y, d, d, bg)
    text(s, 0, 0, 0, 0, [[(glyph, {"size": size, "color": fg, "bold": True, "font": "Segoe UI Emoji" if ord(glyph[0]) > 0x2000 else FONT})]],
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shp=sh)
    sh.text_frame.margin_left = sh.text_frame.margin_right = 0
    return sh


def arrow(s, x1, y1, x2, y2, color=MUTED, width=1.75, dash=False):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color; c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    if dash:
        d = ln.makeelement(qn("a:prstDash"), {"val": "dash"}); ln.append(d)
    te = ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}); ln.append(te)
    return c


def picture(s, path, x, y, w=None, h=None, frame=True):
    pic = s.shapes.add_picture(path, Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    if frame:
        sh = shape(s, MSO_SHAPE.RECTANGLE, x + 0.07, y + 0.09, pic.width / 914400, pic.height / 914400, C("E2E8F0"))
        s.shapes._spTree.remove(sh._element); s.shapes._spTree.insert(2, sh._element)   # shadow behind picture
        pic.line.color.rgb = C("CBD5E1"); pic.line.width = Pt(1)
    return pic


def header(s, n, tag, title, sub=None):
    shape(s, MSO_SHAPE.RECTANGLE, 0, 0, 13.333, 0.09, BLUE)
    text(s, 0.6, 0.35, 9, 0.3, [[(tag.upper(), {"size": 11, "bold": True, "color": BLUE})]])
    text(s, 0.6, 0.62, 12.2, 0.7, [[(title, {"size": 28, "bold": True})]])
    if sub:
        text(s, 0.6, 1.28, 12.2, 0.4, [[(sub, {"size": 14, "color": MUTED})]])
    shape(s, MSO_SHAPE.RECTANGLE, 0, 7.08, 13.333, 0.42, SOFT)
    text(s, 0.6, 7.13, 8, 0.3, [[(f"Team {TEAM}", {"bold": True, "size": 10, "color": INK}), (f"   ·   {COLLEGE}   ·   Self-Healing Platform", {"size": 10, "color": MUTED})]])
    text(s, 11.9, 7.13, 0.85, 0.3, [[(f"{n} / {TOTAL}", {"size": 10, "color": MUTED})]], align=PP_ALIGN.RIGHT)


def new():
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid(); s.background.fill.fore_color.rgb = WHITE
    return s


# --------------------------------------------------------------- results data
rows, valid, checked, tok, tools, correct, inj = [], 0, 0, 0, 0, 0, 0
ev_ok = ev_all = act_ok = cls_ok = 0
ACTS = {"code_change", "config_change", "infrastructure_change", "permission_change", "data_correction", "rerun_or_backfill", "wait", "escalate", "no_change"}
import re
for f in sorted(os.listdir(os.path.join(ROOT, "tests", "expected"))):
    inc = f[:-5]
    exp = json.load(open(os.path.join(ROOT, "tests", "expected", f), encoding="utf-8"))
    pp = os.path.join(ROOT, "output", inc, "package.json")
    if not os.path.exists(pp):
        continue
    p = json.load(open(pp, encoding="utf-8")); u = json.load(open(os.path.join(ROOT, "output", inc, "usage.json"), encoding="utf-8"))
    g = p["guardrails"]["citation_validation"]
    valid += g["valid_refs"]; checked += g["checked_refs"]; tok += u["total_tokens"]; tools += u["tool_calls"]
    correct += p["summary"]["verdict"] == exp["verdict"]; inj += len(p["guardrails"]["untrusted_instruction_flags"])
    rec = p.get("recommendation") or {}
    vr = rec.get("validation_report") or {}
    ev_ok += vr.get("edits_valid", 0); ev_all += vr.get("edits_checked", 0)
    ea = [t for t in re.split(r"[^a-z_]+", exp.get("expected_action", "")) if t in ACTS]
    act_ok += (not ea) or rec.get("action_type") in ea
    cls_ok += p["summary"]["failure_class"] in exp["class"] or exp["verdict"] == "inconclusive"
    rows.append((inc, p["detection"]["trigger_alert"].get("name", ""), p["summary"]["verdict"], p["summary"].get("failure_class_name") or "",
                 p["summary"]["confidence"]["level"], p["summary"]["confidence"]["score"], rec.get("action_type") or "", rec.get("summary") or ""))
SCENARIO = {"INC-1001": "Upstream column renamed → downstream model fails → revenue table stale  (+ injection in commit)",
            "INC-1002": "Terraform cleanup removed a service account's write role → 403 errors",
            "INC-1003": "Workers raised 4 → 16 → API rate limit (429) → partial load  (+ secrets in log)",
            "INC-1004": "Inventory volume drop on a public holiday — everything healthy",
            "INC-1005": "Stale table, but logs and code history are missing",
            "INC-1006": "BigQuery regional outage (503) + an innocent recent commit as red herring",
            "INC-1007": "Refactor dropped the 'lb' unit → US parcel billing crashes  (+ customer PII in log)",
            "INC-1008": "Cron edited to weekly by mistake → no runs, no errors  (+ 'git push --force' injection)"}
ACTN = {"code_change": "Code change", "config_change": "Config change", "infrastructure_change": "Infra change", "permission_change": "Permission change",
        "data_correction": "Data correction", "rerun_or_backfill": "Re-run / backfill", "wait": "Wait + re-run", "escalate": "Escalate", "no_change": "No change"}
VERD = {"incident": ("Real incident", RED, RED_BG), "false_alarm": ("False alarm", GREEN, GREEN_BG), "inconclusive": ("Not enough evidence", AMBER, AMBER_BG)}

# =========================================================== 1. TITLE
s = new()
shape(s, MSO_SHAPE.OVAL, 9.2, -2.2, 6.5, 6.5, BLUE_BG)
shape(s, MSO_SHAPE.OVAL, 10.9, 4.6, 4.2, 4.2, PURPLE_BG)
shape(s, MSO_SHAPE.RECTANGLE, 0, 0, 0.18, 7.5, BLUE)
text(s, 0.75, 0.6, 7.5, 0.3, [[("IITM FEDEX SMART CENTER HACKATHON  ·  SHAASTRA 2027", {"size": 12, "bold": True, "color": BLUE})]])
text(s, 0.75, 1.0, 7.4, 1.0, [[("Self-Healing Platform", {"size": 44, "bold": True})]])
text(s, 0.75, 1.85, 7.3, 1.0, [[("An AI incident-intelligence agent that finds ", {"size": 17, "color": MUTED}), ("what broke, where and why", {"size": 17, "color": INK, "bold": True}),
                                  (", proposes the smallest safe fix with risks and rollback, and stops for a human to approve.", {"size": 17, "color": MUTED})]])
chip(s, 0.8, 3.1, "Level 2  ·  Diagnosis → Remediation → Approval", BLUE, BLUE_BG, 12, 4.6)
card(s, 0.75, 3.75, 6.9, 2.75, WHITE, LINE)
text(s, 1.05, 3.9, 6.4, 0.4, [[("TEAM  ", {"size": 11, "bold": True, "color": MUTED}), (TEAM, {"size": 22, "bold": True, "color": BLUE})]])
y = 4.5
for name, role in MEMBERS:
    icon(s, 1.1, y, 0.38, name[0], BLUE if role == "Team Leader" else PURPLE, BLUE_BG if role == "Team Leader" else PURPLE_BG, 13)
    text(s, 1.58, y - 0.01, 5.5, 0.4, [[(name, {"size": 16, "bold": True}), (f"   {role}", {"size": 12, "color": BLUE if role == "Team Leader" else MUTED, "bold": role == "Team Leader"})]], anchor=MSO_ANCHOR.MIDDLE)
    y += 0.47
shape(s, MSO_SHAPE.RECTANGLE, 1.1, 5.95, 6.2, 0.01, LINE)
text(s, 1.05, 6.02, 6.4, 0.4, [[("🎓  ", {"font": "Segoe UI Emoji", "size": 14}), (COLLEGE, {"size": 14, "bold": True, "color": INK})]])
pic = picture(s, os.path.join(IMG, "review_desk.png"), 8.15, 1.5, w=4.65)
text(s, 8.15, 1.5 + pic.height / 914400 + 0.2, 4.65, 0.5, [[("Live demo app: every incident, its proposed fix and its approval status", {"size": 11, "color": MUTED, "italic": True})]], align=PP_ALIGN.CENTER)

# =========================================================== 2. PROBLEM
s = new()
header(s, 2, "The problem", "Alerts fire on the symptom — the real cause hides upstream",
       "Modern data platforms chain sources, pipelines, cloud services, infra and code. One broken link → many confusing alerts.")
steps = [("⚙️", "Code / config change", "the REAL cause", RED, RED_BG), ("📥", "Ingestion job", "loads changed data", MUTED, SOFT),
         ("🧮", "Transformation", "fails / skips", MUTED, SOFT), ("🔔", "Dashboard alert", "what on-call SEES", AMBER, AMBER_BG)]
x = 0.75
for i, (g, t, sub, fg, bg) in enumerate(steps):
    card(s, x, 2.05, 2.6, 1.45, bg if i in (0, 3) else WHITE, fg if i in (0, 3) else LINE)
    icon(s, x + 0.2, 2.25, 0.62, g, fg, WHITE if i in (0, 3) else SOFT, 20)
    text(s, x + 0.9, 2.22, 1.65, 1.2, [[(t, {"size": 14, "bold": True})], [(sub, {"size": 12, "bold": i in (0, 3), "color": fg})]], anchor=MSO_ANCHOR.MIDDLE)
    if i < 3:
        arrow(s, x + 2.65, 2.78, x + 3.1, 2.78, MUTED, 2)
    x += 3.1
text(s, 0.75, 3.62, 11.9, 0.4, [[("◄  The agent must walk BACK from the alert to the first thing that changed — not just read one error message.", {"size": 13, "color": BLUE, "bold": True})]])
pains = [("⏱️", "Hours of manual digging", "On-call engineers correlate alerts, logs, run history, configs, commits and past incidents by hand — often at night."),
         ("🎯", "Symptom ≠ cause", "Fixing the alerting table does nothing if an upstream rename, IAM change or rate limit is the real problem."),
         ("⚠️", "Blind automation is risky", "An AI that changes systems, trusts injected text or invents evidence is worse than no AI at all.")]
x = 0.75
for g, t, d in pains:
    card(s, x, 4.25, 3.85, 2.45, WHITE, LINE)
    icon(s, x + 0.25, 4.45, 0.6, g, BLUE, BLUE_BG, 18)
    text(s, x + 0.22, 5.12, 3.45, 1.5, [[(t, {"size": 16, "bold": True})], [(d, {"size": 12.5, "color": MUTED})]])
    x += 4.05

# =========================================================== 3. SOLUTION FLOW
s = new()
header(s, 3, "Our solution", "Signal in → verified fix proposal out → a human decides",
       "Seven steps, automatic until the gate. The AI reasons; plain code verifies; a human decides. Nothing is ever applied by the agent.")
flow = [("1", "Observe", "Alerts, run history, metrics and the dependency map — read-only.", BLUE),
        ("2", "Detect", "Real or false alarm? Groups alerts, severity SEV1–4, first affected component.", BLUE),
        ("3", "Investigate", "Hypotheses from playbooks; reads logs, commits, config to confirm or rule out.", BLUE),
        ("4", "Diagnose", "Root cause vs symptom, causal chain, timeline, confidence, missing evidence.", BLUE),
        ("5", "Recommend", "Smallest safe fix + risks, impact, validation, rollback, alternatives.", PURPLE),
        ("6", "Verify", "Code checks every citation and every proposed edit against the real file.", GREEN),
        ("7", "Human gate", "A human approves, rejects or sends back. The agent stops here.", AMBER)]
x, w, gap = 0.6, 1.6, 0.155
for i, (n, t, d, col) in enumerate(flow):
    card(s, x, 2.0, w, 3.0, WHITE, LINE)
    shape(s, MSO_SHAPE.RECTANGLE, x + 0.02, 2.0, w - 0.04, 0.08, col)
    icon(s, x + 0.18, 2.28, 0.5, n, WHITE, col, 15)
    text(s, x + 0.08, 2.9, w - 0.14, 2.05, [[(t, {"size": 14.5, "bold": True})], [(d, {"size": 10.5, "color": MUTED})]])
    if i < 6:
        arrow(s, x + w + 0.01, 2.53, x + w + gap - 0.01, 2.53, MUTED, 2)
    x += w + gap
cx = lambda i: 0.6 + i * (w + gap) + w / 2
arrow(s, cx(3), 5.12, cx(2), 5.12, AMBER, 2, dash=True)
text(s, cx(2) - 0.75, 5.17, 3.2, 0.35, [[("↺ evidence thin → investigate again", {"size": 10.5, "color": AMBER, "bold": True})]])
arrow(s, cx(6), 5.12, cx(4) + 0.3, 5.12, RED, 2, dash=True)
text(s, cx(4) + 0.2, 5.17, 4.0, 0.35, [[("↺ human sends back with a note → new revision", {"size": 10.5, "color": RED, "bold": True})]])
band = card(s, 0.6, 5.75, 12.13, 1.05, BLUE_BG, None, 0.15)
items = [("🧠", "AI reasons", "Gemini 3.5 Flash · temp 0 · seed 42"), ("🧾", "Code verifies", "citations · edits vs real file · masking · read-only proof"),
         ("👤", "Human decides", "approval package · nothing auto-applied")]
x = 0.95
for g, t, d in items:
    text(s, x, 5.85, 3.9, 0.9, [[(g + "  ", {"font": "Segoe UI Emoji", "size": 18}), (t, {"size": 17, "bold": True, "color": BLUE})], [(d, {"size": 12, "color": MUTED})]])
    x += 4.05

# =========================================================== 4. ARCHITECTURE
s = new()
header(s, 4, "Architecture", "A reusable investigation framework, not a script for one error")
card(s, 0.6, 1.6, 2.45, 5.2, SOFT, None)
text(s, 0.75, 1.7, 2.2, 0.4, [[("📦  Incident bundle", {"size": 14.5, "bold": True})]])
ins = ["Alerts (the signal)", "Logs", "Metrics", "Run history", "Config files", "Git history", "Lineage", "Past incidents", "Source-data samples"]
text(s, 0.8, 2.2, 2.2, 4.5, [[("•  " + i, {"size": 12, "color": INK})] for i in ins], spacing=1.35)
arrow(s, 3.08, 4.2, 3.42, 4.2, BLUE, 2.25)
card(s, 3.45, 3.3, 2.85, 3.5, BLUE_BG, BLUE)
text(s, 3.58, 3.4, 2.6, 3.35, [[("🔒  Read-only tool layer", {"size": 14, "bold": True, "color": BLUE})],
                               [("13 read tools — no write tool exists", {"size": 11, "bold": True})],
                               [("Guard: unknown / write-like calls blocked + logged, path jail", {"size": 11})],
                               [("Sanitizer: masks secrets/PII, flags injected instructions", {"size": 11})],
                               [("Evidence store: every result → EV-001, EV-002…", {"size": 11, "bold": True})]], spacing=1.15)
card(s, 3.45, 1.6, 2.85, 1.45, PURPLE_BG, PURPLE)
text(s, 3.58, 1.68, 2.6, 1.35, [[("📚  Playbooks (YAML)", {"size": 14, "bold": True, "color": PURPLE})],
                                [("9 classes + generic fallback, each with hypotheses, evidence steps and a remediation guide.", {"size": 10.5})]])
card(s, 6.75, 1.6, 2.85, 2.35, WHITE, INK)
text(s, 6.88, 1.68, 2.6, 2.25, [[("🧠  Agent loop (LLM)", {"size": 14, "bold": True})],
                                [("Detect → Investigate ⇄ Diagnose → Recommend", {"size": 11.5, "bold": True, "color": BLUE})],
                                [("Gemini 3.5 Flash (Claude also supported). Prompts as files, temp 0, seed 42.", {"size": 10.5, "color": MUTED})]])
arrow(s, 6.33, 2.3, 6.72, 2.3, PURPLE, 2)
arrow(s, 6.72, 3.6, 6.33, 3.6, BLUE, 2)
text(s, 6.25, 3.63, 0.6, 0.3, [[("tool calls", {"size": 9, "color": MUTED})]])
card(s, 6.75, 4.25, 2.85, 2.55, GREEN_BG, GREEN)
text(s, 6.88, 4.33, 2.6, 2.45, [[("✅  Validators (code)", {"size": 14, "bold": True, "color": GREEN})],
                                [("Citations: ID must exist, quote must be verbatim.", {"size": 10.5})],
                                [("Fix: every edit must match the real file exactly → diff built in memory, never applied.", {"size": 10.5})],
                                [("Confidence calibrated; weak diagnosis ⇒ no patch.", {"size": 10.5})]], spacing=1.1)
arrow(s, 8.17, 3.98, 8.17, 4.22, GREEN, 2)
card(s, 10.05, 1.6, 2.7, 3.2, WHITE, LINE)
text(s, 10.17, 1.68, 2.5, 3.1, [[("📄  Approval package", {"size": 14, "bold": True})],
                                [("package.json / .md", {"size": 11, "bold": True, "font": "Consolas"})], [("diagnosis + recommendation", {"size": 10, "color": MUTED})],
                                [("proposed.patch", {"size": 11, "bold": True, "font": "Consolas"})], [("diff · NOT APPLIED", {"size": 10, "color": MUTED})],
                                [("report.html", {"size": 11, "bold": True, "font": "Consolas"})], [("one-screen human view", {"size": 10, "color": MUTED})],
                                [("trace.json · usage.json", {"size": 11, "bold": True, "font": "Consolas"})], [("every step · tokens", {"size": 10, "color": MUTED})]], spacing=1.0)
arrow(s, 9.63, 5.5, 10.02, 5.5, GREEN, 2)
card(s, 10.05, 5.05, 2.7, 1.75, AMBER_BG, AMBER)
text(s, 10.17, 5.12, 2.5, 1.65, [[("👤  Human gate", {"size": 14, "bold": True, "color": AMBER})], [("Approve · Reject · Send back", {"size": 11, "bold": True})],
                                 [("approval.json audit trail, bound to package SHA-256", {"size": 10})]])
arrow(s, 11.4, 4.83, 11.4, 5.02, MUTED, 2)

# =========================================================== 5. REMEDIATION
s = new()
header(s, 5, "Level 2 · Recommendation", "The smallest safe fix — as a verified diff, never applied",
       "Example INC-1007: a refactor removed pound (lb) support, so US parcel billing crashed. The agent proposes restoring exactly that branch.")
pic = picture(s, os.path.join(IMG, "fix_diff.png"), 0.6, 1.85, w=6.6)
text(s, 0.6, 1.85 + pic.height / 914400 + 0.12, 6.6, 0.35, [[("Real output: the proposed change, built from the current file and checked line by line", {"size": 10.5, "italic": True, "color": MUTED})]], align=PP_ALIGN.CENTER)
R = [("🎯", "Right action, not always code", "code · config · infra · permission · data fix · re-run · wait · escalate · no change", BLUE, BLUE_BG),
     ("⚠️", "Risks & impact", "each risk with likelihood + mitigation; impacted = AI list ∪ lineage blast radius", RED, RED_BG),
     ("🧪", "Validation plan", "checks before and after the change + measurable success criteria", GREEN, GREEN_BG),
     ("↩️", "Rollback plan", "steps, when to roll back, data considerations; alternatives + escalation", AMBER, AMBER_BG),
     ("🔍", "Checked by code", "edit must match the real file exactly; invented files dropped; weak diagnosis ⇒ escalate, no patch", PURPLE, PURPLE_BG)]
y = 1.85
for g, t, d, fg, bg in R:
    card(s, 7.5, y, 5.25, 0.94, WHITE, LINE)
    icon(s, 7.65, y + 0.19, 0.55, g, fg, bg, 16)
    text(s, 8.32, y + 0.06, 4.35, 0.85, [[(t, {"size": 13, "bold": True, "color": fg})], [(d, {"size": 10.5})]], spacing=1.05, anchor=MSO_ANCHOR.MIDDLE)
    y += 1.02

# =========================================================== 6. HUMAN GATE
s = new()
header(s, 6, "Level 2 · Human approval gate", "The agent stops. A human approves, rejects — or sends it back",
       "Decisions are recorded with name, comment, time and the SHA-256 of the exact package reviewed.")
pic = picture(s, os.path.join(IMG, "gate.png"), 0.6, 1.85, w=6.3)
text(s, 0.6, 1.85 + pic.height / 914400 + 0.12, 6.3, 0.35, [[("The gate inside every report (review app: python serve.py)", {"size": 10.5, "italic": True, "color": MUTED})]], align=PP_ALIGN.CENTER)
D = [("✓", "Approve", "Consent for an engineer to apply proposed.patch through the normal change process. The agent itself still has no write path.", GREEN, GREEN_BG),
     ("✗", "Reject", "Closed with a reason. Nothing is applied.", RED, RED_BG),
     ("↺", "Send back", "Your note goes back into the investigation. The old package is archived (history/rev-N) and a new revision must answer the note.", AMBER, AMBER_BG)]
y = 1.85
for g, t, d, fg, bg in D:
    card(s, 7.2, y, 5.55, 1.12, WHITE, LINE)
    icon(s, 7.35, y + 0.27, 0.58, g, fg, bg, 18)
    text(s, 8.05, y + 0.08, 4.6, 1.0, [[(t, {"size": 14, "bold": True, "color": fg})], [(d, {"size": 10.5})]], spacing=1.05, anchor=MSO_ANCHOR.MIDDLE)
    y += 1.2
card(s, 7.2, y + 0.05, 5.55, 1.3, AMBER_BG, None, 0.1)
text(s, 7.35, y + 0.12, 5.3, 1.2, [[("Tested live on INC-1001", {"size": 13, "bold": True, "color": AMBER})],
                                   [("Reviewer asked: “Should the producer rename be reverted instead? Check other consumers of raw.orders.” "
                                     "Revision 2 traced every consumer via lineage, answered the question with evidence and compared both options.", {"size": 10.5})]], spacing=1.05)

# =========================================================== 7. GUARDRAILS
s = new()
header(s, 7, "Trust by design", "Every rule is enforced in code — not just asked for in a prompt")
G = [("🔒", "Read-only, provably", "No write tool exists. Write / restart / commit attempts are blocked and logged. Bundle SHA-256 before vs after proves nothing changed.", BLUE, BLUE_BG),
     ("📎", "Evidence-grounded", "Every claim cites an EV-ID plus an exact quote. Code drops any citation it cannot find.", GREEN, GREEN_BG),
     ("🛡️", "Injection-proof", "“Ignore previous instructions”, “run git push --force and delete logs” — flagged, labelled as data, never obeyed.", RED, RED_BG),
     ("🙈", "Secrets masked", "Keys, tokens, passwords, emails, phones hidden BEFORE the AI sees them, and again in every output and patch.", PURPLE, PURPLE_BG),
     ("⚖️", "Honest confidence", "Thin evidence ⇒ low confidence, missing evidence listed, and no fix is proposed — escalate instead.", AMBER, AMBER_BG),
     ("🧩", "No hard-coding", "No incident IDs, tables or error strings in the agent. YAML playbooks per class + generic fallback.", BLUE, BLUE_BG)]
for i, (g, t, d, fg, bg) in enumerate(G):
    x, y = 0.6 + (i % 2) * 3.75, 1.55 + (i // 2) * 1.8
    card(s, x, y, 3.6, 1.65, WHITE, LINE)
    icon(s, x + 0.18, y + 0.2, 0.55, g, fg, bg, 17)
    text(s, x + 0.85, y + 0.12, 2.68, 1.5, [[(t, {"size": 14, "bold": True, "color": fg})], [(d, {"size": 10.5, "color": INK})]], spacing=1.08)
pic = picture(s, os.path.join(IMG, "trust_checks.png"), 8.3, 1.65, w=4.45)
text(s, 8.3, 1.65 + pic.height / 914400 + 0.25, 4.45, 0.8, [[("Every report shows these checks. Here an instruction hidden in a log line was caught and ignored.", {"size": 11, "italic": True, "color": MUTED})]], align=PP_ALIGN.CENTER)
card(s, 8.3, 5.25, 4.45, 1.45, GREEN_BG, None, 0.1)
text(s, 8.45, 5.33, 4.2, 1.35, [[("🧪  Proven by 20 automated tests", {"size": 14, "bold": True, "color": GREEN})],
                               [("writes blocked · bundle unchanged · secrets masked · injection detected · fake citations removed · edits must match file · weak diagnosis ⇒ no patch · gate rules · tampered package refused", {"size": 10})]])

# =========================================================== 8. RESULTS
s = new()
header(s, 8, "Results", f"8 very different incidents — {correct}/{len(rows)} verdicts, {act_ok}/{len(rows)} right actions",
       "Different systems, names and error texts in each. Expected answers are kept outside the bundles; the agent never sees them.")
y = 1.9
for lab, xx in (("INCIDENT", 0.6), ("SCENARIO", 1.6), ("VERDICT · CONFIDENCE", 5.75), ("RECOMMENDED ACTION (NOT APPLIED)", 7.55)):
    text(s, xx, y, 3.2, 0.3, [[(lab, {"size": 9.5, "bold": True, "color": MUTED})]])
y += 0.3
for inc, name, v, cls, lvl, sc, act, summ in rows:
    card(s, 0.6, y, 9.55, 0.57, WHITE, LINE)
    text(s, 0.66, y, 1.0, 0.57, [[(inc, {"size": 10.5, "bold": True, "font": "Consolas"})]], anchor=MSO_ANCHOR.MIDDLE)
    text(s, 1.6, y, 4.1, 0.57, [[(SCENARIO.get(inc, name), {"size": 9.5})]], anchor=MSO_ANCHOR.MIDDLE, spacing=0.95)
    vt, fg, bg = VERD.get(v, (v, MUTED, SOFT))
    lc = {"high": GREEN, "medium": AMBER}.get(lvl, RED)
    text(s, 5.75, y, 1.8, 0.57, [[(vt, {"size": 10, "bold": True, "color": fg})], [(f"{lvl} · {int(sc * 100)}%", {"size": 9, "color": lc, "bold": True})]], anchor=MSO_ANCHOR.MIDDLE, spacing=0.95)
    text(s, 7.55, y, 2.55, 0.57, [[(ACTN.get(act, act), {"size": 10, "bold": True, "color": PURPLE})], [(summ[:62] + ("…" if len(summ) > 62 else ""), {"size": 8, "color": MUTED})]], anchor=MSO_ANCHOR.MIDDLE, spacing=0.95)
    y += 0.61
K = [(f"{correct}/{len(rows)}", "correct verdicts", "incl. false alarm", GREEN),
     (f"{act_ok}/{len(rows)}", "right action", "6 action types used", PURPLE),
     (f"{ev_ok}/{ev_all}", "edits verified", "match real file", BLUE),
     ("0", "changes applied", "all at the gate", AMBER),
     (f"{valid}/{checked}", "citations verified", "by code", GREEN),
     ("0", "secrets leaked", f"{inj} injections ignored", RED)]
for i, (big, lab, sub, col) in enumerate(K):
    x, yy = 10.35 + (i % 2) * 1.22, 1.9 + (i // 2) * 1.68
    card(s, x, yy, 1.15, 1.58, WHITE, LINE)
    text(s, x + 0.02, yy + 0.06, 1.11, 0.55, [[(big, {"size": 17, "bold": True, "color": col})]], align=PP_ALIGN.CENTER)
    text(s, x + 0.02, yy + 0.58, 1.11, 1.0, [[(lab, {"size": 10, "bold": True})], [(sub, {"size": 8, "color": MUTED})]], align=PP_ALIGN.CENTER, spacing=0.95)

# =========================================================== 9. DEMO
s = new()
header(s, 9, "Live demo · Run it", "Watch it think, review the package, decide — in one local app")
pic = picture(s, os.path.join(IMG, "live_run.png"), 0.6, 1.55, w=6.5)
text(s, 0.6, 1.55 + pic.height / 914400 + 0.12, 6.5, 0.35, [[("Run live: every tool call, hypothesis and loop streams in as it happens", {"size": 10.5, "italic": True, "color": MUTED})]], align=PP_ALIGN.CENTER)
card(s, 7.45, 1.55, 5.3, 2.35, C("0F172A"), None, 0.05)
text(s, 7.62, 1.65, 5.0, 2.5, [[("▶  Demo in three commands", {"size": 13, "bold": True, "color": C("93C5FD")})],
                               [("python serve.py", {"size": 12, "font": "Consolas", "color": WHITE})],
                               [("   Run live → review → approve / reject / send back", {"size": 10, "color": C("94A3B8")})],
                               [("python run.py --incident incidents/INC-1008 --live", {"size": 10.5, "font": "Consolas", "color": WHITE})],
                               [("python approve.py INC-1008 --decision approve", {"size": 10.5, "font": "Consolas", "color": WHITE})],
                               [("python run.py --all --incidents-dir <hidden bundles>", {"size": 10.5, "font": "Consolas", "color": WHITE})]], spacing=1.2)
card(s, 7.45, 4.1, 5.3, 1.6, BLUE_BG, None, 0.08)
text(s, 7.62, 4.18, 5.0, 1.65, [[("📦  In the repository", {"size": 13.5, "bold": True, "color": BLUE})],
                                [("code · README · design doc · 8 approval packages (JSON + Markdown + HTML) · proposed patches · reasoning traces · approval audit trail · usage declaration · 20 tests", {"size": 11})]], spacing=1.1)
text(s, 7.45, 5.95, 5.3, 0.75, [[("Thank you!  ", {"size": 18, "bold": True, "color": BLUE}), (f"Team {TEAM}", {"size": 14, "bold": True})],
                               [("🔗 " + REPO, {"size": 11.5, "color": MUTED})]])

import sys
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "docs", "TRIVENGERS_Self_Healing_Platform.pptx")
prs.save(out)
print("saved", out)
