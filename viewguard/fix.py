"""viewguard fix: race 3 Nexus strategies in parallel, accept only a proven patch.

Each candidate runs in its own temporary copy of the repo (deleted afterwards),
so model-written Swift never touches the user's files and never sees held-out
states. The user's file is written only with --apply.
"""
import base64
import concurrent.futures
import difflib
import json
import shutil
import tempfile
import threading
import time
from pathlib import Path

from . import cli, engine, guard, nexus, pixels

STRATEGIES = ["reflow", "wrap", "scroll", "agent"]

# Hard budgets for the agent candidate. First one hit ends the loop with a recorded
# reason; the model never controls how long it runs. Real run 20261218-191014 passed on
# turn 6 of 6, so turns were raised to 8 for margin.
AGENT_BUDGET = {"max_turns": 8, "max_tool_calls": 16, "max_tokens_out": 60000, "max_wall_s": 300}

AGENT_TOOL = {
    "type": "function",
    "function": {
        "name": "check_screen",
        "description": (
            "Apply find/replace edits to the ORIGINAL screen file, build it, render every "
            "test state and return the remaining failures and guard verdicts. Call again "
            "with a revised edit set (always relative to the original file) if anything fails."
        ),
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "required": ["summary", "edits"],
            "properties": {
                "summary": {"type": "string"},
                "edits": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False,
                    "required": ["find", "replace"],
                    "properties": {"find": {"type": "string"}, "replace": {"type": "string"}},
                }},
            },
        },
    },
}

AGENT_SYSTEM = (
    "You fix SwiftUI layout bugs. You have one tool, check_screen(summary, edits): it applies "
    "your edits to the original file, renders every test state and returns the remaining "
    "failures and guard verdicts. Always send the full edit set against the original file, "
    "not against your previous attempt. When a check passes, the loop ends and that source "
    "is your candidate. Keep edits minimal."
)

STRATEGY_HINTS = {
    "reflow": (
        "Restructure the layout so long labels get room: stack the buttons vertically "
        "(full width) instead of side by side, or branch on "
        "`@Environment(\\.dynamicTypeSize)` and use a vertical stack there. A bare "
        "ViewThatFits does not help when the inner row can still compress its buttons "
        "into truncation; give the buttons `.fixedSize(horizontal: false, vertical: true)` "
        "or stack them."
    ),
    "wrap": (
        "Remove lineLimit(1) and fixed heights so labels wrap to multiple lines, and give "
        "each button its own row (full width) so buttons do not compete for horizontal "
        "space; use `.frame(minHeight: 44)` for tap targets."
    ),
    "scroll": (
        "Keep the default layout identical — do not wrap the whole screen in something "
        "that moves content. Read `@Environment(\\.dynamicTypeSize)` and only at "
        "accessibility text sizes put the content in a ScrollView and stack the actions "
        "vertically, full width, with `.controlSize(.large)`."
    ),
}

GUARD_RULES = (
    "Hard rules the guards enforce: (1) no failures in any state, including states not "
    "listed here; (2) every existing control and label still present; (3) no new "
    "minimumScaleFactor, lineLimit( or dynamicTypeSize cap; (4) the default state must "
    "look the same — every element's frame within 20 pt of its original position and at "
    "most 40 pt growth. Buttons in an HStack shrink and truncate before they wrap. "
    "(5) a state may pass an empty string: give that control a fallback label and a "
    "minimum frame (e.g. `cta.isEmpty ? \"Confirm\" : cta`) instead of removing it. "
    "(6) every button in every branch needs a ≥44 pt tap target: add "
    "`.controlSize(.large)` (or `.frame(minHeight: 44)`) — plain buttons render 34 pt "
    "tall, and the 20/40 pt layout tolerance already allows that growth."
)

FIX_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["summary", "edits"],
    "properties": {
        "summary": {"type": "string"},
        "edits": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["find", "replace"],
                "properties": {"find": {"type": "string"}, "replace": {"type": "string"}},
            },
        },
    },
}


