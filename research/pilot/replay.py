"""Offline cross-project rehearsal. See README.md for exact public inputs."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import types

import numpy as np


# Local fingerprints of the two reviewed files, not distributor attestations.
SOURCE_HASH = "1868c76981af4c03635958b835042ae72604352d3d98fcd0028833d61ddfa476"
DONOR_COMMIT = "51c6add4ef65aa224b7e49b383e30de646666af9"
TRAIN_HASH = "ae426533f9d4c6247a5cc1eab89438fed8bf768b0a41d60d42f3a65a7ebc80b0"


def checked_bytes(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Input fingerprint mismatch: {path.name}")
    return data


def inspect_train(values, report):
    # Descriptive pilot split fixed before inspecting the values.
    # The gap is one sample because the donor uses adjacent differences.
    split = len(values) // 2
    fit = values[:split]
    later = values[split + 1:]
    joined = [None if np.isnan(x) else float(x) for x in (*fit, *later)]
    common = {"train_fit_gap_later": [len(fit), 1, len(later)],
              "fit_distinct_finite": int(np.unique(fit[np.isfinite(fit)]).size),
              "later_distinct_finite": int(np.unique(later[np.isfinite(later)]).size)}
    try:
        result = report(joined, split)
    except ValueError as exc:
        return {**common, "evaluation": "unavailable", "donor_reason": str(exc),
                "later_counts": None, "later_alarm_rate": None}
    counts = result["counts"]
    eligible = sum(counts[s] for s in ("below_limit", "above_limit", "within_limits"))
    return {
        **common, "evaluation": "eligible" if eligible else "unavailable",
        "fit_outside_limits": len(result["baseline_flagged_rows"]),
        "later_counts": counts,
        "later_alarm_rate": (counts["above_limit"] + counts["below_limit"]) / eligible
        if eligible else None,
    }


def synthetic_checks(report):
    # Two labelled events, one distractor, fixed independent of the detector.
    truth = [{20, 21}, {70, 71}]
    fixture = [0.0] * 100
    for i in (20, 21, 70, 71, 91):
        fixture[i] = 8.0
    fixture[50] = None
    fit = [-1.0, 1.0] * 10
    observations = report(fit + fixture, len(fit))["observations"]
    expected_rows = range(len(fit) + 1, len(fit) + len(fixture) + 1)
    if [row["row"] for row in observations] != list(expected_rows):
        raise ValueError("Synthetic observations must cover all 100 positions once, in order")
    for index, row in enumerate(observations):
        expected_status = ("unknown" if index == 50 else
                           "above_limit" if index in {20, 21, 70, 71, 91} else
                           "within_limits")
        if row["status"] != expected_status or row["value"] != fixture[index]:
            raise ValueError(f"Synthetic donor value or status changed at index {index}")
    alarms = {row["row"] - len(fit) - 1 for row in observations
              if row["status"] in {"above_limit", "below_limit"}}
    unknown = {row["row"] - len(fit) - 1 for row in observations if row["status"] == "unknown"}
    if alarms != {20, 21, 70, 71, 91} or unknown != {50}:
        raise ValueError("Synthetic donor output or zero-based alignment changed")
    eligible = set(range(len(fixture))) - unknown
    methods = {"none": set(), "all_observed": eligible, "spc": alarms,
               "first_five_observed": set(sorted(eligible)[:5])}
    rows = {}
    for name, selected in methods.items():
        rows[name] = {"marked_points": len(selected),
                      "events_hit": sum(bool(selected & event) for event in truth),
                      "marked_outside_labels": len(selected - set.union(*truth))}
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spc_source", type=Path)
    parser.add_argument("train_a1", type=Path)
    args = parser.parse_args()
    # Execute only the exact reviewed upstream bytes, never an arbitrary module.
    source = checked_bytes(args.spc_source, SOURCE_HASH)
    train = np.load(io.BytesIO(checked_bytes(args.train_a1, TRAIN_HASH)), allow_pickle=False)
    donor = types.ModuleType("fabguard_spc")
    exec(compile(source, "pinned_fabguard_spc.py", "exec"), donor.__dict__)
    metadata = {
        "fabguard_commit": DONOR_COMMIT,
        "fabguard_spc_sha256": SOURCE_HASH,
        "a1_train_sha256": TRAIN_HASH,
        "fingerprints": "locally recorded and verified against input bytes",
        "test_evaluated": False,
        "scaling_limit": "Test uses test extrema. Whether train uses the same scale is unconfirmed.",
        "synthetic_event_matching": "Each labelled event counts once if it contains any marked index.",
        "synthetic_purpose": "Check indexing and counts at a fixed inspection budget",
    }
    print(json.dumps({"metadata": metadata, "channel": "A-1", "input": "train", "shape": list(train.shape),
                      "dtype": str(train.dtype),
                      "observed_train": inspect_train(train[:, 0], donor.individuals_report),
                      "synthetic_only": synthetic_checks(donor.individuals_report)},
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
