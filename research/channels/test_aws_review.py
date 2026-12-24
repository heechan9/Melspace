import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime, timedelta

import numpy as np

from aws_review import HERE, budgets, calibrate, hits, windows, provenance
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

    def test_without_sample(self):
        a = self.t[4] + timedelta(seconds=1)
        b = self.t[4] + timedelta(seconds=59)
        inc, exc = windows(self.t, [(str(a), str(b)), (str(b), str(self.t[5]))])
        self.assertEqual((inc, exc), ({2: (5, 5)}, {1: 'no_observations'}))

    def test_source_lock(self):
        original = provenance()
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name in original['source_sha256_lf']:
                (root/name).write_bytes((HERE/name).read_bytes())
            self.assertEqual(provenance(root), original)
            (root/'aws_review.py').write_text('# changed')
            self.assertNotEqual(provenance(root), original)
            (root/'temporal_rules.py').write_text('# changed')
            with self.assertRaises(ValueError):
                provenance(root)

    def test_short_pool(self):
        q = [Ticket('a', i*5, 1) for i in range(11)]
        cfg, picked = budgets([q,q,q[:2]])
        self.assertFalse(cfg['possible_99'])
        self.assertEqual((cfg['k'],cfg['k20']), (2,2))
        for mode in ('count','fraction','time'):
            self.assertEqual([len(x) for x in picked[mode]], [2,2,2])
        self.assertEqual(budgets([[],[],[]])[0]['seconds'],0)
