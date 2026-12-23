"""Sensitivity only. Model seconds are assumptions, not human measurements."""
from evidence import evidence
from fusion import cli, combine, paired
from review_allocation import rankings


def prefix(queue, budget, overhead):
    if type(budget) is not int or budget < 0 or type(overhead) is not int or overhead < 0:
        raise ValueError("Use nonnegative integer seconds")
    left = budget
    chosen = []
    for t in queue:
        if type(t.active) is not int or t.active < 1:
            raise ValueError("Invalid ticket")
        cost = overhead + t.active
        if cost > left:
            break
        chosen.append(t)
        left -= cost
    return chosen, left


def run(rows, old, labels):
    queues = dict(zip(("longest", "rounds"), rankings(old)))
    queues["union"] = rankings(combine(rows)[0])[1]
    if len(old) < 99:
        raise ValueError("Not enough reference tickets")
    out = {}
    for overhead in (10, 30, 60):
        limit = sum(t.active + overhead for t in queues["longest"][:99])
        chosen, spare = {}, {}
        for name, queue in queues.items():
            chosen[name], spare[name] = prefix(queue, limit, overhead)
        out[str(overhead)] = {
            "simulated_seconds": limit, "unused": spare,
            "order": paired(chosen["longest"], chosen["rounds"], labels),
            "fusion": paired(chosen["rounds"], chosen["union"], labels)}
    return {"evidence": evidence("time_budget"), "events": sum(len(labels[c]) for c in rows),
            "seconds_per_active": 1, "by_overhead": out}


if __name__ == "__main__":
    cli(run)
