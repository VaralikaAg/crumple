"""Unit tests for the fixed rules. No simless, no model: saved trees and OCR lines only."""
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from viewguard import checks

TREE = {  # shape of one simless render --json answer, trimmed to what the rules read
    "nodes": [
        {"role": "text", "label": "Checkout", "frame": [16, 276, 267, 71]},
        {"role": "button", "label": "Cancel", "frame": [16, 566, 167.5, 76.5]},
        {"role": "button", "label": "Jetzt kostenpflichtig bestellen", "frame": [191.5, 566, 187.5, 76.5]},
        {"role": "switch", "label": "Save card", "frame": [16, 503.5, 370, 62.5]},
        {"role": "button", "label": "", "frame": [16, 700, 50, 50]},          # no label
        {"role": "text", "label": "OK", "frame": [0, 0, 0, 0]},               # too short + zero frame
    ],
    "issues": [
        'button "Cancel" tap target 167×76 is smaller than 44×44',
        'button "Pay now" is cut off at the right edge @380,502 22×34',
        'controls overlap: "Cancel" and "Pay now"',
        'button without accessibility label @16,700 50×50',
        'button "Pay now" is exposed twice (as the button and as separate text); hide the inner text from accessibility',
        'something we have no rule for',
    ],
}


class TestLabelVisible(unittest.TestCase):
    def test_full_label_matches(self):
        self.assertTrue(checks.label_visible("Pay now", "PAY NOW!"))

    def test_truncated_label_fails(self):
        self.assertFalse(checks.label_visible("Jetzt kostenpflichtig bestellen", "Jetzt..."))

    def test_punctuation_and_case_ignored(self):
        self.assertTrue(checks.label_visible("Kostenpflichtig bestellen?", "kostenpflichtig bestellen"))

    def test_empty_saw_is_not_visible(self):
        self.assertFalse(checks.label_visible("Checkout", ""))

    def test_short_label_needs_whole_text(self):
        # A 3-char label has no reliable 4-char suffix; the whole label must appear.
        self.assertTrue(checks.label_visible("Pay", "PAY"))
        self.assertFalse(checks.label_visible("Pay", "Pa"))

    def test_empty_want_always_visible(self):
        self.assertTrue(checks.label_visible("", "anything"))


class TestOcrTargets(unittest.TestCase):
    def test_picks_labeled_readable_roles(self):
        t = checks.ocr_targets(TREE["nodes"], 402, 874)
        labels = [label for _, label, _ in t]
        self.assertIn("Checkout", labels)
        self.assertIn("Cancel", labels)

    def test_skips_unlabeled_short_and_zero_frame(self):
        t = checks.ocr_targets(TREE["nodes"], 402, 874)
        labels = [label for _, label, _ in t]
        self.assertNotIn("", labels)
        self.assertNotIn("OK", labels)

    def test_skips_switch_labels(self):
        # Switches are system-sized; their label text is not truncatable by the app.
        t = checks.ocr_targets(TREE["nodes"], 402, 874)
        self.assertNotIn("Save card", [label for _, label, _ in t])

    def test_skips_elements_outside_the_viewport(self):
        # Bug regression: below-the-fold scroll content was OCR'd against the
        # viewport PNG and read as empty, turning reachable buttons into
        # truncation failures. Only fully visible elements can be judged.
        nodes = [
            {"role": "button", "label": "Visible", "frame": [16, 100, 100, 50]},
            {"role": "button", "label": "BelowFold", "frame": [16, 900, 100, 50]},   # y+h > 874
            {"role": "button", "label": "Partial", "frame": [16, 850, 100, 50]},     # straddles the edge
            {"role": "button", "label": "OffRight", "frame": [380, 100, 100, 50]},   # x+w > 402
        ]
        labels = [l for _, l, _ in checks.ocr_targets(nodes, 402, 874)]
        self.assertEqual(labels, ["Visible"])

    def test_skips_non_latin_labels(self):
        # Bug regression: real Nexus states passed Arabic and Japanese CTA labels; the
        # screens rendered them fully visible, but Vision OCR returned garbled/empty
        # text, so correct fixes were rejected as "still failing".
        nodes = [
            {"role": "button", "label": "ادفع الآن", "frame": [84, 505, 117, 60]},
            {"role": "button", "label": "今すぐ支払う", "frame": [22, 430, 358, 85]},
            {"role": "button", "label": "Änderungen jetzt speichern", "frame": [16, 300, 235, 50]},
        ]
        labels = [l for _, l, _ in checks.ocr_targets(nodes, 402, 874)]
        self.assertEqual(labels, ["Änderungen jetzt speichern"])

    def test_no_viewport_given_ocrs_everything(self):
        # Without canvas size there is no fold to respect (caller passes PNG-sized frames).
        labels = [l for _, l, _ in checks.ocr_targets(TREE["nodes"])]
        self.assertIn("Checkout", labels)


class TestCutOffFindings(unittest.TestCase):
    def test_button_truncation_is_a_failure(self):
        targets = checks.ocr_targets(TREE["nodes"], 402, 874)
        # OCR saw every label except the German CTA, which came back empty.
        results = [{"want": l, "saw": "" if "kostenpflichtig" in l else l, "ms": 1} for _, l, _ in targets]
        findings = checks.cut_off_findings(TREE["nodes"], results, targets)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["rule"], "cut_off_text")
        self.assertEqual(findings[0]["severity"], "failure")
        self.assertEqual(findings[0]["want"], "Jetzt kostenpflichtig bestellen")

    def test_body_text_truncation_is_a_warning(self):
        targets = checks.ocr_targets(TREE["nodes"], 402, 874)
        results = [{"want": l, "saw": "" if l == "Checkout" else l, "ms": 1} for _, l, _ in targets]
        findings = checks.cut_off_findings(TREE["nodes"], results, targets)
        self.assertEqual(findings[0]["severity"], "warning")


