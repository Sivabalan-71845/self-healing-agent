"""
service.py - shared run logic for the CLI (run.py), the decision CLI (approve.py) and the review app (serve.py).
Handles revisions: if the last package was SENT BACK by a human, the reviewed package is archived in
history/rev-N/ and the agent re-investigates with the reviewer's note (send-back loop).
"""
import os

from . import approval
from .outputs import write_all

if os.name == "nt":
    os.system("")      # enable ANSI colours in Windows consoles

COL = {"stage": "\033[1;36m", "LOOP": "\033[1;33m", "hypothesis_opened": "\033[33m", "hypothesis_confirmed": "\033[1;31m",
       "hypothesis_rejected": "\033[90m", "BLOCKED": "\033[1;31m", "validator": "\033[32m", "remediation_validator": "\033[32m",
       "detect_result": "\033[1;34m", "ALERT": "\033[1;31m", "targets": "\033[34m"}


def console_step(st):
    """Live CLI printer used by `python run.py --live`."""
    k = st["kind"]
    if k == "tool_call":
        msg = f"   read  {st.get('tool')} {st.get('args') or ''} -> {st.get('evidence_id')}"
        print(f"\033[90m{st['t_s']:>6}s{msg}\033[0m", flush=True)
        return
    label = "" if k == "stage" else f"[{k}] "
    print(f"{COL.get(k, '')}{st['t_s']:>6}s  {label}{st['message']}\033[0m", flush=True)


def out_dir(cfg, bundle_path):
    from .loader import Bundle
    return os.path.join(cfg["paths"]["output"], Bundle(bundle_path).incident_id)


def investigate(agent, cfg, bundle_path, on_step=None, feedback=None):
    """Run the agent once. Automatically continues a SENT_BACK package as a new revision."""
    od = out_dir(cfg, bundle_path)
    state = approval.load(od) if os.path.isdir(od) else None
    revision = 1
    if state:
        if state["status"] == "SENT_BACK":
            approval.archive_revision(od, state["revision"])
            revision = state["revision"] + 1
            feedback = feedback or approval.last_feedback(state)
        elif state["status"] in ("APPROVED", "REJECTED"):
            approval.archive_revision(od, state["revision"])
            revision = state["revision"] + 1
        else:                          # re-running the SAME open revision: keep the note that produced it
            revision = state.get("revision", 1)
            if not feedback and revision > 1:
                feedback = approval.last_feedback(state)
    r = agent.run(bundle_path, feedback=feedback or "", on_step=on_step, revision=revision)
    return r, write_all(r, cfg)