def finding_lines(findings):
    """One line per (rule, subject), with a count of the other states it hit."""
    counts = {}
    for f in findings:
        k = (f["rule"], f["subject"])
        counts[k] = counts.get(k, 0) + 1
    lines = []
    for f in findings:
        k = (f["rule"], f["subject"])
        if counts[k] is None:
            continue
        extra = counts[k] - 1
        counts[k] = None  # mark seen; keep the first state as the example
        lines.append(f"- [{f['rule']}] {f['state']}"
                     + (f" (+{extra} more states)" if extra else "") + f": {f['detail']}")
    return lines


def build_agent_messages(screen, source, findings):
    user = (
        f"File `{screen}View.swift`:\n```swift\n{source}\n```\n\n"
        f"Failing states:\n" + "\n".join(finding_lines(findings)) + "\n\n"
        f"{GUARD_RULES}\n\nUse check_screen(edits) to test a proposal; when it passes, "
        "that source becomes your candidate."
    )
    return [{"role": "system", "content": AGENT_SYSTEM},
            {"role": "user", "content": user}]


def build_fix_messages(screen, source, findings, strategy, previous_failures=None):
    if strategy == "oneshot":
        # Baseline: one generic "make it robust" ask, with no evidence from a run.
        return [
            {"role": "system", "content": (
                "You fix SwiftUI layout bugs. Reply JSON only: {\"summary\": str, \"edits\": "
                "[{\"find\": str, \"replace\": str}]}.")},
            {"role": "user", "content": (
                f"File `{screen}View.swift`:\n```swift\n{source}\n```\n\n"
                "Make this screen robust to real-world states: long text, large Dynamic Type, "
                "small phones, dark mode, long translations. Keep every label and control. "
                "Do not shrink text (no new minimumScaleFactor, lineLimit or dynamicTypeSize). "
                "Each `find` must be an exact substring that occurs exactly once in the file.")},
        ]
    # One line per (rule, subject): a state list 100 findings long only blows the
    # token cap, and the model needs the kind of failure, not every instance.
    user = (
        f"Strategy: {strategy}. {STRATEGY_HINTS.get(strategy, '')}\n\n"
        f"File `{screen}View.swift`:\n```swift\n{source}\n```\n\n"
        f"Failing states:\n" + "\n".join(finding_lines(findings)) + "\n\n"
        f"{GUARD_RULES} Each `find` must be an exact substring that occurs exactly once "
        "in the file. Reply with the smallest edit set that satisfies all of this."
    )
    if previous_failures:
        user += "\n\nPrevious attempts were rejected:\n" + "\n".join(previous_failures)
    return [
        {"role": "system", "content": (
            "You fix SwiftUI layout bugs. Reply JSON only: {\"summary\": str, \"edits\": "
            "[{\"find\": str, \"replace\": str}]}.")},
        {"role": "user", "content": user},
    ]


def apply_edits(source, edits):
    """Apply find/replace edits to one file. Returns (new_source, None) or (None, reason)."""
    for e in edits:
        find, repl = (e.get("find"), e.get("replace")) if isinstance(e, dict) else (None, None)
        if not isinstance(find, str) or not find or not isinstance(repl, str):
            return None, "malformed edit"
        n = source.count(find)
        if n != 1:
            return None, f"find matched {n} times (need exactly 1): {find[:60]!r}"
        source = source.replace(find, repl, 1)
    return source, None


def _hunks(old, new, context=3, cap=60):
    """Unified-diff lines (no file headers), capped: the live code card shows only
    what changed, never the whole file."""
    out = []
    for line in difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=context):
        if line.startswith(("---", "+++")):
            continue
        out.append(line)
        if len(out) >= cap:
            out.append("…")
            break
    return out


def _has_image(messages):
    return any(isinstance(m.get("content"), list)
               and any(p.get("type") == "image_url" for p in m["content"]) for m in messages)


