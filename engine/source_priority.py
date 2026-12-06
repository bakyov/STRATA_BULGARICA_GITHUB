"""Scheduling priority, not a judgment of source credibility."""
from collections import defaultdict, deque
from datetime import datetime, timezone

# Relative scheduling weights, not quotas. Shared categories map to the agreed analytical priorities.
WEIGHTS={'strategy':25,'external_analysis':20,'exec':15,'statements':15,
         'parliament':15,'persons':10,'forum':10,'intl':10,'law':10,
         'media':10,'data':5,'doctrine':5}
DAY=86400

def prioritise(due, registry, now):
    entities=registry.get('entities',{})
    lanes=defaultdict(list)
    for key, record in due:
        meta=record['meta']
        codes=sorted(set(meta.get('entities',[])))
        lane=min(codes,key=lambda c:(len(lanes.get(c,())),c)) if codes else 'unclassified'
        age=max(0,(now-record.get('first_seen',now))/DAY)
        tier=max(({'A':2,'B':1}.get(entities.get(c,{}).get('tier'),0) for c in codes),default=0)
        weight=max((WEIGHTS.get(c,2) for c in meta.get('categories',[])),default=2)
        recency=0
        for day in meta.get('dates',[]):
            try:
                delta=(now-datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())/DAY
                if 0<=delta<=7:recency=2
            except (ValueError,TypeError):pass
        score=weight+3*tier+recency+age/7
        lanes[lane].append((-score,record.get('last_attempt',0),key,record))
    queues={c:deque(sorted(rows,key=lambda x:x[:3])) for c,rows in lanes.items() if rows}
    # Oldest neglected lane first; every nonempty lane gets a turn.
    result=[]
    while queues:
        order=sorted(queues,key=lambda c:(queues[c][0][1],queues[c][0][0],c))
        for c in order:
            _,_,key,record=queues[c].popleft()
            result.append((key,record))
            if not queues[c]:del queues[c]
    return result
