"""Tests for the fix guards, the pixel diff and edit application."""
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from viewguard import fix, guard, pixels, report


def png(w, h, rows):
    """Minimal 8-bit RGB PNG encoder for the diff tests (filter 0)."""
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + r for r in rows)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


class TestApplyEdits(unittest.TestCase):
    def test_single_match_applies(self):
        src = "struct CheckoutView {\n    var cta = \"Pay now\"\n}"
        out, err = fix.apply_edits(src, [{"find": '"Pay now"', "replace": '"Bestellen"'}])
        self.assertIsNone(err)
        self.assertIn('"Bestellen"', out)

    def test_multiple_matches_rejected(self):
        src = "a a a"
        out, err = fix.apply_edits(src, [{"find": "a", "replace": "b"}])
        self.assertIsNone(out)
        self.assertIn("3 times", err)

    def test_no_match_rejected(self):
        out, err = fix.apply_edits("abc", [{"find": "zzz", "replace": "b"}])
        self.assertIsNone(out)
        self.assertIn("0 times", err)

    def test_malformed_edit_rejected(self):
        out, err = fix.apply_edits("abc", [{"find": None, "replace": "b"}])
        self.assertIsNone(out)

    def test_edits_apply_in_order(self):
        # edit 1 turns "one two" into "two two"; edit 2 can then match the new text.
        out, err = fix.apply_edits("one two", [{"find": "one", "replace": "two"}, {"find": "two two", "replace": "x"}])
        self.assertEqual(out, "x")


class TestEvaluateCandidateRejectsEarly(unittest.TestCase):
    """Rejections that happen before any build or render: no simless needed."""

    def _eval(self, reply):
        return fix.evaluate_candidate("c11", "scroll", Path("."), "Checkout", "CheckoutView.swift",
                                      "x", [], [], Path("."), Path("."), [], {}, None, reply_text=reply)

    def test_accepts_a_parsed_dict_reply(self):
        # Bug regression: json_chat returns a parsed dict, but evaluate_candidate ran
        # json.loads on it again and rejected every real candidate as "did not return JSON".
        # Patching copytree to raise proves the candidate got past parsing into the build stage.
        from unittest import mock
        with mock.patch("shutil.copytree", side_effect=RuntimeError("stop after parse")):
            with self.assertRaises(RuntimeError):
                self._eval({"summary": "s", "edits": [{"find": "x", "replace": "y"}]})

    def test_empty_edits_rejected(self):
        cand, _ = self._eval({"summary": "s", "edits": []})
        self.assertEqual(cand["rejected_by"], ["model returned no edits"])

    def test_malformed_edits_rejected(self):
        cand, _ = self._eval({"summary": "s", "edits": [{"find": None, "replace": "y"}]})
        self.assertEqual(cand["rejected_by"], ["malformed edit"])

    def test_bad_json_string_rejected(self):
        cand, _ = self._eval("not json")
        self.assertEqual(cand["rejected_by"], ["model did not return JSON"])

    def test_model_call_failure_rejects_only_that_candidate(self):
        # Bug regression: a failed API call inside one strategy crashed the whole race;
        # it must reject that candidate only.
        from unittest import mock
        from viewguard import nexus

        class FailingClient:
            def json_chat(self, *a, **k):
                raise nexus.NexusError("boom")

        cand, _ = fix.evaluate_candidate("c11", "scroll", Path("."), "Checkout", "CheckoutView.swift",
                                         "x", [], [], Path("."), Path("."), [], {}, FailingClient())
        self.assertEqual(cand["rejected_by"], ["model call failed: boom"])


