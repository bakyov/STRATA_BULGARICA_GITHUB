"""Canonical national risk register; preserves legacy compatibility and unknown states."""
import json
from pathlib import Path
from datetime import date
from monitors import LIKELIHOOD_BAND, signals, analysis_signals, analysis_links, merge_signals, for_risk
from intel import source_grade, fact_grade

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def verified_signal_rows(m):
    """Expose factual revisions only after a two-pass, quoted-source review.

    Candidate snippets remain available in context_candidates, but only facts
    recorded with the reviewed source and actual event date enter instruments.
    """
    sources={s.get('id'):s.get('url') for s in m.get('sources',[])}
    results=[]
    for review in m.get('evidence_reviews',[]):
        if (review.get('method')!='two_pass_ai_source_review'
                or not review.get('anchor_sha256') or not review.get('analysis_id')
                or not review.get('source_url') or not review.get('event_date')):
            continue
        for fact in m.get('facts',[]):
            refs=fact.get('sources') or [fact.get('source')]
            if (fact.get('date')!=review['event_date']
                    or review['source_url'] not in {sources.get(sid) for sid in refs}):
                continue
            results.append(dict(date=review['event_date'],title=fact['text'],
                url=review['source_url'],analysis_id=review['analysis_id'],
                origin='Двуетапно проверен първоизточник',
                evidence_status='verified_primary'))
    return merge_signals(results)


