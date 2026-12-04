"""Global source discovery and multilingual evidence. Candidates are never trusted automatically."""
import datetime as dt,re
from collections import defaultdict
from urllib.parse import urlsplit,urljoin
import collect as c
import advanced as adv
import positions as p
SEEDS={
 'fr-mfa':('FRA','Франция','France Diplomatie','https://www.diplomatie.gouv.fr/fr/presse/espace-presse/declarations-officielles-et-interventions','diplomatie.gouv.fr',r'/fr/(?:presse/[^/]+(?:/[^/]+)+|node/\d+)/?','fr',r'(?:La France|Le Gouvernement français|Le ministère de l’Europe et des Affaires étrangères)'),
 'de-mfa':('DEU','Германия','Auswärtiges Amt','https://www.auswaertiges-amt.de/de/newsroom/presse','auswaertiges-amt.de',r'/de/[^?]+-\d+/?','de',r'(?:Deutschland|Die Bundesregierung|Das Auswärtige Amt)'),
 'es-mfa':('ESP','Испания','Ministerio de Asuntos Exteriores','https://exteriores.gob.es/es/Comunicacion/Comunicados/Paginas/index.aspx','exteriores.gob.es',r'/es/Comunicacion/Comunicados/Paginas/[^/]+\.aspx','es',r'(?:España|El Gobierno de España|El Ministerio de Asuntos Exteriores)'),
}
VERBS={'fr':{'support':r'soutient|appuie','oppose':r's’oppose à|s\'oppose à|ne soutient pas','condemn':'condamne','call':'appelle à','welcome':'salue'},'de':{'support':'unterstützt','oppose':'lehnt ab|unterstützt nicht','condemn':'verurteilt','call':'fordert','welcome':'begrüßt'},'es':{'support':'apoya','oppose':'se opone a|no apoya','condemn':'condena','call':'insta a','welcome':'acoge con satisfacción'}}
VERIFIED_DIRECTORY={
 'GRC':('МВнР на Гърция','https://www.mfa.gr/en/category/current-affairs/'),
 'SRB':('МВнР на Сърбия','https://www.mfa.gov.rs/en/press-service/statements'),
 'TUR':('МВнР на Турция','https://www.mfa.gov.tr/press-information.en.mfa'),
 'JPN':('МВнР на Япония','https://www.mofa.go.jp/press/release/'),
 'IND':('МВнР на Индия','https://www.mea.gov.in/whats-new.htm'),
}
TITLE=r'\b(?:déclaration|communiqué|erklärung|pressemitteilung|comunicado|declaración)\b'
EXCLUDE=r'\b(?:conjoint\w*|gemeinsam\w*|conjunt\w*|interview|entretien|entrevista|rede|discours|discurso)\b'

def multilingual(paragraphs,key,title):
 if not re.search(TITLE,title,re.I) or re.search(EXCLUDE,title,re.I):return []
 *_,lang,actor=SEEDS[key];out=[]; budget=24
 for i,paragraph in enumerate(paragraphs,1):
  for sentence in re.split(r'(?<=[.!?])\s+(?=[A-ZÀ-ÖÜ])',paragraph):
   if sentence.startswith(('«','“','„','"','\'')) or re.search(r'\b(?:si|wenn|falls|selon|laut|según|aber|mais|pero)\b',sentence,re.I):continue
   for stance,verb in sorted(VERBS[lang].items(),key=lambda x:x[0]!='oppose'):
    m=re.match('^('+actor+r')\s+('+verb+r')\s+(.+)$',sentence,re.I)
    if not m:continue
    # Post-verbal negation may reverse an apparent positive statement.
    if stance!='oppose' and re.search(r'\b(?:nicht|kein\w*|pas|jamais|no|nunca)\b',m[3],re.I):continue
    words=sentence.split(); excerpt=' '.join(words[:budget]); budget-=len(excerpt.split())
    out.append(dict(id=c.uid(sentence),actor=m[1],speaker_literal=m[1],stance=stance,label=p.LABELS[stance],object='',object_key='',excerpt=excerpt,truncated=len(words)>len(excerpt.split()),paragraph=i,language=lang,status='Езиков кандидат · без междуправителствена съпоставимост'))
    if budget<=0:return out
    break
 return out

def references(text):
 out=p.explicit_references(text)
 instruments={
  'charter_article':r"(?:Charte des Nations Unies|Charta der Vereinten Nationen|Carta de las Naciones Unidas)",
  'vclt_article':r"(?:Convention de Vienne sur le droit des traités|Wiener Übereinkommen über das Recht der Verträge|Convención de Viena sobre el Derecho de los Tratados)"}
 for typ,instrument in instruments.items():
  pattern=r"\b(?:article|artikel|artículo)\s*\d{1,3}(?:\s*\(\d+\))?\s+(?:de la|der|de l['’])\s*"+instrument
  for m in re.finditer(pattern,text,re.I):
   x={'type':typ,'literal':m[0]}
   if x not in out:out.append(x)
 return out[:30]

def descriptor(key):
 iso,country,name,url,host,pattern,lang,actor=SEEDS[key]
 return dict(iso3=iso,country=country,name=name,host=host,pattern=pattern,lang=lang,actor=actor)

