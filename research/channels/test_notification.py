import unittest
import numpy as np

from notification import delays, evaluate, replay, settings, summarize


class NotificationTests(unittest.TestCase):
    def test_gap_boundary_and_escalation(self):
        v = [1,0,0,0,2,0,2,0,0,0,0,3]
        self.assertEqual(replay(v, 3, 20), ([0,11],[4],[]))
        self.assertEqual(replay(v, 0, 20)[0], [0,4,6,11])

    def test_prefix_never_backfilled(self):
        v = [1,0,1,2,2,2,0,0,0,0,2]
        full = replay(v, 3, 3)
        for n in range(len(v)+1):
            self.assertEqual(replay(v[:n], 3, 3),
                             tuple([i for i in seq if i<n] for seq in full))

    def test_missing_breaks_ticket_and_duration(self):
        self.assertEqual(replay([1,1,-1,1,1,2,2], 10, 3), ([0,3],[5],[5]))

    def test_sustained_is_not_repeated_or_filled(self):
        self.assertEqual(replay([2,2,0,2,2,2,2,0,1,1,1],3,3), ([0],[],[5,10]))
        self.assertEqual(settings(np.ones(24))["persistent"], 25)

    def test_threshold_from_validation(self):
        self.assertEqual(settings(np.array([1,0,1,0,1,0,1]))["gap"], 0)
        self.assertEqual(settings(np.array([1,0,1,0,1,0,1,0,1]))["gap"], 1)
        self.assertEqual(settings(np.array([1,0,0,0]*5))["gap"], 3)

    def test_missing_onset_is_not_a_late_notification(self):
        row = evaluate(np.array([1,0,0,1,1,0,0,0,0,1]), [[2,4],[6,9]],
                       {"gap":0,"persistent":20}, True)
        m = row["methods"]["gap3"]
        self.assertEqual((m["overlap"],m["notified"],m["lost"]), (2,1,1))
        self.assertEqual(m["first_open"], [None,3])
        self.assertEqual(summarize({"x":row})["summary"]["gap3"]["screen"], "hold")

    def test_distinguish_late_from_lost(self):
        row = evaluate(np.array([1,0,1,0,0,0,0,1]), [[2,7]],
                       {"gap":0,"persistent":20}, False)
        self.assertEqual(row["methods"]["gap3"]["later"], 1)
        self.assertEqual(row["methods"]["gap3"]["first_open"], [5])

    def test_continuous_run_can_start_outside_all_labels(self):
        row = evaluate(np.full(30,3), [[5,10],[15,20]], {"gap":0,"persistent":25}, True)
        s = row["methods"]["any"]
        self.assertEqual((s["raw_outside_runs"],s["outside_opens"],s["overlap"],s["notified"]),
                         (0,1,2,0))
        self.assertEqual(s["first_flag"],24)
        self.assertEqual(delays([0,9],[[0,0],[8,9]]),[0,1])


if __name__ == "__main__":
    unittest.main()
