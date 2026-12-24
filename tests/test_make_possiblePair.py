"""Tests for make_possiblePair.py: product length bounds (min/max_distance)."""
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO_ROOT, "Primer3", "make_possiblePair.py")


def hit(primer, side, start, end, seq="chr1", gene="AA_000001"):
    return f"{gene}\tPRIMER_{side}_{primer}_SEQUENCE\t{seq}\t{start}\t{end}\n"


# Primer 0: forward at 1001 (plus strand) and reverse hits giving products of
# 5, 300, 301, 4999 and 5000 bp (dist = reverse start - forward start + 1).
# One outward-facing pair (reverse upstream of the forward) is never counted.
HITS = (
    hit(0, "LEFT", 1001, 1020)
    + hit(0, "RIGHT", 1005, 990)      # dist 5 (overlapping hits)
    + hit(0, "RIGHT", 1300, 1281)     # dist 300
    + hit(0, "RIGHT", 1301, 1282)     # dist 301
    + hit(0, "RIGHT", 5999, 5980)     # dist 4999
    + hit(0, "RIGHT", 6000, 5981)     # dist 5000
    + hit(0, "RIGHT", 501, 482)       # dist -499 (outward)
)


def run(*args):
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "AA.out.tab"), "w") as f:
            f.write(HITS)
        subprocess.run(
            [sys.executable, SCRIPT, "AA", *map(str, args)],
            cwd=tmp, check=True, capture_output=True, text=True,
        )
        with open(os.path.join(tmp, "AA_possiblePair.tab")) as f:
            return sorted(int(line.split("\t")[8]) for line in f)


class TestProductLengthBounds(unittest.TestCase):
    def test_defaults(self):
        # max 5000, min 0: every inward-facing pair shorter than 5000 bp
        self.assertEqual(run(), [5, 300, 301, 4999])

    def test_max_only(self):
        self.assertEqual(run(5000), [5, 300, 301, 4999])
        self.assertEqual(run(4999), [5, 300, 301])

    def test_min_zero_is_default(self):
        self.assertEqual(run(5000, 0), run())

    def test_min_is_exclusive(self):
        self.assertEqual(run(5000, 5), [300, 301, 4999])
        self.assertEqual(run(5000, 300), [301, 4999])

    def test_min_keeps_given_max(self):
        # A third argument must not reset max_distance to its default.
        self.assertEqual(run(4999, 300), [301])

    def test_too_many_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run(
                [sys.executable, SCRIPT, "AA", "5000", "0", "1"],
                check=False, cwd=tmp, capture_output=True, text=True,
            )
            self.assertNotEqual(r.returncode, 0)


sys.path.insert(0, os.path.join(REPO_ROOT, "Primer3"))
import run_extract_hit_regions as rehr  # noqa: E402


class TestRunnerPassesBounds(unittest.TestCase):
    """run_extract_hit_regions reads min/max_distance and passes them on."""

    def pair_args(self, hit_config):
        config = {"species": [{"cds": "a.fa", "genome": "a.fna"}],
                  "extract_hit_regions": hit_config}
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "AA.out"), "w").close()
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                with mock.patch.object(rehr, "run_python_script",
                                       lambda *a: calls.append(a)), \
                     redirect_stdout(io.StringIO()):
                    rehr.run_extract_hit_regions(config)
            finally:
                os.chdir(cwd)
        pair = [c for c in calls if c[1].endswith("make_possiblePair.py")]
        self.assertEqual(len(pair), 1)
        return pair[0][3:]

    def test_old_config_without_min_distance(self):
        self.assertEqual(self.pair_args({"max_distance": 5000}), ("5000", "0"))
        self.assertEqual(self.pair_args({}), ("5000", "0"))
        self.assertEqual(self.pair_args({"min_distance": None}), ("5000", "0"))

    def test_min_distance_passed(self):
        self.assertEqual(
            self.pair_args({"max_distance": 4000, "min_distance": 250}), ("4000", "250")
        )

    def test_invalid_min_distance(self):
        for bad in (-1, "300", 1.5, True, 5000, 6000):
            with self.subTest(min_distance=bad), \
                    redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit):
                self.pair_args({"max_distance": 5000, "min_distance": bad})


if __name__ == "__main__":
    unittest.main()
