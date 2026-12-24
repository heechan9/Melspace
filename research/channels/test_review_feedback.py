import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from checked_save import decode, publish, verify
from review_allocation import Ticket, rankings
from review_feedback import evaluate, event_index, replay


class FeedbackTest(unittest.TestCase):
    def setUp(self):
        self.pool = [Ticket('ABC'[i%3], i, 200-i) for i in range(129)]

    def test_receipts_selected_and_due_only(self):
        for delay in (1, 3, 9):
            called = []
            def answer(t):
                called.append(t)
                return t.channel == 'B'
            rows, counts, _ = replay(self.pool, answer, delay, 0)
            self.assertEqual(called, sum(rows[:-delay], []))
            self.assertEqual(counts, [max(0, k-delay+1)*11 for k in range(9)])
            self.assertEqual(sum(rows[:delay], []), rankings(self.pool)[1][:11*delay])
            self.assertEqual(len(set(sum(rows, []))), 99)
            if delay < 9:
                self.assertEqual({t.channel for t in rows[delay]}, {'B'})

    def test_two_distinct_channels_then_fill(self):
        rows, _, slots = replay(self.pool, lambda t: t.channel == 'A', 1, 2)
        self.assertEqual([len(row) for row in rows], [11]*9)
        self.assertEqual(len(set(sum(rows, []))), 99)
        self.assertEqual(slots, [2]*9)
        self.assertEqual([t.channel for t in rows[1][:2]], ['C', 'A'])
        self.assertEqual({t.channel for t in rows[1][2:]}, {'A'})
        self.assertEqual({t.channel for t in rows[2][:2]}, {'B','C'})
        one = [Ticket('A', i, 1) for i in range(99)]
        self.assertEqual(replay(one, lambda _: False, 1, 2)[2], [1]*9)

    def test_distinct_openings_and_overlap(self):
        pool = [Ticket('A', i, 1) for i in range(105)]
        labels = {'A': {1:(0,0),2:(0,1),3:(99,101),4:(102,103),5:(106,110)}}
        self.assertEqual(event_index(pool,labels)[pool[0]], {'A#1','A#2'})
        r = evaluate(pool, labels)
        self.assertEqual((r['reachable'],r['unreachable'],r['repeated_eligible']), (4,1,1))
        s = r['scenarios']['d9_q0']
        self.assertEqual((s['found'], s['repeat_missed']), (2,['A#3']))

    def test_bad_schedules(self):
        for delay, reserve in [(True,0),(0,0),(1,True),(2,2),(1,3)]:
            with self.assertRaises(ValueError):
                replay(self.pool, bool, delay, reserve)
        for p in (self.pool[:98], self.pool+[self.pool[0]._replace(active=1)]):
            with self.assertRaises(ValueError):
                replay(p, bool, 3, 0)
        with self.assertRaises(ValueError):
            replay(self.pool, lambda _: 1, 3, 0)


class ReplayTest(unittest.TestCase):
    def test_strict_decode(self):
        for raw in ('null','[]','{"x":[{"a":1,"a":1}]}','{"x":NaN}','{"x":1e400}'):
            with self.assertRaises(ValueError):
                decode(raw)
        with self.assertRaises(ValueError):
            verify('{"x":true}', {'x':1})

    def test_no_overwrite_and_cleanup(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'new'/'run'/'report.json'
            with patch('checked_save.os.link', side_effect=OSError('unsupported')):
                with self.assertRaises(OSError):
                    publish(path, {'n':1})
            self.assertEqual(list(path.parent.iterdir()), [])
            publish(path, {'n':1})
            with self.assertRaises(FileExistsError):
                publish(path, {'n':2})
            verify(path.read_bytes(), {'n':1})
            self.assertEqual(list(path.parent.iterdir()), [path])


class CrossCheckTest(unittest.TestCase):
    def test_independent_sql_with_overlap_and_ties(self):
        from queue_sql import recount
        from receipt_audit import summarize
        pool = [Ticket('센서'+str(i%7), i, i%3+1) for i in range(130)]
        labels = {'센서'+str(i):{1:(0,40),2:(30,70),3:(125,128)} for i in range(7)}
        self.assertEqual(recount(pool,labels),evaluate(pool,labels))
        chosen = [pool[0],pool[7],pool[35]]
        audit = summarize(chosen, event_index(pool,labels))
        self.assertEqual(audit,dict(positive=3, distinct=2,redundant=1,max_channel_reviews=3))

    def test_concentrated_feedback_cannot_see_future(self):
        pool = [Ticket(str(i%4),i,1) for i in range(160)]
        old = replay(pool, lambda t: t.channel=='0', 3, 0)[0]
        positive = set(sum(old[:3], []))
        changed = replay(pool, lambda t: (t.channel=='0') == (t in positive), 3, 0)[0]
        self.assertEqual(old[:6], changed[:6])
        self.assertNotEqual(old[6:], changed[6:])
        self.assertEqual(replay(pool,lambda _:False,9,0)[0],replay(pool,lambda _:True,9,2)[0])

    def test_receipt_provenance(self):
        from receipt_audit import provenance, REPORT_SHA, INPUT_SHA
        root = Path(__file__).resolve().parents[2]
        raw = (root/'results/channels/queue_study.json').read_bytes()
        _, meta = provenance(raw)
        self.assertEqual(meta['queue_sha256_lf'], REPORT_SHA)
        stored = decode((root/'results/channels/receipt_audit.json').read_bytes())['provenance']
        self.assertEqual(stored, dict(meta, prepared_input_sha256=INPUT_SHA))
        with self.assertRaisesRegex(ValueError, 'queue report changed'):
            provenance(raw.replace(b'melspace.queue.v1', b'melspace.queue.v2'))
        with patch('receipt_audit.sources', return_value={}):
            with self.assertRaisesRegex(ValueError, 'queue source changed'):
                provenance(raw)
