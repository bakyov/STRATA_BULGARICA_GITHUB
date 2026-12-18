"""STRATA BULGARICA analytical register. Callers own the enclosing transaction."""
import hashlib
import json
import re
import secrets
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit
from pathlib import Path
from zoneinfo import ZoneInfo
from analytic_cases import seed

AS_OF = '2026-12-18'
ROLES = ['Analyst', 'Editor', 'System Administrator']
CONFIDENCE = ['Insufficient evidence', 'Low', 'Moderate', 'High']
STATES = ['Implemented','Substantially implemented','Partially implemented','In progress',
          'Delayed','Not implemented','Reversed','Superseded','Insufficient evidence','Not yet due']
STAGES = ['Registered','Retrieved','Full text available','Reviewed','Analysed','Evidence extracted',
          'Used in assessment','Corroborated','Disputed','Superseded','Inaccessible','Pending review']
HORIZONS = ['7 days','30 days','90 days','180 days','365 days','3 years','5 years','10 years']
TIERS = ['Official primary sources','Academic research','Strategic and specialist analysis',
         'Professional media and commentary']
SYSTEMS = ['Public International Law','European Union Law','Council of Europe legal framework',
           'Domestic Law','Soft Law','Political Commitments']
FIELDS = ['Original commitment','English analytical formulation','Originating instrument',
          'Legal nature','Binding force','Date of adoption','Entry into force','Responsible institution',
          'International counterpart','Policy area','Expected outcome','Implementation criteria',
          'Applicable deadline','Implementation milestones','Officially reported progress',
          'Independently verified progress','Supporting evidence','Contradictory evidence',
          'Implementation gap','Reasons for delay','International legal implications',
          'Strategic implications','Historical changes','Related decisions and assessments']
DIMENSIONS = ['Risk','Likelihood','Impact','Confidence','Trend','Warning','Scenario','Forecast',
              'Implementation','Legal assessment','Strategic position','Last report']
AREAS = ["Bulgaria's International Position","Foreign Policy","International Legal Obligations",
         'European Union','NATO and Collective Security','Black Sea Security','Western Balkans',
         'Relations with Major Powers','Bilateral Relations','Strategic Dependencies',
         'Economic Security','Fiscal Sustainability','Energy Security','Defence and Military Capabilities',
         'Technological Sovereignty','Demographic Constraints','Institutional Capacity',
         'International Reputation','Diplomatic Influence','International Agenda-Setting',
         'Participation in International Law-Making','Domestic Drivers of Foreign Policy',
         'Strategic Resilience','Government Performance','Strategic Opportunities']
# Each instrument specifies object selection, interpretation, limits and adjacent instruments.
TOOLS = [
 ('Strategic Position Assessment','Position','Trace which institution controls the next decision and how Bulgarian participation changes its choices.','Seat, competence, procedural stage','Access alone cannot demonstrate leverage.',[2,3,6]),
 ('Strategic Autonomy Assessment','Autonomy','Compare available national alternatives before and after a legal or financial constraint.','Alternative route, switching cost, decision holder','The absence of a documented alternative does not establish impossibility.',[1,4,19]),
 ('Diplomatic Influence Monitor','Influence','Trace a Bulgarian request through partner acknowledgement to adoption.','Request, partner response, resulting text','Statements by one participant cannot establish causation.',[12,18]),
 ('External Dependencies Monitor','Dependency','Identify what has to be provided externally, by whom and on what terms.','Provider, substitute, exposure','Unmeasured concentration precludes a numerical vulnerability ranking.',[2,20]),
 ('Commitment and Implementation Monitor','Commitment','Compare a defined milestone with dated evidence of delivery at the specified legal level.','Responsible authority, deadline, gap, outcome','The status concerns the stated test only. Review dates are internal.',[6,17]),
 ('International Legal Exposure Monitor','Legal','Identify the source of competence and applicable order, then test legal effects against the operative text.','Instrument, binding force, jurisdiction, remedy','A procedural finding is specific to its instrument. Wider responsibility needs separate analysis.',[5,7]),
 ('Strategic Risk Observatory','Risk','Cross likelihood and impact judgements by file. Record separate reasons and disconfirming signals.','Likelihood, impact, direction','Counts in each cell are observations. No weighted risk index is used.',[8,9]),
 ('Early Warning System','Indicator','Compare each observed signal with its advance trigger. Flag reached thresholds and overdue checks separately.','Trigger, observation, review date','An overdue check increases uncertainty only.',[7,10]),
 ('Scenario Laboratory','Scenario','Pair a mechanism with rival outcomes and specify evidence that would distinguish them.','Branch, trigger, consequence, alternative','Conditional branches are not probabilities. They can overlap.',[7,10,19]),
 ('Forecast Register','Forecast','Freeze the original question, criteria, evidence and estimate. Resolve in a separate record.','Horizon, cut-off, outcome, rationale','Qualitative forecasts remain outside numerical scoring.',[9,11]),
 ('Forecast Performance Dashboard','Forecast','Use the original probability and a verified binary outcome to calculate squared error and calibration by band.','Eligible events, mean Brier score, observed event rates','Unresolved and unquantified forecasts are excluded. Small samples give unstable estimates.',[10]),
 ('Bilateral Relations Monitor','Bilateral','Distinguish a bilateral statement, reciprocal endorsement and a delivered joint action.','Counterpart, channel, output','Regional participation cannot establish bilateral agreement on every issue.',[3,13]),
 ('Strategic Timeline','Event|Decision','Order by event date, preserving the later date of reconstruction.','Date, decision-maker, stage','A chronology cannot identify a causal effect on its own.',[14,17]),
 ('Evidence Register','Evidence|Claim|Document|Source|Proposal','Follow direct and reverse citations. Distinguish extraction from verification.','Tier, locator, verification state, proposed change','A second source may repeat the first. Independence requires review.',[13,16]),
 ('Comparative Assessment','Comparison','Compare the same concept across two named sources, controlling for timing, units and definitions.','Comparator, measure, vintage, difference','A difference between forecasts is neither a realised loss nor a causal estimate.',[17,18]),
 ('Research Archive','Archive|Document|Publication|Review|Proposal','Retain the original locator and version trail. Search by institution, subject or identifier.','Source, date, processing stage','Historical metadata remain unverified until individually reviewed.',[14,13]),
 ('Government Performance Assessment','Performance|Commitment','Separate announcement, adoption, funding, action and measurable result. Search by government, minister, institution, budget, obligation or period.','Official position, resources, implementation gap, external consequence','A single administrative act cannot measure the performance of a whole government.',[5,15,20]),
 ('International Perception Monitor','Perception','Compare the attributed positions of identified observers against the same event.','Speaker, audience, claim, disagreement','The selection cannot represent public opinion.',[3,15]),
 ('Strategic Opportunities Monitor','Opportunity','Test a proposed gain against institutional control, resources and a closure condition.','Window, responsible party, next test','A possible opening carries no guarantee of uptake.',[2,9]),
 ('Institutional Capacity Assessment','Capacity','Identify the administrative function required and compare execution with its benchmark.','Institution, resource, delivery, bottleneck','One process provides limited evidence about enduring capacity.',[4,17])]
