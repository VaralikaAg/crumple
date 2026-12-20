"""viewguard check <Screen>: render the fixed grid + Nexus states, apply fixed rules, report."""
import argparse
import json
import re
import sys
import time

import difflib

from . import checks, engine, fix, live, nexus, ocr, report
from . import states as stategen

# Fixed grid: no AI decides these. Each state is (id_suffix, device, dark, text_size, locale).
GRID = [
    ("default", "iphone", False, None, None),
    ("large-text", "iphone", False, "ax5", None),
    ("small-phone", "iphone-small", False, None, None),
    ("small+large-text", "iphone-small", False, "ax5", None),
    ("dark", "iphone", True, None, None),
    ("dark+large-text", "iphone", True, "ax5", None),
    ("german-locale", "iphone", False, None, "de"),
]

CANVAS = {"iphone": (402, 874), "iphone-small": (375, 667), "iphone-max": (440, 956)}


def fixtures_path(root):
    cfg = json.loads((root / ".simless.json").read_text())
    p = root / cfg.get("kitDir", "") / "SimlessFixtures.swift"
    if not p.exists():
        raise engine.EngineError(f"fixtures file not found: {p}")
    return p


def screen_fixtures(root, screen):
    names = re.findall(r'r\.add\("([^"]+)"\)', fixtures_path(root).read_text())
    return [n for n in names if n == screen or n.startswith(screen + ".")]


def safe_name(sid):
    """A fixture name may contain '/' (simless folder prefixes); make it one filename."""
    return sid.replace("/", "_").replace("@", "__").replace("+", "_")


def base_fixture(fixtures, screen):
    """The default state is the fixture named exactly like the screen; None if absent."""
    return screen if screen in fixtures else None


def check_state(root, run_dir, fixture, suffix, device, dark, text_size, locale):
    """Render one state and apply the rules. Returns (sid, findings, png_path, nodes)."""
    sid = f"{fixture}@{suffix}"
    png = run_dir / f"{safe_name(sid)}.png"
    tree, err = engine.render(root, fixture, png, device=device, dark=dark, text_size=text_size, locale=locale)
    if err is not None:
        return sid, [{"rule": "crash", "severity": "failure", "subject": fixture, "detail": err}], None, []
    nodes = tree.get("nodes", [])
    findings = checks.tree_findings(tree.get("issues", [])) + checks.node_findings(nodes)
    canvas_w, canvas_h = CANVAS[device]
    targets = checks.ocr_targets(nodes, canvas_w, canvas_h)
    results = ocr.read_labels(png, canvas_w, canvas_h, [(label, *f) for _, label, f in targets])
    findings += checks.cut_off_findings(nodes, results, targets)
    findings += checks.spacing_findings(nodes)
    if png is not None:
        findings += checks.contrast_findings(nodes, png, canvas_w, canvas_h)
    return sid, findings, png, nodes


def render_states(root, run_dir, fixtures, screen, nexus_meta=None):
    """Render every fixture over the grid. Returns (states, by_state, default_nodes)."""
    nexus_meta = nexus_meta or {}
    states, by_state, default_nodes = [], {}, []
    nodes_by_id = {}
    for fixture in fixtures:
        meta = nexus_meta.get(fixture)
        for suffix, device, dark, text_size, locale in GRID:
            sid, findings, png, nodes = check_state(root, run_dir, fixture, suffix, device, dark, text_size, locale)
            nodes_by_id[sid] = nodes
            states.append({
                "id": sid, "fixture": fixture, "device": device, "dark": dark,
                "text_size": text_size, "locale": locale, "png": png.name if png else None,
                "source": "nexus" if meta else "fixture",
                "why": meta["reason"] if meta else None,
                "held_out": False,
            })
            by_state[sid] = findings
            if sid == f"{screen}@default":
                default_nodes = nodes
    # Cross-state rule: labels must grow at the largest text size (default vs ax5).
    for fixture in fixtures:
        d, l = f"{fixture}@default", f"{fixture}@large-text"
        if d in nodes_by_id and l in nodes_by_id:
            by_state[l] = by_state.get(l, []) + checks.scale_findings(nodes_by_id[d], nodes_by_id[l])
    return states, by_state, default_nodes


