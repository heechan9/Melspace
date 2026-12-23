import unittest
from rechecks import replay


class ReplayTests(unittest.TestCase):
    def test_gap(self):
        self.assertEqual(list(replay([True]+[False]*3+[True]+[False]*4+[True])),
                         [(0, "open"), (9, "open")])

    def test_missing(self):
        self.assertEqual(list(replay([True]*19+[None]+[True]*40)),
                         [(0, "open"), (20, "open"), (39, "recheck"), (59, "recheck")])
        self.assertEqual(list(replay([None, None, False])), [])

    def test_no_lookahead(self):
        xs = [True]*21 + [False] + [True]*21
        full = list(replay(xs))
        for k in range(len(xs)):
            self.assertEqual(list(replay(xs[:k])), [p for p in full if p[0] < k])
        with self.assertRaises(ValueError):
            list(replay([float("nan")]))
