"""Post-hoc checks on fixed replay inputs. The primary policies are unchanged."""
from collections import Counter
from hashlib import sha256
from math import comb
from pathlib import Path

from evidence import evidence
from fusion import cli, combine, names
from review_allocation import measure, rankings
from time_budget import prefix


def skip_over_budget(queue, budget, overhead):
    """Visit each ticket once in rank order. Do not charge for a skipped ticket."""
    if any(type(n) is not int or n < 0 for n in (budget, overhead)):
        raise ValueError("Invalid time budget")
    chosen = []
    for ticket in queue:
        if type(ticket.active) is not int or ticket.active <= 0:
            raise ValueError("Invalid active duration")
        cost = overhead + ticket.active
        if cost <= budget:
            chosen.append(ticket)
            budget -= cost
    return chosen, budget


def paired_counts(a, b, labels):
    left, right = (measure(q, labels)[1] for q in (a, b))
    return {"events": [len(left), len(right)], "common": len(left & right),
            "gained": names(right - left), "lost": names(left - right)}


def queues(old, new, omit=None):
    # Remove before ranking and truncating, including when the old channel was silent.
    return [rankings([t for t in pool if t.channel != omit])[1] for pool in (old, new)]


def at_count(lists, labels, count):
    if any(len(q) < count for q in lists):
        raise ValueError("Incomplete count comparison")
    return paired_counts(lists[0][:count], lists[1][:count], labels)


def at_time(lists, labels, cap, overhead, select):
    (a, ra), (b, rb) = [select(q, cap, overhead) for q in lists]
    return dict(paired_counts(a, b, labels), reviewed=[len(a), len(b)], unused=[ra, rb])


def periodic_gap(n):
    """Largest unsampled run, including both ends of a nonempty file."""
    if type(n) is not int or n < 1:
        raise ValueError("Expected a positive length")
    k = (5*n + 99)//100
    points = [-1] + [((2*j + 1)*n)//(2*k) for j in range(k)] + [n]
    return max(b-a-1 for a, b in zip(points, points[1:]))


def run(rows, old, labels):
    new, _ = combine(rows)
    meta = evidence("sensitivity")
    meta["baseline_commit"] = "1a8a952390ba22f30fa6345a06d3edb46a7da94f"
    path = Path(__file__).with_name("time_budget.py")
    meta["source_sha256_lf"]["time_budget"] = sha256(path.read_text(encoding="utf8").encode()).hexdigest()
    count = 99
    ranked = queues(old, new)
    core = at_count(ranked, labels, count)
    delta = {}
    for c in sorted(rows):
        a, b = at_count(queues(old, new, c), labels, count)["events"]
        delta[c] = b-a
    without = queues(old, new, "F-7")
    total = sum(len(labels[c]) for c in rows)
    timed = {}
    for overhead in (10, 30, 60):
        # Keep the full-cohort reference cap unchanged when excluding F-7.
        cap = sum(t.active+overhead for t in rankings(old)[0][:count])
        timed[str(overhead)] = {"cap": cap, **{
            key: {name: at_time(lists, labels, cap, overhead, fn)
                  for name, fn in (("stop", prefix), ("skip", skip_over_budget))}
            for key, lists in (("all", ranked), ("without_F7", without))}}
    x, y = len(core["gained"]), len(core["lost"])
    # Arithmetic reference only. Events from the same channel may be dependent.
    p = min(1.0, 2*sum(comb(x+y, k) for k in range(min(x, y)+1))/2**(x+y))
    return {"scope": "post_hoc_exploratory", "evidence": meta,
            "order": ["single_rounds", "union_rounds"], "count": count,
            "all": dict(core, channels=len(rows), total=total),
            "without_F7": dict(at_count(without, labels, count), channels=len(rows)-1,
                               total=total-len(labels["F-7"])),
            "omit_one_delta": delta,
            "delta_histogram": {str(k): v for k, v in Counter(delta.values()).items()},
            "mcnemar_two_sided_if_independent": p,
            "cost_at_99_overhead_30": [sum(t.active+30 for t in q[:count]) for q in ranked],
            "simulated_seconds_by_overhead": timed,
            "periodic_5pct": {"max_unselected_run": max(periodic_gap(r["test_n"]) for r in rows.values()),
                              "min_inclusive_length": min(b-a+1 for c in rows for a,b in labels[c])}}


if __name__ == "__main__":
    cli(run)
