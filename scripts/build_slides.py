"""build_slides.py - builds the 7-slide Level 2 deck (white theme) with python-pptx (MIT).
Images in docs/img/ are real screenshots of the running website (headless browser).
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
SITE = "self-healing-agent-9h3o.onrender.com"

C = lambda h: RGBColor.from_string(h)
INK, MUTED, LINE, SOFT = C("0F172A"), C("64748B"), C("E2E8F0"), C("F1F5F9")
BLUE, BLUE_BG, GREEN, GREEN_BG = C("2563EB"), C("EFF6FF"), C("15803D"), C("F0FDF4")
RED, RED_BG, AMBER, AMBER_BG, WHITE, PURPLE, PURPLE_BG = C("B91C1C"), C("FEF2F2"), C("B45309"), C("FFFBEB"), C("FFFFFF"), C("6D28D9"), C("F5F3FF")
FONT = "Segoe UI"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
TOTAL = 7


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
    text(s, 0.6, 0.32, 9, 0.3, [[(tag.upper(), {"size": 13, "bold": True, "color": BLUE})]])
    text(s, 0.6, 0.62, 12.2, 0.75, [[(title, {"size": 32, "bold": True})]])
    if sub:
        text(s, 0.6, 1.33, 12.2, 0.45, [[(sub, {"size": 17, "color": MUTED})]])
    shape(s, MSO_SHAPE.RECTANGLE, 0, 7.08, 13.333, 0.42, SOFT)
    text(s, 0.6, 7.12, 9, 0.3, [[(f"Team {TEAM}", {"bold": True, "size": 12, "color": INK}), ("   ·   Self-Healing Platform   ·   " + SITE, {"size": 12, "color": MUTED})]])
    text(s, 11.6, 7.12, 1.15, 0.3, [[(f"{n} / {TOTAL}", {"size": 12, "color": MUTED})]], align=PP_ALIGN.RIGHT)


def new():
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid(); s.background.fill.fore_color.rgb = WHITE
    return s



def box(s, x, y, w, h, title, sub, fg, bg, glyph=None, tsize=18, ssize=14):
    card(s, x, y, w, h, bg, fg, 0.08)
    ox = 0
    if glyph:
        icon(s, x + 0.12, y + 0.17, 0.45, glyph, WHITE, fg, 13); ox = 0.5
    text(s, x + 0.12 + ox, y + 0.2, w - 0.25 - ox, 0.5, [[(title, {"size": tsize, "bold": True, "color": fg})]])
    text(s, x + 0.12, y + 0.78, w - 0.24, h - 0.85, [[(sub, {"size": ssize, "color": INK})]], spacing=1.05)


P = lambda f: os.path.join(IMG, f)

# ================================================================ 1. title
s = new()
shape(s, MSO_SHAPE.RECTANGLE, 0, 0, 13.333, 0.12, BLUE)
chip(s, 0.7, 0.7, "IITM FedEx SMART Center Hackathon · Shaastra 2027", BLUE, BLUE_BG, 13)
chip(s, 0.7, 1.12, "LEVEL 2 · COMPLETE SOLUTION", PURPLE, PURPLE_BG, 13, w=3.4)
text(s, 0.65, 1.6, 6.6, 0.9, [[("Self-Healing Platform", {"size": 38, "bold": True})]])
text(s, 0.7, 2.55, 6.1, 1.5, [[("An AI agent that investigates data-platform incidents, finds the ", {"size": 19, "color": MUTED}),
                              ("root cause with evidence", {"size": 19, "bold": True}), (", proposes a ", {"size": 19, "color": MUTED}),
                              ("safe fix", {"size": 19, "bold": True}), (" — and ", {"size": 19, "color": MUTED}),
                              ("stops for human approval.", {"size": 19, "bold": True, "color": BLUE})]], spacing=1.15)
card(s, 0.7, 4.15, 6.0, 1.75, SOFT, None, 0.06)
text(s, 0.9, 4.25, 5.7, 1.7, [[("Team TRIVENGERS", {"size": 22, "bold": True, "color": BLUE})],
                             [("Siva Balan S (Team Leader)  ·  Shabari Raj Kumar S  ·  Shailesh M", {"size": 15, "bold": True})],
                             [(COLLEGE, {"size": 15, "color": MUTED})]], spacing=1.3)
text(s, 0.7, 6.1, 6.4, 0.9, [[("🌐  " + SITE, {"size": 16, "bold": True, "color": BLUE})],
                             [("💻  " + REPO, {"size": 16, "bold": True})]], spacing=1.25)
picture(s, P("web_home.png"), 7.15, 1.35, w=5.6)
text(s, 7.15, 5.4, 5.6, 0.4, [[("Live website — runs the agent in real time", {"size": 14, "color": MUTED, "italic": True})]], align=PP_ALIGN.CENTER)

# ================================================================ 2. problem -> solution + flow
s = new()
header(s, 2, "Problem & solution", "One alert → a verified fix, with a human in control")
for x, fg, bg, head, pts in [(0.6, RED, RED_BG, "😓  The problem", ["One alert — evidence spread across logs, metrics, runs, config, git, lineage",
                                                                    "Engineers dig manually for hours: what broke, where, why?", "A rushed fix can make it worse"]),
                             (6.85, GREEN, GREEN_BG, "✅  Our solution", ["AI agent investigates read-only and cites evidence for every claim",
                                                                         "Recommends the smallest safe fix with risks, validation & rollback", "A human approves — nothing is ever auto-applied"])]:
    card(s, x, 1.6, 5.9, 2.5, bg, None, 0.06)
    text(s, x + 0.25, 1.72, 5.45, 2.35, [[(head, {"size": 21, "bold": True, "color": fg})]] + [[("• " + p, {"size": 16})] for p in pts], spacing=1.2)
steps = [("Observe", "👁"), ("Detect", "🚨"), ("Investigate", "🔎"), ("Diagnose", "🧠"), ("Validate", "✔"), ("Recommend", "🛠"), ("Human gate", "👤")]
w, g = 1.58, 0.205
for i, (n, gl) in enumerate(steps):
    x = 0.6 + i * (w + g)
    fg, bg = (AMBER, AMBER_BG) if i == 6 else (GREEN, GREEN_BG) if i == 4 else (PURPLE, PURPLE_BG) if i == 5 else (BLUE, BLUE_BG)
    card(s, x, 4.45, w, 1.45, bg, fg, 0.1)
    icon(s, x + w / 2 - 0.3, 4.58, 0.6, gl, WHITE, fg, 16)
    text(s, x, 5.27, w, 0.5, [[(f"{i + 1}. {n}", {"size": 14, "bold": True, "color": fg})]], align=PP_ALIGN.CENTER)
    if i < 6:
        arrow(s, x + w + 0.01, 5.17, x + w + g - 0.01, 5.17, INK, 2)
text(s, 0.6, 6.15, 12.2, 0.6, [[("AI reasons", {"size": 17, "bold": True, "color": BLUE}), ("  ·  ", {"size": 17}),
                               ("plain code verifies", {"size": 17, "bold": True, "color": GREEN}), ("  ·  ", {"size": 17}),
                               ("a human decides.", {"size": 17, "bold": True, "color": AMBER}),
                               ("   Send back with a note → the agent re-investigates.", {"size": 17, "color": MUTED})]], align=PP_ALIGN.CENTER)

# ================================================================ 3. architecture
s = new()
header(s, 3, "Architecture", "How the agent is built")
bw, bh, xs = 2.8, 1.7, [0.6, 3.73, 6.86, 9.99]
row1 = [("Incident bundle", "alerts · logs · metrics · runs · config · lineage · git · past incidents", BLUE, BLUE_BG, "📦"),
        ("Sanitizer", "masks secrets & personal data · flags injected instructions", RED, RED_BG, "🛡"),
        ("Agent loop", "Gemini + 13 read-only tools + playbooks · loops until evidence is enough", PURPLE, PURPLE_BG, "🧠"),
        ("Evidence store", "every tool result saved as EV-### with a fingerprint", BLUE, BLUE_BG, "🧾")]
for x, (t, d, fg, bg, gl) in zip(xs, row1):
    box(s, x, 1.55, bw, bh, t, d, fg, bg, gl, 16, 13.5)
for i in range(3):
    arrow(s, xs[i] + bw + 0.02, 2.4, xs[i + 1] - 0.02, 2.4, INK, 2.25)
r2 = 3.95
row2 = [(xs[3], "Code validators", "checks every citation · fix edits must match the real file · sets confidence", GREEN, GREEN_BG, "✔"),
        (xs[2], "Approval package", "root cause · fix diff (NOT APPLIED) · risks · impact · validation · rollback", PURPLE, PURPLE_BG, "📄"),
        (xs[1], "Human gate", "Approve  ·  Reject  ·  Send back with a note", AMBER, AMBER_BG, "👤"),
        (xs[0], "Outputs", "report · package · proposed.patch · trace · decision record · usage", INK, SOFT, "📁")]
for x, t, d, fg, bg, gl in row2:
    box(s, x, r2, bw, bh, t, d, fg, bg, gl, 16, 13.5)
arrow(s, xs[3] + bw / 2, 1.55 + bh + 0.02, xs[3] + bw / 2, r2 - 0.02, INK, 2.25)
for a, b in [(3, 2), (2, 1), (1, 0)]:
    arrow(s, xs[a] - 0.02, r2 + 0.85, xs[b] + bw + 0.02, r2 + 0.85, INK, 2.25)
arrow(s, xs[1] + bw - 0.3, r2 - 0.02, xs[2] + 0.3, 1.55 + bh + 0.02, AMBER, 2.25, dash=True)
text(s, 3.9, 3.28, 3.2, 0.4, [[("↺ send back → re-investigate", {"size": 13, "bold": True, "color": AMBER})]])
card(s, 0.6, 5.95, 12.15, 0.9, SOFT, None, 0.1)
text(s, 0.8, 5.98, 11.8, 0.85, [[("Tech:  ", {"size": 15, "bold": True}),
                                 ("Python 3.13  ·  Gemini 3.5 Flash (temperature 0, seed 42, JSON mode) + fallback model  ·  YAML playbooks  ·  "
                                  "web review app  ·  Docker  ·  hosted on Render", {"size": 15})]], anchor=MSO_ANCHOR.MIDDLE)

# ================================================================ 4. recommendation & approval package
s = new()
header(s, 4, "Level 2 · Remediation", "Recommendation & approval package")
items = [("🛠", "Fix as a diff", "checked against the real file · marked NOT APPLIED", PURPLE),
         ("⚠", "Risks", "what could go wrong + how to reduce it", RED),
         ("🎯", "Impact", "components affected (from the dependency map)", BLUE),
         ("🧪", "Validation plan", "checks before & after · success criteria", GREEN),
         ("↩", "Rollback plan", "steps to undo · when to roll back", AMBER),
         ("🤔", "Not always a code fix", "wait · escalate · no change — when evidence says so", INK)]
for i, (gl, t, d, fg) in enumerate(items):
    y = 1.6 + i * 0.88
    icon(s, 0.6, y, 0.62, gl, WHITE, fg, 16)
    text(s, 1.38, y - 0.07, 4.9, 0.9, [[(t, {"size": 18, "bold": True, "color": fg})], [(d, {"size": 14, "color": MUTED})]], spacing=1.0)
picture(s, P("fix_diff.png"), 6.5, 1.55, w=6.25)
for j, (lab, fg, bg) in enumerate([("✓  Approve", GREEN, GREEN_BG), ("✗  Reject", RED, RED_BG), ("↺  Send back", AMBER, AMBER_BG)]):
    card(s, 6.5 + j * 2.12, 5.4, 1.98, 0.6, bg, fg, 0.3)
    text(s, 6.5 + j * 2.12, 5.4, 1.98, 0.6, [[(lab, {"size": 17, "bold": True, "color": fg})]], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
text(s, 6.5, 6.1, 6.3, 0.9, [[("The agent stops here. ", {"size": 15, "bold": True}),
                             ("Each decision is recorded with reviewer, comment and time, tied to the exact package reviewed.", {"size": 15, "color": MUTED})]], spacing=1.1)

# ================================================================ 5. trust
s = new()
header(s, 5, "Safety & trust", "Rules enforced in code — not just in prompts")
tiles = [("🔒", "Read-only", "No write tool exists. Other actions are blocked and logged. A fingerprint proves nothing changed.", BLUE, BLUE_BG),
         ("🧾", "Evidence-grounded", "Every claim cites an evidence ID and an exact quote. Fake citations are dropped.", GREEN, GREEN_BG),
         ("📉", "Honest confidence", "Weak evidence → low confidence → escalate, no fix proposed.", AMBER, AMBER_BG),
         ("🙈", "Secrets masked", "Keys, passwords, emails and phones are hidden before the AI sees anything.", PURPLE, PURPLE_BG),
         ("🛡", "Injection-proof", "Text in logs or commits that tries to command the AI is flagged and ignored.", RED, RED_BG),
         ("👤", "Human in control", "Nothing is applied. Approve, reject or send back — always a human.", INK, SOFT)]
for i, (gl, t, d, fg, bg) in enumerate(tiles):
    x, y = 0.6 + (i % 3) * 4.1, 1.65 + (i // 3) * 2.65
    card(s, x, y, 3.95, 2.4, bg, None, 0.06)
    icon(s, x + 0.25, y + 0.25, 0.7, gl, WHITE, fg, 19)
    text(s, x + 1.1, y + 0.33, 2.8, 0.6, [[(t, {"size": 20, "bold": True, "color": fg})]])
    text(s, x + 0.25, y + 1.1, 3.5, 1.25, [[(d, {"size": 15.5})]], spacing=1.1)

# ================================================================ 6. results
s = new()
header(s, 6, "Results", "8 practice incidents — all correct, nothing applied")
kpis = [("8/8", "verdict correct", GREEN), ("8/8", "root cause correct", GREEN), ("8/8", "right action", GREEN), ("0", "secrets leaked", BLUE), ("0", "changes applied", BLUE)]
for i, (v, l, fg) in enumerate(kpis):
    x = 0.6 + i * 2.47
    card(s, x, 1.5, 2.3, 1.2, SOFT, None, 0.1)
    text(s, x, 1.52, 2.3, 0.65, [[(v, {"size": 32, "bold": True, "color": fg})]], align=PP_ALIGN.CENTER)
    text(s, x, 2.17, 2.3, 0.4, [[(l, {"size": 15, "color": MUTED})]], align=PP_ALIGN.CENTER)
rows = [("INC-1001", "Upstream column renamed (customer_id → cust_id)", "Code fix", "95%"),
        ("INC-1002", "Terraform change removed a dataset permission", "Infra fix", "95%"),
        ("INC-1003", "Workers raised 4 → 16, hit the API rate limit", "Config fix", "95%"),
        ("INC-1004", "Holiday volume drop — a false alarm", "No change", "95%"),
        ("INC-1005", "Executor logs missing — not enough evidence", "Escalate", "40%"),
        ("INC-1006", "Cloud BigQuery regional outage", "Wait & re-run", "70%"),
        ("INC-1007", "Code refactor dropped the 'lb' weight unit", "Code fix", "95%"),
        ("INC-1008", "Schedule changed daily → weekly by mistake", "Config fix", "70%")]
tb = s.shapes.add_table(len(rows) + 1, 4, Inches(0.6), Inches(2.9), Inches(12.15), Inches(4.0)).table
for j, wd in enumerate([1.65, 6.8, 2.2, 1.5]):
    tb.columns[j].width = Inches(wd)
for i, r in enumerate([("Incident", "Root cause found by the agent", "Recommended", "Confidence")] + rows):
    for j, v in enumerate(r):
        c = tb.cell(i, j); c.text = v
        c.fill.solid(); c.fill.fore_color.rgb = BLUE if i == 0 else (WHITE if i % 2 else SOFT)
        c.margin_top = c.margin_bottom = Inches(0.03)
        for p in c.text_frame.paragraphs:
            for run in p.runs:
                run.font.size = Pt(15); run.font.name = FONT; run.font.bold = (i == 0 or j == 0)
                run.font.color.rgb = WHITE if i == 0 else INK

# ================================================================ 7. live demo + links
s = new()
header(s, 7, "Live demo", "See it run — real Gemini calls, live in the browser")
picture(s, P("web_live_running.png"), 0.6, 1.6, w=6.6)
text(s, 7.6, 1.5, 5.2, 2.9, [[("How the demo goes", {"size": 21, "bold": True})],
                             [("1.  Pick an incident → ▶ Run live", {"size": 17})],
                             [("2.  Watch the 7 steps, evidence & hypotheses", {"size": 17})],
                             [("3.  Open the approval package", {"size": 17})],
                             [("4.  Approve, reject or send back", {"size": 17})]], spacing=1.35)
card(s, 7.6, 4.3, 5.15, 1.55, BLUE_BG, BLUE, 0.08)
text(s, 7.75, 4.38, 4.95, 1.45, [[("🌐  Live website", {"size": 15, "bold": True, "color": BLUE})], [(SITE, {"size": 15, "bold": True})],
                                 [("💻  " + REPO, {"size": 13, "bold": True})]], spacing=1.2)
text(s, 7.6, 6.05, 5.2, 0.8, [[("Thank you!  ", {"size": 28, "bold": True, "color": BLUE}), (f"Team {TEAM}", {"size": 20, "bold": True})]], anchor=MSO_ANCHOR.MIDDLE)

import sys
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "docs", "TRIVENGERS_Level2_Presentation.pptx")
prs.save(out)
print("saved", out)
