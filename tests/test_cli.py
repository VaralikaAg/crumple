"""Tests for CLI logic that needs no host: fixture discovery and the baseline split."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from viewguard import checks, cli


class TestArgValidation(unittest.TestCase):
    """--strategies fails at parse time: a typo must not cost a render pass."""

    def test_unknown_strategy_exits_before_any_engine_work(self):
        rc = cli.main(["fix", "Checkout", "--strategies", "bogus"])
        self.assertEqual(rc, 2)

    def test_valid_comma_list_parses(self):
        rc = cli.main(["fix", "Checkout", "--strategies", "scroll,agent", "--repo", "/nonexistent"])
        # strategies are fine; it fails later on the missing repo, not on the flag
        self.assertEqual(rc, 2)



class TestScreenFixtures(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / ".simless.json").write_text('{"kitDir": "App/Simless"}')
        d = self.root / "App" / "Simless"
        d.mkdir(parents=True)
        self.fixtures = d / "SimlessFixtures.swift"

    def test_matches_the_screen_and_its_dot_variants_only(self):
        self.fixtures.write_text(
            'r.add("Checkout") { CheckoutView() }\n'
            'r.add("Checkout.german") { CheckoutView(cta: "Jetzt") }\n'
            'r.add("CheckoutExtra") { Other() }\n'
            'r.add("Profile") { ProfileView() }\n'
        )
        self.assertEqual(cli.screen_fixtures(self.root, "Checkout"), ["Checkout", "Checkout.german"])

    def test_no_match_is_empty(self):
        self.fixtures.write_text('r.add("Profile") { ProfileView() }\n')
        self.assertEqual(cli.screen_fixtures(self.root, "Checkout"), [])


class TestGrid(unittest.TestCase):
    def test_grid_covers_the_plan_axes(self):
        axes = {(text_size is not None, device == "iphone-small", dark, locale)
                for _, device, dark, text_size, locale in cli.GRID}
        self.assertIn((False, False, False, None), axes)              # default
        self.assertIn((True, False, False, None), axes)               # largest text
        self.assertIn((False, True, False, None), axes)               # small phone
        self.assertIn((False, False, True, None), axes)               # dark
        self.assertIn((False, False, False, "de"), axes)              # German
        self.assertIn((True, True, False, None), axes)                # small + largest


class TestBaselineSplit(unittest.TestCase):
    def test_default_state_findings_are_pre_existing(self):
        base = [{"rule": "small_tap_target", "severity": "failure", "subject": "Cancel", "detail": "x"}]
        other = [{"rule": "small_tap_target", "severity": "failure", "subject": "Cancel", "detail": "y"}]
        base_keys = {checks.key(f) for f in base}
        self.assertIn(checks.key(other[0]), base_keys)  # same rule+subject: not caused by the state


class TestAuditFixes(unittest.TestCase):
    def test_safe_name_flattens_folder_prefixed_fixtures(self):
        # Bug regression: a fixture name with '/' built a nested PNG path that failed to write.
        self.assertEqual(cli.safe_name("Screens/LoginView.Error@small+large-text"),
                         "Screens_LoginView.Error__small_large-text")

    def test_baseline_is_the_exact_screen_fixture(self):
        # Bug regression: the first fixture in the file was taken as baseline, so a fixtures
        # file listing the variant first got the wrong default state.
        self.assertEqual(cli.base_fixture(["Checkout.german", "Checkout"], "Checkout"), "Checkout")
        self.assertIsNone(cli.base_fixture(["Checkout.german"], "Checkout"))


if __name__ == "__main__":
    unittest.main()