def collect_sources(state,run):
 # One fixed-domain source per cycle, bounded and respecting robots.
 st=state.setdefault('global',{}); keys=list(SEEDS);key=keys[st.get('next',0)%len(keys)];src=descriptor(key);base=SEEDS[key][3];cache={}
 def batch():
  if not p.permitted(base,src,cache):raise ValueError('robots disallows archive')
  parser=c.Anchors();parser.feed(p.fetch(base,src).decode('utf-8','replace')); rows={}
  for href,title in parser.links:
   url=c.safe_url(urljoin(base,href));
   if url==base or not p.allowed(url,src) or len(title)<12 or not re.search(TITLE,title,re.I):continue
   rows[url]=dict(id='feed:'+c.uid(url),url=url,title=title,source=src['name'],country=src['country'],iso3=src['iso3'],date='',kind='Официален индекс',status='Заглавие · дата неустановена')
  if not rows:raise ValueError('No matching statement links; review adapter')
  n=c.merge('feed-'+key,list(rows.values())); old={r['url']:r for r in c.load(c.DATA/f'position-doc-{key}.json',[])};err=st.setdefault('errors',{}); successes=0; attempts=0
  for r in [x for x in c.load(c.DATA/f'feed-{key}.json',[]) if x['url'] not in old and err.get(x['url'],'')<=c.now()][:8]:
   c.check_deadline();attempts+=1
   try:
    if not p.permitted(r['url'],src,cache):raise ValueError('robots disallows article')
    art=p.Article(r['title']);art.feed(p.fetch(r['url'],src).decode('utf-8','replace'))
    if not art.active or sum(map(len,art.paragraphs))<80:raise ValueError('article not identified')
    import hashlib
    text='\n'.join(art.paragraphs);date,basis=p.publication_date(art,r,src)
    n+=c.merge('position-doc-'+key,[{**r,'id':'position:'+c.uid(r['url']),'publisher':key,'date':date,'date_basis':basis,'language':src['lang'],'body_sha256':hashlib.sha256(text.encode()).hexdigest(),'claims':multilingual(art.paragraphs,key,r['title']),'explicit_references':references(text),'status':'Езикови кандидати · оригинален текст'}]);successes+=1;err.pop(r['url'],None)
   except Exception as e:
    err[r['url']]=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=2)).isoformat(); print('global article',r['url'],str(e)[:160],flush=True)
   c.save(c.STATE,state)
  if attempts and not successes:raise ValueError('No article bodies parsed')
  return n
 run('global-'+key,batch);st['next']=st.get('next',0)+1;c.save(c.STATE,state)
 if not st.get('directory_checked') or st['directory_checked']<(dt.date.today()-dt.timedelta(days=30)).isoformat():
  def directory_batch():
   n=discover(countries=c.load(c.ROOT/'engine/countries.json',[]));st['directory_checked']=dt.date.today().isoformat();return n
  run('global-directory',directory_batch)

def directory_rows(bindings,countries):
 by={x['iso2']:x for x in countries};out={}
 for r in bindings:
  cc=adv.val(r,'iso2'); url=c.safe_url(adv.val(r,'website'));entity=adv.val(r,'entity');kind=adv.val(r,'kind')
  if cc not in by or not url.startswith('https://') or not re.fullmatch(r'https?://www.wikidata.org/entity/Q\d+',entity) or kind not in ('country','legislature'):continue
  iso=by[cc]['iso3'];out[(iso,url,kind)]={'iso3':iso,'url':url,'entity':entity,'kind':kind,'status':'Кандидат от Wikidata · непотвърден, без автоматично обхождане'}
 return list(out.values())

def discover(countries):
 query='''SELECT DISTINCT ?iso2 ?entity ?website ?kind WHERE { ?country wdt:P297 ?iso2 . { BIND(?country AS ?entity) BIND("country" AS ?kind) } UNION { ?country wdt:P194 ?entity . BIND("legislature" AS ?kind) } ?entity wdt:P856 ?website . } LIMIT 10000'''
 rows=directory_rows(adv.sparql('https://query.wikidata.org/sparql',query),countries)
 if not rows:raise ValueError('empty directory candidates')
 c.save(c.DATA/'global'/'candidates.json',rows);return len(rows)

def registry(data,countries):
 seeds=defaultdict(list); candidates=defaultdict(list)
 for key,v in SEEDS.items():seeds[v[0]].append(dict(name=v[2],url=v[3],status='Официален архив · адрес проверен, адаптер неизпитан онлайн'))
 for iso,(name,url) in VERIFIED_DIRECTORY.items():seeds[iso].append(dict(name=name,url=url,status='Официален архив · адрес проверен, без автоматичен адаптер'))
 for r in c.load(data/'global'/'candidates.json',[]):candidates[r['iso3']].append(r)
 legacy=c.load(c.ROOT/'engine/source_registry.json',[]);by=defaultdict(list)
 for s in legacy:by[s['country']].append({'name':s['name'],'url':s['url'],'status':'Наследен адрес · без повторна проверка'})
 return [{'iso3':iso,'country':v['name'],'official':seeds[iso],'legacy':by[v['name']],'candidates':candidates[iso],'directory':'https://www.un.org/dgacm/en/content/protocol/blue-book'} for iso,v in countries.items()]
