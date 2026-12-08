import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from evaluate import archive_snapshot, assess, freeze_train, intervals, label_intervals, score


class ChannelTests(unittest.TestCase):
    def test_frozen_limits_do_not_use_validation(self):
        train = np.tile([-1.,1.], 30)
        limits = freeze_train(train)["limits"]
        train[30:] = 1000
        self.assertEqual(freeze_train(train)["limits"], limits)

    def test_archive_replaced_after_snapshot(self):
        payload = io.BytesIO()
        with ZipFile(payload, "w") as fixture:
            fixture.writestr("example", b"original")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "telemetry.zip"
            path.write_bytes(payload.getvalue())
            with archive_snapshot(path) as (archive, fingerprint):
                path.write_bytes(b"replacement")
                self.assertEqual(archive.read("example"), b"original")
                self.assertEqual(fingerprint, hashlib.sha256(payload.getvalue()).hexdigest())

    def test_fit_holds(self):
        self.assertEqual(freeze_train(np.ones(36))["hold"], "constant_fit")
        values = np.zeros(81)
        values[10] = 1000
        self.assertEqual(freeze_train(values)["hold"], "fit_outside_limits")

    def test_index_zero_delay_and_csv_order(self):
        alarm = np.array([0,1,1,1,0,0,1], dtype=bool)
        observed = np.ones_like(alarm)
        out = score(alarm, observed, [[3,4], [0,1]])
        self.assertEqual(intervals(alarm), [(1,3),(6,6)])
        self.assertEqual((out["hits"], out["false_alarm_intervals"], out["telemanom_first_match_hits"]), (2,1,1))
        self.assertEqual(out["delay_by_event_samples"], [0,1])
        self.assertEqual(out["point_precision"], .5)

    def test_nonfinite_and_unavailable(self):
        row = {"spacecraft":"SMAP","anomaly_sequences":"[[1,2]]","num_values":"3"}
        chart = {"limits":[-1,1], "hold":None}
        rec, _ = assess("A-1",chart,[row],np.array([3,np.nan,4]),"fixture")
        self.assertEqual(rec["alarms"],[(0,0),(2,2)])
        self.assertEqual(rec["metrics"]["chart"]["labelled_observed_points"],1)
        self.assertEqual(rec["metrics"]["chart"]["delay_by_event_samples"],[1])
        self.assertEqual(assess("A-1",chart,[row],np.full(3,np.nan),"fixed")[0]["hold"],"no_observed_test")
        self.assertIsNone(assess("P-2",{"hold":"duplicate_label_rows"},[row,row],np.zeros(3),"fixed")[0]["labels"])

    def test_zero_denominators_and_bounds(self):
        blank = np.zeros(5,dtype=bool)
        out = score(blank, ~blank, [])
        self.assertIsNone(out["event_recall"])
        self.assertIsNone(out["point_precision"])
        with self.assertRaises(ValueError):
            label_intervals({"anomaly_sequences":"[[0,5]]", "num_values":"5"},5)


if __name__ == "__main__":
    unittest.main()