def _boxes(findings, nodes, limit=4):
    """Red-box frames (points) for failing findings, matched by label to nodes."""
    out = []
    for f in findings:
        for n in nodes:
            label = (n.get("label") or "").strip()
            if label and label in str(f.get("subject", "")):
                x, y, w, h = n.get("frame") or [0, 0, 0, 0]
                out.append((x, y, w, h, f'[{f["rule"]}] {f.get("detail", "")[:80]}'))
                break
        if len(out) >= limit:
            break
    return out


def _guard_check(repo_copy, cdir, screen, original_source, new_source, fixtures,
                 nexus_meta, orig_png, orig_nodes):
    """Render one proposed source in repo_copy and run the guards.

    Returns (new_failures, (missing, shrink, layout), pixel_diff, nodes).
    `new_failures` includes held-out states; callers decide who sees what.
    """
    cdir.mkdir(parents=True, exist_ok=True)
    states_c, by_state_c, nodes_c = cli.render_states(repo_copy, cdir, fixtures, screen, nexus_meta)
    new_c, _ = cli.split_findings(states_c, by_state_c, screen)
    new_failures = [f for f in new_c if f["severity"] == "failure"]
    missing = guard.missing_labels(orig_nodes, nodes_c)
    shrink = guard.shrink_violations(original_source, new_source)
    layout = guard.default_looks_same(orig_nodes, nodes_c)
    unsafe = guard.unsafe_additions(original_source, new_source)
    # Pixel diff is recorded for the report only: the render stack itself varies
    # ~3% between host states, too noisy to gate on.
    cand_png = cdir / f"{cli.safe_name(screen + '@default')}.png"
    diff = pixels.diff_fraction(orig_png, cand_png) if cand_png.exists() else 1.0
    return new_failures, (missing, shrink, layout, unsafe), round(diff, 4), nodes_c