def split_findings(states, by_state, screen):
    """Baseline split. Returns (new, existing). Raises ValueError when the base fixture is absent."""
    base_id = f"{screen}@default"
    if base_id not in by_state:
        raise ValueError(f"no state {base_id}; cannot take a default baseline")
    base_keys = {checks.key(f) for f in by_state[base_id]}
    new, existing = [], []
    for s in states:
        for f in by_state[s["id"]]:
            rec = {"state": s["id"], **f}
            (existing if checks.key(f) in base_keys else new).append(rec)
    return new, existing


def nexus_states_for(root, screen, fixtures_file, mode, client=None):
    """Ask Nexus for hostile states and compile-filter them.

    Returns (kept, dropped, calls, note, client).
    """
    try:
        if client is None:
            client = nexus.Nexus()
        source, _ = stategen.screen_source(root, screen)
        if source is None:
            raise nexus.NexusError(f"no `struct {screen}View` found in sourceDirs")
        reply, _ = client.json_chat(stategen.build_messages(screen, source), stategen.STATE_SCHEMA, step="states")
        generated = stategen.parse_states(reply, screen)
        kept, dropped = stategen.install_and_filter(
            fixtures_file, screen, generated, reload_fn=lambda: engine.reload(root)[0])
        return kept, dropped, client.calls, None, client
    except (nexus.NexusError, engine.EngineError, ValueError) as e:
        if mode == "nexus":
            raise engine.EngineError(f"nexus states failed: {e}") from e
        return [], [], (client.calls if client else []), f"nexus states skipped ({e})", client


