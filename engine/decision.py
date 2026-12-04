"""Conservative cross-language concept matching, legal evidence and political watch.
No automatic legal conclusions, political prediction probabilities or invented evidence.
"""
import datetime as dt, re, unicodedata, statistics
from collections import defaultdict
import collect as c
import advisor

# Deliberately narrow object equivalence, NOT equivalence of complete propositions.
CONCEPTS={
 'ceasefire':('Прекратяване на огъня', ['a ceasefire','the ceasefire','ceasefire','прекратяване на огъня','прекратяването на огъня','un cessez-le-feu','le cessez-le-feu','eine waffenruhe','die waffenruhe','un alto el fuego','el alto el fuego']),
 'humanitarian_access':('Хуманитарен достъп',['humanitarian access','хуманитарен достъп','хуманитарния достъп','l’accès humanitaire',"l'accès humanitaire",'humanitarian access','humanitären zugang','den humanitären zugang','el acceso humanitario','acceso humanitario']),
 'territorial_integrity':('Териториална цялост (общо)',['territorial integrity','териториалната цялост','териториална цялост','l’intégrité territoriale',"l'intégrité territoriale",'die territoriale integrität','la integridad territorial']),
 'nuclear_disarmament':('Ядрено разоръжаване',['nuclear disarmament','ядрено разоръжаване','ядреното разоръжаване','le désarmement nucléaire','die nukleare abrüstung','el desarme nuclear']),
 'two_state':('Решение за две държави',['the two-state solution','a two-state solution','решението за две държави','решение за две държави','la solution à deux états','die zwei-staaten-lösung','la solución de dos estados']),
}
# Exact common objects: retain category-only comparisons, never infer identical legal context.
CONCEPTS.update({
 'multilateralism':('Многостранно сътрудничество',['multilateralism','мултилатерализъм','многостранното сътрудничество','le multilatéralisme','den multilateralismus','el multilateralismo']),
 'international_law':('Международно право (общо)',['international law','международното право','le droit international','das völkerrecht','el derecho internacional']),
 'un_charter':('Устав на ООН',['the un charter','the charter of the united nations','устава на оон','la charte des nations unies','die charta der vereinten nationen','la carta de las naciones unidas']),
 'peaceful_settlement':('Мирно уреждане на спорове',['the peaceful settlement of disputes','peaceful settlement of disputes','мирното уреждане на спорове','le règlement pacifique des différends','die friedliche beilegung von streitigkeiten','el arreglo pacífico de controversias']),
 'nonproliferation':('Неразпространение на ядрени оръжия',['nuclear non-proliferation','nuclear nonproliferation','неразпространението на ядреното оръжие','la non-prolifération nucléaire','die nukleare nichtverbreitung','la no proliferación nuclear']),
 'human_rights':('Правата на човека (общо)',['human rights','правата на човека','les droits de l’homme','les droits humains','die menschenrechte','los derechos humanos']),
 'international_justice':('Международно правосъдие (общо)',['international justice','международното правосъдие','la justice internationale','die internationale justiz','la justicia internacional']),
 'freedom_navigation':('Свобода на корабоплаването',['freedom of navigation','свободата на корабоплаването','la liberté de navigation','die freiheit der schifffahrt','la libertad de navegación']),
})
def norm(t):return ' '.join(unicodedata.normalize('NFKC',t).casefold().replace('’',"'").strip(' .!?').split())
LOOKUP={norm(x):k for k,(_,xs) in CONCEPTS.items() for x in xs}
# Multilingual extractor in v7 omitted the object. Reconstruct only from full, untruncated sentence with known actor and verb.
VERB=r"(?:soutient|appuie|s['’]oppose à|ne soutient pas|condamne|appelle à|salue|unterstützt nicht|unterstützt|lehnt ab|verurteilt|fordert|begrüßt|apoya|se opone a|no apoya|condena|insta a|acoge con satisfacción)"
def object_of(claim):
 if claim.get('truncated'):return ''
 obj=claim.get('object') or ''
 if obj:return norm(obj)
 actor=claim.get('speaker_literal') or claim.get('actor') or ''
 if not actor:return ''
 m=re.fullmatch(re.escape(actor)+r'\s+'+VERB+r'\s+(.+)',claim.get('excerpt',''),re.I)
 return norm(m[1]) if m else ''
