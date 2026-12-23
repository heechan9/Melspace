import unittest
from time_budget import prefix
from review_allocation import Ticket


class BudgetTests(unittest.TestCase):
    def test_boundary_and_stop(self):
        tickets = [Ticket("A", i, n) for i, n in enumerate([4, 20, 1])]
        self.assertEqual(prefix(tickets, 34, 30), (tickets[:1], 0))
        self.assertEqual(prefix(tickets, 65, 30), (tickets[:1], 31))
        self.assertEqual(prefix(tickets, 33, 30), ([], 33))

    def test_invalid(self):
        for n in (-1, True, 1.2):
            with self.assertRaises(ValueError):
                prefix([], n, 30)
            with self.assertRaises(ValueError):
                prefix([], 10, n)
            with self.assertRaises(ValueError):
                prefix([Ticket("A", 0, n)], 10, 1)
        with self.assertRaises(ValueError):
            prefix([Ticket("A", 0, 0)], 10, 1)
