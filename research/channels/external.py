"""NAB transfer of the fixed point-selection protocol. No NAB scoring claim."""
from evidence import evidence
import argparse
from bisect import bisect_left, bisect_right
import csv
from datetime import datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import numpy as np
from point_models import evaluate_cases

REV = "ea702d75cc2258d9d7dd35ca8e5e2539d71f3140"
FILES = {
    "ambient_temperature_system_failure": "230b68ccca20f59d562afd5d24ad52939c9b784386bed0054018358bf9120581",
    "machine_temperature_system_failure": "92bf5b87fc7f9bba8ca0b7ec63ccaac8cb4a1371a258e8c29a10ae9c018d82a4",
    "cpu_utilization_asg_misconfiguration": "58ba65dc0737cfbac11b51514476d50c438d44011232144bb8d93f392df58f9f"
}
WINDOWS = "1e1fbc4601321aad8d0f8b3784c8134299379f68f6c1f7777565f8ffd57ab6b1"


def verified(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"Unexpected bytes at {path}")
    return raw.decode("utf8")


def split(times, pairs):
    if len(times) < 5 or any(a >= b for a, b in zip(times, times[1:])):
        raise ValueError("Expected increasing timestamps")
    cut = 2*len(times)//5
    spans, dropped = [], []
    for i, (a, b) in enumerate(pairs, 1):
        if a > b:
            raise ValueError("Reversed interval")
        lo, hi = bisect_left(times, a), bisect_right(times, b)-1
        if a < times[cut] or b > times[-1] or lo > hi:
            dropped.append(i)
        else:
            spans.append((lo-cut, hi-cut))
    return cut, spans, dropped


def original_order(times, pairs):
    cut = 2*len(times)//5
    if max(times[:cut]) >= min(times[cut:]):
        raise ValueError("Training and evaluation overlap")
    spans, dropped = [], []
    for i, (a, b) in enumerate(pairs, 1):
        if a < min(times[cut:]) or b > max(times[cut:]):
            dropped.append(i)
            continue
        idx = [j for j, t in enumerate(times[cut:]) if a <= t <= b]
        if not idx:
            dropped.append(i)
            continue
        if idx != list(range(idx[0], idx[-1]+1)) or any(
                y <= x and y <= b and x >= a for x, y in zip(times, times[1:])):
            raise ValueError("Reversal touches a window")
        spans.append((idx[0], idx[-1]))
    return cut, spans, dropped


def run(root):
    windows = json.loads(verified(root/"labels/combined_windows.json", WINDOWS))
    cases, auxiliary, excluded = [], [], {}
    mapping, reversals = {}, {}
    for key, fingerprint in FILES.items():
        name = f"realKnownCause/{key}.csv"
        csv_text = verified(root/"data"/name, fingerprint)
        rows = list(csv.DictReader(io.StringIO(csv_text)))
        times = [datetime.fromisoformat(r["timestamp"]) for r in rows]
        values = np.array([float(r["value"]) for r in rows])
        pairs = [(datetime.fromisoformat(a), datetime.fromisoformat(b)) for a,b in windows[name]]
        held = key == "machine_temperature_system_failure"
        fn = original_order if held else split
        cut, spans, dropped = fn(times, pairs)
        mapping[key] = [i for i in range(1, len(pairs)+1) if i not in dropped]
        excluded[key] = []
        for i in dropped:
            a, b = pairs[i-1]
            reason = ("outside_test" if a < min(times[cut:]) or b > max(times[cut:])
                      else "no_observations")
            excluded[key].append({"index": i, "reason": reason})
        reversals[key] = [i for i in range(1, len(times)) if times[i] <= times[i-1]]
        (auxiliary if held else cases).append((key, values[:cut], values[cut:], spans))
    def score(group):
        result = evaluate_cases(group)
        for key, row in result["channels"].items():
            for method in ("periodic", "deviation", "forest"):
                row[method] = [mapping[key][i-1] for i in row[method]]
        for method, changes in result["forest_vs_deviation"].items():
            restored = []
            for event in changes:
                key, i = event.rsplit("#", 1)
                restored.append(f"{key}#{mapping[key][int(i)-1]}")
            result["forest_vs_deviation"][method] = restored
        return result

    return {"retained_original_windows": mapping, "nonincreasing_indices_zero_based": reversals,
            "evidence": evidence("external"), "files_sha256": FILES,
            "windows_sha256": WINDOWS, "primary": score(cases), "supplemental": score(auxiliary),
            "revision": REV, "excluded_original_windows": excluded}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    print(json.dumps(run(parser.parse_args().root), indent=2, sort_keys=True))
