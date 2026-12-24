"""Offline selection from a closed ticket backlog. Time is a review batch."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256

from checked_save import encode
from review_allocation import rankings

BATCHES, WIDTH = 9, 11
DELAYS = (1, 3, 9)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def replay(pool, answer, delay, reserve):
    """answer is called only for a selected ticket whose outcome is due."""
    require(type(delay) is int and delay in DELAYS, 'delay')
    require(type(reserve) is int and reserve in (0, 2), 'reserve')
    require(len(pool) >= WIDTH * BATCHES, 'insufficient tickets')
    require(len({(t.channel, t.start) for t in pool}) == len(pool), 'duplicate ticket')
    remaining = rankings(pool)[1]
    seen, hits, issued = Counter(), Counter(), Counter()
    batches, receipts, reserved = [], [], []
    for step in range(BATCHES):
        if step >= delay:
            for t in batches[step-delay]:
                result = answer(t)
                require(type(result) is bool, 'invalid receipt')
                seen[t.channel] += 1
                hits[t.channel] += result
        receipts.append(sum(seen.values()))
        scores = {c: Fraction(hits[c]+1, seen[c]+2) for c in {t.channel for t in remaining}}
        # Both stable sorts retain the existing rotation order on ties.
        first = {}
        for t in remaining:
            first.setdefault(t.channel, t)
        priority = sorted(first.values(), key=lambda t: issued[t.channel])[:reserve]
        reserved.append(len(priority))
        candidates = [t for t in remaining if t not in priority]
        candidates.sort(key=lambda t: scores[t.channel], reverse=True)
        chosen = priority + candidates[:WIDTH-len(priority)]
        batches.append(chosen)
        issued.update(t.channel for t in chosen)
        used = set(chosen)
        remaining = [t for t in remaining if t not in used]
    return batches, receipts, reserved


def event_index(pool, labels):
    """IDs stay separate even for overlapping windows. Both endpoints count."""
    return {t: {f'{t.channel}#{i}' for i, (a, b) in labels[t.channel].items()
                if a <= t.start <= b} for t in pool}


def evaluate(pool, labels):
    index = event_index(pool, labels)
    opportunities = Counter(e for group in index.values() for e in group)
    repeated = {e for e, n in opportunities.items() if n >= 3}
    scenarios, sets, selections = {}, {}, {}
    for lag in DELAYS:
        for reserve in (0, 2):
            name = f'd{lag}_q{reserve}'
            batches, arrivals, slots = replay(pool, lambda t: bool(index[t]), lag, reserve)
            flat = [t for row in batches for t in row]
            require(len(set(flat)) == len(flat) == WIDTH*BATCHES, 'review count')
            if lag == BATCHES and not reserve:
                require(flat == rankings(pool)[1][:len(flat)], 'rotation control')
            selected = set()
            curve = []
            for row in batches:
                for t in row:
                    selected.update(index[t])
                curve.append(len(selected))
            sets[name], selections[name] = selected, set(flat)
            scenarios[name] = dict(found=len(selected), cumulative=curve, arrivals=arrivals,
                                   channels=len({t.channel for t in flat}), slots=slots,
                                   active=sum(t.active for t in flat), reviewed=len(flat),
                                   repeat_missed=sorted(repeated-selected),
                                   order_sha256=sha256(encode(batches)).hexdigest())

    def delta(key, reference):
        return dict(added=sorted(sets[key]-sets[reference]), lost=sorted(sets[reference]-sets[key]),
                    common_tickets=len(selections[key] & selections[reference]))

    for key, result in scenarios.items():
        result['vs_rotation'] = delta(key, 'd9_q0')
        if key.endswith('_q2'):
            result['vs_no_quota'] = delta(key, key[:-1]+'0')
    total = sum(map(len, labels.values()))
    return dict(events=total, tickets=len(pool), reachable=len(opportunities),
                unreachable=total-len(opportunities), repeated_eligible=len(repeated),
                candidate_channels=len({t.channel for t in pool}), scenarios=scenarios)
