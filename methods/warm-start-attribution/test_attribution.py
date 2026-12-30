"""Small examples and falsification checks for the paired attribution calculation."""

import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from attribute import FINISH, PLAN, paired, read_csv

HERE = Path(__file__).resolve().parent
REFERENCE, CANDIDATE = read_csv(HERE / "example.csv", (*PLAN, *FINISH))
DESIGN = read_csv(HERE / "plan.csv", PLAN)


def cli(*args):
    return subprocess.run(
        [sys.executable, "-B", HERE / "attribute.py", *args],
        capture_output=True,
        text=True,
    )


class AttributionTests(unittest.TestCase):
    def test_interaction_and_both_directions(self):
        for direction, sign in [("min", 1), ("max", -1)]:
            rows = [dict(r, direction=direction) for r in (REFERENCE, CANDIDATE)]
            reference, candidate = paired(rows, "reference")
            self.assertEqual(candidate["inherited"], sign * 10)
            self.assertEqual(candidate["added"], sign * 11)
            self.assertEqual(candidate["added_on_baseline"], sign * 15)
            self.assertEqual(candidate["retained"], sign * 6)
            self.assertEqual(candidate["edge_on_baseline"], sign * -3)
            self.assertEqual(candidate["edge_on_warm"], sign)
            self.assertEqual(candidate["interaction"], sign * 4)
            self.assertEqual(
                candidate["interaction"], candidate["retained"] - reference["retained"]
            )
            for r in (reference, candidate):
                self.assertEqual(r["total"], r["inherited"] + r["added"])
                self.assertEqual(r["retained"], r["inherited"] + r["change_in_added"])

    def test_single_method_keeps_losses_and_ties(self):
        row = dict(CANDIDATE, baseline_finish="100", warm_finish="91")
        (out,) = paired([row])
        self.assertEqual(out["added"], -1)
        self.assertEqual(out["added_on_baseline"], 0)
        self.assertNotIn("interaction", out)

    def test_decimal_precision(self):
        row = dict(CANDIDATE, warm_start="1" + 32 * "0", warm_finish="9" * 32 + ".999")
        self.assertEqual(paired([row])[0]["added"], Decimal("0.001"))

    def test_reject_incomplete_or_misaligned_panels(self):
        for field in ("seed", "budget", "snapshot", "instance", "start_id", "credit", "source"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                paired([REFERENCE, dict(CANDIDATE, **{field: "different"})], "reference")
        for rows in ([REFERENCE], [REFERENCE, CANDIDATE, CANDIDATE]):
            with self.assertRaises(ValueError):
                paired(rows, "reference")
        with self.assertRaises(ValueError):
            paired([REFERENCE, CANDIDATE], "absent")

    def test_reject_missing_whole_block(self):
        expanded = DESIGN + [dict(r, seed="2") for r in DESIGN]
        with self.assertRaisesRegex(ValueError, "plan"):
            paired([REFERENCE, CANDIDATE], "reference", expanded)

    def test_reject_invalid_scores_or_direction(self):
        for row in [
            dict(CANDIDATE, direction="lower"),
            dict(CANDIDATE, baseline_finish="Infinity"),
            dict(CANDIDATE, warm_finish="NaN"),
            dict(CANDIDATE, start_id=CANDIDATE["baseline_id"]),
        ]:
            with self.assertRaises(ValueError):
                paired([row])

    def test_cli_malformed_input_emits_no_partial_results(self):
        original = (HERE / "example.csv").read_text()
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "rows.csv"
            for bad in [
                original.replace("baseline_id", "start_id"),
                original.replace(",Team B,", ",,"),
                original.replace(",85,79", ",85,79,extra"),
                original.replace(",85,79", ",85,invalid"),
                original.replace(",85,79", ",85"),
                "",
            ]:
                path.write_text(bad)
                result = cli(path, "--reference", "reference")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")

    def test_cli_machine_readable_output(self):
        run = cli(
            HERE / "example.csv", "--plan", HERE / "plan.csv", "--reference", "reference", "--jsonl"
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        baseline, candidate = map(json.loads, run.stdout.splitlines())
        self.assertEqual(baseline["interaction"], "0")
        self.assertEqual(candidate["interaction"], "4")
        self.assertEqual(candidate["credit"], CANDIDATE["credit"])


if __name__ == "__main__":
    unittest.main()