KINDS = sorted({k for t in TOOLS for k in t[1].split('|')})
def catalogue():
    return {str(i):t[0] for i,t in enumerate(TOOLS,1)}

def today():
    try:
        return datetime.now(ZoneInfo('Europe/Sofia')).date().isoformat()
    except KeyError:
        return datetime.now(timezone.utc).date().isoformat()

def due(start, horizon):
    count,unit=horizon.split()
    d=date.fromisoformat(start)
    if unit=='days':
        return (d+timedelta(days=int(count))).isoformat()
    try:
        return d.replace(year=d.year+int(count)).isoformat()
    except ValueError:
        return d.replace(year=d.year+int(count),day=28).isoformat()

def _url(value):
    if not value or len(value)>2048 or re.search(r'[\s\\\x00-\x1f]',value):
        return ''
    try:
        u=urlsplit(value)
        if u.scheme in ('http','https') and u.hostname and not u.username and not u.password:
            return value
    except ValueError:
        pass
    return ''

def _fingerprint(value):
    return hashlib.sha256(value.encode()).hexdigest()

def _json(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,allow_nan=False)

def _id(kind):
    return kind[:3].upper()+'-'+secrets.token_hex(6)

def _base(key, kind, title, summary, status, links=(), confidence='Moderate',
          details=None, url='', origin='Public source review', checked=AS_OF, review='2027-01-18', released=True):
    return dict(id=key,kind=kind,title=title,summary=summary,status=status,links=list(links),
                confidence=confidence,details=details or {},url=url,origin=origin,
                created=checked,last_checked=checked,last_change=checked,last_evidence=checked,
                next_review=review,released=released,version=1)

def _write(db, r, author, reason, *, previous=None):
    if previous:
        if previous['id']!=r['id'] or previous['kind']!=r['kind']:
            raise ValueError('Immutable identifier or kind.')
        r['version']=previous['version']+1
    k=r['id']
    data=_json(r)
    sort_date=r['details'].get('Event date',r['last_change'])
    row=(r['kind'],r['status'],r['released'],sort_date,r['next_review'],r['version'],data,k)
    if previous:
        if db.execute('UPDATE an_objects SET kind=?,status=?,released=?,at=?,review=?,v=?,data=? WHERE id=? AND v=?',
                      row+(previous['version'],)).rowcount!=1:
            raise ValueError('The object has changed. Reload the current version.')
    else:
        db.execute('INSERT INTO an_objects(kind,status,released,at,review,v,data,id) VALUES(?,?,?,?,?,?,?,?)',row)
    db.execute('INSERT INTO an_history VALUES(?,?,?,?,?,?)',(k,r['version'],r['last_checked'],author,reason,data))
    db.executemany('INSERT OR IGNORE INTO an_edges VALUES(?,?)',((k,link) for link in r['links']))

def _get(db,k,staff=False):
    row=db.execute('SELECT data FROM an_objects WHERE id=? AND (released=1 OR ?)',(k,staff)).fetchone()
    if not row:
        raise ValueError('Record unavailable.')
    return json.loads(row[0])

