"""Offline temporal alarms and a separate equal-cost, retrospective inspection study."""
import argparse
import csv
from collections import Counter
import json
from pathlib import Path
import tempfile

import numpy as np

from evaluate import (HERE, archive_snapshot, assess, canonical, catalog, digest,
                      file_hash, intervals, label_intervals, make_freeze, ratio,
                      score, telemetry)
from temporal_rules import GRIDS, INSPECTION_PERCENT, SCOPE, lock_for, statistics_for, train_plan

RESULTS = HERE.parents[1] / "results" / "channels"
RANKERS = ("periodic", *GRIDS)
TRANSITIONS = ("both", "gained", "lost", "neither")


def selected_indices(stats, observed):
    """Select the same count and same eligible index pool, with stable chronology on ties."""
    indices = np.flatnonzero(observed)
    n = len(indices)
    if not n:
        raise ValueError("No observed samples to rank")
    k = (n * INSPECTION_PERCENT + 99) // 100
    middle = ((2 * np.arange(k) + 1) * n) // (2 * k)
    chosen = {"periodic": indices[middle]}
    ties = {}
    for name in GRIDS:
        scores = stats[name]
        if not np.array_equal(np.isfinite(scores), observed):
            raise ValueError("Inconsistent observation mask")
        order = indices[np.argsort(-scores[indices], kind="stable")]
        chosen[name] = order[:k]
        boundary = scores[order[k - 1]]
        ties[name] = {"at_cutoff": int(np.count_nonzero(scores == boundary)),
                      "selected_at_cutoff": int(np.count_nonzero(scores[order[:k]] == boundary))}
    return k, chosen, ties


def inspect(stats, observed, labels):
    k, chosen, ties = selected_indices(stats, observed)
    truth = np.zeros_like(observed)
    for start, end in labels:
        truth[start:end + 1] = True
    report = {"k": k, "observed": int(observed.sum()), "events": len(labels),
              "labelled_observed_points": int((truth & observed).sum())}
    reference = set()
    for name in RANKERS:
        ids = chosen[name]
        if len(ids) != k or len(np.unique(ids)) != k or not observed[ids].all():
            raise ValueError("Mismatched review budget or invalid observation IDs")
        hits = {i for i, (start, end) in enumerate(labels) if np.any((ids >= start) & (ids <= end))}
        if name == "periodic":
            reference = hits
        report[name] = {
            "hits": len(hits), "events": len(labels), "hit_points": int(truth[ids].sum()),
            "both": len(hits & reference), "gained": len(hits - reference),
            "lost": len(reference - hits), "neither": len(labels) - len(reference | hits),
            "ties": ties.get(name), "selected_id_sha256": digest(canonical(ids.tolist())),
        }
    return report


def evaluate_channel(fit, row, values):
    observed = np.isfinite(values)
    hold = fit["hold"]
    if hold is None and not observed.any():
        hold = "no_observed_test"
    result = {"hold": hold, "methods": {}, "budget": None, "test_n": len(values),
              "observed": int(observed.sum())}
    if hold:
        return result
    stats = statistics_for(values, fit["center"], fit["scale"])
    labels = label_intervals(row, len(values))
    result["budget"] = inspect(stats, observed, labels)
    for name, calibration in fit["calibration"].items():
        threshold = calibration["threshold"]
        entry = {"threshold": threshold, "hold": None, "alarms": [], "score": None,
                 "validation_observed": fit["validation_observed"], "grid_alarm_counts": calibration["grid_alarm_counts"]}
        if threshold is None:
            entry["hold"] = "calibration_failed"
        else:
            alarm = observed & (stats[name] > threshold)
            entry["alarms"] = intervals(alarm)
            entry["score"] = score(alarm, observed, labels)
        result["methods"][name] = entry
    return result


def aggregate_scores(scores):
    counts = ("events", "hits", "misses", "alarm_intervals", "false_alarm_intervals",
              "marked_points", "hit_points", "labelled_observed_points",
              "telemanom_first_match_hits", "telemanom_first_match_misses")
    totals = {key: sum(s[key] for s in scores) for key in counts}
    return dict(totals, channels=len(scores), event_recall=ratio(totals["hits"], totals["events"]),
                point_precision=ratio(totals["hit_points"], totals["marked_points"]),
                point_recall=ratio(totals["hit_points"], totals["labelled_observed_points"]))


def aggregate_inspections(budgets):
    output = {"channels": len(budgets), "methods": {}}
    for key in ("events", "k", "observed", "labelled_observed_points"):
        output[key] = sum(r[key] for r in budgets)
    for name in RANKERS:
        totals = {key: sum(r[name][key] for r in budgets) for key in ("hits", "hit_points", *TRANSITIONS)}
        if name != "periodic":
            totals["split_tie_channels"] = sum(
                r[name]["ties"]["at_cutoff"] > r[name]["ties"]["selected_at_cutoff"] for r in budgets)
        totals["event_recall"] = ratio(totals["hits"], output["events"])
        totals["inspection_precision"] = ratio(totals["hit_points"], output["k"])
        output["methods"][name] = totals
    return output


