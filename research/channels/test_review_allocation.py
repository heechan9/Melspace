import json
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from random import Random

from notification import replay
from review_allocation import (PLAN, Ticket, check_plan, compare, digest, grouped,
                               measure, prepare, rankings, run, run_files)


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
        for pool, p in [([], 20), ([t, t], 20), ([t], -20), ([t], 0), ([t], True), ([t], 101)]:
            with self.assertRaises(ValueError):
                compare(pool, {"A": []}, p)

    def test_one_start_matches_each_overlapping_event(self):
        intervals = [(10, 20), (15, 25)]
        for labels in (intervals, intervals[::-1]):
            result, events = measure([Ticket("A", 17, 1)], {"A": labels})
            self.assertEqual(events, {("A", 1), ("A", 2)})
            self.assertEqual((result["events"], result["hit_starts"]), (2, 1))

    def test_shared_endpoint_and_repeated_matches(self):
        tickets = [Ticket("A", t, 1) for t in (2, 7, 12, 19)]
        result, _ = measure(tickets, {"A": [(2, 7), (7, 12)]})
        self.assertEqual((result["events"], result["hit_starts"]), (2, 3))

    def test_overlap_loss_changes_screen(self):
        # The second A ticket is replaced with B. Its second event must not disappear silently.
        pool = [Ticket("A", 0, 3), Ticket("A", 10, 2), Ticket("B", 0, 1)]
        row = compare(pool, {"A": [(0, 10), (10, 15)], "B": [(0, 1)]}, 50)
        self.assertEqual((row["gained"], row["lost"], row["screen"]),
                         (["B#1"], ["A#2"], "hold"))


class InputTest(unittest.TestCase):
    def setUp(self):
        self.records = [{"id": "A", "labels": [[1, 2]]}]
        method = {"alarms": [[1, 1]], "score": {"events": 1}}
        self.temporal = {
            "common": {"ids": []},
            "channels": {"A": {"observed": 4, "test_n": 4, "methods": {"shewhart": method}}},
        }
        self.plan = {
            "labels_sha256": digest({"A": [[1, 2]]}),
            "temporal_sha256": digest(self.temporal),
            "cohorts": {"common": 0, "stress": 1, "distinct": 0},
            "distinct_excludes": [], "gap": 3,
        }

    def test_valid_inputs_in_both_formats(self):
        expected = prepare(self.temporal, self.records, self.plan)
        self.assertEqual(expected[1]["A"], [Ticket("A", 1, 1)])
        records = {"channels": [{"channel": "A", "labels": [[1, 2]]}]}
        self.assertEqual(prepare(self.temporal, records, self.plan), expected)

    def test_duplicate_with_matching_hashes(self):
        with self.assertRaises(ValueError):
            prepare(self.temporal, self.records * 2, self.plan)

    def test_only_labels_changed(self):
        self.records[0]["labels"][0][1] = 3
        with self.assertRaises(ValueError):
            prepare(self.temporal, self.records, self.plan)

    def test_only_temporal_changed(self):
        self.temporal["channels"]["A"]["methods"]["shewhart"]["alarms"] = [[1, 2]]
        with self.assertRaises(ValueError):
            prepare(self.temporal, self.records, self.plan)

    def test_modified_plan_and_matching_inputs(self):
        # The fixture has valid data digests but is not the prespecified study.
        prepare(self.temporal, self.records, self.plan)
        with self.assertRaisesRegex(ValueError, "Review plan"):
            run(self.temporal, self.records, self.plan)


class PlanTest(unittest.TestCase):
    def test_pinned_plan_and_single_field_changes(self):
        plan = json.loads(PLAN.read_bytes())
        check_plan(plan)
        for key, value in (("basis", "0" * 40), ("gap", 5), ("primary_percent", 10),
                           ("temporal_sha256", "0" * 64), ("labels_sha256", "0" * 64)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Review plan"):
                check_plan({**plan, key: value})

    def test_reject_before_input_io(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "modified.json"
            path.write_text("{}", encoding="utf-8")
            missing = Path(tmp) / "missing.json"
            with self.assertRaisesRegex(ValueError, "Review plan"):
                run_files(missing, missing, path)