def init(db, include_private=True):
    """Initialise once. No commits and no executescript, so the caller can roll back."""
    for sql in [
      'CREATE TABLE IF NOT EXISTS an_objects(id TEXT PRIMARY KEY,kind TEXT,status TEXT,released INTEGER,at TEXT,review TEXT,v INTEGER,data TEXT)',
      'CREATE INDEX IF NOT EXISTS an_kind ON an_objects(kind,released,at)',
      'CREATE TABLE IF NOT EXISTS an_history(id TEXT,v INTEGER,checked TEXT,author TEXT,reason TEXT,data TEXT,PRIMARY KEY(id,v))',
      'CREATE TABLE IF NOT EXISTS an_edges(src TEXT,dst TEXT,PRIMARY KEY(src,dst))',
      'CREATE INDEX IF NOT EXISTS an_inverse ON an_edges(dst,src)',
      'CREATE TABLE IF NOT EXISTS an_raw(id TEXT PRIMARY KEY,digest TEXT,body TEXT)',
      'CREATE INDEX IF NOT EXISTS an_digest ON an_raw(digest)',
      'CREATE TABLE IF NOT EXISTS an_settings(key TEXT PRIMARY KEY,value TEXT)',
      """CREATE TRIGGER IF NOT EXISTS an_frozen BEFORE UPDATE ON an_objects WHEN OLD.kind='Forecast'
         AND (OLD.released=1 OR NEW.released!=1 OR json_remove(OLD.data,'$.released','$.version')!=json_remove(NEW.data,'$.released','$.version'))
         BEGIN SELECT RAISE(ABORT,'Forecasts are immutable'); END""",
      """CREATE TRIGGER IF NOT EXISTS an_preserve BEFORE DELETE ON an_objects BEGIN SELECT RAISE(ABORT,'Append a correction'); END""",
      *[f"""CREATE TRIGGER IF NOT EXISTS an_history_{op} BEFORE {op} ON an_history BEGIN SELECT RAISE(ABORT,'Immutable history'); END""" for op in ('UPDATE','DELETE')]]:
        db.execute(sql)
    import lab
    lab.init(db)
    db.execute("CREATE INDEX IF NOT EXISTS an_review ON an_objects(review)")
    if not db.execute("SELECT value FROM an_settings WHERE key='seed-1'").fetchone():
        db.execute("INSERT INTO an_settings VALUES('seed-1','2026-12-18')")
        for r in seed(_base, FIELDS):
            _validate(r)
            _write(db,r,'Research desk','Initial evidence review')
    pilot=Path(__file__).parent/'protected'/'v8-commitments.json'
    if include_private and pilot.is_file() and not pilot.is_symlink() and not db.execute(
          "SELECT 1 FROM an_settings WHERE key='v8'").fetchone():
        import_v8(db,json.loads(pilot.read_bytes()))
        db.execute("INSERT INTO an_settings VALUES('v8',?)",(_fingerprint(pilot.read_text(encoding='utf-8')),))
    cases=pilot.with_name('research-register.json')
    if include_private and cases.is_file() and not cases.is_symlink() and not db.execute(
          "SELECT 1 FROM an_settings WHERE key='research-1'").fetchone():
        for r in json.loads(cases.read_bytes()):
            if not r['id'].startswith('PR-') or r['kind'] not in KINDS or r['released']:
                raise ValueError('Private register contains an invalid entry.')
            _validate(r)
            _write(db,r,'Research desk','Internal research file for review')
        db.execute("INSERT INTO an_settings VALUES('research-1',?)",(_fingerprint(cases.read_text(encoding='utf-8')),))
    if db.execute('SELECT dst FROM an_edges LEFT JOIN an_objects ON dst=id WHERE id IS NULL').fetchone():
        raise ValueError('Invalid reference in the research register.')

def import_v8(db,rows):
    """Keep earlier research decisions and their source references within the staff boundary."""
    known={d['url']:d['id'] for (raw,) in db.execute("SELECT data FROM an_objects WHERE kind='Evidence'")
           if (d:=json.loads(raw))['url']}
    for row in rows:
        key=row['id']
        if not re.fullmatch(r'BG-[A-Z0-9-]+',key) or row['confidence'] not in CONFIDENCE:
            raise ValueError('Unexpected pilot format.')
        refs=[]
        for uri in [row['url']]+re.findall(r'https?://[^\s"<>]+',_json(row['details'])):
            uri=_url(uri.rstrip('.,;'))
            if not uri:
                continue
            ref=known.get(uri)
            if not ref:
                ref='REF-'+_fingerprint(uri)[:20]
                known[uri]=ref
                citation=_base(ref,'Document','Pilot reference · '+urlsplit(uri).hostname,
                               'Historical locator awaiting a fresh source check. See linked dossier for scope.',
                               'Pending review',confidence='Insufficient evidence',url=uri,
                               origin='V8 pilot',released=False,review=row['next_review'])
                citation['last_checked']=citation['last_change']=citation['last_evidence']=''
                _write(db,citation,'Migration','Reference indexed only')
            refs.append(ref)
        obj=_base(key,'Commitment',row['title'],row['summary'],row['status'],sorted(set(refs)),
                  row['confidence'],row['details'],_url(row['url']),row['origin'],
                  row['last_checked'],row['next_review'],False)
        obj['details']['Access']='Internal V8 pilot · separate from the public research samples'
        obj['last_evidence']=obj['last_change']=''
        _validate(obj)
        _write(db,obj,'Migration','Private pilot preserved with its original identifier')

def _english(s):
    return not re.search(r'[\u0400-\u052f\x00-\x08\x0b\x0c\x0e-\x1f]',s)

