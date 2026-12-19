"""
pipeline.py - the agent loop.

  OBSERVE   (code)  baseline read-only evidence: inventory, alerts, runs, metrics, lineage
  DETECT    (LLM)   real vs false alarm, grouping, class, severity, first affected component
  PLAYBOOKS (code)  pick class playbooks + generic fallback, fetch their evidence
  INVESTIGATE (LLM, loop) hypotheses -> confirm/reject -> request more read-only tools -> repeat
  DIAGNOSE  (LLM)   root cause, causal chain, timeline, confidence, missing evidence
            -> may LOOP BACK to investigate if it asks for more evidence (recorded)
  VALIDATE  (code)  every citation checked, unsupported claims removed, confidence calibrated
  [Level 2 hooks]   recommend() + approval gate - package status stays AWAITING_HUMAN_REVIEW
Nothing in here knows about any specific incident, table or error string.
"""
import json
import os
import time
from string import Template

from .evidence import EvidenceStore
from .llm import LLM
from .loader import Bundle
from .playbooks import catalogue, guidance, load_playbooks, planned_calls, select
from .sanitizer import sanitize
from .tools import TOOL_DOCS, ToolBox
from .trace import Trace
from .validator import Validator


def _prompt(cfg, name):
    with open(os.path.join(cfg["paths"]["prompts"], name), encoding="utf-8") as fh:
        return fh.read()


def _j(x):
    return json.dumps(x, indent=1, ensure_ascii=False)


