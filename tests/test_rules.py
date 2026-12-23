import runtime
import unittest, math
from backend.rules import classify, age_on


class RuleTests(unittest.TestCase):
    def setUp(self):
        self.r = dict(
            low=3.5, high=5, critical_low=2.8, critical_high=6.2, inclusive=False
        )

    def test_all_boundaries(self):
        for value, flag in [
            (2.79, "critical"),
            (2.8, "low"),
            (3.49, "low"),
            (3.5, "normal"),
            (5, "normal"),
            (5.01, "high"),
            (6.2, "high"),
            (6.21, "critical"),
        ]:
            with self.subTest(value=value):
                self.assertEqual(classify(value, self.r), flag)

    def test_inclusive_critical(self):
        self.r["inclusive"] = True
        for v in (2.8, 6.2):
            self.assertEqual(classify(v, self.r), "critical")

    def test_finite(self):
        for v in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError):
                classify(v, self.r)

    def test_birthday(self):
        self.assertEqual(age_on("2008-07-14", "2026-07-13"), 17)
        self.assertEqual(age_on("2008-07-14", "2026-07-14"), 18)