def import_legacy(db, records):
    """Index material held separately. An archived status never counts as a verified claim."""
    count=0
    now=today()
    def key_for(url):
        if not _url(url):
            return ''
        u=urlsplit(url)
        return (u.scheme.lower(),u.netloc.lower(),u.path.rstrip('/'),u.query)
    addresses={}
    packets={}
    for (data,) in db.execute("SELECT data FROM an_objects WHERE kind IN ('Evidence','Document','Commitment')"):
        obj=json.loads(data)
        uri=key_for(obj.get('url',''))
        if uri:
            addresses.setdefault(uri,[]).append(obj['id'])
        for packet in obj['details'].get('Source packets',[]):
            packets.setdefault(packet,[]).append(obj['id'])
    known={k for k, in db.execute("SELECT id FROM an_objects WHERE kind='Archive'")}
    for source in records:
        raw=_json(source)
        digest=_fingerprint(raw)
        key='LEG-'+digest[:24]
        if key in known:
            continue
        known.add(key)
        def usable(name,default=''):
            s=str(source.get(name) or '').strip()
            return s[:1000] if s and _english(s) else default
        uid=usable('id',key)
        title=usable('title','Archived record '+uid)
        status=usable('status')
        r=_base(key,'Archive',title,usable('summary','Index entry only. Consult the protected original before use.'),
                status if status in STAGES else 'Pending review',confidence='Insufficient evidence',
                url=_url(str(source.get('url') or '')),origin=usable('origin','Legacy collection'),
                details={'Original date':usable('date','Unknown'),'Legacy reference':uid,'Index fingerprint':digest,
                         'Review':'Processing state as supplied by the collection. Unverified.'},
                checked=now,review='',released=False)
        r['last_checked']=r['last_evidence']=r['last_change']=''
        r['links']=sorted(set(addresses.get(key_for(r['url']),[])+packets.get(uid,[])))
        if r['links']:
            r['details']['Link basis']='Matching resource address or packet ID. No independent corroboration implied.'
        _write(db,r,'Migration','Indexed without semantic validation')
        count+=1
    return count

def _expand(db,r,staff):
    key=r['id']
    edges=db.execute("""SELECT x.id FROM an_objects x JOIN
         (SELECT src AS id FROM an_edges WHERE dst=? UNION SELECT dst AS id FROM an_edges WHERE src=?) e
         ON x.id=e.id WHERE x.released OR ? ORDER BY x.id""",(key,key,staff))
    r['links']=[x[0] for x in edges]
    if staff:
        r['details']['Visibility']='Subscribers' if r['released'] else 'Internal only'
    r['history']=[]
    for v,checked,reason,data in db.execute('SELECT v,checked,reason,data FROM an_history WHERE id=? ORDER BY v DESC',(key,)):
        older=json.loads(data)
        if staff or older['released']:
            entry={'version':v,'checked':checked,'status':older['status'],'summary':older['summary']}
            if staff:
                entry['reason']=reason
            r['history'].append(entry)
    if r['kind']=='Forecast':
        outcome=_outcome(db,key,staff)
        r['details']['Outcome']=outcome[0] if outcome else 'Unresolved'
        r['details']['Brier score']=_score(r,outcome[0]) if outcome else None
        if outcome:
            r['status']='Resolved'
    return r

def _observations(db,r,staff):
    """Provide an audit of direct support without upgrading the confidence judgement."""
    data=db.execute("""SELECT d.kind,d.data FROM an_edges e JOIN an_objects d ON e.dst=d.id
                   WHERE e.src=? AND (d.released OR ?) ORDER BY d.id""",(r['id'],staff))
    direct=[json.loads(d) for k,d in data if k=='Evidence']
    if direct:
        r['details']['Evidence by publisher']=dict(sorted(Counter(d['origin'] for d in direct).items()))
        r['details']['Evidence by tier']=dict(sorted(Counter(d['details'].get('Tier','Unclassified') for d in direct).items()))
        r['details']['Evidential scope']='Direct citations only. Publishers can share the same underlying source.'
    if r['kind']=='Commitment':
        deadline=r['details'].get('Applicable deadline','')
        try:
            target=date.fromisoformat(deadline)
        except (ValueError,TypeError):
            return
        days=(target-date.fromisoformat(today())).days
        if r['status'] in ('Implemented','Reversed','Superseded'):
            timeline='Closed for this recorded test'
        elif days<0:
            timeline=f'Deadline passed {abs(days)} days ago. Check the latest substantive finding.'
        else:
            timeline=f'{days} days to the recorded test.'
        r['details']['Deadline check']=timeline
    elif r['kind']=='Forecast':
        if r['details']['Outcome']=='Unresolved':
            r['details']['Resolution window']='Review due' if r['next_review']<today() else 'Observation period open'
    elif r['kind']=='Indicator':
        r['details']['Check status']='Overdue' if r['next_review'] and r['next_review']<today() else 'Within the recorded review window'
    elif r['kind']=='Scenario':
        linked=db.execute("""SELECT d.title FROM (SELECT id,json_extract(data,'$.title') AS title FROM an_objects
                          WHERE kind='Indicator' AND status='Triggered' AND (released OR ?)) d
                          JOIN an_edges e ON d.id=e.dst WHERE e.src=?""",(staff,r['id']))
        r['details']['Triggered indicators cited directly']=[row[0] for row in linked] or ['No directly cited trigger has been marked as reached.']

def record(db,id,staff=False):
    r=_expand(db,_get(db,id,staff),staff)
    if r['kind'] not in ('Source','Document','Evidence','Archive'):
        _observations(db,r,staff)
    if staff and r['kind'] in ('Document','Evidence'):
        raw=db.execute('SELECT body FROM an_raw WHERE id=?',(id,)).fetchone()
        if raw and _english(raw[0]):
            r['details']['Source text for review only']=raw[0]
        elif raw:
            r['details']['Source text']='Original language retained in the protected archive. Consult the cited passage.'
    return r

