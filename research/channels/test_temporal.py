import unittest

import numpy as np

from temporal import (aggregate_inspections, aggregate_scores, evaluate_channel,
                      inspect, selected_indices, summarize)
from temporal_rules import GRIDS, choose_threshold, fit_channel, statistics_for


class TemporalTests(unittest.TestCase):
    def test_calibration_boundary_and_failure(self):
        scores = np.array([3.] * 19 + [6., np.nan])
        self.assertEqual(choose_threshold(scores, [3, 4, 5])["threshold"], 3)
        self.assertEqual(choose_threshold(np.array([3., 4.]), [3, 4, 5])["threshold"], 4)
        self.assertIsNone(choose_threshold(np.array([7.]), [3, 4, 5])["threshold"])

    def test_gap_and_future_have_no_effect_on_reference(self):
        train = np.tile([0., 1.], 20)
        initial = fit_channel(train)
        train[20] = 1e5
        self.assertEqual(fit_channel(train), initial)
        train[21:] = 1e4
        changed = fit_channel(train)
        self.assertEqual(initial["center"], changed["center"])
        self.assertEqual(initial["scale"], changed["scale"])
        self.assertIsNone(changed["calibration"]["shewhart"]["threshold"])

    def test_causal_memory_and_missing_reset(self):
        prefix = statistics_for([2., 2.], 0., 1.)
        full = statistics_for([2., 2., np.nan, 2., -100.], 0., 1.)
        for name in GRIDS:
            np.testing.assert_equal(full[name][:2], prefix[name])
            self.assertTrue(np.isnan(full[name][2]))
            self.assertAlmostEqual(full[name][3], full[name][0])
        self.assertAlmostEqual(full["ewma"][1], 2.16)
        self.assertAlmostEqual(full["cusum"][1], 3.)

    def test_invalid_train_and_no_observations(self):
        self.assertEqual(fit_channel(np.full(40, 0.999))["hold"], "constant_fit")
        train = np.tile([0., 1.], 20)
        train[21:] = np.nan
        self.assertEqual(fit_channel(train)["hold"], "no_validation")
        self.assertEqual(evaluate_channel({"hold": None}, {}, np.array([np.nan]))["hold"], "no_observed_test")

    def test_rank_ties_and_periodic_midpoints_on_finite_pool(self):
        values = np.ones(22)
        values[1] = np.nan
        stats = {name: values.copy() for name in GRIDS}
        k, chosen, ties = selected_indices(stats, np.isfinite(values))
        self.assertEqual(k, 2)
        self.assertEqual(chosen["periodic"].tolist(), [6, 16])
        self.assertEqual(chosen["shewhart"].tolist(), [0, 2])
        self.assertEqual(ties["ewma"], {"at_cutoff": 21, "selected_at_cutoff": 2})
        stats["ewma"][1] = 3
        with self.assertRaises(ValueError):
            selected_indices(stats, np.isfinite(values))

    def test_equal_cost_gain_loss_and_overlapping_labels(self):
        values = np.zeros(40)
        values[[5, 10]] = 9
        labels = [[5, 5], [10, 10], [30, 30], [34, 38], [4, 6]]
        result = inspect({name: values for name in GRIDS}, np.isfinite(values), labels)
        m = result["ewma"]
        self.assertEqual((m["both"], m["gained"], m["lost"], m["neither"]), (1, 2, 1, 1))
        self.assertEqual((m["hits"], m["hit_points"]), (3, 2))
        self.assertEqual(result["k"], 2)

    def test_shared_and_method_holds_are_separate(self):
        sample = np.array([0., 1., 2.])
        row = {"num_values": "3", "anomaly_sequences": "[[1,2]]"}
        fit = fit_channel(np.tile([-1., 1.], 20))
        fit["calibration"]["cusum"]["threshold"] = None
        records = {"A-1": evaluate_channel({"hold": "constant_fit"}, row, sample),
                   "A-2": evaluate_channel(fit, row, sample)}
        summary = summarize(records, {})
        self.assertEqual(summary["held"], {"constant_fit": 1})
        coverage = summary["detector_coverage"]
        self.assertEqual(coverage["cusum"], {"eligible": 1, "calibration_failed": 1,
                                             "evaluated": 0, "held_total": 2})
        self.assertEqual(coverage["ewma"]["evaluated"], 1)
        self.assertEqual(summary["common"]["channels"], 0)
        self.assertEqual(summary["budget"]["channels"], 1)

    def test_failed_calibration_can_still_be_ranked(self):
        fit = fit_channel(np.r_[np.tile([-1., 1.], 10), 0., np.full(19, 100.)])
        record = evaluate_channel(fit, {"num_values": "3", "anomaly_sequences": "[[1,2]]"},
                                  np.array([0., 0., 1.]))
        self.assertIsNone(record["methods"]["ewma"]["score"])
        self.assertEqual(record["budget"]["k"], 1)
        self.assertIsNone(aggregate_scores([])["event_recall"])
        self.assertIsNone(aggregate_inspections([])["methods"]["ewma"]["inspection_precision"])


if __name__ == "__main__":
    unittest.main()