def run_agent_candidate(cid, root, screen, screen_rel, original_source, fixtures,
                        findings, run_dir, orig_png, orig_nodes, nexus_meta, client,
                        held=None, budget=None, log=print, on_event=None, stop_event=None,
                        eyes=True):
    """Agentic fixer: the model calls check_screen(edits) and iterates until a proposal
    passes every guard, or a hard budget trips (turns, tool calls, output tokens, wall
    clock, no-progress). Every exit is a recorded rejection reason.

    on_event streams turn cards for the live view; stop_event ends the search early
    when a sibling candidate already passed; eyes sends the worst failing render to
    the model as context (never as judge: verdicts stay with the rules).
    """
    held = held or set()
    budget = {**AGENT_BUDGET, **(budget or {})}
    emit = on_event or (lambda *a, **k: None)
    cand = {"id": cid, "strategy": "agent", "summary": None, "diff_lines": 0,
            "passed": False, "rejected_by": None, "edits": [], "pixel_diff": None,
            "turns": []}
    work = Path(tempfile.mkdtemp(prefix=f"viewguard-{cid}-"))
    repo_copy = work / "repo"
    cdir = run_dir / f"candidate-{cid}"
    t_start = time.monotonic()
    try:
        shutil.copytree(root, repo_copy,
                        ignore=shutil.ignore_patterns(".viewguard", ".git", ".build", "DerivedData"))
        try:
            engine.up(repo_copy)
        except engine.EngineError as e:
            cand["rejected_by"] = [f"does not build: {str(e).splitlines()[-1][:200]}"]
            return cand, None
        messages = build_agent_messages(screen, original_source, findings)
        tokens_out = turns = calls = 0
        last_args = None
        last_kinds = same_kinds = 0
        prev_failures = len(findings)
        last_reasons = ["no check_screen call made"]

        def reject(reason):
            cand["rejected_by"] = [reason]
            return cand, None

        def call_model():
            # Eyes: if a previous turn sent an image the route can't take, drop the
            # images and retry once text-only — a vision-less model degrades, never fails.
            try:
                return client.tool_chat(messages, [AGENT_TOOL], step="fix:agent")
            except nexus.NexusError:
                if not eyes or not _has_image(messages):
                    raise
                for m in messages:
                    if isinstance(m.get("content"), list):
                        m["content"] = [p for p in m["content"] if p.get("type") != "image_url"]
                cand["eyes_fallback"] = True
                return client.tool_chat(messages, [AGENT_TOOL], step="fix:agent")

        while True:
            if turns >= budget["max_turns"]:
                return reject("budget: turns")
            if calls >= budget["max_tool_calls"]:
                return reject("budget: tool calls")
            if tokens_out >= budget["max_tokens_out"]:
                return reject("budget: tokens")
            if time.monotonic() - t_start >= budget["max_wall_s"]:
                return reject("budget: wall clock")
            if stop_event is not None and stop_event.is_set():
                return reject("race: another candidate already passed")
            turns += 1
            try:
                msg, entry = call_model()
            except nexus.NexusError as e:
                return reject(f"model call failed: {e}")
            tokens_out += entry.get("tokens_out") or 0
            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                return reject("; ".join(last_reasons))
            messages.append({"role": "assistant", "content": msg.get("content"),
                             "tool_calls": tool_calls})
            for tc in tool_calls:
                calls += 1
                if calls > budget["max_tool_calls"]:
                    return reject("budget: tool calls")
                fn = tc.get("function") or {}
                tc_id = tc.get("id") or f"call{calls}"
                args_raw = fn.get("arguments") or ""
                if fn.get("name") != "check_screen":
                    messages.append({"role": "tool", "tool_call_id": tc_id,
                                     "content": json.dumps({"error": f"unknown tool {fn.get('name')!r}; only check_screen exists"})})
                    continue
                if args_raw == last_args:
                    return reject("budget: no_progress")
                last_args = args_raw
                try:
                    args = json.loads(args_raw)
                    edits = args.get("edits")
                    if not isinstance(edits, list) or not edits:
                        raise ValueError("edits must be a non-empty list")
                except (json.JSONDecodeError, ValueError, AttributeError) as e:
                    messages.append({"role": "tool", "tool_call_id": tc_id,
                                     "content": json.dumps({"error": f"bad arguments: {e}"})})
                    continue
                new_source, err = apply_edits(original_source, edits)
                if err:
                    messages.append({"role": "tool", "tool_call_id": tc_id,
                                     "content": json.dumps({"error": err})})
                    continue
                prev_source = (repo_copy / screen_rel).read_text()
                (repo_copy / screen_rel).write_text(new_source)
                ok, out = engine.reload(repo_copy)
                if not ok:
                    # Restore the last good source so the next check starts from a live host.
                    (repo_copy / screen_rel).write_text(prev_source)
                    engine.reload(repo_copy)
                    messages.append({"role": "tool", "tool_call_id": tc_id,
                                     "content": json.dumps({"error": "does not build: " + out.splitlines()[-1][:200]})})
                    continue
                new_failures, parts, diff, nodes_c = _guard_check(repo_copy, cdir, screen, original_source,
                                                                  new_source, fixtures, nexus_meta,
                                                                  orig_png, orig_nodes)
                reasons = guard.verdict(new_failures, *parts)
                if not reasons:
                    cand["summary"] = args.get("summary")
                    cand["edits"] = edits
                    cand["diff_lines"] = guard.diff_lines(original_source, new_source)
                    cand["pixel_diff"] = diff
                    cand["passed"] = True
                    cand["turns"].append({"turn": turns, "passed": True,
                                          "failures": len(new_failures), "eyes": eyes})
                    return cand, new_source
                # The model only ever sees failures outside the held-out states.
                visible = [f for f in new_failures if f["state"] not in held]
                shown = guard.verdict(visible, *parts)
                if not shown:
                    # Visible states pass but hidden ones still fail: ask for a general fix.
                    shown = ["states you cannot see still fail — make the fix general (any text size, any label)"]
                last_reasons = shown
                kinds = tuple(sorted({f"{f['rule']}:{f['subject']}" for f in visible}))
                same_kinds = same_kinds + 1 if kinds == last_kinds else 1
                last_kinds = kinds
                if same_kinds >= 3:
                    return reject("budget: no_progress")
                messages.append({"role": "tool", "tool_call_id": tc_id, "content": json.dumps(
                    {"passed": False, "failures": finding_lines(visible), "guard_violations": shown})})
                png = cdir / f"{cli.safe_name(visible[0]['state'])}.png" if visible else None
                # Eyes: the worst failing render as CONTEXT for the next turn — the
                # verdict above already came from the rules; a model never judges.
                if eyes and png is not None and png.exists():
                    try:
                        data = "data:image/png;base64," + base64.b64encode(png.read_bytes()).decode()
                        messages.append({"role": "user", "content": [
                            {"type": "text", "text": "Context only — the verdict comes from the checks. "
                                                      "This is how your current code renders in the worst failing state:"},
                            {"type": "image_url", "image_url": {"url": data}}]})
                    except OSError:
                        pass
                before = prev_failures
                prev_failures = len(visible)
                sent_eyes = bool(eyes and png is not None and png.exists())
                cand["turns"].append({
                    "turn": turns, "summary": args.get("summary"), "passed": False,
                    "failures_before": before, "failures": len(visible), "eyes": sent_eyes})
                emit("agent_turn", turn=turns, summary=args.get("summary"), file=screen_rel,
                     hunks=_hunks(original_source, new_source), failures_before=before,
                     failures_after=len(visible), png=str(png) if sent_eyes else None,
                     boxes=_boxes(visible, nodes_c), eyes=sent_eyes)
    finally:
        try:
            engine.down(repo_copy)
        except (engine.EngineError, OSError):
            pass  # the copy may never have been created; nothing to stop or clean
        shutil.rmtree(work, ignore_errors=True)


