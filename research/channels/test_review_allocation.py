import unittest
from random import Random

from notification import replay
from review_allocation import Ticket, compare, grouped, measure, prepare, rankings


class AllocationTest(unittest.TestCase):
    def test_union_gaps_and_nested_runs(self):
        runs = [[(0, 4), (8, 8), (13, 13)], [(1, 1), (3, 4)]]
        self.assertEqual(list(grouped("A", runs, 3)),
                         [Ticket("A", 0, 6), Ticket("A", 13, 1)])

    def test_against_original_replay(self):
        rng = Random(23)
        for _ in range(120):
            series = [[], [], []]
            votes = [0] * 100
            for _ in range(12):
                a = rng.randrange(100)
                b = min(99, a + rng.randrange(7))
                rng.choice(series).append((a, b))
                for i in range(a, b+1):
                    votes[i] += 1
            tickets = list(grouped("X", series, 3))
            self.assertEqual([t.start for t in tickets], replay(votes, 3, 1)[0])
            self.assertEqual(sum(t.active for t in tickets), sum(v > 0 for v in votes))

    def test_rounds_and_ties(self):
        a, b, c = Ticket("A", 4, 2), Ticket("A", 0, 2), Ticket("B", 0, 1)
        self.assertEqual(rankings([c, a, b]), ([b, a, c], [b, c, a]))
        self.assertEqual(rankings([b, a, c], latest=True)[1], [a, c, b])

    def test_repeated_starts_only_one_event(self):
        m, hit = measure([Ticket("A", i, 1) for i in (1, 5, 9)], {"A": [(5, 9)]})
        self.assertEqual((m["hit_starts"], hit), (2, {("A", 1)}))

    def test_overlap_without_opening_not_a_hit(self):
        self.assertEqual(measure([Ticket("A", 0, 20)], {"A": [(1, 2)]})[1], set())

    def test_exchange_is_not_gain_without_loss(self):
        row = compare([Ticket("A", 1, 9), Ticket("A", 20, 3), Ticket("B", 1, 2)],
                      {"A": [(20, 21)], "B": [(1, 3)]}, 50)
        self.assertEqual((row["k"], row["lost"], row["gained"], row["screen"]),
                         (2, ["A#1"], ["B#1"], "hold"))

    def test_bad_candidates(self):
        t = Ticket("A", 0, 1)
        for pool, p in [([], 20), ([t, t], 20), ([t], 0), ([t], True), ([t], 101)]:
            with self.assertRaises(ValueError):
                compare(pool, {"A": []}, p)

    def test_duplicate_records_and_changed_input(self):
        for fields in [[{"id": "A", "labels": []}] * 2, [{"id": "A", "labels": []}]]:
            with self.assertRaises(ValueError):
                prepare({"channels": {"A": {}}}, fields, {"labels_sha256": "bad"})
