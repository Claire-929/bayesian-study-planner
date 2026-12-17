import unittest
from collections import defaultdict
from itertools import product

from evaluate import grid_rows
from model import CONCEPT_GAP


class EvaluationTests(unittest.TestCase):
    def test_all_256_profiles_choose_the_highest_utility_action(self):
        profiles = defaultdict(list)
        for row in grid_rows():
            profile = (
                row["concept_1"],
                row["concept_2"],
                row["concept_3"],
                row["days_remaining"],
                row["current_stress"],
            )
            profiles[profile].append(row)

        expected_profiles = set(
            product(CONCEPT_GAP, CONCEPT_GAP, CONCEPT_GAP, (1, 4), ("low", "high"))
        )
        self.assertEqual(len(profiles), 256)
        self.assertEqual(set(profiles), expected_profiles)

        for profile, rows in profiles.items():
            with self.subTest(profile=profile):
                self.assertCountEqual(
                    [row["action"] for row in rows],
                    ["rest", "light", "intensive"],
                )
                recommendations = {row["recommended_action"] for row in rows}
                self.assertEqual(len(recommendations), 1)
                recommendation = recommendations.pop()
                by_action = {row["action"]: row for row in rows}

                for row in rows:
                    for key in ("p_pass", "p_high_stress"):
                        self.assertGreaterEqual(row[key], 0)
                        self.assertLessEqual(row[key], 1)
                    expected_utility = 100 * row["p_pass"] - 45 * row["p_high_stress"]
                    self.assertAlmostEqual(
                        row["expected_utility"], expected_utility, delta=0.01
                    )

                self.assertIn(recommendation, by_action)
                self.assertEqual(
                    by_action[recommendation]["expected_utility"],
                    max(row["expected_utility"] for row in rows),
                )