LEGAL_SIGNALS={
 'opinio':('Възможно твърдение за правно задължение',r'\b(?:obligat(?:ion|ed)|required by international law|international law requires|правно задължени\w*|международното право изисква|obligation juridique|völkerrechtlich verpflichtet|obligación jurídica)\b'),
 'practice':('Възможно описание на действие',r'\b(?:ratified|signed|implemented|adopted|ратифицира\w*|подписа\w*|прие|ratifié|signé|ratifiziert|unterzeichnet|ratificó|firmó)\b'),
}
ILC='https://legal.un.org/ilc/texts/1_13.shtml'
RESP='https://legal.un.org/avl/ha/rsiwa/rsiwa.html'

def semantics(data,countries,asof):
 claims=[]; legal=[];seen=set()
 for p in sorted(data.glob('position-doc-*.json')):
  for r in c.load(p,[]):
   d=c.date(r.get('date'));url=c.safe_url(r.get('url',''));iso=r.get('iso3')
   if not d or d>asof.isoformat() or not url:continue
   for x in r.get('claims',[]):
    if x.get('truncated') or not x.get('excerpt'):continue
    key=(url,x.get('id') or x['excerpt'])
    if key in seen:continue
    seen.add(key)
    row=dict(id=c.uid(str(key)),iso3=iso,country=countries.get(iso,{}).get('name',r.get('country','')),date=d,url=url,title=r.get('title',''),excerpt=x['excerpt'],actor=x.get('actor',''),stance=x.get('stance',''),hash=r.get('body_sha256',''))
    concept=LOOKUP.get(object_of(x))
    if concept:claims.append({**row,'concept':concept,'label':CONCEPTS[concept][0]})
    signals=[k for k,(_,pat) in LEGAL_SIGNALS.items() if re.search(pat,x['excerpt'],re.I)]
    if signals:legal.append({**row,'signals':signals,'questions':['Идентифицирай конкретната правна норма и контекста.','Провери приписването на държавата и действителното поведение независимо от изказването.','Установи дали изказването изразява приемане като право, а не политическа цел.','Потърси представителна и последователна практика, включително противоречащи доказателства.'],'norm_url':ILC,'status':'Кандидат за експертен преглед; не доказва opinio juris или практика.'})
 # Compare only explicit support/oppose, same object category, different states, close dates.
 groups=defaultdict(list)
 for r in claims:
  if r['iso3'] in countries and r['stance'] in ('support','oppose'):groups[r['concept']].append(r)
 pairs=[]
 for concept,rs in groups.items():
  bg=sorted((r for r in rs if r['iso3']=='BGR'),key=lambda r:r['date'],reverse=True)[:50]
  others=sorted((r for r in rs if r['iso3']!='BGR'),key=lambda r:r['date'],reverse=True)[:500]
  for a in bg:
   for b in others:
    if abs((dt.date.fromisoformat(a['date'])-dt.date.fromisoformat(b['date'])).days)>90:continue
    pairs.append(dict(concept=concept,label=CONCEPTS[concept][0],bg=a,other=b,relation='Еднаква заявена насоченост' if a['stance']==b['stance'] else 'Различна заявена насоченост',status='Сходен общ обект; конкретният контекст и правният ефект не са установени.'))
    if len(pairs)>=500:break
   if len(pairs)>=500:break
  if len(pairs)>=500:break
 return dict(concepts={k:v[0] for k,v in CONCEPTS.items()},claims=claims[:1000],comparisons=pairs,legal_candidates=legal[:1000])

