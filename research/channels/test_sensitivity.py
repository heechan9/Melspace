import unittest
from review_allocation import Ticket
from sensitivity import at_count, at_time, periodic_gap, queues, skip_over_budget
from time_budget import prefix


class SensitivityTests(unittest.TestCase):
    def test_skip_is_not_stop_or_reorder(self):
        q = [Ticket('a', i, n) for i, n in enumerate([80, 10, 30, 2])]
        self.assertEqual(prefix(q, 100, 30), ([], 100))
        self.assertEqual(skip_over_budget(q, 100, 30), (q[1:3], 0))
        labels = {'a': [(1, 2), (2, 4)]}
        pair = at_time([q, q[:1]], labels, 100, 30, skip_over_budget)
        self.assertEqual(pair['events'], [2, 0])
        self.assertEqual(pair['lost'], ['a#1', 'a#2'])
        self.assertEqual(pair['unused'], [0, 100])

    def test_omit_before_cutoff(self):
        b = Ticket('B', 5, 120)
        a, a2 = Ticket('A', 1, 99), Ticket('A', 130, 50)
        c, d = Ticket('C', 8, 10), Ticket('D', 11, 100)
        old, new = [c, a2, b, a], [c, b, a2, d, a]
        self.assertEqual(queues(old, new), [[b, a, c, a2], [b, d, a, c, a2]])
        lists = queues(old, new, 'B')
        self.assertEqual(lists, [[a, c, a2], [d, a, c, a2]])
        labels = {'A': [(1, 1)], 'C': [(8, 8)], 'D': [(11, 11)]}
        self.assertEqual(at_count(lists, labels, 2),
                         {'events': [2, 2], 'common': 1, 'gained': ['D#1'], 'lost': ['C#1']})
        with self.assertRaises(ValueError):
            at_count(lists, labels, 4)

    def test_periodic_endpoints(self):
        self.assertEqual([periodic_gap(n) for n in (1, 20, 21, 40, 41)], [0, 10, 9, 19, 13])
        with self.assertRaises(ValueError):
            periodic_gap(0)

    def test_invalid_costs(self):
        for n in (True, -1, 2.5):
            with self.assertRaises(ValueError):
                skip_over_budget([], 10, n)
            with self.assertRaises(ValueError):
                skip_over_budget([], n, 0)
            with self.assertRaises(ValueError):
                skip_over_budget([Ticket("a", 5, n)], 100, 10)
