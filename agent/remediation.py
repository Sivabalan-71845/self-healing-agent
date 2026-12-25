"""
remediation.py - LEVEL 2: Recommend remediation (advice only, never applied).

Flow:
  1. find_targets()  (code)  - which files does the root cause point at? Files whose path/name appears
                               in the verified diagnosis + evidence are read READ-ONLY (as evidence EV-###).
  2. LLM (recommend.txt)     - proposes the smallest fix as exact find/replace edits + risks, impact,
                               validation, rollback, alternatives, escalation.
  3. RemediationValidator (code, not the LLM):
       * every target file must exist and must have been read as evidence
       * every "find" must occur EXACTLY in the current file  -> otherwise the edit is dropped
       * the patch is built IN MEMORY with difflib and labelled "PROPOSED - NOT APPLIED"
       * weak diagnosis (low confidence / inconclusive) -> no patch, escalate / investigate instead
       * risks, validation and rollback must be present -> otherwise flagged incomplete
       * citations checked exactly like the diagnosis
       * impacted components = LLM list UNION code-computed blast radius
Nothing in this file writes to the incident bundle or any system.
"""
import difflib
import json
import os
import re

from .sanitizer import mask

PATCH_ACTIONS = {"code_change", "config_change", "infrastructure_change", "permission_change"}
ALL_ACTIONS = PATCH_ACTIONS | {"data_correction", "rerun_or_backfill", "wait", "escalate", "no_change"}
INLINE_REF = re.compile(r'\(?\[?\s*(\{\s*"id"\s*:\s*"EV-\d+"\s*,\s*"quote"\s*:\s*"(?:[^"\\]|\\.)*"\s*\}\s*,?\s*)+\]?\)?')
PATH_RX = re.compile(r"[\w./-]+\.(?:py|sql|ya?ml|json|tf|tfvars|ini|cfg|conf|toml|properties|sh|js|ts|java|scala|go)\b")


def candidate_files(bundle, tb):
    """All files the agent may target: repo files at HEAD + bundle config/source files."""
    repo = []
    git_dir, work = bundle.git_dir()
    if git_dir:
        out = tb._git("ls-tree", "-r", "--name-only", "HEAD")
        repo = [l.strip() for l in out.splitlines() if l.strip() and not l.startswith("GIT STDERR")]
    elif work:
        rel = os.path.relpath(work, bundle.root).replace("\\", "/")
        repo = [f[len(rel) + 1:] for f in bundle.inventory() if f.startswith(rel + "/")]
    bundle_files = [f for f in bundle.inventory() if f.startswith(("config/", "configs/"))]
    return repo, bundle_files


def find_targets(bundle, tb, diag, evidence_text, max_files=4):
    """Pick files whose path or file name is mentioned in the diagnosis / evidence. Generic, no names hard-coded."""
    repo, bfiles = candidate_files(bundle, tb)
    diag_text = str({k: diag.get(k) for k in ("where", "root_cause", "causal_chain", "what_went_wrong", "why")})
    mentioned = set(PATH_RX.findall(diag_text + "\n" + evidence_text))
    scored = []
    for src, files in (("repo", repo), ("bundle", bfiles)):
        for f in files:
            base = os.path.basename(f)
            stem = os.path.splitext(base)[0]
            score = 0
            if f in diag_text:
                score += 6
            elif base in diag_text:
                score += 4
            elif len(stem) > 3 and stem in diag_text:
                score += 2
            if f in mentioned or base in {os.path.basename(m) for m in mentioned}:
                score += 1
            if score:
                scored.append((score, src, f))
    scored.sort(key=lambda x: (-x[0], x[2]))
    seen, out = set(), []
    for _, src, f in scored:
        if f not in seen:
            seen.add(f)
            out.append((src, f))
    return out[:max_files]


def read_raw(bundle, tb, src, path):
    """Exact current file content (read-only) used to verify edits and build the diff in memory."""
    if src == "repo":
        git_dir, work = bundle.git_dir()
        if git_dir:
            if path.startswith("-") or ".." in path:
                return None
            txt = tb._git("show", f"HEAD:{path}")
            return None if "GIT STDERR:" in txt else txt
        p = tb._safe_path(os.path.join(os.path.relpath(work, bundle.root), path))
    else:
        p = tb._safe_path(path)
    if not os.path.isfile(p):
        return None
    with open(p, "r", encoding="utf-8", errors="replace") as fh:   # read mode only
        return fh.read()


