"""
approval.py - the mandatory HUMAN APPROVAL GATE.

The agent always stops at status AWAITING_HUMAN_REVIEW. Only a human can record a decision:
  approve   -> APPROVED: the proposed change may now be applied by an engineer through the normal
               change process. The agent itself STILL applies nothing (no write tools exist).
  reject    -> REJECTED: closed, reason recorded.
  send_back -> SENT_BACK: the reviewer's note is fed back into a NEW investigation (send-back loop);
               the previous package is archived in history/rev-N/ and a new revision is produced.

Every decision is appended to approval.json (audit trail) together with the SHA-256 of the exact
package that was reviewed, so a decision can never silently apply to a different package.
Decisions only write inside output/ - never to the incident bundle or any investigated system.
"""
import hashlib
import json
import os
import shutil
import time

from .sanitizer import mask

DECISIONS = {"approve": "APPROVED", "reject": "REJECTED", "send_back": "SENT_BACK"}
ALIASES = {"approved": "approve", "reject": "reject", "rejected": "reject", "send-back": "send_back",
           "sendback": "send_back", "send_back_for_more_investigation": "send_back", "more": "send_back"}
OUTPUT_FILES = ("package.json", "package.md", "report.html", "trace.json", "usage.json", "proposed.patch")


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def package_sha(out_dir):
    with open(os.path.join(out_dir, "package.json"), "rb") as fh:   # line endings normalised (git may convert them)
        return hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()


def load(out_dir):
    p = os.path.join(out_dir, "approval.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    return None


def _save(out_dir, state):
    with open(os.path.join(out_dir, "approval.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(state, fh, indent=2, ensure_ascii=False)


def open_gate(out_dir, incident_id, revision):
    """Called after every package is written: (re)opens the gate for the new revision, keeps history."""
    prev = load(out_dir) or {}
    state = {
        "incident_id": incident_id,
        "revision": revision,
        "status": "AWAITING_HUMAN_REVIEW",
        "package_sha256": package_sha(out_dir),
        "applied": False,
        "allowed_decisions": list(DECISIONS),
        "decisions": prev.get("decisions", []),
        "note": "The agent stopped here. Nothing has been applied. A human must approve, reject or send back.",
    }
    _save(out_dir, state)
    return state


def record(out_dir, decision, reviewer, comment=""):
    """Record a human decision. Returns the new state. Raises ValueError on invalid input."""
    decision = ALIASES.get(str(decision).strip().lower(), str(decision).strip().lower())
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {list(DECISIONS)}")
    reviewer = mask(str(reviewer or "").strip())[0][:80]
    comment = mask(str(comment or "").strip())[0][:2000]
    if not reviewer:
        raise ValueError("reviewer name is required (accountability)")
    if decision in ("reject", "send_back") and not comment:
        raise ValueError("a comment is required to reject or send back (tell the agent / team why)")
    state = load(out_dir)
    if not state:
        raise ValueError("no package to review for this incident - run the agent first")
    if state["status"] != "AWAITING_HUMAN_REVIEW":
        raise ValueError(f"this revision was already decided ({state['status']}); a new decision needs a new package")
    sha = package_sha(out_dir)
    if sha != state["package_sha256"]:
        raise ValueError("package.json changed after it was produced - refusing to record a decision on it")
    entry = {"revision": state["revision"], "decision": decision, "status": DECISIONS[decision],
             "reviewer": reviewer, "comment": comment, "time": _now(), "package_sha256": sha}
    state["decisions"].append(entry)
    state["status"] = DECISIONS[decision]
    state["applied"] = False
    state["note"] = {
        "APPROVED": "Approved by a human. The proposed change may now be applied by an engineer through the normal "
                    "change process (proposed.patch / manual steps). The agent itself has applied nothing.",
        "REJECTED": "Rejected by a human. Nothing will be applied.",
        "SENT_BACK": "Sent back for more investigation. The agent will re-investigate using the reviewer's note.",
    }[state["status"]]
    _save(out_dir, state)
    return state


def archive_revision(out_dir, revision):
    """Before a send-back re-run: move the reviewed package into history/rev-N/ (kept for audit)."""
    dst = os.path.join(out_dir, "history", f"rev-{revision}")
    os.makedirs(dst, exist_ok=True)
    for f in OUTPUT_FILES + ("approval.json",):
        src = os.path.join(out_dir, f)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(dst, f))
    return dst


def last_feedback(state):
    for d in reversed((state or {}).get("decisions", [])):
        if d["decision"] == "send_back":
            return d["comment"]
    return ""
