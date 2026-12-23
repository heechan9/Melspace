import unittest
from external import split, verified
from pathlib import Path


class ExternalTests(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual(split(list(range(10)), [(1, 3), (3, 5), (4, 4), (6, 9), (9, 10)]),
                         (4, [(0, 0), (2, 5)], [1, 2, 5]))

    def test_gap(self):
        self.assertEqual(split([1, 2, 4, 10, 11], [(5, 6), (6, 10)]),
                         (2, [(1, 1)], [1]))
        with self.assertRaises(ValueError):
            split([1, 2, 3, 3, 4], [])

    def test_identity(self):
        with self.assertRaises(ValueError):
            verified(Path(__file__), "0"*64)

    def test_reversal(self):
        from external import original_order
        ts = [0, 1, 2, 3, 4, 6, 5, 7, 8, 9]
        self.assertEqual(original_order(ts, [(7, 8)]), (4, [(3, 4)], []))
        with self.assertRaises(ValueError):
            original_order(ts, [(5, 7)])
        with self.assertRaises(ValueError):
            original_order([0, 3, 2, 4, 5], [])