def summarize(channels, original):
    scores = {name: {key: row["methods"][name]["score"] for key, row in channels.items()
                     if row["methods"] and row["methods"][name]["score"] is not None} for name in GRIDS}
    shared_holds = Counter(row["hold"] for row in channels.values() if row["hold"])
    eligible = len(channels) - sum(shared_holds.values())
    coverage = {}
    for name, evaluated in scores.items():
        failures = sum(row["methods"][name]["hold"] == "calibration_failed"
                       for row in channels.values() if not row["hold"])
        if failures + len(evaluated) != eligible:
            raise ValueError("Detector coverage does not reconcile with the eligible pool")
        coverage[name] = {"eligible": eligible, "calibration_failed": failures,
                          "evaluated": len(evaluated), "held_total": len(channels) - len(evaluated)}
    common = sorted(set.intersection(*(set(rows) for rows in scores.values())))
    all_four = sorted(set(common) & original.keys())

    def matched(keys, methods):
        return {"channels": len(keys), "ids": keys,
                "methods": {name: aggregate_scores([rows[key] for key in keys]) for name, rows in methods.items()}}

    return {"scope": SCOPE, "catalog": len(channels),
            "held": dict(shared_holds), "detector_coverage": coverage,
            "detectors": {name: aggregate_scores(list(rows.values())) for name, rows in scores.items()},
            "common": matched(common, scores),
            "with_original": matched(all_four, {"original": original, **scores}),
            "budget": aggregate_inspections([r["budget"] for r in channels.values() if r["budget"]])}


def write_channel_table(path, channels):
    """One row per channel. An empty alarm count is distinct from a measured zero."""
    columns = ["channel", "hold", "observed", "events", "reviewed", "periodic_hits", "periodic_hit_points"]
    fields = ["hold", "threshold", "alarm_hits", "episodes", "false_episodes", "review_hits", "review_hit_points"]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns + [f"{name}_{field}" for name in GRIDS for field in fields])
        for key, row in channels.items():
            budget = row["budget"] or {}
            periodic = budget.get("periodic", {})
            values = [key, row["hold"], row["observed"], budget.get("events"), budget.get("k"),
                      periodic.get("hits"), periodic.get("hit_points")]
            for name in GRIDS:
                method = row["methods"].get(name, {})
                alarms = method.get("score") or {}
                ranked = budget.get(name, {})
                values.extend([row["hold"] or method.get("hold"), method.get("threshold"), alarms.get("hits"), alarms.get("alarm_intervals"),
                               alarms.get("false_alarm_intervals"), ranked.get("hits"), ranked.get("hit_points")])
            writer.writerow(values)


def run(path, out, lock_path):
    if out.exists():
        raise ValueError("Use a new output directory")
    expected = json.loads(lock_path.read_text(encoding="utf-8"))
    original_lock = json.loads((RESULTS / "freeze.json").read_text(encoding="utf-8"))
    with archive_snapshot(path) as (archive, fingerprint):
        plan = train_plan(archive, fingerprint)
        if lock_for(plan) != expected:
            raise ValueError("Training plan, source, protocol or archive hash mismatch")
        original_plan = make_freeze(archive, fingerprint)
        if (original_plan != original_lock["plan"] or
                digest(canonical(original_plan)) != original_lock["sha256"]):
            raise ValueError("Original fixed-chart freeze mismatch")
        channels, original = {}, {}
        for key, rows in catalog(archive).items():
            values, sha = telemetry(archive, "test", key)
            base, _ = assess(key, original_plan["channels"][key], rows, values, sha)
            if base["metrics"] is not None:
                original[key] = base["metrics"]["chart"]
            channels[key] = evaluate_channel(plan["channels"][key], rows[0], values)
            channels[key]["test_sha256"] = sha
    summary = summarize(channels, original)
    summary.update(lock_sha256=digest(canonical(expected)), evaluator_sha256=file_hash(Path(__file__)),
                   original_freeze_sha256=original_lock["sha256"], archive_sha256=fingerprint)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "temporal"
        stage.mkdir()
        write_channel_table(stage / "channels.csv", channels)
        summary["channel_table_sha256"] = file_hash(stage / "channels.csv")
        for filename, payload in (("summary.json", summary), ("training.json", plan)):
            encoded = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
            (stage / filename).write_bytes(encoded.encode("utf-8"))
        (stage / "temporal.json").write_bytes(canonical(dict(summary, channels=channels)))
        if out.exists():
            raise ValueError("Output appeared while running")
        stage.rename(out)
    print(f"{summary['common']['channels']} common alarm channels, "
          f"{summary['budget']['channels']} ranked channels. Results in {out}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--lock", type=Path, default=RESULTS / "temporal_lock.json")
    args = cli.parse_args()
    run(args.archive, args.out, args.lock)