def _outcome(db,key,staff):
    return db.execute("""SELECT status FROM an_objects JOIN an_edges ON src=id
                       WHERE dst=? AND kind='Review' AND status IN ('Yes','No','Indeterminate')
                       AND (released=1 OR ?)""",(key,staff)).fetchone()

def _score(r,outcome):
    p=r['details'].get('Probability')
    return round((float(p)-int(outcome=='Yes'))**2,10) if p is not None and outcome in ('Yes','No') else None

def performance(records):
    buckets={}
    scores=[]
    for r in records:
        score=r['details'].get('Brier score')
        if score is None or r['details'].get('Parent'):
            continue
        p=float(r['details']['Probability'])
        from calibration import band_index
        band=band_index(p)
        group=buckets.setdefault(band,[0,0,0])
        group[0]+=1
        group[1]+=p
        group[2]+=int(r['details']['Outcome']=='Yes')
        scores.append(score)
    return {'eligible':len(scores),'excluded':len(records)-len(scores),
            'mean_brier':round(sum(scores)/len(scores),6) if scores else None,
            'calibration':[{'band':f'{b*10}–{b*10+10}%','count':n,'mean_probability':round(p/n,5),
                            'event_rate':round(y/n,5)} for b,(n,p,y) in sorted(buckets.items())]}

def instrument(db,number,staff=False,q='',offset=0):
    number=int(number)
    if number not in range(1,21):
        raise ValueError('Unknown instrument.')
    title,kinds,method,indicators,limits,related=TOOLS[number-1]
    kinds=kinds.split('|')
    params=kinds+[int(staff)]
    sql=' FROM an_objects WHERE kind IN ('+','.join('?'*len(kinds))+') AND (released=1 OR ?)'
    for word in str(q or '')[:180].lower().split()[:10]:
        sql+=' AND instr(lower(data),?)>0'
        params.append(word)
    total=db.execute('SELECT count(*)'+sql,params).fetchone()[0]
    offset=max(0,int(offset))
    data=db.execute('SELECT data'+sql+' ORDER BY at DESC,id LIMIT ? OFFSET ?',params+([-1,0] if number==11 else [100,offset]))
    rows=[_expand(db,json.loads(x[0]),staff) for x in data]
    if number==7:
        chart=Counter(r['details'].get('Likelihood','Unassessed')+' / '+r['details'].get('Impact','Unassessed') for r in rows)
    elif number==8:
        chart=Counter('Overdue review' if r['next_review'] and r['next_review']<today() else r['status'] for r in rows)
    elif number==13:
        chart=Counter(r['details'].get('Event date','Undated')[:7] for r in rows)
    elif number in (10,11):
        chart=Counter(r['details']['Outcome'] for r in rows)
    else:
        chart=dict(db.execute('SELECT status,count(*)'+sql+' GROUP BY status ORDER BY status',params))
    result=dict(title=title,method=method,indicators=indicators,limitations=limits,
                related=related,total=total,rows=rows,chart=dict(chart))
    if number==11:
        stats=performance(rows)
        result['performance']=stats
        result['rows']=rows[offset:offset+100]
        if not stats['eligible']:
            result['method']+=' Insufficient evidence. No quantified original forecasts in this selection have a verified binary outcome.'
        else:
            result['method']+=f" Mean Brier score {stats['mean_brier']} across {stats['eligible']} forecasts. Excluded {stats['excluded']}."
            for b in stats['calibration']:
                result['method']+=f" {b['band']} (n={b['count']}), mean {b['mean_probability']}, observed {b['event_rate']}."
    if not rows:
        result['method']+=' Insufficient evidence. No matching records are available for this selection.'
    return result

def dashboard(db):
    now=today()
    def n(condition,*args):
        return db.execute('SELECT count(*) FROM an_objects WHERE '+condition,args).fetchone()[0]
    return {'Documents':n("kind='Document'"),'New documents today':n("kind='Document' AND status!='Pending review' AND json_extract(data,'$.created')=?",now),
            'Reviewed documents':n("kind='Document' AND status IN ('Reviewed','Analysed')"),
            'Analysed source entries (including excerpts)':n("kind='Document' AND status='Analysed'"),
            'Evidence in use':n("""kind='Evidence' AND id IN (
                SELECT e.dst FROM an_edges e JOIN an_objects a ON a.id=e.src
                WHERE a.kind NOT IN ('Proposal','Source','Archive','Document','Evidence')
                AND (a.released=1 OR a.id LIKE 'PR-%' OR a.id LIKE 'BG-%'))"""),
            'Independent cross-checks recorded':n("kind='Evidence' AND status='Corroborated'"),
            'Unverified archive entries':n("kind='Archive'"),'References awaiting review':n("kind='Document' AND status='Pending review'"),
            'Private pilot dossiers':n("kind='Commitment' AND id LIKE 'BG-%'"),
            'Pending decisions':n("kind='Proposal' AND status='Pending review'"),
            'Revised assessments':n("kind IN ('Position','Performance','Legal','Risk') AND v>1 AND json_extract(data,'$.last_change')>json_extract(data,'$.created')"),
            'Revised risks':n("kind='Risk' AND v>1 AND json_extract(data,'$.last_change')>json_extract(data,'$.created')"),
            'Reviews within seven days':n("review BETWEEN ? AND ?",now,due(now,'7 days')),
            'Overdue checks':n("review!='' AND review<?",now),
            'Overdue commitments':n("""kind='Commitment' AND status NOT IN ('Implemented','Superseded','Reversed')
              AND json_extract(data,'$.details."Applicable deadline"') GLOB '????-??-??'
              AND json_extract(data,'$.details."Applicable deadline"')<?""",now),
            'Forecasts awaiting resolution':n("""kind='Forecast' AND review<? AND id NOT IN
              (SELECT dst FROM an_edges e JOIN an_objects r ON r.id=e.src WHERE r.kind='Review'
              AND r.status IN ('Yes','No','Indeterminate'))""",now)}

