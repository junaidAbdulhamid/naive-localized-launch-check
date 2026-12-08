from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from launch_check import make_report

DIR = Path(__file__).resolve().parent


class LaunchCheckTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((DIR / "demo.json").read_text())

    def report(self):
        return make_report(self.fixture)

    def test_demo_counts(self):
        report = self.report()
        self.assertEqual((report["comparable"], report["hold"]), (1, 1))

    def test_comparable_exact_delta(self):
        report = self.report()["locales"][0]
        self.assertEqual(report["delta_percentage_points"], "3")
        self.assertEqual(report["draft"]["rate"], "3/20")

    def test_no_spurious_delta(self):
        item = self.report()["locales"][1]
        self.assertEqual(item["reasons"], ["different event"])
        self.assertNotIn("delta_percentage_points", item)
        self.assertNotIn("draft", item)

    def test_empty_groups_rejected(self):
        with self.assertRaisesRegex(ValueError, "nonempty"):
            make_report({"groups": []})

    def test_fractional_negative_delta(self):
        self.fixture["groups"][0].update(eligible=3, completed=1)
        self.fixture["groups"][1].update(eligible=4, completed=1)
        self.assertEqual(self.report()["locales"][0]["delta_percentage_points"], "-25/3")

    def test_order_invariance(self):
        original = self.report()
        self.fixture["groups"].reverse()
        self.assertEqual(original, self.report())

    def test_mixed_errors_are_reported(self):
        row = self.fixture["groups"][1]
        row["contract"].update(revision="v2", denominator="visitors")
        row.update(eligible=0, completed=0, window="different-week")
        self.assertEqual(
            self.report()["locales"][0]["reasons"],
            ["different observation window", "different revision", "different denominator", "draft has zero eligible"],
        )

    def test_missing_control(self):
        del self.fixture["groups"][0]
        self.assertEqual(self.report()["locales"][0]["reasons"], ["missing control"])

    def test_duplicate_group_rejected(self):
        self.fixture["groups"].append(deepcopy(self.fixture["groups"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.report()

    def test_unknown_field_rejected(self):
        self.fixture["groups"][0]["extra"] = "unsupported"
        with self.assertRaises(ValueError):
            self.report()

    def test_boolean_not_count(self):
        self.fixture["groups"][0]["completed"] = True
        with self.assertRaises(ValueError):
            self.report()

    def test_more_completions_than_eligible_rejected(self):
        self.fixture["groups"][0]["completed"] = 101
        with self.assertRaises(ValueError):
            self.report()

    def cli(self, path):
        return subprocess.run(
            [sys.executable, str(DIR / "launch_check.py"), str(path)],
            capture_output=True, text=True, check=False,
        )

    def test_cli_hold(self):
        result = self.cli(DIR / "demo.json")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout), self.report())

    def test_cli_no_hold(self):
        self.fixture["groups"] = self.fixture["groups"][:2]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "case.json"
            path.write_text(json.dumps(self.fixture))
            result = self.cli(path)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_cli_deep_json_has_clean_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "deep.json"
            path.write_text("[" * 2000 + "0" + "]" * 2000)
            result = self.cli(path)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_cli_invalid_duplicate_key(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "case.json"
            path.write_text('{"groups":[],"groups":[]}')
            result = self.cli(path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("duplicate JSON key", result.stderr)
            self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
