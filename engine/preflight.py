"""Structural and cross-reference gate. Separate release readiness in release.py."""
import json,sys,datetime as dt
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REQUIRED=('manifest.json','coverage.json','strategic.json','advisor/index.json','research/index.json','decision/index.json','operations/index.json','speeches/index.json','command.json','bulk-corpus.json','pro.json','doctrine.json','focus.json','memory.json','verification.json','release.json','tools-v2.json','practice.json','observatory.json')
FILE_LIMIT=90_000_000;SITE_LIMIT=750_000_000

TEMPLATE=('fact','qualification','significance','alternative','indicators','confidence','sources')
def inspect_actor_data(loaded):
 '''Събрани материали и състояние на източниците на субектите: цели адреси, дати, известни субекти, без бъдещи дати.'''
 import re
 err=[];reg=json.loads((ROOT/'engine/actors.json').read_text(encoding='utf-8'));ids={a['id'] for a in reg['actors']};today=dt.date.today()
 for i in loaded.get('actor_items.json') or []:
  if i.get('actor') not in ids:err.append('actors: item for unknown actor '+str(i.get('actor')))
  if not re.match(r'https?://[^/\s]+',str(i.get('url',''))):err.append('actors: item without URL '+str(i.get('id')))
  d=i.get('date')
  if d:
   if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',d):err.append('actors: bad date '+str(i.get('id')))
   elif dt.date.fromisoformat(d)>today+dt.timedelta(days=3):err.append('actors: future date '+str(i.get('id')))
  if len(i.get('excerpt',''))>240:err.append('actors: excerpt over 240 characters '+str(i.get('id')))
 for k,r in (loaded.get('actor_health.json') or {}).items():
  if k.split('|')[0] not in ids:err.append('actors: health for unknown actor '+k.split('|')[0])
  if r.get('state') not in ('ok','blocked','robots','unreachable','error'):err.append('actors: bad health state '+k)
 import actors
 for e in actors.validate_apis(actors.load_apis(ROOT),ids):err.append('apis: '+e)
 for k,r in (loaded.get('api_health.json') or {}).items():
  if r.get('state') not in ('ok','blocked','robots','unreachable','error','unexpected','needs_key','no_probe'):err.append('apis: bad health state '+k)
 if any('api_key' in json.dumps(v) or 'subscription-key' in json.dumps(v) for v in (loaded.get('api_health.json') or {}).values()):err.append('apis: key material in health file')
 return err
def inspect_observatory(o):
 '''Public snapshot: scope, treaty cross-references, brief template and review labelling.'''
 err=[];ents=set(o['scope']['entities']);ins={i['id'] for i in o['treaties']['instruments']}|{'icj'}
 if len(ents)!=12:err.append('observatory: scope must hold 12 entities')
 for x in o['treaties']['observations']:
  if x['instrument'] not in ins or x['iso3'] not in ents:err.append('observatory: broken observation '+x.get('id',''))
  if x['action']!='signature_only' and not x.get('date'):err.append('observatory: consent without date '+x.get('id',''))
 for a in o['treaties']['actions']:
  if a['instrument'] not in ins:err.append('observatory: broken action '+a['id'])
 for b in o['briefs']:
  miss=[k for k in TEMPLATE if not b.get(k)]
  if miss:err.append('observatory: brief '+b['id']+' lacks '+','.join(miss))
  if b.get('reviewed') and not (b.get('reviewed_by') and b.get('reviewed_on')):err.append('observatory: unsigned review '+b['id'])
  if not all(str(s.get('url','')).startswith('https://') for s in b.get('sources',[])):err.append('observatory: brief source without https '+b['id'])
 text=json.dumps([o['briefs'],o['documents']],ensure_ascii=False)
 if 'ChatGPT' in text:err.append('observatory: model-generated inherited text in public data')
 a=o.get('analysis') or {}
 if not a.get('monitors'):err.append('observatory: no risk monitors')
 for m in a.get('monitors',[]):
  if not (m.get('judgment') and m.get('sources') and m.get('law',{}).get('provisions') and m.get('law',{}).get('recommendations')):err.append('observatory: incomplete monitor '+m.get('id',''))
  if set(m.get('entities',[]))-ents:err.append('observatory: monitor entity outside scope '+m['id'])
 ac=o.get('actors') or {}
 if len(ac.get('actors',[]))<30:err.append('observatory: actor registry missing or incomplete')
 for x in ac.get('actors',[]):
  if not x.get('sources'):err.append('observatory: actor without sources '+x.get('id',''))
  for s in x.get('sources',[]):
   if not str(s.get('url','')).startswith('https://'):err.append('observatory: actor source without https '+x.get('id',''))
 it=o.get('intel') or {}
 if not (it.get('national') and it.get('ach')):err.append('observatory: intelligence module missing')
 for m in (o.get('analysis') or {}).get('monitors',[]):
  if any('grade' not in f for f in m.get('facts',[])) or 'warning' not in m:err.append(f"observatory: monitor {m.get('id')} without source grades or warning level")
 tl=o.get('tools') or {}
 if not (tl.get('decisions') and tl.get('whatif') and tl.get('navigator')):err.append('observatory: analytical tools missing')
 r=o['release'];
 if r['public_ready']!=all(g['passed'] for g in r['gates']):err.append('observatory: inconsistent readiness')
 return err

