"""
approve.py - record the HUMAN decision for an approval package (the agent never decides by itself).

  python approve.py INC-1001 --show                                  # print the package summary
  python approve.py INC-1001 --decision approve   --reviewer "Siva"  --comment "ok, apply in next window"
  python approve.py INC-1001 --decision reject    --reviewer "Siva"  --comment "owner says rename was wrong"
  python approve.py INC-1001 --decision send_back --reviewer "Siva"  --comment "also check the IAM change" --rerun

approve   -> status APPROVED. Nothing is applied by the agent; an engineer applies proposed.patch through the normal process.
reject    -> status REJECTED.
send_back -> status SENT_BACK. With --rerun the agent immediately re-investigates using the comment (new revision).
Every decision is stored in output/<INC>/approval.json, bound to the SHA-256 of the reviewed package.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)

import yaml  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from agent import approval  # noqa: E402
from agent.outputs import refresh_views  # noqa: E402


def find_bundle(inc, incidents_dir):
    from agent.loader import Bundle
    for d in sorted(os.listdir(incidents_dir)):
        p = os.path.join(incidents_dir, d)
        if os.path.isdir(p) and (d == inc or Bundle(p).incident_id == inc):
            return p
    return None


def main():
    ap = argparse.ArgumentParser(description="Human approval gate")
    ap.add_argument("incident", help="incident id, e.g. INC-1001")
    ap.add_argument("--decision", choices=["approve", "reject", "send_back"])
    ap.add_argument("--reviewer")
    ap.add_argument("--comment", default="")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--rerun", action="store_true", help="after send_back, re-investigate immediately")
    ap.add_argument("--incidents-dir", default="incidents")
    a = ap.parse_args()
    cfg = yaml.safe_load(open("config.yaml", encoding="utf-8"))
    od = os.path.join(cfg["paths"]["output"], a.incident)
    if not os.path.exists(os.path.join(od, "package.json")):
        sys.exit(f"No package for {a.incident}. Run: python run.py --incident incidents/<folder>")
    pkg = json.load(open(os.path.join(od, "package.json"), encoding="utf-8"))
    st = approval.load(od)
    s, rec = pkg["summary"], pkg.get("recommendation") or {}
    print(f"{a.incident} rev {pkg.get('revision')} | {s['verdict']} | {s['failure_class']} | {s['severity']} | confidence {s['confidence']['level']} {s['confidence']['score']}")
    print(f"Root cause : {(pkg['diagnosis'].get('root_cause') or {}).get('statement')}")
    print(f"Recommend  : {rec.get('action_type')} - {rec.get('summary')}")
    print(f"Gate status: {st['status'] if st else 'n/a'}   (applied: False)")
    if a.show or not a.decision:
        if os.path.exists(os.path.join(od, "proposed.patch")):
            print("\n" + open(os.path.join(od, "proposed.patch"), encoding="utf-8").read())
        return
    try:
        st = approval.record(od, a.decision, a.reviewer, a.comment)
    except ValueError as e:
        sys.exit(f"Not recorded: {e}")
    refresh_views(od)
    print(f"Recorded: {st['status']} by {a.reviewer}. {st['note']}")
    if a.decision == "send_back" and a.rerun:
        load_dotenv()
        from agent.pipeline import IncidentAgent
        from agent.service import console_step, investigate
        b = find_bundle(a.incident, a.incidents_dir)
        if not b:
            sys.exit("bundle folder not found for re-run")
        r, out = investigate(IncidentAgent(cfg), cfg, b, on_step=console_step)
        print(f"\nNew revision {r['revision']} written to {out} - waiting for a human decision again.")


if __name__ == "__main__":
    main()