def evaluate_candidate(cid, strategy, root, screen, screen_rel, original_source, fixtures,
                       findings, run_dir, orig_png, orig_nodes, nexus_meta, client,
                       previous_failures=None, reply_text=None):
    """Produce one candidate and run it through the guards. Never touches the user's files."""
    cand = {"id": cid, "strategy": strategy, "summary": None, "diff_lines": 0,
            "passed": False, "rejected_by": None, "edits": [], "pixel_diff": None}
    if reply_text is None:
        messages = build_fix_messages(screen, original_source, findings, strategy, previous_failures)
        try:
            # 4096 was hit by real Auto replies: a fix that rewrites a whole body
            # runs long, and a truncated reply is a wasted candidate.
            reply, _ = client.json_chat(messages, FIX_SCHEMA, step=f"fix:{strategy}", max_tokens=16384)
        except nexus.NexusError as e:
            # One strategy's failed call is that candidate's rejection, not the race's end.
            cand["rejected_by"] = [f"model call failed: {e}"]
            return cand, None
    elif isinstance(reply_text, str):
        try:
            reply = json.loads(reply_text)
        except json.JSONDecodeError:
            cand["rejected_by"] = ["model did not return JSON"]
            return cand, None
    else:
        reply = reply_text
    edits = reply.get("edits") if isinstance(reply, dict) else None
    if not isinstance(edits, list) or not edits:
        cand["rejected_by"] = ["model returned no edits"]
        return cand, None
    cand["summary"] = reply.get("summary")
    new_source, err = apply_edits(original_source, edits)
    if err:
        cand["rejected_by"] = [err]
        return cand, None
    cand["edits"] = edits
    cand["diff_lines"] = guard.diff_lines(original_source, new_source)

    work = Path(tempfile.mkdtemp(prefix=f"viewguard-{cid}-"))
    repo_copy = work / "repo"
    try:
        shutil.copytree(root, repo_copy,
                        ignore=shutil.ignore_patterns(".viewguard", ".git", ".build", "DerivedData"))
        (repo_copy / screen_rel).write_text(new_source)
        try:
            engine.up(repo_copy)
        except engine.EngineError as e:
            cand["rejected_by"] = [f"does not build: {str(e).splitlines()[-1][:200]}"]
            return cand, None
        new_failures, parts, diff, _nodes = _guard_check(repo_copy, run_dir / f"candidate-{cid}", screen,
                                                         original_source, new_source, fixtures, nexus_meta,
                                                         orig_png, orig_nodes)
        cand["pixel_diff"] = diff
        reasons = guard.verdict(new_failures, *parts)
        cand["passed"] = not reasons
        cand["rejected_by"] = reasons or None
        return cand, new_source
    finally:
        try:
            engine.down(repo_copy)
        except (engine.EngineError, OSError):
            pass  # the copy may never have been created; nothing to stop or clean
        shutil.rmtree(work, ignore_errors=True)