def main(argv=None):
    ap = argparse.ArgumentParser(prog="viewguard")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="find breaking states for a screen")
    c.add_argument("screen")
    c.add_argument("--repo", default=".", help="path inside the app repo (default: cwd)")
    c.add_argument("--no-build", action="store_true", help="skip `simless up`")
    c.add_argument("--states", choices=["grid", "nexus", "both"], default="both",
                   help="grid = fixed grid only, nexus = Nexus-written states only, both = grid + nexus")
    c.add_argument("--json", action="store_true", help="print the run record as JSON")
    f = sub.add_parser("fix", help="find breaking states, race fixes, prove the winner")
    f.add_argument("screen")
    f.add_argument("--repo", default=".", help="path inside the app repo (default: cwd)")
    f.add_argument("--no-build", action="store_true", help="skip `simless up`")
    f.add_argument("--states", choices=["grid", "nexus", "both"], default="both")
    f.add_argument("--apply", action="store_true", help="write the winning patch to your file")
    f.add_argument("--baseline", choices=["oneshot"],
                   help="evidence baseline: one generic 'make it robust' ask, no findings, one round")
    f.add_argument("--live", action="store_true",
                   help="write live.html in the run dir as the run happens: screenshot cards, "
                        "code hunks, agent turns. Open it in a browser; it refreshes itself")
    f.add_argument("--strategies", default=None,
                   help="comma-separated subset of reflow,wrap,scroll,agent (default: all four). "
                        "A trusted daily run can use e.g. 'scroll,agent' to spend fewer tokens")
    f.add_argument("--json", action="store_true", help="print the run record as JSON")
    a = ap.parse_args(argv)
    a.t_start = time.monotonic()  # total_wall_s: the one-command cost for the benchmark
    if a.cmd == "fix" and getattr(a, "strategies", None):
        # Fail at parse time, not after the check phase: a typo should cost
        # milliseconds, not a full render pass.
        bad = [s.strip() for s in a.strategies.split(",")
               if s.strip() and s.strip() not in fix.STRATEGIES + ["oneshot"]]
        if bad:
            print(f"viewguard: unknown strategies {bad}; choose from {fix.STRATEGIES + ['oneshot']}",
                  file=sys.stderr)
            return 2

    try:
        root = engine.find_root(a.repo)
        fixtures_file = fixtures_path(root)
        fixtures = screen_fixtures(root, a.screen)
        if not fixtures:
            print(f"viewguard: no fixture named {a.screen} (or {a.screen}.*) in SimlessFixtures.swift", file=sys.stderr)
            return 2
        if not a.no_build:
            print(f"{a.screen}: building the app headlessly (no Simulator)…", file=sys.stderr, flush=True)
            engine.up(root)
        kept, dropped, calls, nexus_note, client = ([], [], [], None, None)
        if a.states in ("nexus", "both"):
            print("  asking Fireworks Nexus to invent hostile states from the source…", file=sys.stderr, flush=True)
            kept, dropped, calls, nexus_note, client = nexus_states_for(
                root, a.screen, fixtures_file, a.states)
            if nexus_note:
                print(f"viewguard: {nexus_note}", file=sys.stderr)
            fixtures = screen_fixtures(root, a.screen)
    except engine.EngineError as e:
        print(f"viewguard: {e}", file=sys.stderr)
        return 2

    nexus_meta = {s["name"]: s for s in kept}
    if a.states == "nexus":
        # The plain screen fixture still renders: it is the default baseline the
        # "caused by a state" rule compares against.
        fixtures = [f for f in fixtures if f in nexus_meta or f == base_fixture(fixtures, a.screen)]

    run_id = time.strftime("%Y%m%d-%H%M%S")
    run_dir = root / ".viewguard" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    # A finding counts as caused by a state only if the default state passes the same rule.
    if base_fixture(fixtures, a.screen) is None:
        print(f"viewguard: no fixture named exactly {a.screen}; cannot take a default baseline",
              file=sys.stderr)
        return 2
    print(f"  rendering {a.screen} in every state and checking it with fixed rules…", file=sys.stderr, flush=True)
    states, by_state, default_nodes = render_states(root, run_dir, fixtures, a.screen, nexus_meta)
    new, existing = split_findings(states, by_state, a.screen)

    failures = [f for f in new if f["severity"] == "failure"]
    warnings = [f for f in new if f["severity"] == "warning"]

    # Hold out a third of the breaking states (at least one): the fixer never sees them.
    held = stategen.hold_out({f["state"] for f in failures})
    for s in states:
        s["held_out"] = s["id"] in held

    source_of = {s["id"]: s["source"] for s in states}
    grid_keys = {checks.key(f) for f in failures if source_of[f["state"]] != "nexus"}
    nexus_keys = {checks.key(f) for f in failures if source_of[f["state"]] == "nexus"}
    missed = len(nexus_keys - grid_keys)

    record = {
        "screen": a.screen, "run_id": run_id, "states": states,
        "findings": new, "pre_existing": existing,
        "nexus": {"kept": [s["name"] for s in kept], "dropped": [s["id"] for s in dropped],
                  "note": nexus_note, "grid_missed_by_nexus": missed},
        "calls": calls,
    }

    if a.cmd == "fix":
        return run_fix_command(a, root, run_id, run_dir, states, failures, new, existing,
                               fixtures, nexus_meta, kept, dropped, nexus_note, missed,
                               held, default_nodes, client, calls)

    if a.json:
        print(json.dumps(record, indent=2, ensure_ascii=False))
    else:
        print(f"{a.screen}: {len(states)} states, {len(failures)} failure(s), {len(warnings)} warning(s)")
        for f in new:
            tag = "FAIL" if f["severity"] == "failure" else "warn"
            print(f"  {tag} [{f['rule']}] {f['state']}: {f['detail']}")
        if existing:
            print(f"  {len(existing)} finding(s) already present in the default state (listed in run.json)")
        if kept or dropped or nexus_note:
            print(f"  nexus: {len(kept)} state(s) kept, {len(dropped)} dropped (did not compile), "
                  f"{missed} failure kind(s) the grid missed")
        if held:
            print(f"  held out from the fixer: {', '.join(sorted(held))}")
        print(f"  run: {run_dir / 'run.json'}")
    record["total_wall_s"] = round(time.monotonic() - a.t_start, 1)
    (run_dir / "run.json").write_text(json.dumps(record, indent=2, ensure_ascii=False))
    report.write_report(record, run_dir)
    return 1 if failures else 0