def forms(db,role):
    if role not in ROLES:
        return []
    forms=[]
    def add(label,action,hint,**fields):
        forms.append(dict(label=label,action=action,hint=hint,fields=fields,defaults={}))
    add('Register evidence','ingest','Paste a lawful source passage and a matching excerpt. Use the ID of an existing assessment, or NEW for an independent citation. Enter a reviewed English paraphrase. The proposal stays internal until editorial review.',
        publisher='text',title='text',url='url',publication_date='date',tier=TIERS,passage='textarea',
        excerpt='textarea',locator='text',finding='textarea',target_id='text',
        relevance='textarea',effect=['Review for change','No change','Contradiction'],optional_second_evidence_id='text')
    add('Open an analytical file','create','Cite approved evidence IDs separated by spaces. For an event or decision enter its date. Add named fields as one label and value per line, separated by an equals sign.',
        kind=sorted(set(KINDS)-{'Archive','Evidence','Source','Document','Forecast','Commitment','Proposal','Review'}),
        title='text',summary='textarea',area=AREAS,status='text',confidence=CONFIDENCE,evidence_ids='text',
        optional_event_date='date',optional_details='textarea',next_review='date')
    add('Open a commitment dossier','commit','Fill in all fields. Give explicit reasons for unknown facts. Enter YYYY-MM-DD or explain why no precise deadline applies.',
        title='text',status=STATES,confidence=CONFIDENCE,evidence_ids='text',next_review='date',
        **{field.lower().replace(' ','_'):'textarea' for field in FIELDS})
    add('Register a forecast','predict','Use a probability from 0 to 1 only when the evidence and method justify it. The original is immutable. A revision requires a new forecast with a parent ID.',
        question='text',horizon=HORIZONS,yes='textarea',no='textarea',reason='textarea',alternative='textarea',
        indicators='textarea',revision_test='textarea',evidence_ids='text',optional_probability='text',
        optional_parent_id='text',confidence=CONFIDENCE)
    if role in ROLES[1:]:
        add('Release a file to subscribers','release','Review the full draft and its references first. This makes its contents visible to all subscribers.',record_id='text',reason='textarea')
        add('Decide an evidence proposal','decide','Check the original and the independence of any second source. An accepted English finding inherits the visibility of the target. For a change enter a revised summary. Amend details using one field=value per line.',
            proposal_id='text',decision=['Keep assessment','Apply change','Approve citation','Reject'],
            reason='textarea',optional_verification=['','Corroborated','Disputed'],optional_summary='textarea',optional_status='text',optional_confidence=['']+CONFIDENCE,
            optional_details='textarea',optional_next_review='date')
        add('Resolve a forecast','resolve','Use a new approved evidence ID documenting the observed outcome after the cut-off.',forecast_id='text',outcome=['Yes','No','Indeterminate'],evidence_ids='text',reason='textarea')
    return forms

def _parse(text):
    details={}
    for line in text.splitlines():
        if line.strip():
            key,sep,value=line.partition('=')
            if not sep or not key.strip() or not value.strip() or len(key)>100:
                raise ValueError('Enter one field=value pair per line.')
            details[key.strip()]=value.strip()
    return details

def _validate(r):
    d=r['details']
    if r['kind']=='Commitment':
        if r['status'] not in STATES or not all(d.get(f) for f in FIELDS):
            raise ValueError('Check the commitment classification and dossier fields.')
    if r['kind']=='Risk' and not all(d.get(f) for f in ['Likelihood','Impact','Trend','Trigger']):
        raise ValueError('Risk details require Likelihood, Impact, Trend and Trigger.')
    if r['kind']=='Indicator' and not all(d.get(f) for f in ['Trigger','Observation']):
        raise ValueError('Indicator details require Trigger and Observation.')
    if r['kind']=='Scenario' and not all(d.get(f) for f in ['Trigger','Alternative']):
        raise ValueError('Scenario details require Trigger and Alternative.')
    if r['kind']=='Legal' and d.get('Framework') not in SYSTEMS:
        raise ValueError('Choose a Framework from '+', '.join(SYSTEMS)+'.')
    if r['kind'] in ('Event','Decision'):
        date.fromisoformat(d.get('Event date',''))

