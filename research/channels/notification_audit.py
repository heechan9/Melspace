"""Post-hoc sensitivity audit for identical test inputs and reference-range drift."""
import argparse
from collections import defaultdict
from pathlib import Path
import json

import numpy as np

from evaluate import archive_snapshot, canonical, catalog, digest, telemetry
from notification import run, summarize


def repeated(groups):
    return sorted(sorted(ids) for ids in groups.values() if len(ids) > 1)


def sensitivity(rows, duplicates):
    affected = {k for group in duplicates for k in group if k in rows}
    clean = {k:r for k, r in rows.items() if k not in affected}
    if not clean:
        return None
    summary = summarize(clean)["summary"]
    return {"remaining": sorted(clean), "excluded": sorted(affected),
            "methods": {k:summary[k] for k in ("any","gap3","majority","majority_grouped")}}


def audit(path):
    report = run(path)
    by_file, by_signal = defaultdict(list), defaultdict(list)
    details = {}
    with archive_snapshot(path) as (archive, fingerprint):
        if fingerprint != report["archive_sha256"]:
            raise ValueError("Input changed after replay")
        entries = catalog(archive)
        for key in entries:
            signal, sha = telemetry(archive, "test", key)
            by_file[sha].append(key)
            by_signal[digest(signal.astype("<f8").tobytes())].append(key)
        groups = repeated(by_signal)
        for ids in groups:
            train_hashes, labels = set(), set()
            for key in ids:
                train, sha = telemetry(archive, "train", key)
                train_hashes.add(sha)
                labels.add(canonical([json.loads(r["anomaly_sequences"]) for r in entries[key]]))
                signal, _ = telemetry(archive, "test", key)
                fit = train[:len(train)//2]
                if not len(fit) or not np.isfinite(fit).all():
                    raise ValueError("Missing fit range")
                observed = signal[np.isfinite(signal)]
                details[key] = {"test_observed": len(observed),
                                "outside_fit_range": int(((observed < fit.min()) |
                                                          (observed > fit.max())).sum())}
            for key in ids:
                details[key].update(unique_train_files=len(train_hashes), unique_label_sets=len(labels))
    return {"archive_sha256":fingerprint, "channels":len(entries),
            "distinct_signals":len(by_signal), "distinct_files":len(by_file),
            "repeated_test_files":repeated(by_file), "repeated_signals":groups,
            "diagnostics":details, "common_without_repeats":sensitivity(report["common"]["channels"], groups)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    value = audit(args.zip)
    with args.out.open("xb") as stream:
        stream.write((json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode())
