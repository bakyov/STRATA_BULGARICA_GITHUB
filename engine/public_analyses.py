"""Public thematic analyses, independently of capped live snapshots."""
import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from public_catalogue import atomic, encode, host, OFFICIAL

def valid_text(value, limit):
    return isinstance(value,str) and bool(value.strip()) and len(value)<=limit

def standalone_id(entity,question,ids):
    return hashlib.sha256('|'.join(['analysis',entity,question,*sorted(ids)]).encode()).hexdigest()[:16]

def build(c, registry, output):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    # Official institutional hosts across entities: an EU act may concern Bulgaria.
    allowed={host(s['url']) for s in registry['sources'] if s['category'] in OFFICIAL}
    allowed.discard('')
    entries=[]
    excluded=0
    for ident,entity,question,completed,raw in c.execute("SELECT id,entity,question,completed,result FROM jobs WHERE status='completed' ORDER BY completed DESC,id"):
        try:
            if entity not in registry['entities'] or not valid_text(question,2000) or not re.fullmatch(r'[a-f0-9]{16}',ident):
                raise ValueError('identity')
            dt.datetime.fromisoformat(completed)
            result=json.loads(raw)
            ids=result['evidence_ids']
            body=result['analysis']
            # No internal tasks: only standalone, deterministically identified syntheses.
            if (not isinstance(ids,list) or not 1<=len(ids)<=100 or
                not all(isinstance(i,str) and re.fullmatch(r'[a-f0-9]{24}',i) for i in ids) or
                len(set(ids))!=len(ids) or ident!=standalone_id(entity,question,ids) or
                result.get('status')!='imported_unreviewed' or not valid_text(body,100000)):
                raise ValueError('publication gate')
            sources=[]
            for i in ids:
                row=c.execute('SELECT title,url,category FROM items WHERE id=? AND entity=?',(i,entity)).fetchone()
                if not row or not valid_text(row[0],1000) or row[2] not in OFFICIAL or host(row[1]) not in allowed:
                    raise ValueError('evidence publication gate')
                if not c.execute('SELECT 1 FROM evidence_notes WHERE entity=? AND evidence_id=? AND length(trim(locator))>0',(entity,i)).fetchone():
                    raise ValueError('no anchored evidence note')
                sources.append({'id':i,'title':row[0],'url':row[1]})
            record={'id':ident,'entity':entity,'title':question,'date':completed[:10],
                    'review':'unreviewed','analysis':body,'sources':sources}
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError):
            excluded+=1
            continue
        data=encode(record)
        filename=ident+'-'+hashlib.sha256(data).hexdigest()+'.json'
        path=output/filename
        if not path.exists() or path.read_bytes()!=data:
            atomic(path,data)
        entries.append({'id':ident,'entity':entity,'title':question,'date':record['date'],
                        'review':'unreviewed','file':filename,
                        'search_text':body, 'source_titles':[s['title'] for s in sources]})
    manifest={'schema':'strata.analyses/1','count':len(entries),
              'entities':{k:v['name'] for k,v in registry['entities'].items()},'entries':entries}
    atomic(output/'index.json',encode(manifest))
    keep={e['file'] for e in entries}
    for path in output.glob('*.json'):
        if re.fullmatch(r'[a-f0-9]{16}-[a-f0-9]{64}\.json',path.name) and path.name not in keep:
            path.unlink()
    return {'published_analyses':len(entries),'excluded_completed_analyses':excluded}
