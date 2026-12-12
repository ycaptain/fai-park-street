"""Small cases that do not need the transit archive."""

import unittest

import numpy as np

from balanced430.ucs import search
from columns import GROUPS, SUMMARY
from decision_tests import design, fit_threshold, verify_sweep
from policy_search import check


class RouteTests(unittest.TestCase):
    clock = {"R": [0, 0, 96], "G": [0, 0, 824], "O": [0, 0, 503]}

    def test_tie_favors_green(self):
        self.assertEqual(search([1600, 1600], self.clock)[:2], (0, 1600))

    def test_negative_wait(self):
        with self.assertRaises(ValueError):
            search([1300, 1600], self.clock)

    def test_candidate_groups(self):
        features = np.zeros((4, 65))
        features[:, 16] = 1600
        features[:, 45] = 1550
        features[:, 17] = [2, 1, 0, 0]
        features[:, 46] = [1, 0, 3, 0]
        gap, groups = design(features)
        np.testing.assert_array_equal(gap, [50] * 4)
        self.assertEqual(
            [GROUPS[i] for i in groups],
            ["both", "green_only", "orange_only", "neither"],
        )
        self.assertEqual(tuple(SUMMARY), (*range(18), *range(36, 47)))

    def test_equal_gaps_switch_together(self):
        # Separating the two tied rows would give a spurious cost of 20.
        gaps = np.array([0.0, 0.0])
        times = np.array([[10, 30], [30, 10]])
        self.assertEqual(fit_threshold(gaps, times), (0.0, 40))

    def test_threshold_against_enumeration(self):
        verify_sweep()

    def test_policy_tree_against_enumeration(self):
        check()


if __name__ == "__main__":
    unittest.main()
