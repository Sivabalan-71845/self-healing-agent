"""
loader.py - understands an "incident bundle" folder. Everything is read-only.

Documented bundle format (all parts optional except alerts):
  alerts.json         list of alerts (or {"alerts": [...]}); the trigger has "trigger": true (else first)
  logs/*.log          plain-text logs
  metrics.json        metric series
  run_history.json    pipeline / job runs
  lineage.json        {"nodes": [...], "edges": [{"from": a, "to": b}]}   (a feeds b)
  config/             any config files (yaml, json, ini, tf ...)
  repo.git/ or repo/  a git repository (bare or normal) of the relevant code
  past_incidents.json list of previous incidents
  source_data/        samples of source data (csv / json)
  tickets.json        optional ticket text

To adapt to the organisers' format later, only change FILE_ALIASES below.
"""
import hashlib
import json
import os

# logical name -> list of accepted file/folder names (first match wins)
FILE_ALIASES = {
    "alerts": ["alerts.json", "alert.json", "signal.json", "alerts"],
    "metrics": ["metrics.json", "metrics"],
    "run_history": ["run_history.json", "runs.json", "job_runs.json", "execution_history.json"],
    "lineage": ["lineage.json", "dependencies.json", "dag.json"],
    "past_incidents": ["past_incidents.json", "incidents_history.json", "postmortems.json"],
    "tickets": ["tickets.json", "ticket.json"],
    "logs": ["logs"],
    "config": ["config", "configs"],
    "source_data": ["source_data", "data", "samples"],
    "repo": ["repo.git", "repo", "code"],
}


class Bundle:
    def __init__(self, path: str):
        self.root = os.path.realpath(path)
        if not os.path.isdir(self.root):
            raise FileNotFoundError(f"Incident bundle not found: {path}")
        self.incident_id = os.path.basename(self.root.rstrip("/\\"))
        self.parts = {}
        for logical, names in FILE_ALIASES.items():
            for n in names:
                p = os.path.join(self.root, n)
                if os.path.exists(p):
                    self.parts[logical] = p
                    break

    # ---------------------------------------------------------------- helpers
    def path(self, logical):
        return self.parts.get(logical)

    def load_json(self, logical, default=None):
        p = self.parts.get(logical)
        if not p:
            return default
        if os.path.isdir(p):  # folder of json files -> merged list
            out = []
            for f in sorted(os.listdir(p)):
                if f.endswith(".json"):
                    with open(os.path.join(p, f), encoding="utf-8") as fh:
                        d = json.load(fh)
                    out.extend(d if isinstance(d, list) else [d])
            return out
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)

    def alerts(self) -> list:
        a = self.load_json("alerts", [])
        if isinstance(a, dict):
            a = a.get("alerts", [a])
        return a

    def trigger_alert(self) -> dict:
        a = self.alerts()
        for x in a:
            if x.get("trigger"):
                return x
        return a[0] if a else {}

    def git_dir(self):
        """Return (git_dir, work_tree_or_None) if the bundle has a git repo."""
        p = self.parts.get("repo")
        if not p:
            return None, None
        if os.path.isdir(os.path.join(p, ".git")):
            return os.path.join(p, ".git"), p
        if os.path.exists(os.path.join(p, "HEAD")) and os.path.isdir(os.path.join(p, "objects")):
            return p, None  # bare repo
        return None, p      # plain code folder, no history

    def inventory(self) -> list:
        """All bundle files (git internals hidden - use the git tools for history)."""
        files = []
        for dp, dn, fn in os.walk(self.root):
            dn[:] = [d for d in dn if d != ".git" and not d.endswith(".git")]
            for f in fn:
                files.append(os.path.relpath(os.path.join(dp, f), self.root).replace("\\", "/"))
        return sorted(files)

    def coverage(self) -> dict:
        """Which core evidence source types exist (used to cap confidence when most are missing)."""
        logs = [f for f in self.inventory() if f.startswith("logs/") or f.endswith(".log")]
        return {"logs": bool(logs), "run_history": "run_history" in self.parts, "metrics": "metrics" in self.parts,
                "change_history": bool(self.git_dir()[0]), "config": "config" in self.parts, "lineage": "lineage" in self.parts}

    def fingerprint(self) -> str:
        """SHA-256 over every file in the bundle - compared before/after a run to PROVE nothing changed."""
        h = hashlib.sha256()
        for dp, dn, fn in sorted(os.walk(self.root)):
            dn.sort()
            for f in sorted(fn):
                fp = os.path.join(dp, f)
                h.update(os.path.relpath(fp, self.root).encode())
                with open(fp, "rb") as fh:
                    h.update(fh.read())
        return h.hexdigest()
