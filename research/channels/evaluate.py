"""Offline, train-frozen control charts for the public Telemanom Kaggle archive."""
import argparse
import csv
import hashlib
import io
import json
import math
import re
import tempfile
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
from zipfile import ZipFile

import numpy as np


HERE = Path(__file__).resolve().parent
LABELS = "labeled_anomalies.csv"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def catalog(archive):
    by_channel = defaultdict(list)
    text = archive.read(LABELS).decode("utf-8-sig")
    for row in csv.DictReader(io.StringIO(text)):
        key = row["chan_id"]
        if not re.fullmatch(r"[A-Z]+-[0-9]+", key):
            raise ValueError(f"Unexpected channel identifier {key!r}")
        by_channel[key].append(row)
    if not by_channel:
        raise ValueError("Empty channel catalog")
    return dict(sorted(by_channel.items()))


def telemetry(archive, part, channel):
    path = f"data/data/{part}/{channel}.npy"
    payload = archive.read(path)
    array = np.load(io.BytesIO(payload), allow_pickle=False)
    if array.ndim != 2 or not array.shape[1] or array.dtype.kind not in "fiu":
        raise ValueError(f"{path}: expected a numeric two-dimensional array")
    return np.asarray(array[:, 0], dtype=float), digest(payload)


def freeze_train(values):
    cut = len(values) // 2
    fit = values[:cut]
    val = values[cut + 1:]
    result = {"fit_n": cut, "gap_n": min(1, len(values)-cut), "validation_n": len(val)}
    if cut < 10 or not np.isfinite(fit).all():
        return dict(result, hold="insufficient_or_nonfinite_fit")
    center = float(np.mean(fit))
    width = 3.0 * float(np.mean(np.abs(np.diff(fit)))) / 1.128
    lo, hi = center - width, center + width
    if width == 0:
        return dict(result, hold="constant_fit")
    if not (math.isfinite(lo) and math.isfinite(hi) and lo < center < hi):
        return dict(result, hold="unresolved_limits")
    flags = int(((fit < lo) | (fit > hi)).sum())
    if flags:
        return dict(result, hold="fit_outside_limits", fit_flags=flags)
    finite = np.isfinite(val)
    marked = finite & ((val < lo) | (val > hi))
    return dict(result, hold=None, limits=[lo, hi], validation_observed=int(finite.sum()),
                validation_alarm_points=int(marked.sum()))


@contextmanager
def archive_snapshot(path):
    fingerprint = hashlib.sha256()
    with tempfile.TemporaryFile() as snapshot:
        with path.open("rb") as source:
            while chunk := source.read(1024 * 1024):
                fingerprint.update(chunk)
                snapshot.write(chunk)
        snapshot.seek(0)
        with ZipFile(snapshot) as archive:
            yield archive, fingerprint.hexdigest()


def make_freeze(archive, archive_hash):
    rows = catalog(archive)
    channels = {}
    for key, entries in rows.items():
        if len(entries) != 1:
            channels[key] = {"hold": "duplicate_label_rows", "label_rows": len(entries)}
            continue
        train, fingerprint = telemetry(archive, "train", key)
        channels[key] = dict(freeze_train(train), train_sha256=fingerprint)
    return {"protocol_sha256": file_hash(HERE / "protocol.json"),
            "evaluator_sha256": file_hash(Path(__file__)),
            "archive_sha256": archive_hash, "labels_sha256": digest(archive.read(LABELS)),
            "channels": channels}

def intervals(mask):
    edges = np.diff(np.r_[False, mask, False].astype(np.int8))
    return list(zip(np.flatnonzero(edges == 1).tolist(),
                    (np.flatnonzero(edges == -1) - 1).tolist()))


def label_intervals(row, length):
    if int(row["num_values"]) != length:
        raise ValueError("Test length disagrees with label metadata")
    pairs = json.loads(row["anomaly_sequences"])
    if not isinstance(pairs, list):
        raise ValueError("Expected a list of labelled intervals")
    for pair in pairs:
        if (not isinstance(pair, list) or len(pair) != 2 or
                any(type(i) is not int for i in pair) or not 0 <= pair[0] <= pair[1] < length):
            raise ValueError("Invalid inclusive label interval")
    return pairs  # Preserve CSV order for telemanom first-match comparison.


def ratio(num, den):
    return num / den if den else None


