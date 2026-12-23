"""Replay observed alarm state. None breaks both the episode and persistence."""
from collections import Counter
from evidence import evidence
from fusion import cli, combine, names
from review_allocation import Ticket, measure


PERIOD = 20


def replay(states, period=PERIOD):
    if type(period) is not int or period < 2:
        raise ValueError("Invalid persistence period")
    previous = None
    streak = 0
    for i, state in enumerate(states):
        if state is None:
            previous = None
            streak = 0
        elif state is False:
            streak = 0
        elif state is True:
            if previous is None or i - previous > 4:
                yield i, "open"
            streak += 1
            if streak % period == 0:
                yield i, "recheck"
            previous = i
        else:
            raise ValueError("Use True, False or None")


def scenario(rows, labels, fusion, mask):
    opens, reminders = [], []
    missing = 0
    for c, row in rows.items():
        flags = [False] * row["test_n"]
        methods = row["methods"]
        for key in ("shewhart", "ewma") if fusion else ("shewhart",):
            if methods.get(key, {}).get("score") is None:
                continue
            for a, b in methods[key]["alarms"]:
                flags[a:b+1] = [True] * (b-a+1)
        if mask:
            missing += len(flags)//100
            flags[99::100] = [None] * (len(flags)//100)
        for i, kind in replay(flags):
            (opens if kind == "open" else reminders).append(Ticket(c, i, 1))
    before = measure(opens, labels)[1]
    after = measure(opens + reminders, labels)[1]
    return {"missing": missing, "opens": len(opens), "reminders": len(reminders),
            "before": len(before), "after": len(after), "added": names(after-before),
            "reminders_outside": len(reminders)-measure(reminders, labels)[0]["hit_starts"]}, opens, before


def run(rows, old, labels):
    out = {}
    for fusion, reference in ((False, old), (True, combine(rows)[0])):
        summary, opens, base = scenario(rows, labels, fusion, False)
        if Counter((t.channel, t.start) for t in opens) != Counter(
                (t.channel, t.start) for t in reference):
            raise ValueError("Opening mismatch against batch")
        masked, _, masked_base = scenario(rows, labels, fusion, True)
        masked["lost_opens_events"] = names(base-masked_base)
        masked["extra_opens_events"] = names(masked_base-base)
        out["union" if fusion else "single"] = {"observed": summary, "simulated": masked}
    return dict(out, period=PERIOD, evidence=evidence("rechecks"),
                mask="every 100th observation after detection", scope="all candidates")


if __name__ == "__main__":
    cli(run)
