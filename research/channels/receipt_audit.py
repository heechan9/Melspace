"""Post-hoc diagnostics of repeated positives, with no policy changes."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from checked_save import decode, encode
from queue_study import PROTOCOL, aws, review, nasa, cloud, sources
from review_feedback import event_index, replay, require


REPORT_SHA = 'a7f6596e100114b827a050e60d3d30f7738768a05f0dd9f4f79169fffc4d104e'


# Canonical ticket pools and event windows passed to the audit.
INPUT_SHA = {
    'nasa': 'b72e353526f02ffac1ec88000baea8817bdef1580f16df3c269f31a4bfcf3407',
    'aws': '5cd08f35f55d3a5d3eecf4824d957cafc60f3c8151d984479f43629fe37185f9',
}


def provenance(raw):
    # Pin the exact original queue report, including its protocol and source hashes.
    data = raw.replace(b'\r\n', b'\n')
    require(sha256(data).hexdigest() == REPORT_SHA, 'queue report changed')
    reference = decode(data)
    require(reference['protocol'] == PROTOCOL and
            reference['review_plan'] == review.PLAN_SHA256 and
            reference['nab_source'] == aws.PLAN['source'], 'protocol changed')
    source = sources()
    require(source == reference['source_sha256_lf'], 'queue source changed')
    source['receipt_audit.py'] = sha256(Path(__file__).read_text(encoding='utf8').encode()).hexdigest()
    return reference, dict(schema='melspace.receipts.v1', protocol=PROTOCOL,
                           review_plan=review.PLAN_SHA256, nab_source=aws.PLAN['source'],
                           queue_sha256_lf=REPORT_SHA, source_sha256_lf=source)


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
    raw = args.report.read_bytes()
    reference, meta = provenance(raw)
    results = {'provenance': meta}
    meta['prepared_input_sha256'] = {}
    for dataset,(pools,labels) in [('nasa',nasa(args.temporal,args.records)),('aws',cloud(args.nab))]:
        meta['prepared_input_sha256'][dataset] = sha256(encode([pools, labels])).hexdigest()
        results[dataset] = {k:inspect(pool,labels,reference[dataset][k])
                            for k,pool in zip(('single','combined'),pools,strict=True)}
    require(meta['prepared_input_sha256'] == INPUT_SHA, 'prepared input changed')
    require(provenance(raw)[1]['source_sha256_lf'] == meta['source_sha256_lf'],
            'source changed during audit')
    print(json.dumps(results, sort_keys=True, indent=2, allow_nan=False))
