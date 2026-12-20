"""Print one table line per viewguard run record. Usage: summarize.py [runs_dir]"""
import json
import sys
from pathlib import Path

runs = Path(sys.argv[1] if len(sys.argv) > 1 else "../Evidence/runs")
rows = []
for p in sorted(runs.glob("*/run.json")):
    r = json.loads(p.read_text())
    fails = [f for f in r.get("findings", []) if f.get("severity") == "failure"]
    warns = [f for f in r.get("findings", []) if f.get("severity") == "warning"]
    win = r.get("winner") or {}
    cands = r.get("candidates", [])
    calls = r.get("calls", [])
    rows.append((
        r.get("run_id", p.parent.name), r.get("screen", "?"),
        len(r.get("states", [])), len(fails), len(warns), len(r.get("pre_existing", [])),
        r.get("nexus", {}).get("grid_missed_by_nexus", "-"),
        (f"{win.get('id')} {win.get('strategy')}" if win else "-"),
        r.get("fix_wall_s", "-"),
        sum(c.get("elapsed_s", 0) for c in cands) or "-",
        len(calls), sum(c.get("tokens_in", 0) + c.get("tokens_out", 0) for c in calls),
        r.get("baseline", ""),
    ))

hdr = ("run", "screen", "states", "fail", "warn", "pre", "missed", "winner", "wall_s", "sum_s", "calls", "tokens", "baseline")
w = [max(len(str(x)) for x in col) for col in zip(hdr, *rows)] if rows else [len(h) for h in hdr]
print("  ".join(h.ljust(n) for h, n in zip(hdr, w)))
for row in rows:
    print("  ".join(str(x).ljust(n) for x, n in zip(row, w)))