class TestTreeFindings(unittest.TestCase):
    def test_maps_each_rule(self):
        f = {x["rule"]: x for x in checks.tree_findings(TREE["issues"])}
        self.assertEqual(f["small_tap_target"]["subject"], "Cancel")
        self.assertEqual(f["off_screen"]["subject"], "Pay now")
        self.assertEqual(f["overlap"]["subject"], "Cancel / Pay now")
        self.assertEqual(f["no_label"]["subject"], "button")
        self.assertEqual(f["duplicate_label"]["subject"], "Pay now")

    def test_unknown_issue_becomes_a_warning(self):
        f = [x for x in checks.tree_findings(TREE["issues"]) if x["rule"] == "issue"]
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["severity"], "warning")


class TestNodeFindings(unittest.TestCase):
    def test_tiny_button_is_a_failure_and_tiny_body_is_a_warning(self):
        nodes = [
            {"role": "button", "label": "Buy", "frame": [16, 100, 60, 8]},
            {"role": "text", "label": "Terms apply", "frame": [16, 120, 200, 9]},
            {"role": "text", "label": "Checkout", "frame": [16, 140, 200, 20.5]},
        ]
        f = {x["subject"]: x for x in checks.node_findings(nodes)}
        self.assertEqual(f["Buy"]["rule"], "tiny_text")
        self.assertEqual(f["Buy"]["severity"], "failure")
        self.assertEqual(f["Terms apply"]["severity"], "warning")
        self.assertNotIn("Checkout", f)

    def test_empty_tree_is_a_blank_screen(self):
        f = checks.node_findings([])
        self.assertEqual(f[0]["rule"], "blank_screen")
        self.assertEqual(f[0]["severity"], "failure")


def _png(w, h, bg, fg, block=4):
    """Minimal RGB PNG: bg with a fg block in the top-left corner."""
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    rows = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            row += bytes(fg if (x < block and y < block) else bg)
        rows.append(b"\x00" + bytes(row))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b"")


class TestContrastRule(unittest.TestCase):
    def _check(self, fg, height=10):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.png"
            p.write_bytes(_png(40, 40, (255, 255, 255), fg))
            nodes = [{"role": "text", "label": "Terms apply", "frame": [0, 0, 20, height]}]
            return checks.contrast_findings(nodes, p, 402, 874)

    def test_low_contrast_text_is_flagged(self):
        f = self._check((170, 170, 170))  # grey on white, ~2.3:1
        self.assertEqual(f[0]["rule"], "low_contrast")
        self.assertEqual(f[0]["severity"], "warning")

    def test_high_contrast_text_passes(self):
        self.assertEqual(self._check((20, 20, 20)), [])

    def test_large_text_threshold_is_lower(self):
        self.assertEqual(self._check((120, 120, 120), height=30), [])  # ~3.8:1, ok at 3:1
        self.assertTrue(self._check((120, 120, 120), height=10))       # fails 4.5:1


class TestSpacingRule(unittest.TestCase):
    def test_controls_closer_than_8pt_are_flagged(self):
        nodes = [{"role": "button", "label": "Cancel", "frame": [16, 100, 80, 44]},
                 {"role": "button", "label": "Pay", "frame": [100, 100, 80, 44]}]  # 4 pt gap
        f = checks.spacing_findings(nodes)
        self.assertEqual(f[0]["rule"], "crowded_controls")
        self.assertIn("Cancel / Pay", f[0]["subject"])

    def test_8pt_gap_and_overlap_are_not_spacing_findings(self):
        ok = [{"role": "button", "label": "A", "frame": [16, 100, 80, 44]},
              {"role": "button", "label": "B", "frame": [104, 100, 80, 44]}]
        overlap = [{"role": "button", "label": "A", "frame": [16, 100, 80, 44]},
                   {"role": "button", "label": "B", "frame": [50, 100, 80, 44]}]
        self.assertEqual(checks.spacing_findings(ok), [])
        self.assertEqual(checks.spacing_findings(overlap), [])


class TestScaleRule(unittest.TestCase):
    def test_label_that_does_not_grow_is_flagged(self):
        base = [{"role": "text", "label": "LIS → FRA", "frame": [16, 100, 60, 15.5]}]
        big = [{"role": "text", "label": "LIS → FRA", "frame": [16, 100, 60, 15.5]}]
        f = checks.scale_findings(base, big)
        self.assertEqual(f[0]["rule"], "fixed_text_size")
        self.assertEqual(f[0]["severity"], "failure")

    def test_label_that_grows_passes(self):
        base = [{"role": "text", "label": "Deliver to", "frame": [16, 100, 72, 20.5]}]
        big = [{"role": "text", "label": "Deliver to", "frame": [16, 100, 180, 62.5]}]
        self.assertEqual(checks.scale_findings(base, big), [])


class TestBaselineKey(unittest.TestCase):
    def test_key_ignores_detail(self):
        a = {"rule": "cut_off_text", "subject": "Pay now", "detail": "one state"}
        b = {"rule": "cut_off_text", "subject": "Pay now", "detail": "another state"}
        self.assertEqual(checks.key(a), checks.key(b))


if __name__ == "__main__":
    unittest.main()