def score(marked, observed, labels):
    alarms = intervals(marked)
    truth = np.zeros(len(marked), dtype=bool)
    delays = []
    for start, end in labels:
        truth[start:end+1] = True
        offsets = np.flatnonzero(marked[start:end+1])
        delays.append(int(offsets[0]) if offsets.size else None)
    hits = sum(d is not None for d in delays)
    fp = 0
    first_matches = set()
    for start, end in alarms:
        first = next((i for i, (a, b) in enumerate(labels) if a <= end and b >= start), None)
        if first is None:
            fp += 1
        else:
            first_matches.add(first)
    tp_points = int((marked & truth).sum())
    positive = int((observed & truth).sum())
    flagged = int(marked.sum())
    return {"events": len(labels), "hits": hits, "misses": len(labels)-hits,
            "alarm_intervals": len(alarms), "false_alarm_intervals": fp,
            "event_recall": ratio(hits, len(labels)), "event_precision": ratio(hits, hits+fp),
            "delay_by_event_samples": delays,
            "telemanom_first_match_hits": len(first_matches),
            "telemanom_first_match_misses": len(labels)-len(first_matches),
            "marked_points": flagged, "labelled_observed_points": positive, "hit_points": tp_points,
            "point_recall": ratio(tp_points, positive), "point_precision": ratio(tp_points, flagged)}


def assess(key, frozen, entries, values, test_hash):
    observed = np.isfinite(values)
    labels = label_intervals(entries[0], len(values)) if len(entries) == 1 else []
    hold = frozen["hold"]
    if not observed.any() and hold is None:
        hold = "no_observed_test"
    record = {"channel": key, "spacecraft": entries[0]["spacecraft"], "hold": hold,
              "test_sha256": test_hash, "test_n": len(values), "unknown_n": int((~observed).sum()),
              "labels": labels if len(entries) == 1 else None, "metrics": None}
    marked = np.zeros(len(values), dtype=bool)
    if hold is None:
        lo, hi = frozen["limits"]
        marked = observed & ((values < lo) | (values > hi))
        record["metrics"] = {name: score(mask, observed, labels) for name, mask in
                             (("chart", marked), ("none", np.zeros_like(marked)), ("all_observed", observed))}
        record["alarms"] = intervals(marked)
    return record, marked


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def run(args, archive, archive_hash):
    from report import chart_image, write_report
    lock = json.loads(args.freeze.read_text(encoding="utf-8"))
    frozen = lock["plan"]
    if lock["sha256"] != digest(canonical(frozen)) or frozen != make_freeze(archive, archive_hash):
        raise ValueError("Freeze differs from the current code, protocol, archive or fit. Prepare again.")
    keys = list(frozen["channels"]) if args.channel is None else sorted(set(args.channel))
    bad = set(keys) - frozen["channels"].keys()
    if bad:
        raise ValueError(f"Unknown channel: {sorted(bad)}")
    if args.out.exists():
        raise ValueError(f"Choose a new output directory: {args.out}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    records, images = [], []
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        stage = Path(tmp) / "report"
        stage.mkdir()
        rows = catalog(archive)
        for key in keys:
            values, test_hash = telemetry(archive, "test", key)
            fit = frozen["channels"][key]
            record, marked = assess(key, fit, rows[key], values, test_hash)
            records.append(record)
            images.append(chart_image(values, record, fit, marked))
        holds = Counter(r["hold"] for r in records if r["hold"])
        report = {"reporter_sha256": file_hash(HERE / "report.py"),
                  "freeze_sha256": lock["sha256"], "protocol_sha256": frozen["protocol_sha256"],
                  "archive_sha256": frozen["archive_sha256"], "catalog_channels": len(frozen["channels"]),
                  "requested": len(keys), "processed": len(records), "scored": len(records)-sum(holds.values()),
                  "held": dict(sorted(holds.items())), "scope": "Offline test; train/test scale equivalence unknown.",
                  "channels": records}
        write_json(stage / "metrics.json", report)
        write_report(stage / "index.html", report, images)
        if args.out.exists():
            raise ValueError("Output destination appeared during evaluation")
        stage.rename(args.out)
    print(f"{report['scored']}/{len(keys)} channels scored; report: {args.out / 'index.html'}")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("archive", type=Path)
    prep = sub.add_parser("prepare")
    prep.add_argument("archive", type=Path)
    prep.add_argument("--freeze", type=Path, required=True)
    evaluate = sub.add_parser("run")
    evaluate.add_argument("archive", type=Path)
    evaluate.add_argument("--freeze", type=Path, required=True)
    evaluate.add_argument("--channel", action="append", help="Repeat to select channels. Default: full catalog.")
    evaluate.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.action == "list":
        with ZipFile(args.archive) as archive:
            print("\n".join(catalog(archive)))
        return
    with archive_snapshot(args.archive) as (archive, archive_hash):
        if args.action == "prepare":
            plan = make_freeze(archive, archive_hash)
            with args.freeze.open("x", encoding="utf-8") as out:
                json.dump({"sha256": digest(canonical(plan)), "plan": plan}, out, indent=2, allow_nan=False)
                out.write("\n")
        else:
            run(args, archive, archive_hash)


if __name__ == "__main__":
    main()
