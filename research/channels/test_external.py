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

    def test_verified_and_held_fixture(self):
        import json
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import external as ex
        held = "machine_temperature_system_failure"
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"data/realKnownCause").mkdir(parents=True)
            (root/"labels").mkdir()
            files, windows = {}, {}
            for key in ("normal", held):
                order = list(range(10))
                if key == held:
                    order[5:7] = [6, 5]
                name = f"realKnownCause/{key}.csv"
                raw = "timestamp,value\n" + "".join(
                    f"2020-01-01T{i:02d}:00:00,{i}\n" for i in order)
                path = root/"data"/name
                path.write_bytes(raw.encode())
                files[key] = ex.sha256(raw.encode()).hexdigest()
                self.assertEqual(verified(path, files[key]), raw)
                windows[name] = [["2020-01-01T00:00", "2020-01-01T02:00"],
                                 ["2020-01-01T07:10", "2020-01-01T07:20"],
                                 ["2020-01-01T07:00", "2020-01-01T09:00"]]
            raw = json.dumps(windows).encode()
            (root/"labels/combined_windows.json").write_bytes(raw)
            with patch.object(ex, "FILES", files), patch.object(ex, "WINDOWS", ex.sha256(raw).hexdigest()):
                result = ex.run(root)
            self.assertEqual(list(result["primary"]["channels"]), ["normal"])
            self.assertEqual(list(result["supplemental"]["channels"]), [held])
            self.assertEqual(result["supplemental"]["channels"][held]["periodic"], [3])
            self.assertEqual(result["excluded_original_windows"][held],
                             [{"index": 1, "reason": "outside_test"},
                              {"index": 2, "reason": "no_observations"}])