def _action(db,p,role,email,selected=None):
    when=today()
    options={x['action']:x['fields'] for x in forms(db,role)}
    a=p.get('action')
    if not isinstance(a,str) or a not in options:
        raise ValueError('This action is unavailable for your role.')
    fields={}
    for key,kind in options[a].items():
        value=p.get(key,'')
        if not isinstance(value,str):
            raise ValueError('Use text fields.')
        value=value.strip()
        if not value and not key.startswith('optional_'):
            raise ValueError('A required field is empty. Check '+key.replace('_',' ')+'.')
        if value and isinstance(kind,list) and value not in kind:
            raise ValueError('Select a listed option.')
        if value and kind=='date':
            value=date.fromisoformat(value).isoformat()
        if value and kind=='url' and not _url(value):
            raise ValueError('Use an HTTP or HTTPS source location.')
        if len(value)>(80000 if key=='passage' else 5000) or (key not in ('passage','excerpt') and not _english(value)):
            raise ValueError('Use British English and keep each entry within its length limit.')
        fields[key]=value
    p=fields
    review=p.get('next_review') or p.get('optional_next_review')
    if review and review<when:
        raise ValueError('The next review cannot be in the past.')
    def evidence(ids):
        selected=list(dict.fromkeys(ids.replace(',',' ').split()))
        if not selected or len(selected)>30:
            raise ValueError('Supply between one and thirty evidence references.')
        for key in selected:
            if _get(db,key)['kind']!='Evidence':
                raise ValueError('Only approved evidence IDs are eligible.')
        return selected
    def add(kind,title,summary,status,links,details,*,url='',released=False,review='',confidence='Moderate',origin='Research desk'):
        r=_base(_id(kind),kind,title,summary,status,links,confidence,details,url,origin,when,review,released)
        _validate(r)
        _write(db,r,email,'Registration')
        return r['id']
    def revise(old,reason,**changes):
        update={**old,**changes}
        _validate(update)
        _write(db,update,email,reason,previous=old)
    if a=='ingest':
        target=(_get(db,p['target_id'],True) if p['target_id']!='NEW' else
                dict(id='NEW',kind='Evidence citation',title='a new citation',released=True,version=0))
        if not target['released'] and not target['id'].startswith(('BG-','PR-')):
            raise ValueError('Only released or private pilot files are eligible.')
        if target['kind'] in ('Forecast','Archive','Source','Document','Evidence','Proposal','Review'):
            raise ValueError('Select a released assessment, commitment, risk, indicator or other analytical file.')
        if p['publication_date']>when or p['excerpt'] not in p['passage']:
            raise ValueError('Check the publication date and provide an exact extract from the passage.')
        other=evidence(p['optional_second_evidence_id']) if p['optional_second_evidence_id'] else []
        fingerprint=_fingerprint(' '.join(p['passage'].split()))
        existing=db.execute('SELECT id FROM an_raw WHERE digest=? ORDER BY id LIMIT 1',(fingerprint,)).fetchone()
        doc=None
        if existing:
            # Capture syndication separately without treating a repeat as independent confirmation.
            for row in db.execute('SELECT id,body FROM an_raw WHERE digest=?',(fingerprint,)):
                existing_doc=_get(db,row[0],True)
                if (row[1]==p['passage'] and existing_doc['url']==p['url'] and existing_doc['title']==p['title']
                    and existing_doc['origin']==p['publisher'] and
                    existing_doc['details'].get('Publication date')==p['publication_date']):
                    doc=row[0]
                    break
        if not doc:
            source=add('Source',p['publisher'],p['tier'],'Registered',[],{'Tier':p['tier']},url=p['url'])
            doc=add('Document',p['title'],'Source passage held for inspection. Completeness unverified.',
                    'Retrieved',[source],{'Publication date':p['publication_date'],'Passage fingerprint':fingerprint,
                    'Text match':existing[0] if existing else 'No exact match'},url=p['url'],origin=p['publisher'])
            db.execute('INSERT INTO an_raw VALUES(?,?,?)',(doc,fingerprint,p['passage']))
        signature=_fingerprint(_json([doc,p['excerpt'],target['id'],*(selected or ())]))
        old=db.execute("""SELECT id FROM an_objects WHERE kind='Proposal'
                     AND json_extract(data,'$.details.Fingerprint')=?""",(signature,)).fetchone()
        if old:
            return old[0],'This passage has already been referred to this file.'
        proof=add('Evidence',p['title'],p['finding'],'Evidence extracted',[doc],
                  {'Tier':p['tier'],'Locator':p['locator'],'Publication date':p['publication_date'],
                   'Extract digest':_fingerprint(p['excerpt'])},url=p['url'],origin=p['publisher'])
        db.execute('INSERT INTO an_raw VALUES(?,?,?)',(proof,_fingerprint('extract:'+p['excerpt']),p['excerpt']))
        check='Review independence and scope' if other else 'No separate evidence supplied'
        if existing:
            check+=' · duplicate passage detected'
        affected=[i for i,t in enumerate(TOOLS,1) if target['kind'] in t[1].split('|')]
        key=add('Proposal','Review '+target['title'],p['relevance'],'Pending review',[proof]+([target['id']] if target['id']!='NEW' else [])+other,
                {'Target':target['id'],'Version':target['version'],'Evidence':proof,'Selected passage':selected,'Fingerprint':signature,
                 'Corroboration':check,'Other evidence':other,'Affected instruments':affected,
                 'Impact screen':{dim:p['effect'] if dim.lower() in p['relevance'].lower() or dim==target['kind']
                                  else 'Review required' for dim in DIMENSIONS},
                 'Proposed disposition':p['effect']},review=when,confidence='Insufficient evidence')
        return key,'Evidence queued for editorial review.'
    if a=='decide':
        proposal=_get(db,p['proposal_id'],True)
        d=proposal['details']
        if proposal['kind']!='Proposal' or proposal['status']!='Pending review':
            raise ValueError('Select an open evidence proposal.')
        reason=p['reason']
        choice=p['decision']
        if choice!='Reject':
            if d.get('Selected passage'):
                author=db.execute('SELECT author FROM an_history WHERE id=? AND v=1',(proposal['id'],)).fetchone()[0]
                origin=db.execute('SELECT actor FROM lab_source WHERE id=?',(d['Selected passage'][0],)).fetchone()
                if not origin or email in (author,origin[0]):
                    raise ValueError('A separate editor must check a lab submission.')
            if db.execute('SELECT 1 FROM lab_exception WHERE proposal=?',(proposal['id'],)).fetchone():
                raise ValueError('This legacy submission has an unresolved passage. Resubmit a specific extract.')
            if (choice=='Approve citation')!=(d['Target']=='NEW'):
                raise ValueError('Approve citation applies only to stand-alone evidence.')
            target=_get(db,d['Target'],True) if d['Target']!='NEW' else {'released':True,'links':[],'next_review':''}
            proof=_get(db,d['Evidence'],True)
            doc=_get(db,proof['links'][0],True)
            supporting=[_get(db,k) for k in d['Other evidence']]
            if p['optional_verification']=='Corroborated':
                if not any(other['origin'].lower()!=proof['origin'].lower() and other['url']!=proof['url']
                           and other['details'].get('Extract digest')!=proof['details']['Extract digest']
                           for other in supporting):
                    raise ValueError('Corroboration requires a distinct publication and publisher.')
                if doc['details']['Text match']!='No exact match':
                    raise ValueError('A duplicate passage cannot establish independent corroboration.')
            changes=dict(last_checked=when,last_evidence=when,links=target['links']+[proof['id']],
                         next_review=review or target['next_review'])
            if choice=='Apply change':
                if target['version']!=d['Version']:
                    raise ValueError('Another review changed this file. Reassess the new version before changing it.')
                if not p['optional_summary']:
                    raise ValueError('Supply the revised assessment and reasons.')
                revised=dict(summary=p['optional_summary'],status=p['optional_status'] or target['status'],
                             confidence=p['optional_confidence'] or target['confidence'],
                             details={**target['details'],**_parse(p['optional_details'])})
                if all(target[name]==value for name,value in revised.items()):
                    raise ValueError('No material change. Use Keep assessment.')
                changes.update(revised,last_change=when)
            if choice!='Approve citation':
                revise(target,reason,**changes)
            proof_status='Reviewed' if choice=='Approve citation' else 'Used in assessment'
            revise(proof,reason,released=target['released'],status=p['optional_verification'] or proof_status,
                   links=proof['links']+d['Other evidence'],last_checked=when)
            revise(doc,reason,status='Analysed',last_checked=when)
        revise(proposal,reason,status=choice,details={**d,'Rationale':reason},next_review='',last_checked=when)
        return proposal['id'],'Decision recorded for evidence '+d['Evidence']+'.'
    if a=='release':
        old=_get(db,p['record_id'],True)
        if old['released'] or old['id'].startswith(('BG-','PR-')) or old['kind'] in ('Archive','Source','Document','Evidence','Proposal','Review'):
            raise ValueError('Only unpublished analytical files are eligible.')
        for link in old['links']:
            _get(db,link)
        revise(old,p['reason'],released=True)
        return old['id'],'Released to subscribers.'
    links=evidence(p['evidence_ids'])
    if a=='resolve':
        f=_get(db,p['forecast_id'])
        if f['kind']!='Forecast' or _outcome(db,f['id'],True) or f['next_review']>=when:
            raise ValueError('The forecast must be open and its cut-off day must have passed.')
        if not any(_get(db,e)['details'].get('Publication date','')>=f['created'] for e in links):
            raise ValueError('Supply evidence published during or after the forecast window.')
        key=add('Review',f['title'],p['reason'],p['outcome'],[f['id']]+links,
                {'Forecast':f['id'],'Brier score':_score(f,p['outcome'])},released=True)
        return key,'Forecast outcome registered.'
    confidence=p['confidence']
    if a=='predict':
        prob=p['optional_probability']
        if prob and not 0<=float(prob)<=1:
            raise ValueError('Probability must lie between 0 and 1.')
        parent=p['optional_parent_id']
        if parent:
            if _get(db,parent)['kind']!='Forecast':
                raise ValueError('Choose a forecast as parent.')
            links.append(parent)
        key=add('Forecast',p['question'],p['reason'],'Open',links,
                {'Horizon':p['horizon'],'Yes':p['yes'],'No':p['no'],'Alternative':p['alternative'],
                 'Indicators':p['indicators'],'Revision test':p['revision_test'],'Parent':parent,
                 'Probability':float(prob) if prob else None},confidence=confidence,review=due(when,p['horizon']))
    elif a=='commit':
        details={f:p[f.lower().replace(' ','_')] for f in FIELDS}
        key=add('Commitment',p['title'],details['English analytical formulation'],p['status'],links,details,
                confidence=confidence,review=review)
    else:
        d={**_parse(p['optional_details']),'Research area':p['area']}
        if p['optional_event_date']:
            d['Event date']=p['optional_event_date']
        key=add(p['kind'],p['title'],p['summary'],p['status'],links,d,confidence=confidence,review=review)
    return key,'Draft registered for editorial review.'

def action(db,payload,role,email,*,selected=None):
    if not isinstance(payload,dict):
        raise ValueError('Use a form object.')
    if not db.in_transaction:
        db.execute('BEGIN IMMEDIATE')
    db.execute('SAVEPOINT analytical_action')
    try:
        key,message=_action(db,payload,role,email,selected)
        if payload['action']=='ingest':
            import lab
            lab.refer(db,key,email,selected)
        db.execute('RELEASE analytical_action')
        return {'id':key,'message':message+' '+key}
    except Exception:
        db.execute('ROLLBACK TO analytical_action')
        db.execute('RELEASE analytical_action')
        raise

