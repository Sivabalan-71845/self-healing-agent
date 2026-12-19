"""
playbooks.py - the reusable investigation framework.

Each failure class is ONE YAML file in playbooks/ (hypotheses + evidence to fetch).
Adding a new class = drop a new YAML file there. No code change needed.
generic.yaml is the fallback for unseen classes and is always used as an extra lens.
"""
import glob
import os

import yaml

REQUIRED = {"id", "name", "description", "hypotheses", "evidence"}


def load_playbooks(folder: str) -> dict:
    books = {}
    for f in sorted(glob.glob(os.path.join(folder, "*.y*ml"))):
        with open(f, encoding="utf-8") as fh:
            pb = yaml.safe_load(fh)
        missing = REQUIRED - set(pb or {})
        if missing:
            raise ValueError(f"Playbook {f} missing keys: {missing}")
        books[pb["id"]] = pb
    if "generic" not in books:
        raise ValueError("generic.yaml fallback playbook is required")
    return books


def catalogue(books: dict) -> str:
    """Short list shown to the LLM for classification."""
    return "\n".join(f"- {b['id']}: {b['name']} - {b['description']} Signals: {', '.join(map(str, b.get('signals') or []))}"
                     for b in books.values())


def select(books: dict, primary: str, candidates: list) -> list:
    """Primary + candidates (max 3 known classes) + generic fallback (always)."""
    chosen = []
    for c in [primary] + list(candidates or []):
        if c in books and c not in chosen and c != "generic":
            chosen.append(c)
    return chosen[:3] + ["generic"]


def guidance(books: dict, ids: list) -> str:
    out = []
    for i in ids:
        b = books[i]
        out.append(f"## {b['id']} ({b['name']})")
        for h in b["hypotheses"]:
            out.append(f"- {h['id']}: {h['statement']} | confirm if: {h.get('confirm_if', '')} | reject if: {h.get('reject_if', '')}")
        if b.get("missing_evidence_checklist"):
            out.append("  typical missing evidence: " + ", ".join(b["missing_evidence_checklist"]))
    return "\n".join(out)


def planned_calls(books: dict, ids: list, fill: dict) -> list:
    """Evidence steps from the chosen playbooks, with <placeholders> filled from the detection result."""
    calls, seen = [], set()
    for i in ids:
        for step in books[i]["evidence"]:
            args = {}
            for k, v in (step.get("args") or {}).items():
                if isinstance(v, str):
                    for ph, val in fill.items():
                        v = v.replace(f"<{ph}>", str(val or ""))
                args[k] = v
            key = (step["tool"], str(sorted(args.items())))
            if key not in seen:
                seen.add(key)
                calls.append({"tool": step["tool"], "args": args, "why": f"[{i}] {step.get('why', '')}"})
    return calls
