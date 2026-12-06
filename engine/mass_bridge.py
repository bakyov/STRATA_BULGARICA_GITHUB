"""Zero-request bridge: anchored machine findings into the existing knowledge ledger.

Never upgrades a source, invents an event date, completes a strategic job, or
writes a risk score. SQLite remains the single-writer cloud checkpoint.
"""
import datetime as dt
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from github_cloud import ROOT, STATE, checkpoint, analytical_progress, run
from public_catalogue import host
sys.path.insert(0,str(ROOT/'vps'))
import knowledge

def canonical(url):
    if not isinstance(url,str) or not host(url):return ''
    p=urlsplit(url)
    return urlunsplit(('https',p.netloc.lower(),p.path or '/',p.query,''))

def anchored_claims(c, registry, documents):
    for doc in documents:
        if not isinstance(doc,dict):continue
        url=canonical(doc.get('url'))
        body=doc.get('body_hash')
        if not url or not isinstance(body,str) or not re.fullmatch(r'[a-f0-9]{64}',body):continue
        matches={}
        for ident in doc.get('source_ids',[]):
            if not isinstance(ident,str) or not re.fullmatch(r'[a-f0-9]{24}',ident):continue
            row=c.execute('SELECT entity,url FROM items WHERE id=?',(ident,)).fetchone()
            if row and row[0] in registry['entities'] and canonical(row[1])==url:
                # The same source can occur under several catalogue categories.
                # Select a deterministic existing ID per entity to avoid duplicate claims.
                matches[row[0]]=min(ident,matches.get(row[0],ident))
        for part_number,part in enumerate(doc.get('parts',[]),1):
            if not isinstance(part,dict):continue
            for entity in sorted(set(part.get('entities',[])) & set(matches)):
                for f in part.get('facts',[]):
                    if not isinstance(f,dict):continue
                    anchor=f.get('anchor_hash');offset=f.get('offset');length=f.get('length')
                    statement=f.get('statement')
                    if not isinstance(anchor,str) or not re.fullmatch(r'[a-f0-9]{64}',anchor):continue
                    if type(offset) is not int or offset<0 or type(length) is not int or not 12<=length<=240:continue
                    if not isinstance(statement,str) or not statement.strip() or len(statement)>500:continue
                    yield {'type':'claim','entity':entity,'kind':'assessment','evidence_id':matches[entity],
                        'proposition':statement,'actor':'Неустановен','legal_status':'Неоценен',
                        'bg_relevance':'Неоценено · извлечено чрез ИИ',
                        'locator':f'mass/1:{body}:part={part_number}:offset={offset}:length={length}:anchor={anchor}'}

def import_documents(c,registry,documents):
    before=c.total_changes
    batch=[];matched=0
    for claim in anchored_claims(c,registry,documents):
        batch.append(claim);matched+=1
        if len(batch)==5000:
            knowledge.ingest(c,registry,{'schema':'strata.knowledge/1','records':batch})
            batch=[]
    if batch:knowledge.ingest(c,registry,{'schema':'strata.knowledge/1','records':batch})
    return {'matched_findings':matched,'new_claims':c.total_changes-before,
        'total_bridge_claims':c.execute("SELECT count(*) FROM evidence_notes WHERE locator LIKE 'mass/1:%'").fetchone()[0]}

def run_bridge():
    mass=ROOT/'site/data/mass'
    index=json.loads((mass/'index.json').read_text(encoding='utf-8'))
    if index.get('schema')!='strata.mass/1':raise ValueError('invalid mass index')
    def documents():
        for shard in index['shards']:
            name=shard['file']
            if not re.fullmatch(r'documents-[a-f0-9]{2}\.json',name):raise ValueError('invalid shard')
            rows=json.loads((mass/name).read_text(encoding='utf-8'))
            if not isinstance(rows,list) or len(rows)!=shard['count']:raise ValueError('invalid shard count')
            yield from rows
    registry=json.loads((ROOT/'vps/registry.json').read_text(encoding='utf-8'))
    env=os.environ.copy();env['OPENAI_API_KEY']='';env['STRATA_PRIORITY_ONLY']='1'
    source=Path(env['STRATA_DATA'])/'strata.sqlite'
    if not source.is_file():raise ValueError('missing cloud runtime')
    with sqlite3.connect(source) as c:
        summary=import_documents(c,registry,documents())
    run('vps/strata.py','init',env=env)
    checkpoint(source,STATE)
    live=json.loads((ROOT/'site/data/vps-live.json').read_text(encoding='utf-8'))
    status=ROOT/'site/data/github-status.json'
    info=json.loads(status.read_text(encoding='utf-8'))
    with sqlite3.connect(STATE) as c:
        info['analytical_progress'],info['snapshot_visible_progress']=analytical_progress(c,live)
    info['mass_bridge']={**summary,'generated':dt.datetime.now(dt.timezone.utc).isoformat()}
    tmp=status.with_suffix('.tmp');tmp.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(status)
    print(json.dumps(summary,ensure_ascii=False))

if __name__=='__main__':run_bridge()
