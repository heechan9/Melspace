"""Run the frozen offline backlog comparison or verify a previous run."""
import argparse
from hashlib import sha256
from pathlib import Path

import aws_review as aws
import review_allocation as review
from checked_save import decode, publish, verify
from fusion import combine
from review_feedback import evaluate, require

HERE = Path(__file__).resolve().parent
PLAN_SHA = 'fc3732480531f37ccf395cd9728a76e1d80d1f0c89344737a54d94221d257458'
PROTOCOL = '7ad42cc00d4d5dc71e99ea3815626d239673f9b6'


def nasa(temporal, records):
    plan = decode(review.PLAN.read_bytes())
    review.check_plan(plan)
    data = decode(temporal.read_bytes())
    groups, tickets, labels = review.prepare(data, decode(records.read_bytes(), (dict, list)), plan)
    keys = sorted(groups['stress'])
    y = {k: dict(enumerate(labels[k], 1)) for k in keys}
    mixed, _ = combine({k: data['channels'][k] for k in keys})
    return ([t for k in keys for t in tickets[k]], mixed), y


def cloud(root):
    x = {k: aws.parse(aws.read(root, 'data/'+k)) for k in aws.PLAN['files']}
    lock = (HERE.parent.parent/'results/channels/aws_lock.json').read_text(encoding='utf8')
    frozen = aws.freeze(x)
    require(lock == aws.encode({'provenance': aws.provenance(), 'channels': frozen}), 'AWS lock')
    _, solo, mixed = aws.queues(x, frozen)
    truth = decode(aws.read(root, 'labels/combined_windows.json'))
    y = {k: aws.windows(x[k][0][f['split']:], truth[k])[0]
         for k, f in frozen.items() if not f['hold']}
    return (solo, mixed), y


def sources():
    paths = ['checked_save.py', 'review_feedback.py', 'queue_study.py', 'QUEUE_PLAN.md',
             'review_allocation.py', 'fusion.py', 'aws_review.py', 'time_budget.py',
             'temporal_rules.py', 'evaluate.py', 'evidence.py']
    return {n: sha256((HERE/n).read_text(encoding='utf8').encode()).hexdigest() for n in paths}


def study(temporal, records, nab):
    code = sources()
    require(code['QUEUE_PLAN.md'] == PLAN_SHA, 'plan mismatch')
    out = dict(protocol=PROTOCOL, source_sha256_lf=code, schema='melspace.queue.v1',
               review_plan=review.PLAN_SHA256, nab_source=aws.PLAN['source'])
    for name, (pools, labels), controls in [
        ('nasa', nasa(temporal, records), [(50, 67, 491, 22), (50, 67, 580, 26)]),
        ('aws', cloud(nab), [(9, 11, 221, 9), (9, 11, 301, 9)])
    ]:
        out[name] = {}
        for key, pool, expected in zip(('single', 'combined'), pools, controls, strict=True):
            report = evaluate(pool, labels)
            require((len(labels), report['events'], len(pool),
                     report['scenarios']['d9_q0']['found']) == expected, 'control '+name+' '+key)
            out[name][key] = report
    require(code == sources(), 'source changed during replay')
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('temporal', 'records', 'nab'):
        p.add_argument(key, type=Path)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--save', type=Path)
    mode.add_argument('--check', type=Path)
    args = p.parse_args()
    result = study(args.temporal, args.records, args.nab)
    if args.save:
        publish(args.save, result)
    else:
        verify(args.check.read_bytes(), result)
    print('PASS  4 queues x 6 policies, 99 unique tickets each')