class IncidentAgent:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.llm = LLM(cfg["llm"])
        self.books = load_playbooks(cfg["paths"]["playbooks"])
        self.system = _prompt(cfg, "system.txt")
        self.tools_doc = "\n".join(f"- {k}: {v}" for k, v in TOOL_DOCS.items())

    # ------------------------------------------------------------------ main
    def run(self, bundle_path: str) -> dict:
        a = self.cfg["agent"]
        t_start = time.time()
        bundle = Bundle(bundle_path)
        fp_before = bundle.fingerprint()
        trace, ev = Trace(), EvidenceStore(a["evidence_char_limit"])
        tb = ToolBox(bundle, ev, trace, a["max_tool_calls"])
        self.llm.calls = []
        lim = a["prompt_evidence_char_limit"]
        over_time = lambda: time.time() - t_start > a["wall_clock_limit_s"]
        loops = []

        # 1) OBSERVE ------------------------------------------------------
        trace.log("stage", "OBSERVE: collecting baseline read-only evidence")
        trigger = bundle.trigger_alert()
        trig = sanitize(_j(trigger), "trigger_alert")
        tb.injections.extend(trig["injections"])
        for name, args in [("list_bundle", {}), ("get_alerts", {}), ("get_run_history", {"last_n": 25}),
                           ("get_metrics", {})]:
            tb.call(name, args, reason="baseline observation")
        comp = trigger.get("component") or trigger.get("resource") or trigger.get("table") or trigger.get("source")
        if comp:
            tb.call("get_lineage", {"node": str(comp), "direction": "both", "depth": 4}, reason="dependency trace of alerting component")

        # 2) DETECT -------------------------------------------------------
        trace.log("stage", "DETECT: real incident vs false alarm, class, severity")
        det = self._ask("detect.txt", "detect", trigger=trig["text"], classes=catalogue(self.books),
                        evidence=ev.as_prompt(limit=lim))
        val = Validator(ev, self.cfg["confidence"])
        det["evidence"] = val.check_refs(det.get("evidence"), "detection")
        if det.get("failure_class") not in self.books:
            trace.log("note", f"unknown class '{det.get('failure_class')}' -> generic fallback")
            det["failure_class"] = "generic"
        trace.log("detect_result", f"incident={det.get('is_incident')} class={det.get('failure_class')} "
                                   f"severity={det.get('severity')} first={det.get('first_affected_component')}")

        # 3) PLAYBOOKS ----------------------------------------------------
        chosen = select(self.books, det["failure_class"], det.get("candidate_classes"))
        trace.log("playbooks", f"selected playbooks: {chosen}", playbooks=chosen)
        fill = {"first_affected_component": det.get("first_affected_component") or comp or "",
                "trigger alert text": trigger.get("message") or trigger.get("name") or ""}
        for c in planned_calls(self.books, chosen, fill):
            tb.call(c["tool"], c["args"], reason="playbook: " + c["why"])

        # 4) INVESTIGATE (loop) + 5) DIAGNOSE (may loop back) -----------
        hyps, hyp_state = [], {}
        rounds, max_rounds = 0, a["max_investigation_rounds"]
        diag = None
        while True:
            # investigate until sufficient or budget used
            while rounds < max_rounds and not over_time():
                rounds += 1
                trace.log("stage", f"INVESTIGATE round {rounds}")
                inv = self._ask("investigate.txt", f"investigate_r{rounds}", round=rounds, max_rounds=max_rounds,
                                max_calls=a["max_tool_calls_per_round"], detection=_j(det),
                                playbooks=guidance(self.books, chosen), hypotheses=_j(hyps) if hyps else "(none yet)",
                                tools=self.tools_doc, evidence=ev.as_prompt(limit=lim))
                hyps = inv.get("hypotheses") or hyps
                trace.hypotheses_delta(hyp_state, hyps, rounds)
                hyp_state = {h.get("id"): h for h in hyps}
                calls = (inv.get("next_tool_calls") or [])[: a["max_tool_calls_per_round"]]
                if inv.get("sufficient") or not calls:
                    trace.log("investigate_done", f"evidence judged sufficient: {inv.get('loop_reason', '')}")
                    break
                loops.append({"from": "investigate", "to": "investigate", "round": rounds,
                              "reason": inv.get("loop_reason", ""), "requested": calls})
                trace.log("LOOP", f"investigate -> investigate (round {rounds}): {inv.get('loop_reason', '')}")
                for c in calls:
                    tb.call(str(c.get("tool")), c.get("args") or {}, reason=f"{c.get('hypothesis', '')}: {c.get('why', '')}")

            trace.log("stage", "DIAGNOSE: root cause analysis")
            diag = self._ask("diagnose.txt", f"diagnose_{len(loops)}", classes=catalogue(self.books), detection=_j(det), hypotheses=_j(hyps),
                             tools=self.tools_doc, evidence=ev.as_prompt(limit=lim))
            more = diag.get("needs_more_evidence") or []
            weak = (diag.get("verdict") == "inconclusive" or
                    float((diag.get("confidence") or {}).get("score", 0) or 0) < self.cfg["confidence"]["high"])
            if more and weak and rounds < max_rounds and not over_time() and tb.calls < a["max_tool_calls"]:
                new = [c for c in more[: a["max_tool_calls_per_round"]]
                       if tb.call(str(c.get("tool")), c.get("args") or {}, reason="diagnosis asked: " + str(c.get("why", "")))]
                loops.append({"from": "diagnose", "to": "investigate", "round": rounds,
                              "reason": "evidence thin - diagnosis requested more", "requested": more})
                trace.log("LOOP", f"diagnose -> investigate: diagnosis requested {len(more)} more evidence item(s)")
                if new:
                    continue
            break

        # 6) VALIDATE (code) ----------------------------------------------
        trace.log("stage", "VALIDATE: checking every citation in code")
        hyps = val.validate_hypotheses(hyps)
        rc = diag.get("root_cause") if isinstance(diag.get("root_cause"), dict) else {}
        if rc and rc.get("failure_class") not in self.books:      # must be a real class id
            trace.log("note", f"invalid root-cause class '{rc.get('failure_class')}' -> {det['failure_class']}")
            rc["failure_class"] = det["failure_class"]
        diag = val.validate_diagnosis(diag, coverage=bundle.coverage())
        trace.log("validator", f"{val.report['valid_refs']}/{val.report['checked_refs']} citations verified, "
                               f"{len(val.report['removed_claims'])} claims removed, confidence={diag['confidence']['level']}")

        blast = self._blast_radius(tb, diag, det)
        fp_after = bundle.fingerprint()
        if fp_after != fp_before:
            trace.log("ALERT", "bundle fingerprint changed during run!")

        # Level 2 hook: remediation + approval gate (not part of Level 1 scope)
        remediation = self.recommend(diag)

        return {
            "bundle": bundle, "trigger": trigger, "detection": det, "playbooks": chosen, "hypotheses": hyps,
            "diagnosis": diag, "blast_radius": blast, "loops": loops, "evidence": ev.all(), "trace": trace.steps,
            "validator": val.report, "blocked": tb.blocked, "injections": _dedupe(tb.injections),
            "masked_counts": tb.masked_counts, "tool_calls": tb.calls, "llm_calls": list(self.llm.calls),
            "seconds": round(time.time() - t_start, 1), "rounds": rounds,
            "fingerprint": {"before": fp_before, "after": fp_after, "unchanged": fp_before == fp_after},
            "remediation": remediation,
            "class_names": {k: v["name"] for k, v in self.books.items()},
        }

    # -------------------------------------------------------------- helpers
    def _ask(self, prompt_file, step, **vars):
        user = Template(_prompt(self.cfg, prompt_file)).safe_substitute(**{k: str(v) for k, v in vars.items()})
        return self.llm.ask_json(self.system, user, step)

    def _blast_radius(self, tb, diag, det):
        """Downstream impact computed by CODE from lineage (not guessed by the LLM)."""
        out = {}
        for label, node in (("root_cause_component", (diag.get("root_cause") or {}).get("component")),
                            ("first_affected_component", det.get("first_affected_component"))):
            if node:
                ev_id = tb.call("get_lineage", {"node": str(node), "direction": "downstream", "depth": 6},
                                reason=f"blast radius of {label}")
                ev = tb.ev.get(ev_id) if ev_id else None
                out[label] = {"node": node, "evidence_id": ev_id, "trace": ev["content"] if ev else "n/a"}
        return out

    def recommend(self, diag):
        """LEVEL 2 HOOK - remediation recommendation will plug in here. Never applies anything."""
        return {"status": "NOT_IN_LEVEL_1_SCOPE", "applied": False,
                "note": "Level 2 will add a proposed (non-applied) change with risks, impact, validation and rollback."}


def _dedupe(items):
    seen, out = set(), []
    for i in items:
        k = (i.get("source"), i.get("text"))
        if k not in seen:
            seen.add(k)
            out.append(i)
    return out
