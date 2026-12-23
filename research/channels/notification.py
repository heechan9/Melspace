"""Replay notifications on PR #10 telemetry. No command or external service is contacted."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from evaluate import (HERE, archive_snapshot, canonical, catalog, file_hash,
                      intervals, label_intervals, score, telemetry)
from temporal_rules import GRIDS, lock_for, statistics_for, train_plan

RESULTS = HERE.parents[1] / "results" / "channels"
PROTOCOL = HERE / "notification_protocol.json"
RULE = json.loads(PROTOCOL.read_text(encoding="utf-8"))
PRIMARY = RULE["primary_gap"]
VOTES = {"any": lambda n: n >= 1, "majority": lambda n: n >= 2,
         "all": lambda n: n == 3, "single": lambda n: n == 1}


def count_votes(values, fit, methods):
    stats = statistics_for(values, fit["center"], fit["scale"])
    counts = np.zeros(len(values), dtype=int)
    for method in methods:
        threshold = fit["calibration"][method]["threshold"]
        if threshold is None:
            raise ValueError("Uncalibrated detector")
        counts += stats[method] > threshold
    counts[~np.isfinite(values)] = -1
    return counts


def replay(votes, gap, persistent):
    """Online state. Outputs are indices of new tickets, upgrades and duration warnings."""
    if gap < 0 or persistent < 1:
        raise ValueError("Invalid gap or persistent limit")
    opened, upgraded, warnings = [], [], []
    last, streak, high = None, 0, False
    for i, v in enumerate(votes):
        if v < 0:
            last, streak, high = None, 0, False
            continue
        if not v:
            streak = 0
            continue
        if last is None or i - last - 1 > gap:
            opened.append(i)
            high = v >= 2
        elif not high and v >= 2:
            upgraded.append(i)
            high = True
        streak += 1
        if streak == persistent:
            warnings.append(i)
        last = i
    return opened, upgraded, warnings


def settings(validation):
    lengths = [b - a + 1 for a, b in intervals(validation > 0)]
    limit = max(20, max(lengths, default=0) + 1)
    selected = 0
    if len(lengths) >= 5:
        for g in RULE["train_gaps"]:
            if 5 * len(replay(validation, g, limit)[0]) <= 4 * len(lengths):
                selected = g
                break
    return {"gap": selected, "persistent": limit, "validation_runs": len(lengths)}


def delays(ids, labels):
    return [next((i - a for i in ids if a <= i <= b), None) for a,b in labels]


def metrics(counts, labels, gap, limit, reference):
    opened, upgraded, warnings = replay(counts, gap, limit)
    latency = delays(opened, labels)
    raw = score(counts > 0, counts >= 0, labels)
    outside = sum(not any(a <= i <= b for a,b in labels) for i in opened)
    lost = sum(a is not None and b is None for a,b in zip(reference, latency, strict=True))
    later = sum(a is not None and b is not None and b > a for a,b in zip(reference, latency, strict=True))
    return {
        "events": len(labels), "overlap": raw["hits"], "raw_runs": raw["alarm_intervals"],
        "raw_outside_runs": raw["false_alarm_intervals"], "active": raw["marked_points"],
        "outside_active": raw["marked_points"] - raw["hit_points"],
        "opens": len(opened), "outside_opens": outside,
        "notified": sum(d is not None for d in latency), "lost": lost, "later": later,
        "low_at_open": sum(int(counts[i] == 1) for i in opened),
        "upgrades": len(upgraded), "persistent_flags": len(warnings),
        "first_open": latency, "first_overlap": raw["delay_by_event_samples"],
        "first_flag": warnings[0] if warnings else None,
    }


def evaluate(votes, labels, config, common):
    base = delays(replay(votes, 0, config["persistent"])[0], labels)
    gaps = {"any": 0, f"gap{PRIMARY}": PRIMARY, "adaptive": config["gap"]}
    gaps.update({f"gap{g}": g for g in RULE["sensitivity_gaps"]})
    rows = {k: metrics(votes, labels, g, config["persistent"], base) for k,g in gaps.items()}
    if common:
        for key in ("majority", "all", "single"):
            subset = np.where(votes < 0, -1, votes * VOTES[key](votes))
            rows[key] = metrics(subset, labels, 0, config["persistent"], base)
        # Post-hoc check of fragmentation under the competing two-vote rule.
        two = np.where(votes < 0, -1, votes * (votes >= 2))
        rows["majority_grouped"] = metrics(two, labels, PRIMARY, config["persistent"],
                                           rows["majority"]["first_open"])
    return {"settings": config, "methods": rows}


def summarize(rows):
    if not rows:
        raise ValueError("No eligible channels")
    example = next(iter(rows.values()))["methods"]
    totals = {}
    for name, data in example.items():
        totals[name] = {k: sum(row["methods"][name][k] for row in rows.values())
                        for k in data if k not in ("first_open", "first_overlap", "first_flag")}
    for name, data in totals.items():
        if name.startswith("gap") or name == "adaptive":
            data["screen"] = ("review" if not data["lost"] and not data["later"] and
                              data["outside_opens"] < totals["any"]["outside_opens"] else "hold")
    return {"size": len(rows), "summary": totals, "channels": rows}


def run(path):
    expected = json.loads((RESULTS / "temporal_lock.json").read_text(encoding="utf-8"))
    groups = {"common": {}, "stress": {}}
    excluded = Counter()
    with archive_snapshot(path) as (archive, fingerprint):
        plan = train_plan(archive, fingerprint)
        if lock_for(plan) != expected:
            raise ValueError("PR #10 source, training plan or input mismatch")
        prepared = {}
        for key, fit in plan["channels"].items():
            if fit["hold"]:
                excluded[fit["hold"]] += 1
                continue
            calibrated = [m for m in GRIDS if fit["calibration"][m]["threshold"] is not None]
            if "shewhart" not in calibrated:
                excluded["shewhart_unavailable"] += 1
                continue
            common = len(calibrated) == len(GRIDS)
            methods = tuple(GRIDS) if common else ("shewhart",)
            train, _ = telemetry(archive, "train", key)
            validation = count_votes(train[fit["fit_n"]+1:], fit, methods)
            prepared[key] = (methods, common, settings(validation))
        entries = catalog(archive)
        for key, (methods, common, config) in prepared.items():
            values, _ = telemetry(archive, "test", key)
            if not np.isfinite(values).any():
                excluded["no_observations"] += 1
                continue
            votes = count_votes(values, plan["channels"][key], methods)
            labels = label_intervals(entries[key][0], len(votes))
            groups["common" if common else "stress"][key] = evaluate(votes, labels, config, common)
    report = {k:summarize(v) for k,v in groups.items()}
    report.update(excluded=dict(excluded), archive_sha256=fingerprint, code_sha256=file_hash(Path(__file__)),
                  protocol_sha256=file_hash(PROTOCOL), primary_gap=PRIMARY)
    report["screen"] = {name: "hold" if any(
        report[g]["summary"][name]["screen"] == "hold" for g in groups) else "review"
        for name in report["common"]["summary"] if name.startswith("gap") or name == "adaptive"}
    return report


def public_summary(report):
    # Remove sample-level timing from the public file. Preserve the paired deltas.
    output = json.loads(canonical(report))
    for group in ("common", "stress"):
        methods = {"any", f"gap{PRIMARY}", "adaptive"}
        if group == "common":
            methods.update(("majority", "majority_grouped"))
        fields = ("opens", "outside_opens", "notified", "lost", "later", "persistent_flags")
        for row in output[group]["channels"].values():
            row["methods"] = {m: {f: data[f] for f in fields}
                              for m, data in row["methods"].items() if m in methods}
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new output path")
    result = run(args.zip)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.out.parent) as tmp:
        stage = Path(tmp) / "results"
        stage.mkdir()
        (stage / "review.json").write_bytes(canonical(result))
        summary = json.dumps(public_summary(result), indent=2, sort_keys=True, allow_nan=False)
        (stage / "summary.json").write_bytes((summary + "\n").encode())
        if args.out.exists():
            raise ValueError("Output exists")
        stage.rename(args.out)
    for group in ("common", "stress"):
        print(group, "opens, outside, notified, lost, later")
        for key, v in result[group]["summary"].items():
            print(key, *(v[t] for t in ("opens","outside_opens","notified","lost","later")), v.get("screen",""))
