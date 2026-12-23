"""Compare equal-size retrospective reviews of grouped notification starts."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from typing import NamedTuple


PLAN = Path(__file__).with_name("review_plan.json")
# Canonical JSON from 8c8ca559facb237357ea09feb6137f0d1491b5d6, including the basis SHA.
PLAN_SHA256 = "9ba64eb3cd1d0eaa4015d005fc4d2723ec79f2608a371b198f9ec43a3970df29"


def digest(data):
    buf = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(buf.encode()).hexdigest()


class Ticket(NamedTuple):
    channel: str
    start: int
    active: int


def grouped(channel, series, gap):
    """Union inclusive intervals; never count quiet gaps towards occupied time."""
    end = None
    for a, b in sorted(pair for rows in series for pair in rows):
        if end is None or a - end - 1 > gap:
            if end is not None:
                yield Ticket(channel, start, active)
            start, active, end = a, b - a + 1, b
        elif b > end:
            active += b - max(end, a - 1)
            end = b
    if end is not None:
        yield Ticket(channel, start, active)


def rankings(pool, reverse_ids=False, latest=False):
    # Secondary check only: reverse channel or local time when durations tie.
    order = sorted({t.channel for t in pool}, reverse=reverse_ids)
    index = {c: i for i, c in enumerate(order)}
    longest = sorted(pool, key=lambda t: (-t.active, index[t.channel],
                                          -t.start if latest else t.start))
    seen = Counter()
    rounds = defaultdict(list)
    for t in longest:
        rounds[seen[t.channel]].append(t)
        seen[t.channel] += 1
    return longest, [t for row in rounds.values() for t in row]


def measure(selected, labels):
    """One start can identify several events. Count the start itself only once."""
    events, hit_starts = set(), set()
    for t in selected:
        for i, (a, b) in enumerate(labels[t.channel], 1):
            if a <= t.start <= b:
                events.add((t.channel, i))
                hit_starts.add((t.channel, t.start))
    counts = Counter(t.channel for t in selected)
    return {
        "events": len(events), "hit_starts": len(hit_starts),
        "channels": len(counts), "active": sum(t.active for t in selected),
        "per_channel": dict(sorted(counts.items()))
    }, events


def compare(pool, labels, percent, **ties):
    if type(percent) is not int or not 1 <= percent <= 100:
        raise ValueError("Invalid budget")
    if len({(t.channel, t.start) for t in pool}) != len(pool):
        raise ValueError("Duplicate start")
    a, b = rankings(pool, **ties)
    k = (len(pool) * percent + 99) // 100
    if not k or len(a) != len(pool) or Counter(a) != Counter(b):
        raise ValueError("Empty or unequal comparison")
    x, left = measure(a[:k], labels)
    y, right = measure(b[:k], labels)

    def names(events):
        return [f"{key}#{i}" for key, i in sorted(events)]

    return {
        "k": k, "longest": x, "rounds": y,
        "both": len(left & right), "gained": names(right - left),
        "lost": names(left - right),
        "screen": "review" if left < right else "hold",
    }


def prepare(temporal, records, plan):
    rows = temporal["channels"]
    if isinstance(records, dict):
        records = records["channels"]  # evaluate.py metrics.json
        key = "channel"
    else:
        key = "id"  # private demo projection
    labels = {r[key]: r["labels"] for r in records}
    if (len(labels) != len(records) or set(labels) != set(rows) or
            digest(labels) != plan["labels_sha256"] or
            digest(temporal) != plan["temporal_sha256"]):
        raise ValueError("Input identity or channel alignment mismatch")
    common = set(temporal["common"]["ids"])
    stress = {c for c, r in rows.items()
              if r["methods"].get("shewhart", {}).get("score")} - common
    groups = {"common": common, "stress": stress,
              "distinct": common - set(plan["distinct_excludes"])}
    if {k: len(v) for k, v in groups.items()} != plan["cohorts"]:
        raise ValueError("Unexpected cohort sizes")
    tickets = {}
    for c in sorted(common | stress):
        r = rows[c]
        if r["observed"] != r["test_n"]:
            raise ValueError("Missing values require new replay")
        detectors = ("shewhart", "ewma", "cusum") if c in common else ("shewhart",)
        series = [r["methods"][m]["alarms"] for m in detectors]
        tickets[c] = list(grouped(c, series, plan["gap"]))
    return groups, tickets, labels


def tie_check(pool, labels, percent):
    checks = {}
    for rev, late in [(True, False), (False, True), (True, True)]:
        row = compare(pool, labels, percent, reverse_ids=rev, latest=late)
        key = ("desc" if rev else "asc") + ("_late" if late else "_early")
        checks[key] = {k: row[k] for k in ("gained", "lost", "k")}
        checks[key].update({m: row[m]["events"] for m in ("longest", "rounds")})
    return checks


def check_plan(plan):
    if digest(plan) != PLAN_SHA256:
        raise ValueError("Review plan differs from the frozen version")


def run(temporal, records, plan):
    check_plan(plan)
    groups, tickets, labels = prepare(temporal, records, plan)
    result = {"plan_sha256": PLAN_SHA256, "groups": {}}
    for group, keys in groups.items():
        pool = [t for c in sorted(keys) for t in tickets[c]]
        reachable, _ = measure(pool, labels)
        result["groups"][group] = {
            "tickets": len(pool), "eligible_channels": len(keys),
            "with_tickets": reachable["channels"],
            "events": sum(len(labels[c]) for c in keys),
            "reachable": reachable["events"],
            "posthoc_ties": tie_check(pool, labels, plan["primary_percent"]),
            "budgets": {str(p): compare(pool, labels, p)
                        for p in [plan["primary_percent"], *plan["sensitivity_percent"]]},
        }
    return result


def run_files(temporal_path, records_path, plan_path=PLAN):
    plan = json.loads(plan_path.read_bytes())
    check_plan(plan)  # Fail before reading the two data files.
    return run(json.loads(temporal_path.read_bytes()), json.loads(records_path.read_bytes()), plan)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("temporal", type=Path)
    parser.add_argument("records", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    output = run_files(args.temporal, args.records)
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