def run_fix(root, screen, screen_rel, original_source, fixtures, findings, run_dir,
            orig_png, orig_nodes, nexus_meta, client, max_rounds=2, log=print, strategies=None,
            held=None, on_event=None):
    """Race the strategies (and the agent); if none passes, retry once with the
    rejection reasons. A passing candidate stops a still-running agent early.

    Returns (candidates, winner_or_None, winner_source_or_None).
    """
    strategies = strategies or STRATEGIES
    emit = on_event or (lambda *a, **k: None)
    candidates, winner, winner_source = [], None, None
    previous = None

    def timed(cid, strategy, stop):
        t0 = time.monotonic()
        if strategy == "agent":
            cand, source = run_agent_candidate(cid, root, screen, screen_rel,
                                               original_source, fixtures, findings, run_dir,
                                               orig_png, orig_nodes, nexus_meta, client, held,
                                               on_event=emit, stop_event=stop)
        else:
            cand, source = evaluate_candidate(cid, strategy, root, screen, screen_rel,
                                              original_source, fixtures, findings, run_dir,
                                              orig_png, orig_nodes, nexus_meta, client, previous)
        cand["elapsed_s"] = round(time.monotonic() - t0, 1)
        return cand, source

    for round_no in range(1, max_rounds + 1):
        log(f"  round {round_no}: racing {', '.join(strategies)}")
        emit("round", round=round_no, strategies=list(strategies))
        stop = threading.Event()
        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(strategies)) as pool:
            futs = [pool.submit(timed, f"c{round_no}{i + 1}", strategy, stop)
                    for i, strategy in enumerate(strategies)]
            for f in concurrent.futures.as_completed(futs):
                cand, source = f.result()
                if cand["passed"]:
                    stop.set()  # a sibling already passed: the agent can stop burning turns
                results.append((cand, source))
        for cand, source in results:
            public = {k: v for k, v in cand.items() if not k.startswith("_")}
            candidates.append(public)
            cdir = run_dir / f"candidate-{cand['id']}"
            after = cdir / f"{cli.safe_name(screen + '@default')}.png"
            emit("candidate", cand=public, pngs={"before": str(orig_png),
                                                 "after": str(after) if after.exists() else None})
            log(f"    {cand['id']} {cand['strategy']:<7} {'PASS' if cand['passed'] else 'reject'}"
                + (f"  ({'; '.join(cand['rejected_by'])})" if cand["rejected_by"] else f"  ({cand['diff_lines']} diff lines)")
                + f"  {cand['elapsed_s']}s")
        winner = guard.pick_winner([c for c, _ in results])
        if winner:
            winner_source = next(s for c, s in results if c["id"] == winner["id"])
            break
        previous = [f"{c['strategy']}: {r}" for c, _ in results for r in (c["rejected_by"] or [])]
    return candidates, winner, winner_source
