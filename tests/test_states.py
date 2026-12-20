"""Tests for Nexus state generation, the snippet guard, the fixtures block and hold-out."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from viewguard import nexus, states

REPLY = {"states": [
    {"id": "long-name", "reason": "German long delivery name", "swift": 'CheckoutView(name: "Maximiliane Freifrau von Hohenstein")'},
    {"id": "empty", "reason": "Empty cart", "swift": "CheckoutView(items: [])"},
    {"id": "bad-import", "reason": "tries to escape", "swift": "import Foundation\nCheckoutView()"},
    {"id": "bad-fs", "reason": "tries the filesystem", "swift": "CheckoutView(path: FileManager.default.currentDirectoryPath)"},
    {"id": "multi-line", "reason": "not one expression", "swift": "let x = 1\nCheckoutView()"},
    {"id": "", "reason": "no id", "swift": "CheckoutView()"},
    {"id": "no-reason", "reason": "", "swift": "CheckoutView()"},
    {"id": "not-a-string", "reason": "swift is a dict", "swift": {"x": 1}},
    {"id": "huge-price", "reason": "9-digit price", "swift": 'CheckoutView(total: 123456789)'},
]}


class TestParseStates(unittest.TestCase):
    def test_keeps_only_safe_single_expressions(self):
        got = states.parse_states(REPLY, "Checkout")
        ids = [s["id"] for s in got]
        self.assertEqual(ids, ["long-name", "empty", "huge-price"])

    def test_limit_is_respected(self):
        got = states.parse_states({"states": REPLY["states"] * 3}, "Checkout", limit=2)
        self.assertEqual(len(got), 2)

    def test_ids_are_sanitized(self):
        got = states.parse_states({"states": [{"id": "Weird ID!!", "reason": "r", "swift": "CheckoutView()"}]}, "Checkout")
        self.assertEqual(got[0]["id"], "weirdid")


class TestSnippetGuard(unittest.TestCase):
    def test_plain_expression_passes(self):
        self.assertTrue(states.safe_snippet('CheckoutView(name: "Ana", cta: "Pay now")'))

    def test_dangerous_tokens_are_rejected(self):
        for bad in ["import UIKit", "ProcessInfo.processInfo", "try! f()", "Task {}", "exit(0)",
                    "a; b", "let x = 1", "x\ny", "URLSession.shared",
                    'CheckoutView(name: "\\(Bundle.main.bundlePath)")',
                    'CheckoutView(name: String(contentsOfFile: "/etc/passwd"))',
                    "CheckoutView(name: Process().launch())", "CheckoutView() // c",
                    "CheckoutView() /* c */", "#selector(foo)", "CheckoutView(name: UserDefaults.standard)"]:
            self.assertFalse(states.safe_snippet(bad), bad)

    def test_empty_and_long_are_rejected(self):
        self.assertFalse(states.safe_snippet(""))
        self.assertFalse(states.safe_snippet("CheckoutView(" + "x" * 600 + ")"))


class TestWriteStates(unittest.TestCase):
    def setUp(self):
        self.f = Path(tempfile.mkstemp(suffix=".swift")[1])
        self.f.write_text(
            "#if SIMLESS\nimport SwiftUI\n\n@MainActor\nfunc simlessFixtures(_ r: SimlessRegistry) {\n"
            '    r.add("Checkout") { CheckoutView() }\n'
            '    r.add("Checkout.german") { CheckoutView(cta: "Jetzt kostenpflichtig bestellen") }\n'
            "}\n#endif\n"
        )

    def tearDown(self):
        self.f.unlink()

    def test_block_is_written_inside_the_fixtures_function(self):
        # Bug regression: the block was inserted before #endif, after the function's
        # closing brace, so the r.add lines were top level and never compiled.
        states.write_states(self.f, [("Checkout.n0", "CheckoutView(name: \"X\")")])
        text = self.f.read_text()
        self.assertIn('r.add("Checkout.n0") { CheckoutView(name: "X") }', text)
        self.assertLess(text.index("viewguard:nexus-states begin"), text.rindex("}"))  # inside the function
        self.assertLess(text.index("viewguard:nexus-states end"), text.index("#endif"))
        self.assertIn('r.add("Checkout.german")', text)  # handwritten fixtures untouched

    def test_rerun_replaces_the_block_not_the_handwritten_fixtures(self):
        states.write_states(self.f, [("Checkout.n0", "CheckoutView()")])
        states.write_states(self.f, [("Checkout.n1", 'CheckoutView(name: "Y")')])
        text = self.f.read_text()
        self.assertNotIn("Checkout.n0", text)
        self.assertIn("Checkout.n1", text)
        self.assertIn('r.add("Checkout.german")', text)

    def test_empty_entries_remove_the_block(self):
        states.write_states(self.f, [("Checkout.n0", "CheckoutView()")])
        states.write_states(self.f, [])
        self.assertNotIn("viewguard:nexus-states", self.f.read_text())


class TestInstallFilter(unittest.TestCase):
    def setUp(self):
        self.f = Path(tempfile.mkstemp(suffix=".swift")[1])
        self.f.write_text("#if SIMLESS\nfunc f(_ r: SimlessRegistry) {\n}\n#endif\n")

    def tearDown(self):
        self.f.unlink()

    def test_drops_states_that_fail_to_compile(self):
        # Fake: the "broken" state fails the reload whenever it is in the file.
        def reload_fn():
            return "Checkout.n1" not in self.f.read_text()

        def fake_write(f, entries):
            f.write_text(" ".join(name for name, _ in entries))

        generated = [
            {"id": "long-name", "reason": "long name", "swift": 'CheckoutView(name: "L")'},
            {"id": "broken", "reason": "does not compile", "swift": "CheckoutView(bogus:)"},
            {"id": "huge-price", "reason": "huge price", "swift": "CheckoutView(total: 9)"},
        ]
        with mock.patch.object(states, "write_states", side_effect=fake_write):
            kept, dropped = states.install_and_filter(self.f, "Checkout", generated, reload_fn)
        self.assertEqual([s["id"] for s in kept], ["long-name", "huge-price"])
        self.assertEqual([s["id"] for s in dropped], ["broken"])
        self.assertEqual([s["name"] for s in kept], ["Checkout.n0", "Checkout.n2"])

    def test_resyncs_after_a_failed_reload(self):
        # Bug regression: a failed patch left the host with no fixtures, so every
        # later render was a false crash. The loop must reload once more at the end.
        calls = []

        def reload_fn():
            return "Checkout.n1" not in self.f.read_text()

        def fake_write(f, entries):
            f.write_text(" ".join(name for name, _ in entries))

        generated = [
            {"id": "ok", "reason": "r", "swift": "CheckoutView()"},
            {"id": "broken", "reason": "r", "swift": "CheckoutView(bogus:)"},
        ]
        real_reload = reload_fn

        def counting_reload():
            calls.append(self.f.read_text())
            return real_reload()

        with mock.patch.object(states, "write_states", side_effect=fake_write):
            kept, dropped = states.install_and_filter(self.f, "Checkout", generated, counting_reload)
        # 2 trials + 1 final resync (the last trial failed).
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls[-1], "Checkout.n0")  # the good state is what the host ends on


class TestHoldOut(unittest.TestCase):
    def test_at_least_one_and_about_a_third(self):
        self.assertEqual(states.hold_out([]), set())
        self.assertEqual(len(states.hold_out(["a"])), 1)
        self.assertEqual(len(states.hold_out(["a", "b", "c"])), 1)
        self.assertEqual(len(states.hold_out(["a", "b", "c", "d", "e", "f"])), 2)

    def test_deterministic(self):
        ids = list("abcdefgh")
        self.assertEqual(states.hold_out(ids), states.hold_out(ids))


class TestNexusLedger(unittest.TestCase):
    def test_ledger_records_served_model_and_tokens(self):
        resp = {"model": "glm-5.3", "choices": [{"message": {"content": '{"states": []}'}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
        with mock.patch("urllib.request.urlopen") as up:
            up.return_value.__enter__.return_value.read.return_value = __import__("json").dumps(resp).encode()
            client = nexus.Nexus(api_key="test-key")
            reply, entry = client.json_chat([{"role": "user", "content": "hi"}], states.STATE_SCHEMA, step="states")
        self.assertEqual(reply, {"states": []})
        self.assertEqual(entry["served_model"], "glm-5.3")
        self.assertEqual(entry["tokens_in"], 10)
        self.assertEqual(entry["tokens_out"], 5)
        self.assertEqual(client.calls, [entry])

    def _json_chat_with(self, content, completion_tokens=5):
        resp = {"model": "m", "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": completion_tokens}}
        with mock.patch("urllib.request.urlopen") as up:
            up.return_value.__enter__.return_value.read.return_value = __import__("json").dumps(resp).encode()
            client = nexus.Nexus(api_key="test-key")
            return client.json_chat([{"role": "user", "content": "hi"}], states.STATE_SCHEMA, step="s")

    def test_json_chat_strips_markdown_fences_and_prose(self):
        # Bug regression: real Auto replies wrapped the JSON in ```json fences with
        # prose around it, and every fix candidate was rejected as "did not return JSON".
        reply, _ = self._json_chat_with('```json\n{"states": []}\n```\nDone!')
        self.assertEqual(reply, {"states": []})

    def test_json_chat_names_the_token_cap_when_truncated(self):
        # Bug regression: replies cut off at max_tokens surfaced as "did not return JSON: None".
        with self.assertRaises(nexus.NexusError) as ctx:
            self._json_chat_with('{"states": [{"id": "x", "reason": "y", "sw', completion_tokens=4096)
        self.assertIn("4096-token cap", str(ctx.exception))

    def test_tool_chat_returns_tool_calls_and_ledgers_the_call(self):
        msg = {"content": None, "tool_calls": [{"id": "t1", "type": "function",
                                                "function": {"name": "check_screen", "arguments": "{}"}}]}
        resp = {"model": "m", "choices": [{"message": msg}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 7}}
        with mock.patch("urllib.request.urlopen") as up:
            up.return_value.__enter__.return_value.read.return_value = __import__("json").dumps(resp).encode()
            client = nexus.Nexus(api_key="test-key")
            out, entry = client.tool_chat([{"role": "user", "content": "hi"}], [], step="fix:agent")
        self.assertEqual(out["tool_calls"][0]["function"]["name"], "check_screen")
        self.assertEqual(entry["step"], "fix:agent")
        self.assertEqual(entry["tokens_out"], 7)
        self.assertEqual(client.calls, [entry])

    def test_missing_key_is_an_error_not_a_crash(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(nexus.NexusError):
                nexus.Nexus()

    def test_http_error_becomes_nexuserror(self):
        import urllib.error
        err = urllib.error.HTTPError("url", 403, "Forbidden", {}, __import__("io").BytesIO(b"no access"))
        with mock.patch("urllib.request.urlopen", side_effect=err):
            client = nexus.Nexus(api_key="k")
            with self.assertRaises(nexus.NexusError):
                client.chat([{"role": "user", "content": "x"}])


if __name__ == "__main__":
    unittest.main()