def inspect_analysis_indexes(loaded):
 """Check complete and mutually consistent public analysis inventories."""
 import re
 errors=[]
 def require(ok,message):
  if not ok:errors.append('analyses: '+message)
 a=loaded.get('analyses/index.json')
 m=loaded.get('mass/index.json')
 try:
  if a is not None:
   rows=a['entries']; ids=[e['id'] for e in rows]
   require(a['schema']=='strata.analyses/1' and len(ids)==len(set(ids))==a['count'],'strategic index count/identity mismatch')
   require(a['published_count']==sum(e['availability']=='analysis' for e in rows),'strategic published count mismatch')
   require(a['archive_count']==sum(e['availability']=='bibliography_only' for e in rows),'strategic archive count mismatch')
   for e in rows:
    file=e['file']; ident=e['id']
    require(bool(re.fullmatch(r'[a-f0-9]{16}-[a-f0-9]{64}\.json',file)) and file.startswith(ident+'-'),'invalid strategic filename '+ident)
    row=loaded.get('analyses/'+file,{})
    require(row.get('id')==ident and row.get('availability')==e['availability'],'missing or mismatched strategic record '+ident)
    if e['availability']=='analysis':require(bool(row.get('analysis')),'empty strategic text '+ident)
    elif e['availability']=='bibliography_only':require('analysis' not in row,'archived narrative exported '+ident)
  if m is not None:
   require(m['schema']=='strata.mass/1','mass index schema')
   documents={}; document_files={}
   for s in m['shards']:
    file=s['file']; rows=loaded.get('mass/'+file,[])
    require(bool(re.fullmatch(r'documents-[a-f0-9]{2}\.json',file)) and len(rows)==s['count'],'mass shard count '+file)
    for row in rows:
     ident=row['id']
     require(ident not in documents and file=='documents-'+ident[:2]+'.json','duplicate or misplaced document '+ident)
     documents[ident]=row;document_files[ident]=file
   syn=loaded.get('mass/syntheses.json',[])
   groups={row['group']:row for row in syn}
   require(len(groups)==len(syn)==m['syntheses'],'synthesis count mismatch')
   require(len(documents)==m['analysed_documents'],'document count mismatch')
   entries=m['entries']; ids=[e['id'] for e in entries]
   require(len(ids)==len(set(ids))==len(documents)+len(groups),'mass index count/identity mismatch')
   indexed_docs=set();indexed_groups=set()
   for e in entries:
    require(e['availability']=='analysis','invalid mass availability')
    if e['mass_type']=='document':
     ident=e['id']; indexed_docs.add(ident)
     require(ident in documents and e['file']==document_files.get(ident),'missing document detail '+ident)
    elif e['mass_type']=='synthesis':
     group=e['group'];indexed_groups.add(group)
     require(group in groups and e['file']=='syntheses.json','missing synthesis detail '+group)
    else:require(False,'unknown mass entry type')
   require(indexed_docs==set(documents) and indexed_groups==set(groups),'unindexed analytical records')
   for group,row in groups.items():
    require(bool(row.get('analysis')) and bool(row.get('evidence_ids')) and all(i in documents and row.get('versions',{}).get(i)==documents[i].get('body_hash') for i in row.get('evidence_ids',[])),'stale or missing synthesis evidence '+group)
 except (KeyError,TypeError,AttributeError,ValueError) as exc:errors.append('analyses: invalid index '+str(exc))
 routing=loaded.get('analysis-routing.json')
 if routing is not None:
  try:
   rows=routing['rows']
   expected={e['id'] for idx in (a,m) if idx for e in idx['entries'] if e['availability']=='analysis'}
   actual={r['id'] for r in rows}
   require(routing['schema']=='strata.analysis-routing/1','routing schema')
   require(len(rows)==len(actual)==routing['total']==routing['archived'],'routing count mismatch')
   require(actual==expected,'missing or unexpected analysis routing receipts')
   for row in rows:
    require(row['archive'] is True,'analysis absent from archive '+row['id'])
    require(all(isinstance(row[k],list) for k in ('entities','topics','risks','review_pending')),'invalid routing destinations '+row['id'])
    require(set(row['review_pending'])<=set(row['risks']),'review outside linked risks '+row['id'])
   for field,key in [('entity_linked','entities'),('topic_linked','topics'),('risk_linked','risks'),('review_pending','review_pending')]:
    require(routing[field]==sum(bool(r[key]) for r in rows),'routing metric mismatch '+field)
   require(routing['archive_only']==sum(not any(r[k] for k in ('entities','topics','risks')) for r in rows),'archive-only routing count mismatch')
  except (KeyError,TypeError,AttributeError,ValueError) as exc:errors.append('analyses: invalid routing '+str(exc))
 return errors

