"""Fixed-count experiment on the 50 previously inspected channels."""
from evidence import evidence
import argparse
import json
from pathlib import Path

from review_allocation import PLAN, check_plan, grouped, measure, prepare, rankings


def inputs(temporal, records):
    plan = json.loads(PLAN.read_bytes())
    check_plan(plan)
    data = json.loads(temporal.read_bytes())
    groups, tickets, labels = prepare(data, json.loads(records.read_bytes()), plan)
    keys = sorted(groups["stress"])
    return {c: data["channels"][c] for c in keys}, [t for c in keys for t in tickets[c]], labels


def combine(rows):
    pool, used = [], []
    for c, row in sorted(rows.items()):
        methods = row["methods"]
        signals = [methods["shewhart"]["alarms"]]
        if methods.get("ewma", {}).get("score") is not None:
            used.append(c)
            signals.append(methods["ewma"]["alarms"])
        pool.extend(grouped(c, signals, 3))
    return pool, used


def names(events):
    return [f"{c}#{i}" for c, i in sorted(events)]


def paired(left, right, labels):
    a, x = measure(left, labels)
    b, y = measure(right, labels)
    return {"before": dict(a, reviewed=len(left)), "after": dict(b, reviewed=len(right)),
            "both": len(x & y), "added": names(y - x), "lost": names(x - y),
            "strict_gain": x < y}


def fixed(old, new, labels, count=99):
    if type(count) is not int or count <= 0:
        raise ValueError("Invalid count")
    for pool in (old, new):
        if len(pool) < count or len({(t.channel, t.start) for t in pool}) != len(pool):
            raise ValueError("Insufficient or duplicate tickets")
    left, right = (rankings(p)[1][:count] for p in (old, new))
    return {"pools": [len(old), len(new)],
            "reachable": [measure(p, labels)[0]["events"] for p in (old, new)],
            **paired(left, right, labels)}


def run(rows, old, labels):
    new, used = combine(rows)
    return {"evidence": evidence("fusion"), "channels": len(rows), "events": sum(len(labels[c]) for c in rows),
            "with_ewma": used, **fixed(old, new, labels)}


def cli(experiment):
    p = argparse.ArgumentParser()
    p.add_argument("temporal", type=Path)
    p.add_argument("records", type=Path)
    args = p.parse_args()
    print(json.dumps(experiment(*inputs(args.temporal, args.records)), indent=2, sort_keys=True))


if __name__ == "__main__":
    cli(run)
