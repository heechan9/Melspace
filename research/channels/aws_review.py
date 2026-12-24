"""Independent NAB file cohort. Freeze before label access. See AWS_PLAN.md."""
import argparse
from bisect import bisect_left, bisect_right
import csv
from datetime import datetime
from hashlib import sha256
import io
import json
from pathlib import Path

import numpy as np

from evaluate import intervals
from review_allocation import grouped, rankings
from temporal_rules import fit_channel, statistics_for
from time_budget import prefix

HERE = Path(__file__).parent
PROTOCOL = 'dea893bb5e6617f2c667aa251e3b3ceb3f81f444'


def pinned(filename, digest):
    data = (HERE / filename).read_text(encoding='utf8').encode()
    if sha256(data).hexdigest() != digest:
        raise ValueError(filename)
    return json.loads(data)


PLAN = pinned('aws_plan.json', '5fb996a69b109263c09abd5755661da6052d7689fe629544251f2a08ee55d227')
HASHES = pinned('aws_bytes.json', '73e106efd99c8753ecb44a3a538dcee7ffc35fccb3a3fbdbc91a599ddfa5e1cb')


def read(root, name):
    data = (root / name).read_bytes()
    if sha256(data).hexdigest() != HASHES[name]:
        raise ValueError('NAB input mismatch: ' + name)
    return data.decode('utf8')


def parse(data):
    reader = csv.reader(io.StringIO(data))
    if next(reader) != ['timestamp', 'value']:
        raise ValueError('header')
    times, values = [], []
    for stamp, value in reader:
        times.append(datetime.fromisoformat(stamp))
        values.append(float(value))
    return times, np.array(values)


def calibrate(times, x):
    cut = len(x) * 2 // 5
    steps = [b-a for a, b in zip(times, times[1:])]
    if not steps or min(steps).total_seconds() <= 0:
        return {'hold': 'timestamp_order'}
    if len(set(steps)) != 1:
        return {'hold': 'irregular'}
    if not np.isfinite(x).all():
        return {'hold': 'nonfinite'}
    fit = fit_channel(x[:cut])
    if not fit['hold'] and fit['calibration']['shewhart']['threshold'] is None:
        fit['hold'] = 'shewhart_calibration'
    return fit


def freeze(inputs):
    return {k: dict(calibrate(t, x), split=len(x)*2//5, rows=len(x),
                    sha256=HASHES['data/'+k]) for k, (t, x) in inputs.items()}


def queues(inputs, frozen):
    old, new = [], []
    for key, f in frozen.items():
        if f['hold']:
            continue
        values = inputs[key][1][f['split']:]
        stat = statistics_for(values, f['center'], f['scale'])
        signals = []
        for method in ('shewhart', 'ewma'):
            threshold = f['calibration'][method]['threshold']
            if threshold is not None:
                signals.append(intervals(stat[method] > threshold))
        old.extend(grouped(key, signals[:1], 3))
        new.extend(grouped(key, signals, 3))
    return [*rankings(old), rankings(new)[1]]


def budgets(lists):
    common = min(map(len, lists))
    k = min(99, common)
    small = min(common, (len(lists[0])+4)//5)
    seconds = sum(t.active + 30 for t in lists[0][:k])
    return {'possible_99': k == 99, 'k': k, 'k20': small, 'seconds': seconds,
            'sizes': list(map(len, lists))}, {
        'count': [q[:k] for q in lists],
        'fraction': [q[:small] for q in lists],
        'time': [prefix(q, seconds, 30)[0] for q in lists]}


def windows(times, raw):
    include, exclude = {}, {}
    for i, pair in enumerate(raw, 1):
        a, b = map(datetime.fromisoformat, pair)
        if a > b:
            raise ValueError('reversed label')
        if a < times[0] or b > times[-1]:
            exclude[i] = 'before' if b < times[0] else 'after' if a > times[-1] else 'boundary'
        else:
            include[i] = (bisect_left(times, a), bisect_right(times, b)-1)
    return include, exclude


def hits(q, labels):
    return {Path(t.channel).stem+'#'+str(i) for t in q
            for i, (a, b) in labels[t.channel].items() if a <= t.start <= b}


def compare(selected, labels):
    sets = [hits(q, labels) for q in selected]
    return {'reviewed': list(map(len, selected)), 'found': list(map(len, sets)),
            'events': [sorted(s) for s in sets],
            'gained': sorted(sets[2]-sets[1]), 'lost': sorted(sets[1]-sets[2])}


def evaluate(inputs, frozen, root):
    lists = queues(inputs, frozen)
    summary, selected = budgets(lists)
    local = {k: budgets([[t for t in q if t.channel == k] for q in lists])
             for k, f in frozen.items() if not f['hold']}
    truth = json.loads(read(root, 'labels/combined_windows.json'))
    rows, labels = {}, {}
    for k, f in frozen.items():
        row = rows[k] = {'hold': f['hold'], 'all_windows': len(truth[k])}
        if f['hold']:
            continue
        labels[k], excluded = windows(inputs[k][0][f['split']:], truth[k])
        limits, choices = local[k]
        row.update(limits, test_windows=list(labels[k]), excluded=excluded,
                   ewma=f['calibration']['ewma']['threshold'] is not None,
                   count=compare(choices['count'], labels), fraction=compare(choices['fraction'], labels))
    return dict(summary, protocol=PROTOCOL, source=PLAN['source'],
                eligible=len(labels), events=sum(map(len, labels.values())), files=rows,
                comparisons={k: compare(q, labels) for k, q in selected.items()})


def encode(obj):
    return json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+'\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('lock', type=Path)
    parser.add_argument('--freeze', action='store_true')
    args = parser.parse_args()
    data = {k: parse(read(args.root, 'data/'+k)) for k in PLAN['files']}
    expected = encode(freeze(data))
    if args.freeze:
        with args.lock.open('x', encoding='utf8', newline='\n') as stream:
            stream.write(expected)
    else:
        lock = args.lock.read_text(encoding='utf8')
        if lock != expected:
            raise ValueError('training lock mismatch')
        print(encode(evaluate(data, json.loads(lock), args.root)), end='')
