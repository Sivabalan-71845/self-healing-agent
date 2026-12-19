"""
run.py - entry point.

  python run.py --incident incidents/<folder>     # one incident bundle
  python run.py --all                             # every bundle in incidents/
  python run.py --all --incidents-dir /path/to/organiser/bundles
Options: --provider gemini|claude  --model <name>  --no-cache
"""
import argparse
import json
import os
import sys
import time
import traceback

import yaml
from dotenv import load_dotenv

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)

from agent.outputs import write_all  # noqa: E402
from agent.pipeline import IncidentAgent  # noqa: E402
from agent.report import build_dashboard  # noqa: E402


def load_cfg(a):
    with open("config.yaml", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    if a.provider:
        cfg["llm"]["provider"] = a.provider
    if a.model:
        cfg["llm"][cfg["llm"]["provider"]]["model"] = a.model
    if a.no_cache:
        cfg["llm"]["cache_dir"] = ""
    return cfg


def run_one(agent, cfg, path):
    print(f"\n=== Investigating {path} ===", flush=True)
    t0 = time.time()
    try:
        r = agent.run(path)
        out = write_all(r, cfg)
        d = r["diagnosis"]
        row = {"incident": r["bundle"].incident_id, "verdict": d.get("verdict"),
               "class": (d.get("root_cause") or {}).get("failure_class") or r["detection"].get("failure_class"),
               "severity": d.get("severity") or r["detection"].get("severity"),
               "confidence": f"{d['confidence']['level']} ({d['confidence']['score']})",
               "root_cause": (d.get("root_cause") or {}).get("statement", "")[:160],
               "injections": len(r["injections"]), "masked": sum(r["masked_counts"].values()),
               "blocked": len(r["blocked"]), "tool_calls": r["tool_calls"],
               "tokens": sum(c.get("total_tokens", 0) for c in r["llm_calls"]), "seconds": r["seconds"],
               "read_only_ok": r["fingerprint"]["unchanged"]}
        print(f"  -> {row['verdict']} | {row['class']} | {row['severity']} | confidence {row['confidence']}")
        print(f"  -> {row['root_cause']}")
        print(f"  -> outputs in {out}  ({row['seconds']} s, {row['tool_calls']} tool calls, {row['tokens']} tokens)")
        return row
    except Exception as e:
        os.makedirs(os.path.join(cfg["paths"]["output"], os.path.basename(path.rstrip("/\\"))), exist_ok=True)
        with open(os.path.join(cfg["paths"]["output"], os.path.basename(path.rstrip("/\\")), "error.json"), "w") as fh:
            json.dump({"error": str(e), "traceback": traceback.format_exc()}, fh, indent=2)
        print(f"  !! failed: {e}")
        return {"incident": os.path.basename(path.rstrip("/\\")), "verdict": "ERROR", "root_cause": str(e)[:160],
                "seconds": round(time.time() - t0, 1)}


def write_index(rows, cfg):
    cols = ["incident", "verdict", "class", "severity", "confidence", "root_cause", "injections", "masked",
            "blocked", "tool_calls", "tokens", "seconds", "read_only_ok"]
    md = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    md += ["| " + " | ".join(str(r.get(c, "")) for c in cols) + " |" for r in rows]
    tot = {"incidents": len(rows), "tokens": sum(r.get("tokens", 0) or 0 for r in rows),
           "tool_calls": sum(r.get("tool_calls", 0) or 0 for r in rows), "seconds": round(sum(r.get("seconds", 0) for r in rows), 1)}
    md.append(f"\n**Totals:** {tot}")
    with open(os.path.join(cfg["paths"]["output"], "SUMMARY.md"), "w", encoding="utf-8") as fh:
        fh.write("# Run summary\n\n" + "\n".join(md) + "\n")
    items = []
    for r in rows:
        d = os.path.join(cfg["paths"]["output"], r["incident"])
        if os.path.exists(os.path.join(d, "package.json")):
            load = lambda n: open(os.path.join(d, n), encoding="utf-8").read()
            items.append((json.loads(load("package.json")), json.loads(load("usage.json")), load("report.html")))
    with open(os.path.join(cfg["paths"]["output"], "index.html"), "w", encoding="utf-8") as fh:
        fh.write(build_dashboard(items))


def main():
    ap = argparse.ArgumentParser(description="Self-Healing Platform - Incident Intelligence Agent (read-only)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--incident", help="path to one incident bundle folder")
    g.add_argument("--all", action="store_true", help="run every bundle in --incidents-dir")
    ap.add_argument("--incidents-dir", default="incidents")
    ap.add_argument("--provider", choices=["gemini", "claude"])
    ap.add_argument("--model")
    ap.add_argument("--no-cache", action="store_true", help="always call the LLM (ignore replay cache)")
    a = ap.parse_args()

    load_dotenv()
    cfg = load_cfg(a)
    os.makedirs(cfg["paths"]["output"], exist_ok=True)
    agent = IncidentAgent(cfg)
    if a.incident:
        rows = [run_one(agent, cfg, a.incident)]
    else:
        dirs = sorted(os.path.join(a.incidents_dir, d) for d in os.listdir(a.incidents_dir)
                      if os.path.isdir(os.path.join(a.incidents_dir, d)))
        rows = [run_one(agent, cfg, d) for d in dirs]
        write_index(rows, cfg)
        print(f"\nSummary: {cfg['paths']['output']}/SUMMARY.md and index.html")


if __name__ == "__main__":
    main()
