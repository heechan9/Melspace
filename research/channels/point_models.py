"""Retrospective equal point budgets. No threshold selected using labels."""
from evidence import ARCHIVE, evidence
import argparse
import json
from pathlib import Path

import numpy as np
import sklearn
from sklearn.ensemble import IsolationForest
from evaluate import archive_snapshot, telemetry
from fusion import inputs, names


def features(x):
    if x.ndim != 1 or not len(x) or not np.isfinite(x).all():
        raise ValueError("Expected a nonempty finite channel")
    return np.column_stack((x, np.diff(x, prepend=x[0])))


def choose(fit, test):
    train_x = features(fit)
    if len(fit) < 2 or np.std(fit) == 0:
        raise ValueError("No variation in training")
    model = IsolationForest(n_estimators=64, random_state=13, n_jobs=1,
                            max_samples=min(256, len(fit))).fit(train_x)
    x = features(test)
    n = len(x)
    k = (n*5+99)//100
    scores = {"deviation": np.abs(test-np.mean(fit)),
              "forest": -model.score_samples(x)}
    selected = {"periodic": ((2*np.arange(k)+1)*n)//(2*k)}
    for key, score in scores.items():
        selected[key] = np.argsort(-score, kind="stable")[:k]
    return selected


def evaluate_cases(cases):
    methods = ("periodic", "deviation", "forest")
    hits = {m: set() for m in methods}
    points = {m: 0 for m in methods}
    details = {}
    total = 0
    for key, fit, test, labels in cases:
        if key in details:
            raise ValueError("Duplicate channel")
        selected = choose(fit, test)
        details[key] = row = {"fit": len(fit), "test": len(test),
                              "events": len(labels), "budget": len(selected["periodic"])}
        total += len(labels)
        for method, indices in selected.items():
            covered = np.zeros(len(indices), dtype=bool)
            events = []
            for i, (a, b) in enumerate(labels, 1):
                if not 0 <= a <= b < len(test):
                    raise ValueError("Out of range label")
                mask = (indices >= a) & (indices <= b)
                if mask.any():
                    hits[method].add((key, i))
                    events.append(i)
                covered |= mask
            points[method] += int(covered.sum())
            row[method] = events
    return {"sklearn": sklearn.__version__, "numpy": np.__version__,
            "channels": details, "events": total, "hit_points": points,
            "budget": sum(r["budget"] for r in details.values()),
            "found": {k: len(s) for k, s in hits.items()},
            "forest_vs_deviation": {"added": names(hits["forest"]-hits["deviation"]),
                                    "lost": names(hits["deviation"]-hits["forest"])}}


def nasa_cases(archive, rows, labels):
    for c, row in rows.items():
        train, _ = telemetry(archive, "train", c)
        test, _ = telemetry(archive, "test", c)
        if len(test) != row["test_n"]:
            raise ValueError("Inconsistent channel")
        yield c, train[:len(train)//2], test, labels[c]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("temporal", "records", "archive"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    rows, _, labels = inputs(args.temporal, args.records)
    with archive_snapshot(args.archive) as (archive, checksum):
        if checksum != ARCHIVE:
            raise ValueError("Unexpected archive")
        result = evaluate_cases(nasa_cases(archive, rows, labels))
    result["evidence"] = evidence("point_models")
    print(json.dumps(result, sort_keys=True, indent=2))
