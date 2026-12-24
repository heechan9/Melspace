"""Reconstruct the selection in SQLite from the same prepared tickets and labels.

Independent of the Python ranking, matching, updating and metrics. Shared inputs
and detector preparation are not independently reproduced by this check.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3

from checked_save import decode, verify
from queue_study import cloud, nasa


def query(db, lag, reserve):
    db.execute('DELETE FROM chosen')
    groups, curve, arrived, slots = [], [], [], []
    for step in range(9):
        due = step-lag
        arrived.append(db.execute('SELECT COUNT(*) FROM chosen WHERE step<=?', (due,)).fetchone()[0])
        rows = db.execute("""
        WITH history AS (
          SELECT channel, COUNT(*) issued, COUNT(*) FILTER(WHERE step<=:due) received,
            SUM(CASE WHEN step<=:due AND EXISTS
                (SELECT 1 FROM matches m WHERE m.channel=c.channel AND m.start=c.start)
                THEN 1 ELSE 0 END) hits
          FROM chosen c GROUP BY channel
        ), available AS (
          SELECT t.*, COALESCE(h.issued,0) prior,
            (1.0+COALESCE(h.hits,0))/(2+COALESCE(h.received,0)) score,
            ROW_NUMBER() OVER (PARTITION BY t.channel ORDER BY pos) remaining
          FROM tickets t LEFT JOIN history h USING(channel)
          LEFT JOIN chosen c USING(channel,start) WHERE c.start IS NULL
        ), quota AS (
          SELECT pos, ROW_NUMBER() OVER (ORDER BY prior,pos) slot
          FROM available WHERE remaining=1 ORDER BY prior,pos LIMIT :quota
        )
        SELECT channel,start,active,slot FROM available LEFT JOIN quota USING(pos)
        ORDER BY slot IS NULL,slot,score DESC,pos LIMIT 11
        """, dict(due=due,quota=reserve)).fetchall()
        slots.append(sum(r[3] is not None for r in rows))
        groups.append([r[:3] for r in rows])
        db.executemany('INSERT INTO chosen VALUES(?,?,?)', [(c,t,step) for c,t,_,_ in rows])
        curve.append(db.execute('SELECT COUNT(DISTINCT event) FROM matches JOIN chosen USING(channel,start)').fetchone()[0])
    events = {e for e, in db.execute('SELECT DISTINCT event FROM matches JOIN chosen USING(channel,start)')}
    selected = set(db.execute('SELECT channel,start FROM chosen'))
    payload = json.dumps(groups, ensure_ascii=False, allow_nan=False, separators=(',',':'))+'\n'
    missed = [e for e, in db.execute("""SELECT event FROM matches LEFT JOIN chosen USING(channel,start)
               GROUP BY event HAVING COUNT(*)>=3 AND COUNT(step)=0 ORDER BY event""")]
    summary = dict(order_sha256=hashlib.sha256(payload.encode()).hexdigest(), reviewed=len(selected),
                   found=len(events), cumulative=curve, arrivals=arrived, slots=slots,
                   channels=len({c for c,_ in selected}), repeat_missed=missed,
                   active=db.execute('SELECT SUM(active) FROM tickets JOIN chosen USING(channel,start)').fetchone()[0])
    return summary, events, selected


def recount(pool, labels):
    db = sqlite3.connect(':memory:')
    try:
        db.executescript("""
        CREATE TABLE raw(channel,start,active,PRIMARY KEY(channel,start));
        CREATE TABLE labels(channel,event,a,b);
        CREATE TABLE chosen(channel,start,step,PRIMARY KEY(channel,start));
        """)
        db.executemany('INSERT INTO raw VALUES(?,?,?)', pool)
        db.executemany('INSERT INTO labels VALUES(?,?,?,?)',
                       [(c,f'{c}#{i}',a,b) for c,y in labels.items() for i,(a,b) in y.items()])
        db.executescript("""
        CREATE TABLE tickets AS SELECT channel,start,active,
          ROW_NUMBER() OVER(ORDER BY turn,active DESC,channel,start) pos
          FROM (SELECT *,ROW_NUMBER() OVER(PARTITION BY channel ORDER BY active DESC,start) turn FROM raw);
        CREATE TABLE matches AS SELECT channel,start,event FROM raw JOIN labels USING(channel)
          WHERE start BETWEEN a AND b;
        CREATE INDEX lookup ON matches(channel,start);
        """)
        table = {f'd{lag}_q{q}':query(db,lag,q) for lag in (1,3,9) for q in (0,2)}
        for key,(row,events,selected) in table.items():
            for field, other in [('vs_rotation','d9_q0'),('vs_no_quota',key[:-1]+'0')]:
                if field=='vs_no_quota' and key.endswith('0'):
                    continue
                _,prev,ids = table[other]
                row[field] = dict(added=sorted(events-prev), lost=sorted(prev-events),
                                  common_tickets=len(ids & selected))
        total = db.execute('SELECT COUNT(*) FROM labels').fetchone()[0]
        reachable, repeated = db.execute("""SELECT COUNT(*),COUNT(*) FILTER(WHERE n>=3)
                FROM (SELECT COUNT(*) n FROM matches GROUP BY event)""").fetchone()
        return dict(tickets=len(pool), events=total, reachable=reachable, unreachable=total-reachable,
                    repeated_eligible=repeated, candidate_channels=len({t.channel for t in pool}),
                    scenarios={k:v[0] for k,v in table.items()})
    finally:
        db.close()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('temporal','records','nab','report'):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    report = decode(args.report.read_bytes())
    actual = {}
    for dataset, (pools,labels) in [('nasa',nasa(args.temporal,args.records)), ('aws',cloud(args.nab))]:
        actual[dataset] = {k:recount(pool,labels)
                           for k,pool in zip(('single','combined'),pools,strict=True)}
    verify(json.dumps(actual), {k:report[k] for k in actual})
    print('PASS  SQLite 24/24 scenarios with batch order, receipts and paired events')
