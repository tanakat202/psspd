"""Tests for check_product_length: min_distance against product_size_range."""
import os
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO_ROOT, "Primer3", "check_product_length.py")
sys.path.insert(0, os.path.join(REPO_ROOT, "Primer3"))
import check_product_length as cpl  # noqa: E402


def cfg(min_distance=None, size_range=None, **primer3):
    config = {"extract_hit_regions": {"max_distance": 5000}}
    if min_distance is not None:
        config["extract_hit_regions"]["min_distance"] = min_distance
    if size_range is not None:
        primer3["product_size_range"] = size_range
    if primer3:
        config["make_primer3_input"] = primer3
    return config


class TestLowerEnd(unittest.TestCase):
    def test_single_and_multiple_ranges(self):
        self.assertEqual(cpl.product_size_lower_end("300-500"), 300)
        self.assertEqual(cpl.product_size_lower_end("400-500 150-250"), 150)
        self.assertEqual(cpl.product_size_lower_end("  100-200   300-500 "), 100)

    def test_unreadable(self):
        for value in ("", "300", "300-", "500-300", "300-500,600-700",
                      "a-b", 300, None, ["300-500"]):
            with self.subTest(value=value):
                self.assertIsNone(cpl.product_size_lower_end(value))


class TestCheckConfig(unittest.TestCase):
    def test_at_lower_end_is_error(self):
        errors, warnings = cpl.check_config(cfg(300, "300-500"))
        self.assertEqual(len(errors), 1)
        self.assertIn("(300)", errors[0])
        self.assertIn("300 - 27 = 273", errors[0])
        self.assertEqual(warnings, [])

    def test_above_lower_end_is_error(self):
        self.assertEqual(len(cpl.check_config(cfg(400, "300-500"))[0]), 1)

    def test_below_lower_end_passes(self):
        self.assertEqual(cpl.check_config(cfg(299, "300-500")), ([], []))

    def test_zero_or_absent_passes(self):
        self.assertEqual(cpl.check_config(cfg(0, "300-500")), ([], []))
        self.assertEqual(cpl.check_config(cfg(None, "300-500")), ([], []))
        self.assertEqual(cpl.check_config({}), ([], []))

    def test_default_range_when_absent(self):
        # product_size_range defaults to "300-500" as in make_primer3_input.py
        self.assertEqual(len(cpl.check_config(cfg(300))[0]), 1)
        self.assertEqual(cpl.check_config(cfg(299)), ([], []))

    def test_multiple_ranges_use_smallest_lower_end(self):
        self.assertEqual(cpl.check_config(cfg(149, "400-500 150-250")), ([], []))
        self.assertEqual(len(cpl.check_config(cfg(150, "400-500 150-250"))[0]), 1)

    def test_primer_max_size_in_message(self):
        errors, _ = cpl.check_config(cfg(300, "300-500", primer_max_size=25))
        self.assertIn("300 - 25 = 275", errors[0])

    def test_unreadable_range_warns_and_passes(self):
        errors, warnings = cpl.check_config(cfg(300, "300-500,600-700"))
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)

    def test_invalid_min_distance_is_error(self):
        for bad in (-1, "300", 1.5, True, 5000):
            with self.subTest(min_distance=bad):
                self.assertEqual(len(cpl.check_config(cfg(bad, "300-500"))[0]), 1)


class TestCommandLine(unittest.TestCase):
    def run_check(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "config.yaml")
            with open(path, "w") as f:
                f.write(text)
            return subprocess.run([sys.executable, SCRIPT, path], check=False,
                                  capture_output=True, text=True)

    def test_error_exits_nonzero(self):
        r = self.run_check(
            "make_primer3_input:\n  product_size_range: \"300-500\"\n"
            "extract_hit_regions:\n  max_distance: 5000\n  min_distance: 300\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Error: extract_hit_regions.min_distance (300)", r.stderr)

    def test_sample_config_passes(self):
        r = subprocess.run(
            [sys.executable, SCRIPT, os.path.join(REPO_ROOT, "config_sample.yaml")],
            check=False, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr), (0, ""))


if __name__ == "__main__":
    unittest.main()