class TestRunFixPlumbing(unittest.TestCase):
    """The race loop itself, with candidate evaluation stubbed out."""

    def _run(self, strategies=None, **kw):
        from unittest import mock
        seen = []

        def fake(cid, strategy, *a, **k):
            seen.append(strategy)
            return {"id": cid, "strategy": strategy, "passed": True, "rejected_by": None,
                    "diff_lines": 1}, "src"

        def fake_agent(cid, *a, **k):
            seen.append("agent")
            return {"id": cid, "strategy": "agent", "passed": True, "rejected_by": None,
                    "diff_lines": 1}, "src"

        with mock.patch.object(fix, "evaluate_candidate", side_effect=fake), \
             mock.patch.object(fix, "run_agent_candidate", side_effect=fake_agent):
            cands, winner, src = fix.run_fix(
                Path("."), "Checkout", "x", "s", [], [], Path("."), Path("."), [], {}, None,
                log=lambda *_: None, strategies=strategies, **kw)
        return cands, winner, seen

    def test_records_elapsed_and_wall_time_per_candidate(self):
        cands, winner, seen = self._run()
        self.assertEqual(len(cands), 4)
        self.assertIn("agent", seen)
        self.assertTrue(all(isinstance(c.get("elapsed_s"), float) for c in cands))
        self.assertIsNotNone(winner)

    def test_single_strategy_baseline_runs_one_shot(self):
        cands, winner, seen = self._run(strategies=["oneshot"], max_rounds=1)
        self.assertEqual(seen, ["oneshot"])
        self.assertEqual(len(cands), 1)

    def test_oneshot_prompt_has_no_findings(self):
        msgs = fix.build_fix_messages("Checkout", "struct CheckoutView {}", [], "oneshot")
        user = msgs[1]["content"]
        self.assertNotIn("Failing states", user)
        self.assertIn("robust", user)

    def test_strategy_prompt_still_lists_findings(self):
        f = [{"rule": "cut_off_text", "state": "Checkout.german@large-text", "subject": "Pay now",
              "detail": "button cut off"}]
        user = fix.build_fix_messages("Checkout", "src", f, "scroll")[1]["content"]
        self.assertIn("Failing states", user)
        self.assertIn("cut_off_text", user)

    def test_strategy_prompt_carries_hint_and_guard_rules(self):
        # The real model wrapped the whole screen in a ScrollView (default layout moved
        # 282 pt) because the prompt never stated the strategy or the guards.
        f = [{"rule": "cut_off_text", "state": "Checkout.german@large-text", "subject": "Pay now", "detail": "x"}]
        user = fix.build_fix_messages("Checkout", "s", f, "scroll")[1]["content"]
        self.assertIn("controlSize(.large)", user)        # the scroll hint
        self.assertIn("within 20 pt", user)               # the layout guard
        self.assertIn("HStack shrink and truncate", user) # the layout pitfall
        self.assertIn("fallback label", user)             # the empty-string state rule
        self.assertIn("≥44 pt tap target", user)          # the tap-target rule in every branch

    def test_findings_are_deduped_per_rule_and_subject(self):
        # Bug regression: 101 findings (same failure across many states) went to the
        # model one by one and blew the token cap. One line per (rule, subject) now.
        mk = lambda st: {"rule": "cut_off_text", "state": st, "subject": "Pay now", "detail": "button cut off"}
        f = [mk(f"Checkout.german@{s}") for s in ("default", "large-text", "dark", "small-phone")] + \
            [{"rule": "small_tap_target", "state": "Checkout.german@default", "subject": "Pay now", "detail": "small"}]
        user = fix.build_fix_messages("Checkout", "src", f, "scroll")[1]["content"]
        self.assertEqual(user.count("button cut off"), 1)
        self.assertIn("(+3 more states)", user)
        self.assertIn("small_tap_target", user)


