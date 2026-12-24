import unittest
from datetime import datetime, timedelta

import numpy as np

from aws_review import budgets, calibrate, hits, windows
from review_allocation import Ticket


class AWSReview(unittest.TestCase):
    def setUp(self):
        self.t = [datetime(2020, 1, 1)+timedelta(minutes=i) for i in range(100)]

    def test_train_only(self):
        x = np.array([0., 1.] * 50)
        before = calibrate(self.t, x)
        x[40:] = 1e9
        self.assertEqual(before, calibrate(self.t, x))
        self.assertIsNone(before['hold'])
        for i, reason in [(2, 'timestamp_order'), (99, 'irregular')]:
            stamps = self.t.copy()
            stamps[i] += timedelta(minutes=1)
            self.assertEqual(calibrate(stamps, x)['hold'], reason)

    def test_windows(self):
        t = [v.isoformat() for v in self.t]
        included, exc = windows(self.t[40:], [(t[1],t[39]),(t[39],t[40]),(t[40],t[-1]),(t[-1],t[-1])])
        self.assertEqual(exc, {1:'before',2:'boundary'})
        self.assertEqual(hits([Ticket('a',59,1)]*2, {'a':included}), {'a#3','a#4'})
        self.assertEqual(hits([Ticket('a',0,1)], {'a':included}), {'a#3'})

    def test_short_pool(self):
        q = [Ticket('a', i*5, 1) for i in range(11)]
        cfg, picked = budgets([q,q,q[:2]])
        self.assertFalse(cfg['possible_99'])
        self.assertEqual((cfg['k'],cfg['k20']), (2,2))
        self.assertEqual([len(x) for x in picked['time']], [2,2,2])
        self.assertEqual(budgets([[],[],[]])[0]['seconds'],0)
