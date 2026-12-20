"""Benchmark table from viewguard run records: time, tokens, calls, guard rejections, proof.

Usage: python3 tools/bench.py [runs_dir] [--all]
By default only real-API runs are shown (mock-model runs with --all).
"""
import json
import sys
from collections import Counter
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--")]
runs = Path(args[0] if args else "../Evidence/runs")
show_all = "--all" in sys.argv

REJECT_KINDS = [
    ("still failing", "still failing"),
    ("shrinking", "text shrink"),
    ("default screen changed", "default moved"),
    ("labels/controls removed", "label removed"),
    ("model call failed", "call failed"),
    ("does not build", "no build"),
]


def kind_of(reasons):
    text = "; ".join(reasons or [])
    return next((label for key, label in REJECT_KINDS if key in text), "other")


rows = []
for p in sorted(runs.glob("*/run.json")):
    r = json.loads(p.read_text())
    calls = r.get("calls", [])
    is_mock = all(str(c.get("served_model", "")).startswith("mock-") for c in calls)
    if (not calls or is_mock) and not show_all:
        continue
    cands = r.get("candidates", [])
    rejected = [c for c in cands if not c.get("passed")]
    kinds = Counter(kind_of(c.get("rejected_by")) for c in rejected)
    win = r.get("winner") or {}
    states = r.get("states", [])
    rows.append({
        "run": r.get("run_id", p.parent.name),
        "screen": r.get("screen", "?"),
        "mode": "baseline:" + r["baseline"] if r.get("baseline") else ("fix" if cands or win else "check"),
        "wall_s": r.get("total_wall_s", "-"),
        "race_s": r.get("fix_wall_s", "-"),
        "states": len(states),
        "held_out": sum(1 for s in states if s.get("held_out")),
        "fail": sum(1 for f in r.get("findings", []) if f.get("severity") == "failure"),
        "missed": r.get("nexus", {}).get("grid_missed_by_nexus", "-"),
        "calls": len(calls),
        "tok_in": sum(c.get("tokens_in", 0) for c in calls),
        "tok_out": sum(c.get("tokens_out", 0) for c in calls),
        "models": ",".join(sorted({str(c.get("served_model")) for c in calls})),
        "cands": len(cands),
        "rej": ",".join(f"{k}:{v}" for k, v in kinds.items()) or "-",
        "winner": f"{win.get('id')} {win.get('strategy')} {win.get('diff_lines')}L" if win else ("none" if cands else "-"),
    })

if not rows:
    print("no runs with Nexus calls")
    sys.exit(0)
cols = list(rows[0].keys())
w = [max(len(c), *(len(str(r[c])) for r in rows)) for c in cols]
print("  ".join(c.ljust(n) for c, n in zip(cols, w)))
for r in rows:
    print("  ".join(str(r[c]).ljust(n) for c, n in zip(cols, w)))