class RemediationValidator:
    def __init__(self, citation_validator, min_conf_for_patch=0.45):
        self.cv = citation_validator
        self.min_conf = min_conf_for_patch
        self.report = {"edits_checked": 0, "edits_valid": 0, "dropped_edits": [], "notes": [], "complete": True}

    def validate(self, rec, diag, targets_raw, target_ev, blast_nodes, bundle_id):
        rec = dict(rec or {})
        conf = diag.get("confidence") or {}
        verdict = diag.get("verdict")
        action = rec.get("action_type") if rec.get("action_type") in ALL_ACTIONS else "escalate"
        if rec.get("action_type") not in ALL_ACTIONS:
            self.report["notes"].append(f"unknown action type '{rec.get('action_type')}' -> escalate")

        # 1) weak diagnosis -> never propose a change
        weak = verdict == "inconclusive" or float(conf.get("score") or 0) < self.min_conf
        if weak and action in PATCH_ACTIONS | {"data_correction"}:
            self.report["notes"].append("diagnosis too weak for a change: patch suppressed, escalate instead")
            action = "escalate"
            rec["changes"] = []
        if verdict == "false_alarm" and action not in ("no_change", "config_change"):
            self.report["notes"].append(f"false alarm: '{action}' replaced by no_change")
            action, rec["changes"] = "no_change", []
        rec["action_type"] = action

        # 2) verify every edit against the real current file, build diff in memory
        changes, patch = [], []
        for ch in rec.get("changes") or []:
            path = str(ch.get("target_path", "")).strip().lstrip("./")
            key = next((k for k in targets_raw if k[1] == path or k[1].endswith("/" + path)), None)
            if not key or targets_raw[key] is None:
                self.report["dropped_edits"].append({"path": path, "reason": "target file not found / not read as evidence"})
                continue
            original = new = targets_raw[key]
            good = []
            for ed in ch.get("edits") or []:
                self.report["edits_checked"] += 1
                find, repl = str(ed.get("find", "")), str(ed.get("replace", ""))
                n = new.count(find) if find else 0
                if n != 1:
                    self.report["dropped_edits"].append({"path": path, "find": find[:120],
                                                         "reason": "text not found in current file" if n == 0 else f"text occurs {n} times (ambiguous)"})
                    continue
                if "[MASKED:" in repl:
                    self.report["dropped_edits"].append({"path": path, "reason": "edit would write a masked secret"})
                    continue
                new = new.replace(find, repl, 1)
                good.append({"find": find, "replace": repl})
                self.report["edits_valid"] += 1
            if not good or new == original:
                continue
            diff = "".join(difflib.unified_diff(original.splitlines(True), new.splitlines(True),
                                                fromfile=f"a/{key[1]}", tofile=f"b/{key[1]}  (PROPOSED - NOT APPLIED)"))
            diff, _ = mask(diff)
            changes.append({"target_path": key[1], "target_source": key[0], "evidence_id": target_ev.get(key),
                            "description": ch.get("description", ""), "edits": good, "diff": diff, "applied": False})
            patch.append(diff)
        rec["changes"] = changes
        if action in PATCH_ACTIONS and not changes:
            if rec.get("manual_steps"):
                self.report["notes"].append("no verifiable file edit; change described as manual steps only")
            else:
                self.report["notes"].append("no verifiable change could be produced -> escalate")
                rec["action_type"] = "escalate"

        # 3) citations (inline {"id","quote"} JSON pasted into prose is moved into the evidence list, then verified)
        refs = list(rec.get("evidence") or [])
        for k in ("summary", "rationale"):
            txt = str(rec.get(k) or "")
            for m in INLINE_REF.finditer(txt):
                for obj in re.findall(r'\{[^{}]*\}', m.group(0)):
                    try:
                        refs.append(json.loads(obj))
                    except ValueError:
                        pass
            rec[k] = re.sub(r"\s{2,}", " ", INLINE_REF.sub("", txt)).replace(" .", ".").replace(" ,", ",").strip()
        seen = set()
        refs = [r for r in refs if isinstance(r, dict) and not ((r.get("id"), r.get("quote")) in seen or seen.add((r.get("id"), r.get("quote"))))]
        rec["evidence"] = self.cv.check_refs(refs, "recommendation")

        # 4) completeness (rules: risks, impact, validation, rollback)
        vp, rb = rec.get("validation_plan") or {}, rec.get("rollback_plan") or {}
        missing = [n for n, ok in (("risks", rec.get("risks")), ("validation_plan", any(vp.values()) if isinstance(vp, dict) else vp),
                                   ("rollback_plan", (rb.get("steps") if isinstance(rb, dict) else rb) or rec["action_type"] in ("no_change", "wait", "escalate")))
                   if not ok]
        if missing:
            self.report["complete"] = False
            self.report["notes"].append("missing sections: " + ", ".join(missing))

        # 5) impact = LLM list UNION blast radius from lineage (code)
        imp = [str(x) for x in rec.get("impacted_components") or []]
        rec["impacted_components"] = list(dict.fromkeys(imp + [b for b in blast_nodes if b not in imp]))

        # 6) confidence cannot exceed the diagnosis confidence; penalise dropped edits
        try:
            c = float(rec.get("confidence", 0.5))
        except (TypeError, ValueError):
            c = 0.5
        c = min(c, float(conf.get("score") or 0)) - 0.1 * len(self.report["dropped_edits"]) - (0.1 if missing else 0)
        rec["confidence"] = round(max(0.05, c), 2)

        rec["applied"] = False
        rec["status"] = "PROPOSED - NOT APPLIED - AWAITING HUMAN APPROVAL"
        rec["patch"] = "".join(patch)
        rec["validation_report"] = self.report
        return rec


def blast_nodes(blast):
    out = []
    for v in (blast or {}).values():
        for line in str(v.get("trace", "")).splitlines():
            if line.startswith("DOWNSTREAM"):
                for part in line.split(":", 1)[1].split(","):
                    n = part.strip().split("(depth")[0].strip()
                    if n and n != "none":
                        out.append(n)
    return list(dict.fromkeys(out))
