import unittest
from fusion import combine, fixed, paired
from review_allocation import Ticket


class FusionTests(unittest.TestCase):
    def test_union_and_fallback(self):
        rows = {c: {"methods": {"shewhart": {"alarms": [(0, 3), (8, 8)]},
                                "ewma": {"alarms": [(3, 4)], "score": score}}}
                for c, score in (("A", {"n": 1}), ("B", None))}
        pool, used = combine(rows)
        self.assertEqual(used, ["A"])
        self.assertEqual(pool, [Ticket("A", 0, 6), Ticket("B", 0, 4), Ticket("B", 8, 1)])

    def test_pairing(self):
        out = paired([Ticket("A", 0, 1)], [Ticket("A", 3, 1)],
                     {"A": [(0, 0), (1, 3), (3, 5)]})
        self.assertEqual(out["lost"], ["A#1"])
        self.assertEqual(out["after"]["hit_starts"], 1)
        self.assertEqual(len(out["added"]), 2)
        self.assertFalse(out["strict_gain"])

    def test_count(self):
        t = Ticket("A", 1, 1)
        for a in ([], [t, t]):
            with self.assertRaises(ValueError):
                fixed(a, [t], {}, 1)

    def test_exact_budget(self):
        items = [Ticket("A", i, 1) for i in range(105)]
        result = fixed(items, list(reversed(items)), {"A": [(98, 98), (99, 104)]})
        for side in ("before", "after"):
            self.assertEqual(result[side]["reviewed"], 99)
            self.assertEqual(result[side]["events"], 1)
        with self.assertRaises(ValueError):
            fixed(items[:98], items, {"A": []})