def inspect(root=ROOT):
 data=root/'site/data';errors=[];total=0;count=0;loaded={}
 for name in REQUIRED:
  if not (data/name).is_file():errors.append('missing '+name)
 for p in (root/'site').rglob('*'):
  if not p.is_file():continue
  size=p.stat().st_size;total+=size
  if size>FILE_LIMIT:errors.append(f'{p.relative_to(root)}: file exceeds internal 90 MB threshold')
  if p.suffix=='.json':
   count+=1
   try:
    def bad(x):raise ValueError('nonfinite number '+x)
    def unique(pairs):
     d={}
     for k,v in pairs:
      if k in d:raise ValueError('duplicate key '+k)
      d[k]=v
     return d
    obj=json.loads(p.read_text(encoding='utf-8'),parse_constant=bad,object_pairs_hook=unique)
    if not isinstance(obj,(dict,list)):raise ValueError('expected object or list')
    if p.is_relative_to(data):loaded[str(p.relative_to(data))]=obj
   except (ValueError,UnicodeError,OSError) as exc:errors.append(f'{p.relative_to(root)}: {exc}')
 if total>SITE_LIMIT:errors.append('site exceeds internal 750 MB threshold')
 for n in REQUIRED:
  if n in loaded and not loaded[n]:errors.append('empty required '+n)
 def require(ok,message):
  if not ok:errors.append(message)
 try:
  c=loaded.get('command.json',{});b=loaded.get('bulk-corpus.json',{});m=loaded.get('memory.json',{});p=loaded.get('pro.json',{});d=loaded.get('doctrine.json',{});f=loaded.get('focus.json',{});v=loaded.get('verification.json',{});rel=loaded.get('release.json',{})
  countries=c['countries'];records=c['records'];codes={x['iso3'] for x in countries};ids={x['id'] for x in records};docs={x['id'] for x in p['documents']};syms={x['symbol'] for x in b['records']};mid={x['id'] for x in m['records']}
  require(len(countries)==195 and len(codes)==195,'invalid country registry');require(bool(records) and len(ids)==len(records),'empty or duplicate command records');require(bool(docs) and len(docs)==len(p['documents']),'empty or duplicate document cards');require(len(syms)==len(b['records']),'duplicate bulk symbols');require(b['metadata_count']+b['reference_count']==len(syms),'bulk count mismatch');require(b['metadata_count']==sum(x['level']=='metadata' for x in b['records']),'bulk metadata count mismatch')
  require(len(mid)==len(m['records'])==len(records)+len(docs)+len(syms),'unified catalog count or ID mismatch')
  for x in b['records']:
   if x['level']=='metadata':require(bool(x.get('title')) and bool(x.get('date')) and dt.date.fromisoformat(x['date'])<=dt.date.today(),'invalid bulk metadata '+x['symbol'])
   else:require(x['level']=='reference' and not x.get('title') and not x.get('date'),'invalid reference '+x['symbol'])
  for brief in p['briefs']:require(bool(brief['evidence']) and set(brief['evidence'])<=docs,'broken brief evidence '+brief['id'])
  for k,profile in d['profiles'].items():require(k in codes and set(profile['documents'])<=docs and all(o['doc'] in docs for o in profile['observations']),'broken doctrine '+k)
  for g in f['groups']:require(set(g['countries'])<=codes and set(g['docs'])<=docs,'broken focus '+g['id'])
  for key,file in [('bulk_corpus','bulk-corpus.json'),('memory','memory.json'),('pro','pro.json'),('doctrine','doctrine.json'),('focus','focus.json'),('verification','verification.json'),('release','release.json'),('tools_v2','tools-v2.json'),('practice','practice.json')]:require(c.get(key)==loaded.get(file),'snapshot mismatch '+key)
  for claim in v['claims']:require(claim.get('review',{}).get('verdict')=='supported' and all(a['source_id'] in mid for a in claim['anchors']),'unreviewed or missing claim evidence')
  from practice import validate
  validate(loaded.get('practice.json',{}),c)
  require(rel.get('operational_approved') is False,'operational approval cannot be automatic')
  errors.extend(inspect_observatory(loaded.get('observatory.json',{})))
  errors.extend(inspect_actor_data(loaded))
  errors.extend(inspect_analysis_indexes(loaded))
 except (KeyError,TypeError,ValueError,AttributeError) as e:errors.append('schema or cross-reference failure: '+str(e))
 return {'files_json':count,'site_bytes':total,'errors':errors}
if __name__=='__main__':
 r=inspect();print(json.dumps(r,ensure_ascii=False));sys.exit(bool(r['errors']))
