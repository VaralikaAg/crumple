"""End-to-end test of the Swift Vision OCR helper against a saved render PNG.

Regression test for the bug where the helper silently printed nothing: it
guarded on 6 pipe-separated fields when every argument has 5 (label|x|y|w|h),
so no item ever passed the guard.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from viewguard import ocr

PNG = Path(__file__).parent / "data-german-ax5.png"
# Frames from the saved render of Checkout.german at ax5, canvas 402x874 (PNG is 2x).
ITEMS = [
    ("Jetzt kostenpflichtig bestellen", 191.5, 566, 187.5, 76.5),
    ("Cancel", 16, 566, 167.5, 76.5),
    ("Maximiliane Freifrau von Hohenstein-Schwarzenberg", 193, 394, 193, 62.5),
]


@unittest.skipUnless(PNG.exists() and Path("/usr/bin/swiftc").exists(), "needs the saved PNG and swiftc")
class TestOcrHelper(unittest.TestCase):
    def test_one_result_per_item(self):
        # Bug regression: a wrong field count returned nothing at all.
        results = ocr.read_labels(PNG, 402, 874, ITEMS)
        self.assertEqual(len(results), len(ITEMS))

    def test_truncated_label_is_read_as_cut_off(self):
        results = ocr.read_labels(PNG, 402, 874, ITEMS)
        from viewguard import checks
        cta = results[0]
        self.assertEqual(cta["want"], "Jetzt kostenpflichtig bestellen")
        self.assertFalse(checks.label_visible(cta["want"], cta["saw"]),
                         f"expected the CTA to be cut off, OCR saw {cta['saw']!r}")

    def test_labels_with_pipe_characters_do_not_break_the_protocol(self):
        results = ocr.read_labels(PNG, 402, 874, [("a|b", 16, 276, 267, 71)])
        self.assertEqual(len(results), 1)


if __name__ == "__main__":
    unittest.main()
