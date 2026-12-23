import unittest
import numpy as np
from point_models import features, choose, evaluate_cases


class ModelTests(unittest.TestCase):
    def test_no_lookahead(self):
        x = np.array([3., 9., 2.])
        np.testing.assert_equal(features(x)[:2], features(x[:2]))
        self.assertEqual(features(x)[0, 1], 0)
        with self.assertRaises(ValueError):
            features(np.array([np.nan]))

    def test_stable_and_equal(self):
        out = choose(np.arange(30.), np.zeros(21))
        for indices in out.values():
            self.assertEqual(len(set(indices)), 2)
        self.assertEqual(list(out["forest"]), [0, 1])
        self.assertEqual(list(out["periodic"]), [5, 15])
        self.assertEqual(list(out["deviation"]), [0, 1])

    def test_events_and_points(self):
        out = evaluate_cases([("c", np.arange(10.), np.zeros(20), [(0, 0), (0, 1)])])
        self.assertEqual(out["found"]["forest"], 2)
        self.assertEqual(out["hit_points"]["forest"], 1)
