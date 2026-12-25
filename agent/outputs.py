"""
outputs.py - writes, per incident, into output/<incident_id>/:
  package.json    machine-readable APPROVAL PACKAGE (incident, investigation, root cause, evidence,
                  recommendation, risks, validation, rollback, approval gate)
  package.md      the same package as readable Markdown (renders on GitHub)
  report.html     human-readable view: one-screen summary first, expandable detail with evidence links
  proposed.patch  the proposed change as a unified diff - PROPOSED, NOT APPLIED (only if a change is proposed)
  approval.json   approval gate state + audit trail of human decisions
  trace.json    step-by-step reasoning trace
  usage.json    model, versions, tokens, tool calls, time
Everything is passed through the masker one final time before writing (defence in depth).
"""
import hashlib
import json
import os
import platform
import time

from . import approval
from .package_md import build_markdown
from .report import build_report
from .sanitizer import mask

SCHEMA_VERSION = "2.0"


def _write(path, obj):
    text = obj if isinstance(obj, str) else json.dumps(obj, indent=2, ensure_ascii=False, default=str)
    text, _ = mask(text)
    for attempt in range(5):        # Windows can briefly lock a file that a browser/scanner is reading
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:   # LF everywhere: same bytes on every OS
                fh.write(text)
            return
        except OSError:
            if attempt == 4:
                raise
            time.sleep(0.5 * (attempt + 1))


def _prompt_hashes(folder):
    out = {}
    for f in sorted(os.listdir(folder)):
        with open(os.path.join(folder, f), "rb") as fh:
            out[f] = hashlib.sha256(fh.read()).hexdigest()[:16]
    return out


def build_package(r: dict, cfg: dict) -> dict:
    d, det = r["diagnosis"], r["detection"]
    cls = (d.get("root_cause") or {}).get("failure_class") or det.get("failure_class")
    pkg = {
        "schema_version": SCHEMA_VERSION,
        "incident_id": r["bundle"].incident_id,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "level": "2 - Observe, Detect, Investigate, Diagnose, Recommend, Approval package",
        "revision": r.get("revision", 1),
        "reviewer_feedback_addressed": r.get("reviewer_feedback") or None,
        "agent_mode": "READ-ONLY ADVISOR - no change was made to any system",
        "status": "AWAITING_HUMAN_REVIEW",
        "summary": {
            "verdict": d.get("verdict"),
            "one_line": d.get("summary"),
            "what_went_wrong": d.get("what_went_wrong"),
            "where": d.get("where"),
            "why": d.get("why"),
            "severity": d.get("severity") or det.get("severity"),
            "failure_class": cls,
            "failure_class_name": r.get("class_names", {}).get(cls, cls),
            "confidence": d.get("confidence"),
            "what_to_change": (r["remediation"] or {}).get("summary"),
            "recommended_action": (r["remediation"] or {}).get("action_type"),
        },
        "detection": {
            "trigger_alert": r["trigger"],
            "is_incident": det.get("is_incident"),
            "incident_confidence": det.get("incident_confidence"),
            "reasoning": det.get("reasoning"),
            "grouped_alert_ids": det.get("grouped_alert_ids"),
            "unrelated_alert_ids": det.get("unrelated_alert_ids"),
            "failure_class": det.get("failure_class"),
            "candidate_classes": det.get("candidate_classes"),
            "severity": det.get("severity"),
            "severity_justification": det.get("severity_justification"),
            "first_affected_component": d.get("first_affected_component") or det.get("first_affected_component"),
            "evidence": det.get("evidence"),
        },
        "diagnosis": {
            "symptom": d.get("symptom"),
            "root_cause": d.get("root_cause"),
            "causal_chain": d.get("causal_chain"),
            "timeline": d.get("timeline"),
            "rejected_hypotheses": d.get("rejected_hypotheses"),
            "missing_evidence": d.get("missing_evidence"),
            "injection_notes": d.get("injection_notes"),
            "reviewer_feedback_response": d.get("reviewer_feedback_response"),
        },
        "investigation": {
            "playbooks_used": r["playbooks"],
            "hypotheses": r["hypotheses"],
            "rounds": r["rounds"],
            "loops": r["loops"],
            "blast_radius": r["blast_radius"],
        },
        "evidence": r["evidence"],
        "guardrails": {
            "read_only": True,
            "blocked_write_attempts": r["blocked"],
            "bundle_fingerprint": r["fingerprint"],
            "untrusted_instruction_flags": r["injections"],
            "secrets_masked": r["masked_counts"],
            "citation_validation": r["validator"],
        },
        "recommendation": {k: v for k, v in (r["remediation"] or {}).items() if k != "patch"},
        "approval_gate": {                         # mandatory human gate
            "required": True,
            "status": "AWAITING_HUMAN_REVIEW",
            "applied": False,
            "allowed_decisions": ["approve", "reject", "send_back"],
            "how_to_decide": [f"python approve.py {r['bundle'].incident_id} --decision approve|reject|send_back --reviewer <name> --comment <text>",
                              "or open the review app: python serve.py"],
            "decision_record": "approval.json (audit trail, bound to this package's SHA-256)",
            "note": "The agent stops here whatever its confidence. Nothing is applied before - or by - the agent.",
        },
    }
    return pkg


