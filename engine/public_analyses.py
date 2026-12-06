"""Public thematic analyses, independently of capped live snapshots."""
import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from public_catalogue import atomic, encode, host, OFFICIAL, PUBLIC_METADATA, KINDS, source_class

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
    registered={(s['category'],host(s['url'])) for s in registry['sources'] if s['category'] in PUBLIC_METADATA and host(s['url'])}
    registered_by_entity={(s.get('entity'),s['category'],host(s['url'])) for s in registry['sources'] if s['category'] in PUBLIC_METADATA and host(s['url'])}
    entries=[]
    excluded=archived=0
    reasons={}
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
            issues=set()
            for i in ids:
                row=c.execute('SELECT title,url,category,kind FROM items WHERE id=? AND entity=?',(i,entity)).fetchone()
                if not row or not valid_text(row[0],1000) or not host(row[1]):
                    issues.add('missing_or_invalid_source')
                    continue
                title,url,category,kind=row
                h=host(url)
                official=category in OFFICIAL and h in allowed
                # Accept registered research, data, media and forum sources as evidence of their
                # own content, not as proof of official acts. The strategic review gate stays separate.
                if not official and (category,h) not in registered:
                    issues.add('source_outside_registered_gate')
                if kind not in KINDS:
                    issues.add('unknown_source_kind')
                if not c.execute('SELECT 1 FROM evidence_notes WHERE entity=? AND evidence_id=? AND length(trim(locator))>0',(entity,i)).fetchone():
                    issues.add('missing_anchored_note')
                if official or (category,h) in registered:
                    in_catalogue=kind in KINDS and ((kind=='original_curated_metadata' and category in OFFICIAL) or (entity,category,h) in registered_by_entity)
                    sources.append({'id':i,'title':title,'url':url,'source':h,'source_class':source_class(category),'in_catalogue':in_catalogue})
            if issues:
                # The record is discoverable immediately; do not export an unverified
                # narrative or a question that might assert a sensitive premise.
                excluded+=1
                archived+=1
                for reason in sorted(issues):
                    reasons[reason]=reasons.get(reason,0)+1
                record={'id':ident,'entity':entity,'title':'Аналитичен материал за проверка · '+ident,
                        'date':completed[:10],'review':'unreviewed','availability':'bibliography_only',
                        'sources':sources,'source_count':len(ids),'limitations':sorted(issues)}
            else:
                record={'id':ident,'entity':entity,'title':question,'date':completed[:10],
                        'review':'unreviewed','availability':'analysis','analysis':body,'sources':sources}
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError):
            excluded+=1
            reasons['invalid_or_internal_record']=reasons.get('invalid_or_internal_record',0)+1
            continue
        data=encode(record)
        filename=ident+'-'+hashlib.sha256(data).hexdigest()+'.json'
        path=output/filename
        if not path.exists() or path.read_bytes()!=data:
            atomic(path,data)
        entries.append({'id':ident,'entity':entity,'title':record['title'],'date':record['date'],
                        'review':'unreviewed','availability':record['availability'],'file':filename,
                        'search_text':record.get('analysis',''), 'source_titles':[s['title'] for s in sources],
                        'source_ids':[s['id'] for s in sources if s['in_catalogue']]})
    manifest={'schema':'strata.analyses/1','count':len(entries),'published_count':len(entries)-archived,'archive_count':archived,
              'entities':{k:v['name'] for k,v in registry['entities'].items()},'entries':entries}
    atomic(output/'index.json',encode(manifest))
    keep={e['file'] for e in entries}
    for path in output.glob('*.json'):
        if re.fullmatch(r'[a-f0-9]{16}-[a-f0-9]{64}\.json',path.name) and path.name not in keep:
            path.unlink()
    return {'published_analyses':len(entries)-archived,'excluded_completed_analyses':excluded,
            'archived_analyses':archived,'exclusion_reasons':reasons}
