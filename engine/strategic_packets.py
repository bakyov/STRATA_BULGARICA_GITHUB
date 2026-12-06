"""Read-only thematic research packets from the durable document ledger.
Keyword matches are discovery candidates, not verified evidence or risk assessments.
"""
import argparse
import json
import sqlite3
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'site' / 'strategic-topics.json'

def normal(value):
    return unicodedata.normalize('NFC', str(value or '')).lower()

def load(path=CONFIG):
    cfg = json.loads(Path(path).read_text(encoding='utf-8'))
    assert cfg['schema'] == 'strata.strategic-topics/1'
    groups = {g['id'] for g in cfg['groups']}
    topics = {t['id']: t for t in cfg['topics']}
    if not groups or not topics or len(cfg['groups']) != len(groups) or len(cfg['topics']) != len(topics):
        raise ValueError('invalid strategic agenda')
    for t in topics.values():
        if (t['group'] not in groups or not t['terms'] or not t['question']
                or not set(t['directions']) <= set(cfg['directions'])
                or not set(t['source_ids']) <= set(cfg['sources'])):
            raise ValueError('invalid topic: '+t['id'])
    if set().union(*(set(t['directions']) for t in topics.values())) != set(cfg['directions']):
        raise ValueError('directions not covered')
    return cfg, topics

def packet(conn, topic, cfg, limit=30, entity=None):
    if not 1 <= limit <= 100:
        raise ValueError('limit must be 1..100')
    terms = [normal(t) for t in topic['terms']]
    rows = conn.execute('SELECT id,entity,category,title,url,published,kind FROM items')
    matches = []
    for ident, code, category, title, url, date, kind in rows:
        if entity and code != entity:
            continue
        hits = sum(term in normal(title) for term in terms)
        if hits:
            matches.append((hits, {'id':ident,'entity':code,'category':category,
                'title':title,'url':url,'published':date,'kind':kind}))
    matches.sort(key=lambda x:(x[1]['entity']=='BGR',x[0],x[1]['published'] or '',str(x[1]['id'])),reverse=True)
    return {'topic_id':topic['id'],'question':topic['question'],
            'directions':topic['directions'],'candidate_count':len(matches),
            'candidates':[r for _,r in matches[:limit]],
            'source_endpoints':[cfg['sources'][k] for k in topic['source_ids']],
            'status':'metadata_discovery_only',
            'instructions':'Read primary source text; verify date, locator, relevance and existing analyses before importing. A candidate is not evidence until inspected. Keep entity-specific evidence IDs consistent. No automatic risk score.'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',type=Path,default=ROOT/'github-state'/'strata.sqlite')
    p.add_argument('--topic')
    p.add_argument('--entity')
    p.add_argument('--limit',type=int,default=30)
    a=p.parse_args()
    cfg,topics=load()
    if a.topic and a.topic not in topics:
        p.error('Unknown topic; omit --topic to list topics')
    with sqlite3.connect(a.db.resolve().as_uri()+'?mode=ro',uri=True) as conn:
        if a.topic:
            result=packet(conn,topics[a.topic],cfg,a.limit,a.entity)
        else:
            result=[{'id':t['id'],'title':t['title'],'candidate_count':packet(conn,t,cfg,1,a.entity)['candidate_count']} for t in topics.values()]
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