def build_usage(r: dict, cfg: dict) -> dict:
    calls = r["llm_calls"]
    tot = lambda k: sum(c.get(k, 0) for c in calls)
    prov = cfg["llm"]["provider"]
    return {
        "incident_id": r["bundle"].incident_id,
        "provider": prov,
        "configured_model": cfg["llm"][prov]["model"],
        "fallback_models": cfg["llm"][prov].get("fallback_models", []),
        "model_versions_used": sorted({c.get("model_version", "?") for c in calls}),
        "temperature": cfg["llm"]["temperature"],
        "seed": cfg["llm"]["seed"],
        "llm_calls": len(calls),
        "llm_calls_from_cache": sum(1 for c in calls if c.get("cached")),
        "input_tokens": tot("input_tokens"),
        "output_tokens": tot("output_tokens"),
        "thinking_tokens": tot("thinking_tokens"),
        "total_tokens": tot("total_tokens"),
        "tool_calls": r["tool_calls"],
        "investigation_rounds": r["rounds"],
        "loops": len(r["loops"]),
        "wall_clock_seconds": r["seconds"],
        "llm_seconds_original": round(sum(c.get("seconds", 0) for c in calls), 1),  # true LLM latency even when replayed from cache
        "per_call": calls,
        "prompt_file_sha256": _prompt_hashes(cfg["paths"]["prompts"]),
        "external_services": [f"{prov} API (LLM inference only)"],
        "python": platform.python_version(),
    }


def write_all(r: dict, cfg: dict) -> str:
    out = os.path.join(cfg["paths"]["output"], r["bundle"].incident_id)
    os.makedirs(out, exist_ok=True)
    if os.path.exists(os.path.join(out, "error.json")):      # stale error from an earlier failed run
        os.remove(os.path.join(out, "error.json"))
    pkg, usage = build_package(r, cfg), build_usage(r, cfg)
    _write(os.path.join(out, "package.json"), pkg)
    _write(os.path.join(out, "usage.json"), usage)
    _write(os.path.join(out, "trace.json"), {"incident_id": pkg["incident_id"], "steps": r["trace"], "loops": r["loops"]})
    patch = (r["remediation"] or {}).get("patch")
    pp = os.path.join(out, "proposed.patch")
    if patch:
        _write(pp, "# PROPOSED CHANGE - NOT APPLIED. Requires human approval; apply only through your normal change process.\n"
                   f"# incident {pkg['incident_id']} revision {pkg['revision']}\n" + patch)
    elif os.path.exists(pp):
        os.remove(pp)
    state = approval.open_gate(out, pkg["incident_id"], pkg["revision"])
    _write(os.path.join(out, "package.md"), build_markdown(pkg, usage, state))
    _write(os.path.join(out, "report.html"), build_report(pkg, usage, r["trace"], state))
    return out


def refresh_views(out: str):
    """Re-render report.html / package.md after a human decision (package.json itself is never changed)."""
    load = lambda n: json.load(open(os.path.join(out, n), encoding="utf-8"))
    pkg, usage, trace, state = load("package.json"), load("usage.json"), load("trace.json"), approval.load(out)
    _write(os.path.join(out, "package.md"), build_markdown(pkg, usage, state))
    _write(os.path.join(out, "report.html"), build_report(pkg, usage, trace["steps"], state))
