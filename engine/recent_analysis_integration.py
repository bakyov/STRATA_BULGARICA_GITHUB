"""Rolling 24-hour analytical assimilation registry: no AI calls, no fabricated scores.

Every mass document/synthesis with exact analysed_at within the window and every
strategic entry with exact timestamp is accounted for. Day-only strategic
records are included as date-granularity candidates, explicitly marked as such.
Routing provides potential instrument destinations, not independently verified
risk evidence; unlinked records are retained, never silently dropped.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

def read(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default

def stamp(value):
    if not isinstance(value, str) or 'T' not in value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except ValueError:
        return None

def build(root, analysis, now=None, intel=None, tools=None):
    root=Path(root)
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError('UTC timestamp required')
    cutoff=now-timedelta(hours=24)
    folder=root/'site/data'
    mass=read(folder/'mass/index.json',{})
    strategic=read(folder/'analyses/index.json',{})
    routing=read(folder/'analysis-routing.json',{})
    routes={r['id']:r for r in routing.get('rows',[]) if isinstance(r,dict) and r.get('id')}
    manual=read(root/'engine/manual_analytical_integrations.json',{})
    manual_risks={}
    for item in manual.get('entries', []):
        manual_risks.setdefault(item['analysis_id'],set()).update(item.get('risk_ids', []))
    selected={}
    def add(entry, origin):
        ident=entry.get('id')
        if not isinstance(ident,str) or not ident:
            return
        analysed=stamp(entry.get('analysed_at')) or stamp(entry.get('created_at'))
        day=entry.get('date')
        if analysed:
            if not cutoff<=analysed<=now:
                return
            temporal='exact_24h'
        elif origin=='strategic' and day in {now.date().isoformat(), cutoff.date().isoformat()}:
            temporal='date_only_unconfirmed_24h'
        else:
            return
        route=routes.get(ident,{})
        curated=manual_risks.get(ident,set())
        risks=sorted(set(route.get('risks') or []) | curated)
        forecasts=sorted(set(route.get('forecast_ids') or []) | {f['id'] for f in analysis.get('forecast_register',[]) if curated.intersection(f.get('risk_ids',[]))})
        scenarios=sorted(set(route.get('scenario_ids') or []) | {s['id'] for s in analysis.get('scenario_register',[]) if s.get('risk_id') in curated and s.get('id')})
        warnings=sorted(set(route.get('warning_risk_ids') or []) | {w['risk_id'] for w in (intel or {}).get('warnings',[]) if w.get('risk_id') in curated})
        selected[ident]={
            'id':ident,'kind':entry.get('mass_type') or origin,
            'analysed_at':analysed.isoformat() if analysed else None,
            'date':day,'temporal_precision':temporal,
            'availability':entry.get('availability'),
            'entities':entry.get('entities') or ([entry['entity']] if entry.get('entity') else []),
            'topics':route.get('topics') or entry.get('topics') or [],
            'risk_candidates':risks,'forecast_context_ids':forecasts,
            'scenario_context_ids':scenarios,'warning_context_ids':warnings,
            'review_pending':route.get('review_pending') or [],
            'state':'candidate_context_not_verified_risk_change',
        }
    for e in mass.get('entries',[]):
        add(e,'mass')
    for e in strategic.get('entries',[]):
        if e.get('availability')=='analysis':
            add(e,'strategic')
    rows=sorted(selected.values(),key=lambda x:(x.get('analysed_at') or x['date'] or '',x['id']),reverse=True)
    risk_map={}
    for item in rows:
        for rid in item['risk_candidates']:
            risk_map.setdefault(rid,[]).append(item['id'])
    for risk in analysis.get('risk_register',[]):
        ids=risk_map.get(risk['id'],[])
        if ids:
            risk['recent_24h_analysis_candidates']={
                'count':len(ids),'analysis_ids':ids,
                'status':'routing_candidates_only_no_automatic_warning_or_probability_change'
            }
    def attach(register, field, key='id'):
        mapping={}
        for item in rows:
            for ident in item[field]:
                mapping.setdefault(ident, []).append(item['id'])
        for obj in register or []:
            ids=mapping.get(obj.get(key), [])
            obj['recent_24h_analysis_candidates']={
                'count':len(ids),'analysis_ids':ids,
                'status':'candidate_context_not_verified_risk_change'
            }
        return {k:len(v) for k,v in sorted(mapping.items())}
    for key in ('risk_register','monitors'):
        attach(analysis.get(key), 'risk_candidates')
    forecast_counts=attach(analysis.get('forecast_register'), 'forecast_context_ids')
    scenario_counts=attach(analysis.get('scenario_register'), 'scenario_context_ids')
    warning_counts=attach((intel or {}).get('warnings'), 'warning_context_ids', 'risk_id')
    attach((tools or {}).get('forecast_register'), 'forecast_context_ids')
    attach((tools or {}).get('scenario_register'), 'scenario_context_ids')
    summary={
        'schema':'strata.recent-analytical-assimilation/1',
        'generated_at':now.isoformat(),
        'window_start':cutoff.isoformat(),
        'window_end':now.isoformat(),
        'entries_total':len(rows),
        'exact_24h':sum(r['temporal_precision']=='exact_24h' for r in rows),
        'date_only_unconfirmed':sum(r['temporal_precision']!='exact_24h' for r in rows),
        'documents':sum(r['kind']=='document' for r in rows),
        'syntheses':sum(r['kind']=='synthesis' for r in rows),
        'strategic':sum(r['kind']=='strategic' for r in rows),
        'risk_linked':sum(bool(r['risk_candidates']) for r in rows),
        'unlinked':sum(not r['risk_candidates'] for r in rows),
        'review_pending':sum(bool(r['review_pending']) for r in rows),
        'candidate_links_by_forecast':forecast_counts,
        'candidate_links_by_scenario':scenario_counts,
        'candidate_links_by_warning':warning_counts,
        'candidate_links_by_risk':{k:len(v) for k,v in sorted(risk_map.items())},
        'method':'All records kept; routing links are candidate context. No risk, warning, scenario likelihood or forecast probability changes without evidence review.',
        'entries':rows
    }
    target=folder/'recent-analytical-assimilation.json'
    target.write_text(json.dumps(summary,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8')
    analysis['recent_24h_assimilation']={k:v for k,v in summary.items() if k!='entries'}
    return summary