class TestAgentLoop(unittest.TestCase):
    """The bounded agent fixer: fake model + stubbed render/guard, no simless needed."""

    def setUp(self):
        from unittest import mock
        self.mock = mock
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "repo"
        self.root.mkdir()
        self.src = 'let cta = "Pay now"\n'
        (self.root / "CheckoutView.swift").write_text(self.src)
        self.patches = [
            mock.patch.object(fix.engine, "up"),
            mock.patch.object(fix.engine, "reload", return_value=(True, "")),
            mock.patch.object(fix.engine, "down"),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        __import__("shutil").rmtree(self.tmp, ignore_errors=True)

    class Client:
        def __init__(self, replies):
            self.replies = list(replies)
            self.seen = []

        def tool_chat(self, messages, tools, step=""):
            self.seen.append([dict(m) for m in messages])
            if not self.replies:
                raise AssertionError("loop asked for more turns than the script allowed")
            msg = self.replies.pop(0)
            entry = {"step": step, "served_model": "fake", "ms": 1,
                     "tokens_in": 10, "tokens_out": 10, "usd": None}
            return msg, entry

    def call(self, args, tc_id="t1", name="check_screen"):
        import json as _json
        return {"role": "assistant", "content": None, "tool_calls": [
            {"id": tc_id, "type": "function",
             "function": {"name": name, "arguments": _json.dumps(args)}}]}

    def edits(self, repl):
        return {"summary": "s", "edits": [{"find": '"Pay now"', "replace": f'"{repl}"'}]}

    def run_agent(self, replies, guard_returns, held=None, budget=None, client=None,
                  on_event=None, stop_event=None, eyes=True):
        client = client or self.Client(replies)
        self.guard_calls = iter(guard_returns)
        with self.mock.patch.object(fix, "_guard_check", side_effect=lambda *a: next(self.guard_calls)):
            cand, src = fix.run_agent_candidate(
                "c41", self.root, "Checkout", "CheckoutView.swift", self.src, ["Checkout"],
                [{"rule": "cut_off_text", "state": "Checkout@large-text", "subject": "Pay now",
                  "detail": "cut"}],
                self.tmp / "run", self.tmp / "orig.png", [], {}, client, held=held,
                budget=budget, log=lambda *_: None, on_event=on_event,
                stop_event=stop_event, eyes=eyes)
        return cand, src, client

    def failing(self, subject="Pay now", state="Checkout@large-text"):
        return ([{"rule": "cut_off_text", "state": state, "subject": subject, "detail": "cut"}],
                ([], [], []), 0.01, [])

    def test_turn_budget_ends_the_loop(self):
        # Distinct proposals, distinct failures: nothing passes, so turns run out.
        replies = [self.call(self.edits(f"v{i}")) for i in range(3)]
        cand, src, client = self.run_agent(replies, [self.failing(f"Pay now{i}") for i in range(3)],
                                           budget={"max_turns": 3})
        self.assertEqual(cand["rejected_by"], ["budget: turns"])
        self.assertFalse(cand["passed"])
        self.assertIsNone(src)

    def test_identical_call_twice_is_no_progress(self):
        args = self.edits("Bestellen")
        cand, src, _ = self.run_agent([self.call(args), self.call(args)], [self.failing()])
        self.assertEqual(cand["rejected_by"], ["budget: no_progress"])

    def test_same_failures_three_checks_is_no_progress(self):
        replies = [self.call(self.edits(f"v{i}")) for i in range(3)]
        cand, _, _ = self.run_agent(replies, [self.failing()] * 3, budget={"max_turns": 6})
        self.assertEqual(cand["rejected_by"], ["budget: no_progress"])

    def test_tool_call_budget_and_wall_clock_and_tokens(self):
        replies = [self.call(self.edits("a")), self.call(self.edits("b"))]
        cand, _, _ = self.run_agent(replies, [self.failing("x"), self.failing("y")],
                                    budget={"max_tool_calls": 1})
        self.assertEqual(cand["rejected_by"], ["budget: tool calls"])
        cand, _, _ = self.run_agent([self.call(self.edits("a"))], [self.failing()],
                                    budget={"max_wall_s": 0})
        self.assertEqual(cand["rejected_by"], ["budget: wall clock"])
        cand, _, _ = self.run_agent([self.call(self.edits("a"))], [self.failing()],
                                    budget={"max_tokens_out": 5})
        self.assertEqual(cand["rejected_by"], ["budget: tokens"])

    def test_passing_check_ends_loop_and_returns_source(self):
        cand, src, _ = self.run_agent([self.call(self.edits("Bestellen"))],
                                      [([], ([], [], []), 0.02, [])])
        self.assertTrue(cand["passed"])
        self.assertIsNone(cand["rejected_by"])
        self.assertIn('"Bestellen"', src)
        self.assertEqual(cand["strategy"], "agent")
        self.assertGreater(cand["diff_lines"], 0)

    def test_held_out_states_never_reach_the_model(self):
        held = {"Checkout.german@large-text"}
        failures = self.failing("Pay now")[0] + self.failing("Secret Label", "Checkout.german@large-text")[0]
        cand, _, client = self.run_agent(
            [self.call(self.edits("a")), {"role": "assistant", "content": "done"}],
            [(failures, ([], [], []), 0.01, [])], held=held)
        self.assertEqual(cand["rejected_by"], ["still failing: cut_off_text:Pay now"])
        tool_msgs = [m for m in client.seen[-1] if m.get("role") == "tool"]
        blob = " ".join(str(m.get("content")) for m in tool_msgs)
        self.assertIn("Pay now", blob)
        self.assertNotIn("Secret Label", blob)
        self.assertNotIn("Checkout.german@large-text", blob)

    def test_unknown_tool_and_bad_args_are_returned_as_errors(self):
        bad = {"summary": "s", "edits": [{"find": "zzz", "replace": "y"}]}
        cand, _, client = self.run_agent(
            [self.call({}, name="rm_rf"), self.call(bad), {"role": "assistant", "content": "give up"}],
            [])
        self.assertEqual(cand["rejected_by"], ["no check_screen call made"])
        tool_msgs = [m for m in client.seen[-1] if m.get("role") == "tool"]
        self.assertIn("unknown tool", tool_msgs[0]["content"])
        self.assertIn("0 times", tool_msgs[1]["content"])

    def test_model_call_failure_rejects_candidate(self):
        from viewguard import nexus

        class Boom:
            def tool_chat(self, *a, **k):
                raise nexus.NexusError("boom")

        cand, _, _ = self.run_agent([], [], client=Boom())
        self.assertEqual(cand["rejected_by"], ["model call failed: boom"])

    def test_stop_event_ends_the_search_early(self):
        # Credit saver: a sibling candidate already passed, so the agent stops
        # between turns instead of burning its remaining budget.
        import threading
        stop = threading.Event()
        stop.set()
        cand, _, _ = self.run_agent([self.call(self.edits("a"))], [], stop_event=stop)
        self.assertEqual(cand["rejected_by"], ["race: another candidate already passed"])

    def test_eyes_falls_back_to_text_when_the_route_rejects_images(self):
        # Eyes: the image is context for the model; if the served route can't take
        # it, the same turn is retried text-only instead of failing the candidate.
        import json as _json
        from viewguard import nexus

        cdir = self.tmp / "run" / "candidate-c41"
        cdir.mkdir(parents=True)
        (cdir / "Checkout__large-text.png").write_bytes(
            (Path(__file__).parent / "data-german-ax5.png").read_bytes())

        class VisionlessRoute:
            def __init__(self):
                self.calls = 0
                self.edits_iter = iter(["a", "b"])

            def tool_chat(self, messages, tools, step=""):
                self.calls += 1
                if fix._has_image(messages):
                    raise nexus.NexusError("HTTP 400: image part not supported")
                args = {"summary": "s", "edits": [{"find": '"Pay now"',
                                                  "replace": f'"{next(self.edits_iter)}"'}]}
                return ({"role": "assistant", "content": None, "tool_calls": [{
                    "id": f"t{self.calls}", "type": "function",
                    "function": {"name": "check_screen", "arguments": _json.dumps(args)}}]},
                    {"step": step, "served_model": "fake", "ms": 1,
                     "tokens_in": 10, "tokens_out": 10, "usd": None})

        client = VisionlessRoute()
        self.guard_calls = iter([self.failing(), self.failing()])
        with self.mock.patch.object(fix, "_guard_check", side_effect=lambda *a: next(self.guard_calls)):
            cand, _ = fix.run_agent_candidate(
                "c41", self.root, "Checkout", "CheckoutView.swift", self.src, ["Checkout"],
                [{"rule": "cut_off_text", "state": "Checkout@large-text", "subject": "Pay now",
                  "detail": "cut"}],
                self.tmp / "run", self.tmp / "orig.png", [], {}, client,
                budget={"max_turns": 2, "max_tool_calls": 4}, log=lambda *_: None)
        # turn 1 (text) + turn 2 (image rejected, retried text) = 3 model calls
        self.assertEqual(client.calls, 3)
        self.assertTrue(cand.get("eyes_fallback"))
        self.assertEqual(cand["rejected_by"], ["budget: turns"])

    def test_turn_events_and_transcript_are_recorded(self):
        events = []
        cand, _, _ = self.run_agent(
            [self.call(self.edits("a")), self.call(self.edits("b")), {"role": "assistant", "content": "done"}],
            [self.failing("Pay now"), self.failing("Pay now2")], on_event=lambda k, **d: events.append((k, d)))
        turns = [e for k, e in events if k == "agent_turn"]
        self.assertEqual(len(turns), 2)
        self.assertEqual(turns[0]["failures_before"], 1)   # the initial finding count
        self.assertEqual(turns[0]["failures_after"], 1)
        self.assertEqual(turns[1]["failures_before"], 1)
        self.assertTrue(turns[0]["hunks"])                 # the live code card: only changed lines
        self.assertIn("+", turns[0]["hunks"][0] if turns[0]["hunks"] else [""])
        self.assertEqual(cand["turns"][0]["turn"], 1)
        self.assertFalse(cand["turns"][0]["passed"])

    def test_hunks_show_only_changed_regions(self):
        old = "".join(f"line{i}\n" for i in range(20))
        new = old.replace("line5", "LINE5")
        hunks = fix._hunks(old, new)
        self.assertTrue(any("+LINE5" in h for h in hunks))
        self.assertTrue(any("-line5" in h for h in hunks))
        self.assertNotIn("---", hunks)
        self.assertIn("line2", "\n".join(hunks))    # context around the change stays
        self.assertNotIn("line15", "\n".join(hunks))  # far-away code does not

    def test_boxes_match_findings_to_node_frames(self):
        nodes = [
            {"role": "button", "label": "Pay now", "frame": [10, 20, 100, 44]},
            {"role": "button", "label": "Cancel", "frame": [120, 20, 80, 44]},
            {"role": "text", "label": "Checkout", "frame": [16, 60, 150, 40]},
        ]
        findings = [
            {"rule": "cut_off_text", "subject": "Pay now", "detail": 'button "Pay now" is cut off'},
            {"rule": "overlap", "subject": "Cancel / Pay now", "detail": "Cancel overlaps Pay now"},
            {"rule": "no_label", "subject": "something unmatched", "detail": "no label"},
        ]
        boxes = fix._boxes(findings, nodes)
        self.assertEqual(len(boxes), 2)  # unmatched finding skipped, not a crash
        self.assertEqual(boxes[0][:4], (10, 20, 100, 44))
        self.assertIn("Pay now", boxes[0][4])
        # For an overlap subject, either element's box is a valid marker; the first
        # matching node in tree order wins (here: Pay now, not Cancel).
        self.assertEqual(boxes[1][:4], (10, 20, 100, 44))


class TestGuard(unittest.TestCase):
    def test_missing_labels_detects_removed_controls(self):
        before = [{"role": "button", "label": "Cancel"}, {"role": "button", "label": "Pay now"}]
        after = [{"role": "button", "label": "Pay now"}]
        self.assertEqual(guard.missing_labels(before, after), [("button", "Cancel")])

    def test_no_missing_when_unchanged(self):
        nodes = [{"role": "button", "label": "Cancel"}]
        self.assertEqual(guard.missing_labels(nodes, nodes), [])

    def test_unlabelled_nodes_do_not_count(self):
        before = [{"role": "button", "label": ""}, {"role": "button", "label": "Pay"}]
        after = [{"role": "button", "label": "Pay"}]
        self.assertEqual(guard.missing_labels(before, after), [])

    def test_shrink_violations(self):
        orig = "Button(cta) {}"
        shrunk = "Button(cta) {}.minimumScaleFactor(0.7).lineLimit(1)"
        self.assertEqual(guard.shrink_violations(orig, shrunk), ["minimumScaleFactor", "lineLimit"])
        self.assertEqual(guard.shrink_violations("a.lineLimit(1)", "a"), [])

    def test_env_read_of_dynamic_type_is_not_a_cap(self):
        # Bug regression: @Environment(\.dynamicTypeSize) was counted as a shrink cap,
        # so every responsive fix that reads the text size was rejected.
        orig = 'struct V: View { var body: some View { Text("a") } }'
        read = 'struct V: View {\n @Environment(\\.dynamicTypeSize) private var textSize\n var body: some View { Text("a") } }'
        self.assertEqual(guard.shrink_violations(orig, read), [])
        capped = 'Text("a").dynamicTypeSize(.large)'
        self.assertEqual(guard.shrink_violations(orig, capped), ["dynamicTypeSize"])
        ranged = 'Text("a").dynamicTypeSize(...DynamicTypeSize.accessibility3)'
        self.assertEqual(guard.shrink_violations(orig, ranged), ["dynamicTypeSize"])

    def test_verdict_reasons(self):
        fail = [{"rule": "cut_off_text", "subject": "Pay now"}]
        self.assertIn("still failing", guard.verdict(fail, [], [], [])[0])
        self.assertIn("labels/controls removed", guard.verdict([], [("button", "Cancel")], [], [])[0])
        self.assertIn("shrinking", guard.verdict([], [], ["lineLimit"], [])[0])
        self.assertIn("default screen changed", guard.verdict([], [], [], ["moved"])[0])
        self.assertEqual(guard.verdict([], [], [], []), [])
        self.assertIn("unsafe APIs added", guard.verdict([], [], [], [], ["URLSession"])[0])

    def test_unsafe_additions_flags_only_new_apis(self):
        orig = 'Text("a")'
        self.assertEqual(guard.unsafe_additions(orig, 'Text("a").onTapGesture {}'), [])
        self.assertEqual(guard.unsafe_additions(orig, 'Text("a").onAppear { URLSession.shared }'),
                         ["URLSession"])
        same = "let d = Data(contentsOf: u)"
        self.assertEqual(guard.unsafe_additions(same, same), [])

    def test_default_looks_same_accepts_growth_for_tap_targets(self):
        orig = [{"role": "button", "label": "Pay now", "frame": [100, 502, 87, 34]},
                {"role": "text", "label": "Checkout", "frame": [16, 360, 153, 40]}]
        # .controlSize(.large): buttons grow, a wider sibling pushes the next one 16 pt right.
        grown = [{"role": "button", "label": "Pay now", "frame": [116, 494, 104, 50]},
                 {"role": "text", "label": "Checkout", "frame": [16, 352, 153, 40]}]
        self.assertEqual(guard.default_looks_same(orig, grown), [])

    def test_default_looks_same_rejects_restyle(self):
        orig = [{"role": "button", "label": "Pay now", "frame": [100, 502, 87, 34]}]
        moved = [{"role": "button", "label": "Pay now", "frame": [16, 790, 370, 50]}]   # bottom bar
        self.assertEqual(len(guard.default_looks_same(orig, moved)), 1)
        widened = [{"role": "button", "label": "Pay now", "frame": [100, 502, 271, 50]}]
        self.assertEqual(len(guard.default_looks_same(orig, widened)), 1)
        shrunk = [{"role": "button", "label": "Pay now", "frame": [100, 502, 87, 28]}]
        self.assertEqual(len(guard.default_looks_same(orig, shrunk)), 1)

    def test_default_looks_same_ignores_a_missing_label(self):
        # Missing labels are reported by missing_labels; not double-counted here.
        orig = [{"role": "button", "label": "Cancel", "frame": [16, 502, 76, 34]}]
        self.assertEqual(guard.default_looks_same(orig, []), [])

    def test_pick_winner_smallest_diff(self):
        cands = [
            {"id": "c13", "passed": True, "diff_lines": 40},
            {"id": "c12", "passed": True, "diff_lines": 8},
            {"id": "c11", "passed": False, "diff_lines": 2, "rejected_by": ["no"]},
        ]
        self.assertEqual(guard.pick_winner(cands)["id"], "c12")
        self.assertIsNone(guard.pick_winner([cands[2]]))

    def test_diff_lines_counts_additions_and_removals(self):
        self.assertEqual(guard.diff_lines("a\nb", "a\nc"), 2)
        self.assertEqual(guard.diff_lines("a\nb", "a\nb"), 0)


class TestPixels(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def test_decode_roundtrip(self):
        p = self.d / "t.png"
        p.write_bytes(png(2, 1, [b"\x10\x20\x30\x40\x50\x60"]))
        w, h, bpp, px = pixels.decode(p)
        self.assertEqual((w, h, bpp), (2, 1, 3))
        self.assertEqual(px, b"\x10\x20\x30\x40\x50\x60")

    def test_diff_fraction_identical_is_zero(self):
        a = self.d / "a.png"
        a.write_bytes(png(2, 1, [b"\x00\x00\x00\xff\xff\xff"]))
        self.assertEqual(pixels.diff_fraction(a, a), 0.0)

    def test_diff_fraction_one_of_two_pixels(self):
        a, b = self.d / "a.png", self.d / "b.png"
        a.write_bytes(png(2, 1, [b"\x00\x00\x00\xff\xff\xff"]))
        b.write_bytes(png(2, 1, [b"\x00\x00\x00\x00\x00\x00"]))  # second pixel differs
        self.assertEqual(pixels.diff_fraction(a, b), 0.5)

    def test_diff_fraction_ignores_small_deltas(self):
        a, b = self.d / "a.png", self.d / "b.png"
        a.write_bytes(png(1, 1, [b"\x00\x00\x00"]))
        b.write_bytes(png(1, 1, [b"\x04\x04\x04"]))
        self.assertEqual(pixels.diff_fraction(a, b), 0.0)

    def test_diff_fraction_different_sizes_is_one(self):
        a, b = self.d / "a.png", self.d / "b.png"
        a.write_bytes(png(2, 1, [b"\x00\x00\x00\xff\xff\xff"]))
        b.write_bytes(png(1, 1, [b"\x00\x00\x00"]))
        self.assertEqual(pixels.diff_fraction(a, b), 1.0)

    def test_decodes_a_real_simless_render(self):
        p = Path(__file__).parent / "data-german-ax5.png"
        if not p.exists():
            self.skipTest("saved render PNG not present")
        w, h, bpp, _ = pixels.decode(p)
        self.assertEqual((w, h, bpp), (804, 1748, 4))


class TestReport(unittest.TestCase):
    def test_report_is_self_contained_and_identity_free(self):
        d = Path(tempfile.mkdtemp())
        record = {
            "screen": "Checkout", "run_id": "test",
            "states": [{"id": "Checkout@default", "source": "fixture", "why": None, "held_out": False}],
            "findings": [{"severity": "failure", "rule": "cut_off_text", "state": "Checkout.german@large-text",
                          "detail": 'button "Jetzt" is cut off'}],
            "pre_existing": [], "calls": [{"step": "fix:scroll", "served_model": "m", "ms": 900,
                                           "tokens_in": 1, "tokens_out": 2}],
            "candidates": [{"id": "c11", "strategy": "scroll", "passed": True, "rejected_by": None,
                            "diff_lines": 6, "pixel_diff": 0.0}],
            "winner": {"id": "c11", "strategy": "scroll", "passed": True, "rejected_by": None,
                       "diff_lines": 6, "pixel_diff": 0.0},
            "patch": "--- a/x\n+++ b/x\n@@\n-old\n+new\n",
        }
        out = report.write_report(record, d)
        html = out.read_text()
        self.assertTrue(out.exists())
        self.assertIn("fixed", html)
        self.assertIn("scroll", html)
        self.assertIn("served model", html)
        self.assertNotIn(str(d.parent), html)  # no absolute paths leak into the report


class TestLiveView(unittest.TestCase):
    """live.html: the run talks to the user in screenshot cards, self-refreshing."""

    def setUp(self):
        from viewguard import live
        self.live = live
        self.tmp = Path(tempfile.mkdtemp())
        self.png = self.tmp / "state.png"
        self.png.write_bytes((Path(__file__).parent / "data-german-ax5.png").read_bytes())

    def tearDown(self):
        __import__("shutil").rmtree(self.tmp, ignore_errors=True)

    def test_each_event_rewrites_a_self_refreshing_page(self):
        v = self.live.LiveView(self.tmp)
        v.event("status", text="fixing Checkout")
        v.event("round", round=1, strategies=["reflow", "wrap", "scroll", "agent"])
        v.event("agent_turn", turn=2, summary="wrap the buttons", file="CheckoutView.swift",
                hunks=["@@ -1,3 +1,3 @@", "-    HStack {", "+    WrappingRow {"],
                failures_before=92, failures_after=40, png=str(self.png),
                boxes=[(10, 20, 100, 44, "[cut_off_text] button cut off")], eyes=True)
        v.event("candidate", cand={"id": "c11", "strategy": "scroll", "passed": False,
                                   "rejected_by": ["still failing"], "elapsed_s": 63.0},
                pngs={"before": None, "after": None})
        page = v.path.read_text()
        self.assertIn('http-equiv="refresh"', page)
        self.assertIn("fixing Checkout", page)
        self.assertIn("agent turn 2", page)
        self.assertIn("92 → <b>40</b>", page)
        self.assertIn("data:image/", page)
        self.assertIn("class=\"box\"", page)          # red box over the failing element
        self.assertIn("<del>-    HStack {</del>", page)  # live code hunks, changed lines only
        self.assertIn("<ins>+    WrappingRow {</ins>", page)
        self.assertIn("c11", page)
        self.assertIn("scroll", page)
        # newest card first: the candidate card sits before the agent-turn card
        self.assertLess(page.index("c11"), page.index("agent turn 2"))

    def test_done_event_sets_final_status_and_survives_on_disk(self):
        v = self.live.LiveView(self.tmp)
        v.event("done", text="fixed by agent")
        self.assertTrue(v.path.exists())
        self.assertIn("fixed by agent", v.path.read_text())


if __name__ == "__main__":
    unittest.main()