def integrate(root, analysis, intel, tools):
    root=Path(root)
    paths=[root/'site/thematic-assessments.json',root/'engine/legacy-strategic-topics.json',root/'engine/national_risk_model.json']
    if not all(p.is_file() for p in paths):
        return
    dossiers,cfg,model=map(load,paths)
    topics={t['id']:t for t in cfg['topics']}
    cases={c['id']:c for c in dossiers['cases']}
    specs=model['risks']
    priority_ids=model.get('priority_ids',[])
    if len(priority_ids)<10 or len(set(priority_ids))!=len(priority_ids):
        raise ValueError('Priority portfolio must contain at least ten unique risks')
    if set(topics)!=set(cases) or set(cases)!=set(specs):
        raise ValueError('National risk coverage mismatch')
    groups={g['id']:g['title'] for g in cfg['groups']}
    scales=analysis['scales']
    texts={1:'Без осезаеми последици за гражданите, обществото или държавата.',2:'Ограничени последици в отделен сектор или район.',3:'Съществени секторни, регионални или многосекторни последици.',4:'Значителни последици за живота, здравето, правата, икономиката, институциите или сигурността.',5:'Тежки системни последици за населението, държавността или критични услуги.'}
    for x in scales['impact']: x['text']=texts[x['level']]
    lk={x['level']:x for x in scales['likelihood']}
    im={x['level']:x for x in scales['impact']}
    icfg=load(root/'engine/intel.json')
    register=[]
    for m in analysis['monitors']:
        m=dict(m)
        ts=[t for t in topics.values() if m['id'] in t.get('monitors',[])]
        m.update(kind='event', assessment_status='existing', topic_ids=[t['id'] for t in ts], group_ids=sorted({t['group'] for t in ts}), directions=sorted({v for t in ts for v in t['directions']}))
        register.append(m)
    items=[]
    for file,key,origin in [('pro.json','documents','Официален документ'),('command.json','records','Индексиран запис')]:
        p=root/'site/data'/file
        if p.is_file():items.extend(dict(x,origin=origin) for x in load(p).get(key,[]))
    linked=analysis_signals(root)
    all_links=analysis_links(root)
    today=max(analysis['asof'],date.today().isoformat()) if analysis.get('asof') else date.today().isoformat()
    forecasts={}
    for id,c in cases.items():
        spec=specs[id];t=topics[id];l=spec['likelihood'];impact=spec['impact'];band=LIKELIHOOD_BAND.get(l)
        if (l is not None and l not in lk) or impact not in im:raise ValueError(id+': invalid rating')
        for k in ('event_end','resolve_by'):date.fromisoformat(spec[k])
        if spec['resolve_by']<spec['event_end'] or not spec['criteria'] or not spec['rationale']:raise ValueError(id+': invalid forecast')
        srcids=list(dict.fromkeys(c['source_ids']+[spec['resolution_source']]))
        sources=[dict(id=k,title=dossiers['sources'][k]['name'],url=dossiers['sources'][k]['url'],period=dossiers['sources'][k]['period']) for k in srcids]
        byid={s['id']:s for s in sources}
        for s in sources:s['grade'],s['grade_label']=source_grade(s['url'],icfg['source_classes'])
        facts=[dict(text=f['text'],sources=f['source_ids'],date=f.get('date')) for f in c['facts']]
        if spec.get('baseline'):facts.append(dict(text=spec['baseline'],sources=[spec['resolution_source']],date=None))
        for f in facts:f['grade']=fact_grade(f,byid,icfg['source_classes'])
        indicators=[dict(text=i['text'],status=i['status'] if i.get('status') in ('observed','partial','not_observed') and i.get('source_ids') else 'unknown',direction='watch',note=i.get('note','Изисква съпоставима серия и проверка.'),observed_at=i.get('observed_at'),source_ids=i.get('source_ids',[])) for i in c['indicators']]
        if spec.get('baseline'):indicators.insert(0,dict(text='Изходно наблюдение',status='observed',direction='watch',note=spec['baseline']))
        scenarios=[dict(id='nat-'+id+'-'+s['type'],name=s['title'],type=s['type'],text=s['condition'],likelihood=None,trigger=s['condition'],risk_id='nat-'+id) for s in c['scenarios']]
        f=dict(id=spec['forecast_id'],question=spec['question'],event_end=spec['event_end'],resolve_by=spec['resolve_by'],criteria=spec['criteria'],resolution_source=byid[spec['resolution_source']]['url'],resolution_source_title=byid[spec['resolution_source']]['title'],likelihood=l,probability_band=lk[l]['range'] if l else None,assessment_status='expert_provisional' if l else 'pending',rationale=spec['rationale'],outcome=None,risk_ids=[])
        if f['id'] in forecasts:
            if forecasts[f['id']]['question']!=f['question'] or forecasts[f['id']]['likelihood']!=l:raise ValueError('Shared forecast inconsistent')
            f=forecasts[f['id']]
        else:forecasts[f['id']]=f
        f['risk_ids'].append('nat-'+id)
        m=dict(id='nat-'+id,title=c['risk'],short=t['title'],area=groups[t['group']],group_ids=[t['group']],topic_ids=[id],directions=t['directions'],kind='national',question=spec['question'],judgment=c['analysis'],implications=c['implications'],horizon=c['horizon'],updated=c['asof'],likelihood=l,band=band,likelihood_term=lk[l]['term'] if l else 'Неоценена',likelihood_range=lk[l]['range'] if l else None,impact=impact,impact_term=im[impact]['term'],impact_basis=spec['impact_basis'],score=band*impact if band else None,confidence='умерена' if l else 'ниска',trend=None,assessment_status=f['assessment_status'],assessment_basis=spec['rationale'],facts=facts,sources=sources,indicators=indicators,scenarios=scenarios,forecast=f,forecast_text=c['forecast'],drivers=[c['analysis']],options=[c['response']],law={'text':'Правните последици зависят от конкретните факти и приложимите актове.','provisions':[],'recommendations':[]},entities=['BGR'],linked_monitors=c['linked_monitors'],keywords=t['terms'],signals=[],warning=None,stale=False)
        m['signals']=merge_signals(signals(m,items,today),for_risk(linked.get(m['id'],[]),m.get('keywords')),asof=today)
        m['linked_analysis_ids']=all_links.get(m['id'],[])
        m['linked_analyses']=len(m['linked_analysis_ids'])
        if m['score'] is not None:
            level=3 if m['score']>=12 else 2 if m['score']>=6 else 1
            m['warning']=dict(level=level,term=next(x['term'] for x in intel['warning_levels'] if x['level']==level),basis='baseline_only',pressure=None,relief=None)
        register.append(m)
    # Priority event forecasts use independently specified, auditable binary questions.
    # An event risk's broad likelihood is not the probability of its narrower event forecast.
    pcfg=load(root/'engine/priority_forecasts.json')
    if pcfg.get('schema')!='strata.priority-forecasts/1':
        raise ValueError('Invalid priority forecast schema')
    expected_events={rid for rid in priority_ids if not rid.startswith('nat-')}
    configured={row['risk_id'] for row in pcfg['forecasts']} | {row['risk_id'] for row in pcfg['links']}
    if configured!=expected_events or len(pcfg['forecasts'])+len(pcfg['links'])!=len(expected_events):
        raise ValueError('Priority event forecast coverage mismatch')
    risk_by_id={m['id']:m for m in register}
    for spec in pcfg['forecasts']:
        rid=spec['risk_id']
        if spec['id'] in forecasts or rid not in risk_by_id:
            raise ValueError('Priority forecast ID conflict: '+rid)
        if spec.get('likelihood') is not None or spec.get('probability_band') is not None:
            raise ValueError('Unsupported event forecast probability: '+rid)
        for key in ('event_end','resolve_by'):
            date.fromisoformat(spec[key])
        if spec['resolve_by']<spec['event_end'] or not all(spec.get(k) for k in ('question','criteria','resolution_source','rationale')):
            raise ValueError('Incomplete event forecast: '+rid)
        if not spec['resolution_source'].startswith('https://'):
            raise ValueError('Invalid event forecast source: '+rid)
        f=dict(spec,id=spec['id'],risk_ids=[rid],assessment_status='pending',
               outcome=None,national_priority=True,forecast_scope='narrower_event',
               evidence=[],evidence_analysis_ids=[],evidence_latest_date=None)
        forecasts[f['id']]=f
        risk_by_id[rid]['forecast']=f
        risk_by_id[rid]['forecast_scope']='narrower_event'
    for link in pcfg['links']:
        rid=link['risk_id']; fid=link['forecast_id']
        if rid not in risk_by_id or fid not in forecasts:
            raise ValueError('Invalid shared forecast link: '+rid)
        f=forecasts[fid]
        if rid in f['risk_ids']:
            raise ValueError('Duplicate forecast risk link: '+rid)
        f['risk_ids'].append(rid)
        risk_by_id[rid]['forecast']=f
        risk_by_id[rid]['forecast_scope']=link['relation']
    missing=set(priority_ids)-{m['id'] for m in register}
    if missing:raise ValueError('Unresolved priority risks: '+', '.join(sorted(missing)))
    # Distribute every relevant analyst-package context to downstream instruments.
    # This never adds evidence or updates a probability, warning level or outcome.
    package_path=root/'site/data/package-context.json'
    package_by_risk={}
    if package_path.is_file():
        package_data=load(package_path)
        if package_data.get('schema')!='strata.package-context/1':
            raise ValueError('Invalid analyst package context schema')
        known={m['id'] for m in register}
        for row in package_data['rows']:
            if row.get('status')!='unverified_context_only':
                raise ValueError('An analyst-package candidate was mislabelled as evidence')
            for rid in row['risk_ids']:
                if rid in known:
                    package_by_risk.setdefault(rid,[]).append({
                        'id':row['id'],'package':row['package'],'record_index':row['record_index'],
                        'record_type':row['record_type'],'date':row.get('date'),
                        'title':row['title'],'excerpt':row.get('excerpt'),
                        'source_url':row.get('source_url'),
                        'status':'unverified_context_only'})
    priority_set=set(priority_ids)
    for m in register:
        m['linked_analysis_ids']=all_links.get(m['id'],[])
        m['linked_analyses']=len(m['linked_analysis_ids'])
        if m.get('kind')=='national':
            ident=m['id'][4:]
            if m.get('likelihood') is not None:
                m['rating_asof']=specs[ident].get('rating_asof') or cases[ident].get('rating_asof') or m['updated']
            m['evidence_reviews']=cases[ident].get('evidence_reviews',[])
        m['verified_signals']=verified_signal_rows(m)
        m['analyst_package_context']=package_by_risk.get(m['id'],[])
        m['analyst_package_context_ids']=[x['id'] for x in m['analyst_package_context']]
        m['context_candidates']=m.get('signals',[])
        m['national_priority']=m['id'] in priority_set
        for s in m.get('scenarios',[]):
            s['national_priority']=m['national_priority']
    # Preserve the event/national distinction and existing forecast identities.
    for f in forecasts.values():
        f['national_priority']=any(rid in priority_set for rid in f['risk_ids'])
    register.sort(key=lambda m:(m['score'] is None,-(m['score'] or 0),m['title']))
    analysis['risk_register']=register
    analysis['asof']=max([analysis['asof']]+[m['updated'] for m in register if m.get('updated')])
    from forecast_lifecycle import overlay
    registry=root/'engine/forecast_registry.json'
    if registry.is_file():overlay(list(forecasts.values()),load(registry),date.today())
    # Each shared forecast receives the union of evidence for every associated risk.
    # Preserve the registered probability and outcome until a justified review revises them.
    by_risk={m['id']:m for m in register}
    for f in forecasts.values():
        rows=[]
        for rid in f['risk_ids']:
            rows.extend(by_risk[rid].get('verified_signals',[]))
        f['evidence']=merge_signals(rows)
        f['analyst_package_context_ids']=sorted({cid for rid in f['risk_ids']
            for cid in by_risk[rid].get('analyst_package_context_ids',[])})
        f['context_candidates']=merge_signals(*(by_risk[rid].get('context_candidates',[]) for rid in f['risk_ids']))
        f['evidence_analysis_ids']=sorted({r['analysis_id'] for r in f['evidence'] if r.get('analysis_id')})
        f['linked_analysis_ids']=sorted({aid for rid in f['risk_ids'] for aid in by_risk[rid].get('linked_analysis_ids',[])})
        f['evidence_latest_date']=max((r['date'] for r in f['evidence']),default=None)
    analysis['forecast_register']=list(forecasts.values())
    analysis['scenario_register']=[dict(s,risk_id=m['id'],national_priority=m['national_priority'],evidence_analysis_ids=sorted({r['analysis_id'] for r in m.get('verified_signals',[]) if r.get('analysis_id')}),linked_analysis_ids=m.get('linked_analysis_ids',[]),analyst_package_context_ids=m.get('analyst_package_context_ids',[]),assessment_date=m.get('updated')) for m in register for s in m['scenarios']]
    analysis['risk_model']=dict(priority_ids=priority_ids,asof=model['asof'],method=model['method'],count=len(register),scored=sum(m['score'] is not None for m in register),pending=sum(m['score'] is None for m in register))
    intel['risk_ids']=[m['id'] for m in register]
    intel['warnings']=[dict(risk_id=m['id'],national_priority=m['national_priority'],warning=m.get('warning'),indicators=m['indicators'],evidence=m.get('verified_signals',[]),context_candidates=m.get('context_candidates',[]),linked_analyses=m.get('linked_analyses',0),linked_analysis_ids=m.get('linked_analysis_ids',[]),analyst_package_context_ids=m.get('analyst_package_context_ids',[]),assessment_date=m.get('updated')) for m in register]
    tools['risk_ids']=[m['id'] for m in register]
    tools['scenario_register']=analysis['scenario_register']
    tools['forecast_register']=analysis['forecast_register']
