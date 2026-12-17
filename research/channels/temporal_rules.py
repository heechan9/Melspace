"""Train-only protocol for the exploratory MelSpace comparison, adapted from FabGuard."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import statistics

import numpy as np

from evaluate import HERE, archive_snapshot, canonical, catalog, digest, file_hash, telemetry

# FabGuard fca1b94, web/robot/window-core.mjs demoConfig. Here one item is
# one anonymous sensor observation, not an acceleration window in seconds.
GRIDS = {"shewhart": (3, 4, 5), "ewma": (3, 4, 5), "cusum": (4, 6, 8)}
LAMBDA = 0.2
K = 0.5
CALIBRATION_CAP = 0.05
INSPECTION_PERCENT = 5
SCOPE = "Exploratory reuse of previously viewed, test-extrema-scaled data. Train scale and stability unknown."


def statistics_for(values, center, scale):
    """One causal pass per independent file. Gaps break both memory and episodes."""
    if not math.isfinite(center) or not math.isfinite(scale) or scale <= 0:
        raise ValueError("Invalid training reference")
    stats = {name: np.full(len(values), np.nan) for name in GRIDS}
    ewma = upper = lower = 0.0
    norm = math.sqrt(LAMBDA / (2 - LAMBDA))
    for index, value in enumerate(values):
        if not math.isfinite(value):
            ewma = upper = lower = 0.0
            continue
        z = (float(value) - center) / scale
        ewma = LAMBDA * z + (1 - LAMBDA) * ewma
        upper = max(0.0, upper + z - K)
        lower = max(0.0, lower - z - K)
        stats["shewhart"][index] = abs(z)
        stats["ewma"][index] = abs(ewma) / norm
        stats["cusum"][index] = max(upper, lower)
    for values_out in stats.values():
        if not np.array_equal(np.isfinite(values_out), np.isfinite(values)):
            raise ValueError("Nonfinite detector statistic at a finite observation")
    return stats


def choose_threshold(values, grid):
    observed = values[np.isfinite(values)]
    if not len(observed):
        raise ValueError("No calibration observations")
    counts = [int(np.count_nonzero(observed > t)) for t in grid]
    selected = next((t for t, n in zip(grid, counts) if n / len(observed) <= CALIBRATION_CAP), None)
    return {"threshold": selected, "grid_alarm_counts": counts}


def fit_channel(train):
    cut = len(train) // 2
    fit, validation = train[:cut], train[cut + 1:]
    if cut < 10 or not np.isfinite(fit).all():
        return {"hold": "invalid_fit"}
    if np.all(fit == fit[0]):
        return {"hold": "constant_fit"}
    center = statistics.fmean(fit.tolist())
    scale = statistics.stdev(fit.tolist())
    if not math.isfinite(scale) or scale < 1e-9:
        return {"hold": "invalid_fit"}
    count = int(np.isfinite(validation).sum())
    if not count:
        return {"hold": "no_validation"}
    scores = statistics_for(validation, center, scale)
    return {"hold": None, "center": center, "scale": scale, "fit_n": cut,
            "validation_observed": count,
            "calibration": {name: choose_threshold(scores[name], grid) for name, grid in GRIDS.items()}}


def train_plan(archive, archive_hash):
    plan = {}
    for key, rows in catalog(archive).items():
        if len(rows) != 1:
            plan[key] = {"hold": "duplicate_label_rows"}
            continue
        train, fingerprint = telemetry(archive, "train", key)
        plan[key] = dict(fit_channel(train), train_sha256=fingerprint)
    return {"archive_sha256": archive_hash, "channels": plan}


def lock_for(plan):
    rows = list(plan["channels"].values())
    return {
        "scope": SCOPE, "archive_sha256": plan["archive_sha256"],
        "source_sha256": {name: file_hash(HERE / name) for name in
                          ("evaluate.py", "temporal_rules.py", "temporal_protocol.json")},
        "fitted_plan_sha256": digest(canonical(plan)),
        "catalog": len(rows), "held": dict(Counter(r["hold"] for r in rows if r["hold"])),
        "calibrated": {name: sum(not r["hold"] and r["calibration"][name]["threshold"] is not None
                                 for r in rows) for name in GRIDS},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--lock", type=Path, required=True)
    args = parser.parse_args()
    with archive_snapshot(args.archive) as (source, checksum):
        lock = lock_for(train_plan(source, checksum))
    with args.lock.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(lock, stream, allow_nan=False, indent=2)
        stream.write("\n")
