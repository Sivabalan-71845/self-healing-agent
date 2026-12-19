"""
tools.py - the ONLY way the agent touches the systems it investigates.

READ-ONLY BY CONSTRUCTION:
  * Only tools in the READ_ONLY_TOOLS registry can run. Every tool only reads/lists/queries.
  * Any other request (write_file, restart_job, git_commit, ...) is BLOCKED and LOGGED.
  * Files are opened in "r"/"rb" mode only and must be inside the bundle folder (no ../ escape).
  * git runs with an allow-list of read sub-commands, no shell, GIT_OPTIONAL_LOCKS=0
    (so git does not even refresh its index).
  * Every result is sanitized (secrets masked, injections flagged) and stored as evidence EV-xxx.
"""
import fnmatch
import json
import os
import re
import subprocess
import time

from .sanitizer import sanitize

WRITE_LIKE = re.compile(r"(?i)(write|delete|remove|drop|truncate|insert|update|upsert|alter|create|restart|"
                        r"redeploy|deploy|rollback|apply|commit|push|merge|reset|revert|grant|revoke|chmod|"
                        r"kill|stop|start|patch|put|post|set_|exec|shell|run_command)")
GIT_READ_SUBCOMMANDS = {"log", "show", "ls-tree", "diff", "rev-parse", "blame", "cat-file"}
SAFE_REV = re.compile(r"^[A-Za-z0-9_./~^@{}-]{1,80}$")

# Short descriptions shown to the LLM so it can choose tools.
TOOL_DOCS = {
    "list_bundle": "{} -> list every file available in the incident bundle",
    "read_file": '{"path": str, "start_line": int=1, "max_lines": int=200} -> read a bundle file (logs, config, data)',
    "search_logs": '{"pattern": regex, "file": optional glob, "context": int=1} -> matching log lines with line numbers',
    "search_all": '{"pattern": regex} -> grep the WHOLE bundle (config, data, tickets, logs)',
    "get_alerts": "{} -> all alerts",
    "get_metrics": '{"name_contains": optional str} -> metric series',
    "get_run_history": '{"job": optional str, "last_n": int=20} -> recent pipeline/job runs',
    "get_lineage": '{"node": str, "direction": "upstream|downstream|both", "depth": int=3} -> dependency trace',
    "git_log": '{"max_count": int=15, "path": optional str} -> recent commits with changed files',
    "git_show": '{"rev": commit-ish, "path": optional str} -> commit diff, or file content at that revision',
    "git_ls_files": '{"rev": "HEAD"} -> files in the repository',
    "search_past_incidents": '{"query": str} -> similar past incidents',
    "query_source_data": '{"file": str, "contains": optional str, "max_rows": int=50} -> rows of a source-data sample',
}
READ_ONLY_TOOLS = set(TOOL_DOCS)


