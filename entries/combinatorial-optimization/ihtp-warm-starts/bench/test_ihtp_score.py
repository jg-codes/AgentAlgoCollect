"""Reconcile the published report and ensure malformed trials cannot pass the checker."""

import unittest
from statistics import mean

import score


class TestReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = score.load()
        cls.runs = score.index(cls.rows)
        cls.result = score.analyze(cls.runs)

    def test_matched_seed_then_case(self):
        cases, seeds = score.design("strong")
        ratios = []
        for case in cases:
            values = []
            for seed in seeds:
                block = (case, "strong", seed)
                ref = self.runs[(*block, "sdu")]["scored_cost"]
                new = self.runs[(*block, "adaptive")]["scored_cost"]
                values.append(100 * (1 - new / ref))
            ratios.append(mean(values))
        actual = self.result["results"]["strong"]["comparisons"]["sdu"]
        self.assertAlmostEqual(actual["mean"], mean(ratios))
        self.assertEqual(actual["losses"], sum(x < 0 for x in ratios))
        self.assertEqual(len(cases), actual["losses"] + actual["wins"] + actual["ties"])

    def test_costs_and_interaction(self):
        results = self.result["results"]
        for m in ("adaptive", "sdu"):
            self.assertEqual(
                sum(self.result["strong_terms"][m].values()),
                results["strong"]["totals"][m],
            )
        old = results["weak"]["totals"]
        new = results["strong"]["totals"]
        self.assertEqual(
            results["strong"]["retained"]["interaction"],
            (new["sdu"] - new["adaptive"]) - (old["sdu"] - old["adaptive"]),
        )

    def test_no_missing_or_duplicate_runs(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            score.index(self.rows[:-1])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            score.index(self.rows + [self.rows[0]])

    def test_corrupt_rows(self):
        for change in (
            {"instance_sha256": "0" * 64},
            {"start_sha256": "1" * 64},
            {"output_sha256": "broken"},
            {"initial": "1"},
            {"scored_cost": "-1"},
            {"PatientDelay": "-1"},
            {"state": "timeout"},
            {"violations": "1"},
            {"first": "1000"},
            {"cpu": "nan"},
            {"cpu": "10.1"},
            {"seconds": "9"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                score.index([dict(self.rows[0], **change), *self.rows[1:]])

    def test_failed_arm_must_keep_start(self):
        row = dict(self.rows[0], state="failed", cpu="10.1")
        row["scored_cost"] = row["initial"]
        score.index([row, *self.rows[1:]])
        row["scored_cost"] = "0"
        with self.assertRaisesRegex(ValueError, "Failed run"):
            score.index([row, *self.rows[1:]])

    def test_generated_report(self):
        report = (score.ROOT / "report.md").read_text(encoding="utf-8")
        self.assertEqual(score.render(self.result), report)


if __name__ == "__main__":
    unittest.main()
