"""Post-hoc diagnostics of repeated positives, with no policy changes."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from checked_save import decode, encode
from queue_study import nasa, cloud
from review_feedback import event_index, replay, require


def summarize(tickets, index):
    seen, positive, redundant = set(), 0, 0
    for t in tickets:
        matches = index[t]
        positive += bool(matches)
        redundant += bool(matches) and matches <= seen
        seen.update(matches)
    biggest = max(Counter(t.channel for t in tickets).values(), default=0)
    return dict(positive=positive, distinct=len(seen), redundant=redundant,
                max_channel_reviews=biggest)


def inspect(pool, labels, report):
    index = event_index(pool, labels)
    rows = {}
    for delay, reserve in [(9,0),(3,0),(3,2)]:
        key = f'd{delay}_q{reserve}'
        received = []

        def answer(t):
            received.append(t)
            return bool(index[t])

        batches, _, _ = replay(pool, answer, delay, reserve)
        original = report['scenarios'][key]
        require(sha256(encode(batches)).hexdigest()==original['order_sha256'], 'order changed')
        all_reviews = summarize(sum(batches, []), index)
        require(all_reviews['distinct']==original['found'], 'event count')
        require(len(received)==original['arrivals'][-1], 'arrival count')
        rows[key] = dict(all=all_reviews, received=summarize(received, index))
    return rows


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('temporal','records','nab','report'):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    reference = decode(args.report.read_bytes())
    results = {}
    for dataset,(pools,labels) in [('nasa',nasa(args.temporal,args.records)),('aws',cloud(args.nab))]:
        results[dataset] = {k:inspect(pool,labels,reference[dataset][k])
                            for k,pool in zip(('single','combined'),pools,strict=True)}
    print(json.dumps(results, sort_keys=True, indent=2))