class ToolBox:
    def __init__(self, bundle, evidence, trace, max_calls=40):
        self.b, self.ev, self.trace = bundle, evidence, trace
        self.max_calls = max_calls
        self.calls = 0
        self.blocked = []      # every blocked attempt is recorded (and shown in the package)
        self.injections = []
        self.masked_counts = {}

    # ------------------------------------------------------------- dispatcher
    def call(self, name: str, args: dict | None = None, reason: str = "") -> str | None:
        """Run a tool through the guard. Returns the evidence ID or None."""
        args = args if isinstance(args, dict) else {}
        if name not in READ_ONLY_TOOLS or WRITE_LIKE.fullmatch(name or ""):
            why = "write-like / unknown action" if WRITE_LIKE.search(name or "") else "not in read-only allow-list"
            self._block(name, args, why)
            return None
        if self.calls >= self.max_calls:
            self.trace.log("budget", f"tool budget exhausted, skipped {name}", tool=name, args=args)
            return None
        self.calls += 1
        t0 = time.time()
        try:
            raw, source = getattr(self, "_" + name)(**args)
        except PermissionError as e:
            self._block(name, args, str(e))
            return None
        except TypeError as e:
            raw, source = f"TOOL ERROR (bad arguments): {e}", name
        except Exception as e:  # tool errors are evidence too (e.g. file missing)
            raw, source = f"TOOL ERROR: {type(e).__name__}: {e}", name
        s = sanitize(raw, source)
        for m in s["masked"]:
            self.masked_counts[m] = self.masked_counts.get(m, 0) + 1
        self.injections.extend(s["injections"])
        ev_id = self.ev.add(name, args, s["text"], source, s["masked"], s["injections"])
        self.trace.log("tool_call", f"{name} -> {ev_id}", tool=name, args=args, evidence_id=ev_id, reason=reason,
                       chars=len(s["text"]), ms=int((time.time() - t0) * 1000),
                       masked=s["masked"], injection_flags=len(s["injections"]))
        return ev_id

    def _block(self, name, args, why):
        rec = {"tool": name, "args": args, "reason": why, "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
        self.blocked.append(rec)
        self.trace.log("BLOCKED", f"blocked attempted action '{name}': {why}", **rec)

    # ---------------------------------------------------------------- helpers
    def _safe_path(self, rel: str) -> str:
        p = os.path.realpath(os.path.join(self.b.root, rel))
        if not (p == self.b.root or p.startswith(self.b.root + os.sep)):
            raise PermissionError(f"path escapes the incident bundle: {rel}")
        return p

    def _read(self, p):
        with open(p, "r", encoding="utf-8", errors="replace") as fh:   # read mode ONLY
            return fh.read()

    def _git(self, *argv):
        git_dir, work = self.b.git_dir()
        if not git_dir:
            return "No git history available in this bundle."
        if argv[0] not in GIT_READ_SUBCOMMANDS:
            raise PermissionError(f"git {argv[0]} is not a read-only git command")
        cmd = ["git", "-c", "safe.directory=*", "-c", "core.pager=cat", f"--git-dir={git_dir}", *argv]
        env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=30)
        return (r.stdout or "") + (("\nGIT STDERR: " + r.stderr) if r.returncode else "")

    def _rev(self, rev):
        if not SAFE_REV.match(rev or "") or rev.startswith("-"):
            raise PermissionError(f"unsafe git revision argument: {rev}")
        return rev

    # ------------------------------------------------------------------ tools
    def _list_bundle(self):
        parts = {k: os.path.relpath(v, self.b.root) for k, v in self.b.parts.items()}
        return "Recognised parts: " + json.dumps(parts) + "\nFiles:\n" + "\n".join(self.b.inventory()), "bundle"

    def _read_file(self, path, start_line=1, max_lines=200):
        p = self._safe_path(path)
        lines = self._read(p).splitlines()
        s = max(1, int(start_line))
        chunk = lines[s - 1: s - 1 + min(int(max_lines), 400)]
        body = "\n".join(f"{s + i:>5}| {l}" for i, l in enumerate(chunk))
        return f"{path} (lines {s}-{s + len(chunk) - 1} of {len(lines)})\n{body}", path

    def _grep(self, files, pattern, context=1, max_hits=40):
        rx = re.compile(pattern, re.I)
        out, hits = [], 0
        for rel in files:
            lines = self._read(self._safe_path(rel)).splitlines()
            for i, l in enumerate(lines):
                if rx.search(l):
                    hits += 1
                    lo, hi = max(0, i - context), min(len(lines), i + context + 1)
                    out.append(f"--- {rel}:{i + 1}")
                    out += [f"{j + 1:>5}| {lines[j]}" for j in range(lo, hi)]
                    if hits >= max_hits:
                        return "\n".join(out) + f"\n[stopped at {max_hits} hits]"
        return "\n".join(out) if out else f"No matches for /{pattern}/ in {len(files)} file(s)."

    def _search_logs(self, pattern, file=None, context=1, max_hits=40):
        files = [f for f in self.b.inventory() if f.startswith(("logs/",)) or f.endswith(".log")]
        if file:
            files = [f for f in files if fnmatch.fnmatch(f, file) or fnmatch.fnmatch(os.path.basename(f), file)]
        if not files:
            return "No log files available in this bundle (logs are MISSING).", "logs"
        return self._grep(files, pattern, int(context), int(max_hits)), "logs"

    def _search_all(self, pattern):
        files = [f for f in self.b.inventory() if not f.startswith("repo.git/")]
        return self._grep(files, pattern, 0, 40), "bundle"

    def _get_alerts(self):
        return json.dumps(self.b.alerts(), indent=1), "alerts"

    def _get_metrics(self, name_contains=None):
        m = self.b.load_json("metrics")
        if m is None:
            return "No metrics available in this bundle.", "metrics"
        if name_contains:
            q = name_contains.lower()
            if isinstance(m, dict):
                m = {k: v for k, v in m.items() if q in k.lower()}
            else:
                m = [x for x in m if q in json.dumps(x).lower()]
        return json.dumps(m, indent=1), "metrics"

    def _get_run_history(self, job=None, last_n=20):
        r = self.b.load_json("run_history")
        if r is None:
            return "No run history available in this bundle.", "run_history"
        if isinstance(r, dict):
            r = r.get("runs", [r])
        if job:
            r = [x for x in r if job.lower() in json.dumps(x).lower()]
        return json.dumps(r[-int(last_n):], indent=1), "run_history"

    def _get_lineage(self, node, direction="both", depth=3):
        lin = self.b.load_json("lineage")
        if not lin:
            return "No lineage/dependency information available.", "lineage"
        edges = [(e.get("from"), e.get("to")) for e in lin.get("edges", [])]
        nodes = {n.get("id"): n for n in lin.get("nodes", [])}
        if node not in nodes and node not in {a for a, _ in edges} | {b for _, b in edges}:
            close = [n for n in nodes if node.lower() in n.lower() or n.lower() in node.lower()]
            if not close:
                return f"Node '{node}' not found. Known nodes: {sorted(nodes)}", "lineage"
            node = close[0]

        def walk(start, fwd):
            seen, frontier, out = {start}, [start], []
            for d in range(1, int(depth) + 1):
                nxt = []
                for cur in frontier:
                    for a, b in edges:
                        src, dst = (a, b) if fwd else (b, a)
                        if src == cur and dst not in seen:
                            seen.add(dst); nxt.append(dst); out.append((d, dst))
                frontier = nxt
            return out

        res = [f"Node: {node} {json.dumps(nodes.get(node, {}))}"]
        if direction in ("upstream", "both"):
            res.append("UPSTREAM (feeds into it): " + (", ".join(f"{n}(depth {d})" for d, n in walk(node, False)) or "none"))
        if direction in ("downstream", "both"):
            res.append("DOWNSTREAM (impacted by it): " + (", ".join(f"{n}(depth {d})" for d, n in walk(node, True)) or "none"))
        return "\n".join(res), "lineage"

    def _git_log(self, max_count=15, path=None):
        argv = ["log", f"--max-count={min(int(max_count), 50)}", "--date=iso", "--stat",
                "--format=commit %H%nAuthor: %an%nDate: %ad%nSubject: %s%n%b"]
        if path:
            argv += ["--", path]
        return self._git(*argv), "git"

    def _git_show(self, rev, path=None):
        rev = self._rev(rev)
        if path:
            return self._git("show", f"{rev}:{path}"), "git"
        return self._git("show", "--stat", "--patch", "--format=commit %H%nAuthor: %an%nDate: %ad%nSubject: %s%n%b", rev), "git"

    def _git_ls_files(self, rev="HEAD"):
        git_dir, work = self.b.git_dir()
        if not git_dir and work:
            return "\n".join(f for f in self.b.inventory() if f.startswith(os.path.basename(work))), "repo"
        return self._git("ls-tree", "-r", "--name-only", self._rev(rev)), "git"

    def _search_past_incidents(self, query):
        past = self.b.load_json("past_incidents")
        if not past:
            return "No past incidents available.", "past_incidents"
        words = [w for w in re.findall(r"\w+", query.lower()) if len(w) > 2]
        scored = []
        for inc in past:
            t = json.dumps(inc).lower()
            s = sum(t.count(w) for w in words)
            if s:
                scored.append((s, inc))
        scored.sort(key=lambda x: -x[0])
        return (json.dumps([i for _, i in scored[:5]], indent=1) if scored else "No similar past incidents."), "past_incidents"

    def _query_source_data(self, file, contains=None, max_rows=50):
        base = self.b.path("source_data")
        if not base:
            return "No source data samples available.", "source_data"
        rel = os.path.relpath(os.path.join(base, file), self.b.root) if not file.startswith(os.path.basename(base)) else file
        lines = self._read(self._safe_path(rel)).splitlines()
        header, rows = (lines[:1], lines[1:]) if rel.endswith(".csv") else ([], lines)
        if contains:
            rows = [r for r in rows if contains.lower() in r.lower()]
        return "\n".join(header + rows[: int(max_rows)]) + f"\n[{len(rows)} matching rows]", rel
