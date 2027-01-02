#!/usr/bin/env python3
"""Reproduce one held-out forecast versus assigned-policy design distinction."""

import subprocess
import unittest
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SHA = "d98b6a8ab85b7888655eadf5bdb314358693cf23"


class DesignComparability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", SHA], capture_output=True).returncode:
            raise unittest.SkipTest("pinned Git tree is not available")
        cls.article = subprocess.check_output([
            "git", "-C", str(ROOT), "show", f"{SHA}:Main/Spaced repetition/Technical.mediawiki"
        ]).decode()

    def test_replay_neither_ranking_nor_policy_effect_follows_from_mae(self):
        # Independent table transcription: Settles & Meeder (2016), §4.1/Table 2.
        h_mae, l_mae, h_auc, l_auc = map(F, ("0.128", "0.235", "0.538", "0.542"))
        self.assertIn("0.128 versus 0.235", self.article)
        self.assertIn("0.538 versus 0.542", self.article)
        self.assertLess(h_mae, l_mae)
        self.assertLess(h_auc, l_auc)
        ratio = (l_mae - h_mae) / l_mae
        self.assertEqual(ratio, F(107, 235))
        self.assertAlmostEqual(float(ratio) * 100, 45.53, places=2)
        self.assertIn("Neither result measures delayed learning gains", self.article)

    def test_fixed_illustration_is_not_an_observation(self):
        self.assertAlmostEqual(2 ** (-4 / 2), 0.25)
        self.assertAlmostEqual(2 ** (-4 / 8), 0.7071067811865476)
        self.assertIn("constructed examples, not estimates from the study", self.article)
        self.assertIn("relative improvements against different baselines", self.article)
        self.assertIn("second cumulative exam", self.article)

    def test_unobserved_schedule_outcomes_can_flip_conclusion(self):
        # Illustrative item contexts, NOT transcribed empirical observations.
        # Logger schedules A for easy and B for hard; half of items in each context.
        observed = {"easy/A": F(9, 10), "hard/B": F(1, 2)}
        optimistic = {**observed, "easy/B": F(1)}
        pessimistic = {**observed, "easy/B": F(7, 10)}
        logged_outcome = sum(observed.values()) / 2
        self.assertEqual({k: optimistic[k] for k in observed}, {k: pessimistic[k] for k in observed})
        self.assertEqual(logged_outcome, F(7, 10))
        alternate = lambda world: (world["easy/B"] + world["hard/B"]) / 2
        self.assertEqual(alternate(optimistic) - logged_outcome, F(1, 20))
        self.assertEqual(alternate(pessimistic) - logged_outcome, F(-1, 10))


if __name__ == "__main__":
    unittest.main()