def run_fix_command(a, root, run_id, run_dir, states, failures, new, existing, fixtures,
                    nexus_meta, kept, dropped, nexus_note, missed, held, default_nodes,
                    client, calls):
    record = {
        "screen": a.screen, "run_id": run_id, "states": states,
        "findings": new, "pre_existing": existing,
        "nexus": {"kept": [s["name"] for s in kept], "dropped": [s["id"] for s in dropped],
                  "note": nexus_note, "grid_missed_by_nexus": missed},
        "candidates": [], "winner": None, "patch": None, "applied": False,
        "calls": list(calls),
    }
    if not failures:
        print(f"{a.screen}: no failures to fix ({len(states)} states checked)")
        record["total_wall_s"] = round(time.monotonic() - a.t_start, 1)
        (run_dir / "run.json").write_text(json.dumps(record, indent=2, ensure_ascii=False))
        report.write_report(record, run_dir)
        return 0

    source, path = stategen.screen_source(root, a.screen)
    if source is None:
        print(f"viewguard: no `struct {a.screen}View` found in sourceDirs", file=sys.stderr)
        return 2
    if client is None:
        try:
            client = nexus.Nexus()
        except nexus.NexusError as e:
            print(f"viewguard: fix needs Nexus: {e}", file=sys.stderr)
            return 2

    print(f"{a.screen}: {len(failures)} failure(s) across {len(states)} states; fixing")
    visible = [f for f in failures if f["state"] not in held]
    orig_png = run_dir / f"{safe_name(a.screen + '@default')}.png"
    baseline = getattr(a, "baseline", None)
    strategies = ["oneshot"] if baseline == "oneshot" else None
    if strategies is None and getattr(a, "strategies", None):
        strategies = [s.strip() for s in a.strategies.split(",") if s.strip()] or None
    on_event = None
    if getattr(a, "live", False):
        live_view = live.LiveView(run_dir)
        on_event = live_view.event
        print(f"  live view: {live_view.path} (open in a browser; it refreshes itself)")
    t0 = time.monotonic()
    candidates, winner, winner_source = fix.run_fix(
        root, a.screen, path.relative_to(root), source, fixtures,
        [] if strategies else visible, run_dir, orig_png, default_nodes, nexus_meta, client,
        max_rounds=1 if strategies else 2, strategies=strategies, held=held,
        on_event=on_event)
    record["fix_wall_s"] = round(time.monotonic() - t0, 1)
    if on_event:
        on_event("done", text=("fixed by " + winner["strategy"]) if winner else "not fixed")
    if baseline:
        record["baseline"] = baseline

    record["candidates"] = candidates
    record["winner"] = winner
    record["calls"] = client.calls
    if winner:
        patch = "".join(difflib.unified_diff(
            source.splitlines(keepends=True), winner_source.splitlines(keepends=True),
            fromfile=f"a/{path.relative_to(root)}", tofile=f"b/{path.relative_to(root)}"))
        record["patch"] = patch
        (run_dir / "candidate.patch").write_text(patch)
        if a.apply:
            path.write_text(winner_source)
            ok, out = engine.reload(root)
            record["applied"] = ok
            if not ok:
                print(f"viewguard: --apply wrote the file but the reload failed; "
                      f"rebuild with `simless up`: {out[-300:]}", file=sys.stderr)

    record["total_wall_s"] = round(time.monotonic() - a.t_start, 1)
    (run_dir / "run.json").write_text(json.dumps(record, indent=2, ensure_ascii=False))
    report.write_report(record, run_dir)
    if winner:
        print(f"  fixed by {winner['id']} ({winner['strategy']}): {winner['diff_lines']} changed lines"
              + (", applied to your file" if a.apply else f"; patch at {run_dir / 'candidate.patch'}"))
        if not a.apply:
            print("  re-run with --apply to write it to your file")
        return 0
    print("  not fixed: no candidate passed the guards (see report.html)")
    print(f"  run: {run_dir / 'report.html'}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
