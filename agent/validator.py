"""
validator.py - CODE (not the LLM) checks every claim in the diagnosis.

For every cited evidence reference {"id": "EV-###", "quote": "..."}:
  1. the ID must exist in the evidence store, and
  2. the quote must really appear in that evidence (whitespace/case-insensitive).
A reference failing either check is dropped. A claim left with no valid reference is
REMOVED (or, for the root cause, kept but flagged UNSUPPORTED) and confidence is lowered.
Confidence is then re-calibrated in code from how much valid, independent evidence backs the root cause.
"""
import re

_WS = re.compile(r"\s+")
_LINENO = re.compile(r"(?m)^\s*\d+\|\s?")


def _norm(s: str) -> str:
    return _WS.sub(" ", _LINENO.sub("", s or "")).strip().lower()


class Validator:
    def __init__(self, store, thresholds: dict):
        self.store = store
        self.th = thresholds
        self.report = {"checked_refs": 0, "valid_refs": 0, "dropped_refs": [], "removed_claims": [], "notes": []}

    # ------------------------------------------------------------- reference
    def check_refs(self, refs, where: str) -> list:
        good = []
        for r in refs or []:
            if isinstance(r, str):
                r = {"id": r, "quote": ""}
            if not isinstance(r, dict):
                continue
            self.report["checked_refs"] += 1
            ev_id, quote = str(r.get("id", "")).strip(), str(r.get("quote", ""))
            ev = self.store.get(ev_id)
            if not ev:
                self.report["dropped_refs"].append({"where": where, "id": ev_id, "reason": "evidence ID does not exist"})
                continue
            if quote and _norm(quote) not in _norm(ev["content"]):
                # quote not found verbatim -> keep ID only if the quote is very short / generic? No: drop it.
                self.report["dropped_refs"].append({"where": where, "id": ev_id, "quote": quote[:120],
                                                    "reason": "quote not found in that evidence (possible fabrication)"})
                continue
            if not quote:
                r["quote"] = ""
                r["note"] = "no quote given - ID verified only"
            r["verified"] = True
            good.append(r)
            self.report["valid_refs"] += 1
        return good

    def _claims(self, items, where, text_key):
        kept = []
        for i, it in enumerate(items or []):
            if not isinstance(it, dict):
                continue
            it["evidence"] = self.check_refs(it.get("evidence"), f"{where}[{i}]")
            if it["evidence"]:
                kept.append(it)
            else:
                self.report["removed_claims"].append({"where": where, "claim": str(it.get(text_key, ""))[:200],
                                                      "reason": "no valid evidence"})
        return kept

    # ------------------------------------------------------------ diagnosis
    def validate_diagnosis(self, d: dict, coverage: dict | None = None) -> dict:
        d = dict(d or {})
        self.coverage = coverage or {}
        for key in ("symptom", "root_cause"):
            block = d.get(key) if isinstance(d.get(key), dict) else {"statement": str(d.get(key, ""))}
            block["evidence"] = self.check_refs(block.get("evidence"), key)
            block["supported"] = bool(block["evidence"])
            if not block["supported"]:
                block["statement"] = "[UNSUPPORTED - no verified evidence] " + str(block.get("statement", ""))
                self.report["notes"].append(f"{key} has no verified evidence")
            d[key] = block
        d["causal_chain"] = self._claims(d.get("causal_chain"), "causal_chain", "description")
        d["timeline"] = self._claims(d.get("timeline"), "timeline", "event")
        for h in d.get("rejected_hypotheses") or []:
            h["evidence"] = self.check_refs(h.get("evidence"), "rejected_hypotheses")
        d["confidence"] = self._calibrate(d)
        return d

    def validate_hypotheses(self, hyps: list) -> list:
        for h in hyps or []:
            h["supporting"] = self.check_refs(h.get("supporting"), f"hypothesis {h.get('id')}")
            h["refuting"] = self.check_refs(h.get("refuting"), f"hypothesis {h.get('id')}")
            if h.get("status") == "confirmed" and not h["supporting"]:
                h["status"] = "open"
                h["notes"] = "(downgraded by validator: confirmed without verified evidence) " + str(h.get("notes", ""))
        return hyps

    # ----------------------------------------------------------- confidence
    def _calibrate(self, d: dict) -> dict:
        c = d.get("confidence") if isinstance(d.get("confidence"), dict) else {}
        try:
            llm = float(c.get("score", 0.3))
        except (TypeError, ValueError):
            llm = 0.3
        rc_refs = d["root_cause"]["evidence"]
        chain_refs = [r for s in d.get("causal_chain", []) for r in s["evidence"]]
        ids = {r["id"] for r in rc_refs + chain_refs}
        sources = {self.store.get(i)["tool"] for i in ids}
        if len({r["id"] for r in rc_refs}) >= 2 and len(sources) >= 2:
            cap, why = 0.95, "root cause backed by >=2 verified evidence items from >=2 independent sources"
        elif rc_refs:
            cap, why = 0.70, "root cause backed by limited verified evidence"
        else:
            cap, why = 0.30, "root cause has NO verified evidence"
        dropped = len([x for x in self.report["dropped_refs"] if x["where"].startswith(("root_cause", "causal_chain", "symptom"))])
        penalty = min(0.3, 0.1 * dropped)
        if d.get("verdict") == "inconclusive":
            cap = min(cap, 0.4)
            why += "; verdict inconclusive"
        # evidence coverage: which core source types exist in the bundle at all
        if self.coverage:
            avail = sum(1 for v in self.coverage.values() if v) / len(self.coverage)
            missing = [k for k, v in self.coverage.items() if not v]
            if avail < 0.5:
                cap = min(cap, 0.4)
                why += f"; only {avail:.0%} of core evidence sources available (missing: {', '.join(missing)})"
        score = round(max(0.05, min(llm, cap) - penalty), 2)
        level = "high" if score >= self.th["high"] else "medium" if score >= self.th["medium"] else "low"
        return {"score": score, "level": level, "llm_score": llm, "llm_rationale": c.get("rationale", ""),
                "evidence_coverage": self.coverage,
                "calibration": f"cap {cap} ({why}); penalty {penalty} for {dropped} dropped citations",
                "independent_sources": sorted(sources)}
