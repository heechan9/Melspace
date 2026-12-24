r"""MelSpace 공개 데모 독립 검산 (2026-12-24 기준, Python 3.10+).

실행 예시   python public-demo/audit.py "C:/Projects/Melspace"
저장소 루트에서 실행하면 경로를 생략할 수 있습니다. 읽기 전용, 외부 연결 없음.
TriGuard #60의 개별 항목 대조와 #61의 중복 키 거부를 적용했습니다.
새 연구 결과는 독립 검토 후에만 기준 해시를 갱신하세요.
원시 신호 재현이나 실제 사용자 판독 검사가 아닙니다.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

PIN = {
    "aws_review": "c93d7c2b8edfd4092735dc439e4dcd72aa3f72c4f9068a2ec17662d271748074",
    "fusion": "4819666e45563c3bd0953567e3b5078eb18c972ab25c42a2471c2b1406d30009",
    "review_allocation": "ce32060d1c6d4fd0c090fa06713ac151301a08fff32cdb2fc1076efaf25b2125",
    "time_budget": "d2705eff59242ef34decdce07665c1a5ecf07b6c31ea238a5c6d774b8f0bb0fa",
}


def check(condition, name):
    if not condition:
        raise ValueError(name)


def unique(pairs):
    obj = dict(pairs)
    check(len(pairs) == len(obj), "duplicate JSON key")
    return obj


def invalid_number(value):
    raise ValueError("non-finite or non-integer value in demo data")


def decode(s, demo=False):
    return json.loads(s, object_pairs_hook=unique, parse_constant=invalid_number,
                      parse_float=invalid_number if demo else float)


def ids(seq, name):
    check(isinstance(seq, list) and all(isinstance(x,str) and x for x in seq), name)
    group = set(seq)
    check(len(group) == len(seq), name + " duplicate event")
    return group


def nasa_pair(p, label):
    plus, minus = ids(p['added'],label), ids(p['lost'],label)
    check(plus.isdisjoint(minus), label + " overlap")
    for side, changed in (('before',minus),('after',plus)):
        v = p[side]
        check(v['events']==p['both']+len(changed), label+' event count')
        check(sum(v['per_channel'].values())==v['reviewed'], label+' reviews')
        check(len(v['per_channel'])==v['channels'], label+' channels')
        check(all(k.split('#')[0] in v['per_channel'] for k in changed),label+' channel ID')


def expected(d):
    base = d['review_allocation']['groups']['stress']
    row = base['budgets']['20']
    combo = d['fusion']
    check(dict(row['rounds'],reviewed=row['k'])==combo['before'], 'NASA rotation')
    check(base['events']==combo['events']==d['time_budget']['events'], 'NASA total')
    nasa = {}
    times = d['time_budget']['by_overhead']
    for mode in ('count','time10','time30','time60'):
        if mode=='count':
            p, first, seconds = combo, dict(row['longest'],reviewed=row['k']), 0
        else:
            t = times[mode[4:]]
            p, first, seconds = t['fusion'], t['order']['before'], t['simulated_seconds']
            nasa_pair(t['order'],mode+' rotation')
            check(t['order']['after']==p['before'],mode+' rotation mismatch')
            for key,g in zip(['longest','rounds','union'],[first,p['before'],p['after']]):
                spent = int(mode[4:])*g['reviewed']+g['active']
                check(0<=spent<=seconds and spent+t['unused'][key]==seconds, mode+' time')
        nasa_pair(p,mode)
        methods = [first,p['before'],p['after']]
        nasa[mode] = dict(total=base['events'], checked=[v['reviewed'] for v in methods],
                          found=[v['events'] for v in methods], more=len(p['added']),
                          lost=len(p['lost']), seconds=seconds)
    aws = d['aws_review']
    cloud = {}
    eligible = {Path(k).stem for k,v in aws['files'].items() if v['hold'] is None}
    check(len(eligible)==aws['eligible']==9, 'AWS eligible files')
    for mode in ('count','fraction','time'):
        p = aws['comparisons'][mode]
        groups = [ids(v,mode) for v in p['events']]
        check(len(groups)==3 and [len(v) for v in groups]==p['found'],mode+' AWS counts')
        check(all(e.rsplit('#',1)[0] in eligible for g in groups for e in g),mode+' AWS source')
        more, lost = groups[2]-groups[1], groups[1]-groups[2]
        check(ids(p['gained'],mode)==more and ids(p['lost'],mode)==lost,mode+' AWS event ID mismatch')
        cloud[mode] = dict(total=aws['events'],checked=p['reviewed'],found=p['found'],
                           more=len(more), lost=len(lost), seconds=aws['seconds'] if mode=='time' else 0)
    return dict(nasa=nasa,cloud=cloud)


def audit(root):
    raw = {n:(root/'results'/'channels'/(n+'.json')).read_bytes().replace(b'\r\n',b'\n') for n in PIN}
    truth = expected({n:decode(b.decode('utf-8')) for n,b in raw.items()})
    for n,b in raw.items():
        check(hashlib.sha256(b).hexdigest()==PIN[n],n+' source revision changed')
    # Never execute JS from the deployment. Parse only the static JSON assignment.
    text = (root/'public-demo'/'site'/'data.js').read_text(encoding='utf-8').strip()
    prefix = 'window.results = '
    check(text.startswith(prefix) and text.endswith(';'), 'unexpected JS format')
    actual = decode(text[len(prefix):-1],demo=True)
    check(json.dumps(actual,sort_keys=True)==json.dumps(truth,sort_keys=True), 'public data mismatch')
    print('PASS  NASA 4/4  AWS 3/3  source snapshots 4/4')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path,nargs='?',default=Path.cwd())
    try:
        audit(parser.parse_args().root)
    except (ValueError, KeyError, IndexError, TypeError, OSError, AttributeError, RecursionError) as e:
        print('FAIL',e,file=sys.stderr)
        sys.exit(1)
