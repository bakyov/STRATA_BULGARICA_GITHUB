"""Dated structured primary-register observations. Not document texts or AI judgments."""
from memory import ROOT,read,write,date
from urllib.parse import urlsplit
from collections import Counter

def build(root=ROOT):
 p=root/'site/data/command.json'; s=read(p,{}); d=read(root/'engine/evidence_seed.json',{}); validate(d,s)
 s['practice']=d;write(root/'site/data/practice.json',d);write(p,s);return d

def validate(d,s):
 codes={c['iso3'] for c in s['countries']}; priority={k for g in s['focus']['groups'] for k in g['countries']}; docs={x['id']:x for x in s['pro']['documents']}; allowed={'treaties.un.org','digitallibrary.un.org'}
 def check(cond,msg):
  if not cond: raise ValueError(msg)
 def source(url):return urlsplit(url).scheme=='https' and urlsplit(url).hostname in allowed
 check(d.get('schema')==1 and bool(date(d.get('as_of'))),'schema/date'); ins={x['id']:x for x in d['instruments']}
 check(len(ins)==len(d['instruments']) and bool(ins),'duplicate instrument')
 for x in ins.values():
  check(source(x['url']) and date(x['concluded']) and date(x['global_entry_into_force']) and x['concluded']<=x['global_entry_into_force'],'instrument provenance')
  check(docs.get('practice-'+x['id'],{}).get('url')==x['url'],'instrument card')
 seen=set()
 for o in d['observations']+d['actions']:
  check(o['id'] not in seen,'duplicate observation');seen.add(o['id']); i=ins.get(o['instrument']);check(i and o['iso3'] in codes and o['iso3'] in priority and o['source']==i['url'],'observation provenance');check(date(o['date']) and i['concluded']<=o['date']<=d['as_of'],'observation date')
  if 'action' in o:
   check(o['id']==o['instrument']+':'+o['iso3'] and o['action'] in ('signature','ratification','accession','succession'),'action type')
   sig=o.get('signature');check(sig is None or bool(date(sig)) and i['concluded']<=sig<=o['date'],'signature date')
   check(o['action']!='signature' or sig==o['date'],'signature-only date')
  else:check(bool(o.get('locator')) and bool(o.get('description')),'specific action locator')
 sym=set()
 for b in d['ballots']:
  check(b['symbol'] not in sym and source(b['url']) and date(b['date']) and b['date']<=d['as_of'],'ballot provenance');sym.add(b['symbol']);check(docs.get('practice-vote-'+b['symbol'].split('/')[-1],{}).get('url')==b['url'],'ballot card')
  check(set(b['votes'])<=priority & codes and not set(b['votes'])&{'PSE','XK'},'voting membership');check(set(b['votes'].values())<={'Y','N','A','X'},'vote code'); g=b['global_totals'];check(set(g)=={'Y','N','A','X'} and all(isinstance(n,int) and n>=0 for n in g.values()) and sum(g.values())==193,'global count');check(all(n<=g[k] for k,n in Counter(b['votes'].values()).items()),'subset count')
 return True
if __name__=='__main__':
 d=build();print(len(d['observations']), 'treaty observations;',len(d['actions']),'specific acts;',sum(len(b['votes']) for b in d['ballots']),'votes')
