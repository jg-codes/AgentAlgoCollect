"""Verify the published pair export and its link to the two input ledgers."""

import unittest
from collections import Counter

import reproduce
import score


class TestPairExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = score.index(score.load())
        cls.credits = reproduce.credits()

    def test_paired_rows(self):
        rows = reproduce.pairs(self.runs, self.credits)
        counts = Counter(r["snapshot"] for r in rows)
        self.assertEqual(counts, {"staffing-pass": 96, "2026-12-02": 240, "2026-12-28": 240})
        for row in rows:
            new = row["snapshot"]
            earlier, later = ("weak", "strong") if new == "staffing-pass" else ("competition", new)
            for date, id_key, value in (
                (earlier, "baseline_id", "baseline_finish"),
                (later, "start_id", "warm_finish"),
            ):
                run = self.runs[row["instance"], date, row["seed"], row["method"]]
                self.assertEqual(row[id_key], run["start_sha256"])
                self.assertEqual(row[value], run["scored_cost"])

    def test_bad_credits(self):
        first, *rest = self.credits
        with self.assertRaises(ValueError):
            reproduce.pairs(self.runs, rest)
        with self.assertRaises(ValueError):
            reproduce.pairs(self.runs, [first, *self.credits])
        for change in (
            {"credit": ""},
            {"source_sha256": "bad digest"},
            {"start_sha256": "0" * 64},
            {"initial": "0"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                reproduce.pairs(self.runs, [dict(first, **change), *rest])


if __name__ == "__main__":
    unittest.main()


def test_selected_costs():
    import selected

    assert selected.render() == (score.ROOT / "selected.md").read_text(encoding="utf-8")