def political(data,countries,asof):
 # No prediction from a calendar date. Use latest snapshot only, not merged historical rows.
 snap=c.load(data/'decision'/'election-current.json',{})
 observed=c.date(snap.get('observed','')); names=defaultdict(set)
 for iso,v in countries.items():
  for name in [v['name'],*advisor.ALIASES.get(iso,[])]:names[norm(name)].add(iso)
 events=[]; seen=set()
 if observed and observed<=asof.isoformat():
  for r in snap.get('rows',[]):
   d=c.date(r.get('date'));url=c.safe_url(r.get('url',''));st=r.get('status','').lower()
   if not d or not url or 'upcoming' not in st:continue
   days=(dt.date.fromisoformat(d)-asof).days
   if not -30<=days<=180:continue
   key=(r.get('country'),r.get('title'),d)
   if key in seen:continue
   seen.add(key);codes=names[norm(r.get('country',''))]
   events.append(dict(id=c.uid(str(key)),iso3=next(iter(codes)) if len(codes)==1 else None,country=r.get('country',''),title=r.get('title',''),date=d,url=url,days=days,observed=observed,stale=(asof-dt.date.fromisoformat(observed)).days>7,status='Дата за проверка' if days>=0 else 'Датата е минала; резултат не е установен',checks=['Потвърди датата и вида избори от компетентната национална институция.','Провери резултатите, процедурата по съставяне на правителство и официалната програма.','Съпостави конкретни външнополитически позиции преди и след евентуална промяна.']))
 changes=[]
 for r in c.load(data/'intelligence.json',{}).get('leadership_changes',[]):
  d=c.date(r.get('observed_to',''))
  if d and d<=asof.isoformat() and (asof-dt.date.fromisoformat(d)).days<=90:changes.append(r)
 return dict(observed=observed,events=sorted(events,key=lambda r:r['date']),leadership_changes=changes,source='https://www.idea.int/democracytracker/elections-list')

def evaluate(registry,asof):
 # Expert-entered, pre-registered binary forecasts. Never generate probabilities from calendar metadata.
 rows=[]; seen=set(); scored=[]
 for r in registry:
  if not isinstance(r,dict):continue
  ident=r.get('id'); question=r.get('question'); rule=r.get('resolution_rule'); issued=c.date(r.get('issued','')); due=c.date(r.get('due','')); prob=r.get('probability'); source=c.safe_url(r.get('source',''))
  if not isinstance(ident,str) or not ident or ident in seen or not question or not rule or not issued or not due or not issued<due or issued>asof.isoformat() or type(prob) not in (int,float) or not 0<=prob<=1 or not source:continue
  seen.add(ident);result=r.get('outcome');rd=c.date(r.get('resolved',''));evidence=c.safe_url(r.get('outcome_source',''));valid=type(result) is int and result in (0,1) and due<=rd<=asof.isoformat() and evidence
  row=dict(id=ident,question=question,resolution_rule=rule,issued=issued,due=due,probability=prob,source=source,status='Оценена (експертно въведен резултат)' if valid else 'Изчаква проверен резултат' if due<=asof.isoformat() else 'Отворена',outcome=result if valid else None,outcome_source=evidence if valid else None)
  if valid:row['brier']=(prob-result)**2;scored.append(row['brier'])
  rows.append(row)
 return dict(items=rows,scored=len(scored),brier=round(statistics.mean(scored),4) if scored else None,status='Самодекларирани експертни оценки; Git историята трябва да потвърди предварителна регистрация.')

def build(data,countries,asof=None):
 asof=asof or dt.date.today();s=semantics(data,countries,asof);p=political(data,countries,asof);f=evaluate(c.load(c.ROOT/'engine'/'forecast_registry.json',[]),asof)
 result=dict(version='8.0',asof=asof.isoformat(),semantics=s,politics=p,forecasts=f,method='Ограничен речник на общи обекти, не многоезичен семантичен модел. Политически сигнали, не прогнози. Правни кандидати, не правно заключение.',law_sources=[{'title':'КМП: установяване на международния обичай','url':ILC},{'title':'КМП: международна отговорност','url':RESP}]);c.save(data/'decision'/'index.json',result);return result
