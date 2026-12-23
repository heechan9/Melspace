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
        q = [Ticket('A', 1, 99), Ticket('A', 7, 10), Ticket('B', 5, 1)]
        lists = queues(q, q, 'B')
        self.assertEqual(at_count(lists, {'A': [(7, 7)]}, 2)['common'], 1)
        with self.assertRaises(ValueError):
            at_count(lists, {}, 3)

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
