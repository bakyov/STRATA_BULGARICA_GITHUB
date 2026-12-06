"""Read-only validation of version-bound analytical contributions.

Run: python engine/analytical_contributions.py
No network, no language model, no mutation of the analytical engine or risk register.
A rejected/stale candidate is excluded from the result, never applied to an assessment.
"""
import argparse
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 'strata.analytical-contributions/1'
MODULES = frozenset(('monitor','risk','riskmatrix','intel','horizon','decide',
                     'keyfindings','developments','treaties','entity','topic','briefs'))
KINDS = frozenset(('context','legal_context','monitoring_question','calendar_question',
                   'scenario_condition','strategic_opportunity'))
ID = re.compile(r'[a-f0-9]{16}\Z')
SOURCE_ID = re.compile(r'[a-f0-9]{24}\Z')

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def valid_date(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False

def unique_strings(value):
    return (isinstance(value,list) and bool(value)
            and all(isinstance(s,str) and s.strip() for s in value)
            and len(set(value))==len(value))

def valid_source(source):
    try:
        url=urlsplit(source.get('url',''))
        return (url.scheme=='https' and bool(url.hostname) and not url.username
                and not url.password and bool(source.get('title')))
    except (ValueError,TypeError):
        return False

def check_candidate(c, entries, risks, data):
    if not isinstance(c,dict):
        return 'invalid_record'
    aid=c.get('analysis_id')
    if not isinstance(aid,str) or not ID.fullmatch(aid) or c.get('id')!='contribution-'+aid:
        return 'invalid_id'
    if c.get('status')!='candidate' or c.get('assessment_change') is not False:
        return 'not_readonly_candidate'
    if any(not isinstance(c.get(k),str) or not c[k].strip()
           for k in ('title','anchor','question','criterion','limitation')):
        return 'missing_context'
    if not isinstance(c.get('kind'),str) or c['kind'] not in KINDS:
        return 'invalid_kind'
    if not unique_strings(c.get('risk_ids')) or not set(c['risk_ids'])<=risks:
        return 'unknown_risk'
    if not unique_strings(c.get('modules')) or not set(c['modules'])<=MODULES:
        return 'unknown_module'
    if c.get('deadline') is not None and not valid_date(c['deadline']):
        return 'invalid_deadline'
    if c['kind'] in ('monitoring_question','calendar_question') and c.get('deadline') is None:
        return 'missing_deadline'
    if not unique_strings(c.get('source_ids')) or not all(SOURCE_ID.fullmatch(s) for s in c['source_ids']):
        return 'invalid_sources'
    entry=entries.get(aid)
    if not entry or entry.get('availability')!='analysis':
        return 'not_published'
    file=c.get('analysis_file')
    if not isinstance(file,str) or not re.fullmatch(aid+r'-[a-f0-9]{64}\.json',file):
        return 'invalid_revision'
    if file!=entry.get('file'):
        return 'stale_revision'
    if not set(c['source_ids'])<=set(entry.get('source_ids',[])):
        return 'source_not_indexed'
    try:
        detail=read(data/'analyses'/file)
    except (OSError,ValueError):
        return 'detail_unavailable'
    if detail.get('id')!=aid or detail.get('availability')!='analysis':
        return 'invalid_detail'
    if c['anchor'] not in str(detail.get('analysis','')):
        return 'anchor_missing'
    source_map={s.get('id'):s for s in detail.get('sources',[]) if isinstance(s,dict)}
    if not all(s in source_map and valid_source(source_map[s]) for s in c['source_ids']):
        return 'source_unavailable'
    return None

def build(root=ROOT):
    root=Path(root);data=root/'site/data'
    source=read(root/'engine/analytical_contributions.json')
    if source.get('schema')!=SCHEMA or not isinstance(source.get('records'),list):
        raise ValueError('invalid contribution schema')
    manifest=read(data/'analyses/index.json')
    if manifest.get('schema')!='strata.analyses/1':
        raise ValueError('invalid analysis index')
    obs=read(data/'observatory.json')
    analysis=obs.get('analysis',{})
    risks={m['id'] for m in analysis.get('risk_register',analysis.get('monitors',[]))}
    entries={e['id']:e for e in manifest['entries']}
    if len(entries)!=len(manifest['entries']):
        raise ValueError('duplicate analysis IDs')
    accepted=[]; rejected=[]; seen=set()
    counts={}
    for candidate in source['records']:
        cid=candidate.get('id') if isinstance(candidate,dict) else None
        reason=check_candidate(candidate,entries,risks,data)
        if isinstance(cid,str):
            if cid in seen:
                reason='duplicate_candidate'
            seen.add(cid)
        if reason:
            rejected.append({'id':cid,'reason':reason})
            continue
        accepted.append(candidate)
        for module in candidate['modules']:
            counts[module]=counts.get(module,0)+1
    return {'schema':SCHEMA,'asof':source.get('asof'),'method':source.get('method'),
            'records':accepted,'rejected':rejected,
            'metrics':{'considered':len(source['records']),'accepted_candidates':len(accepted),
                       'rejected_candidates':len(rejected),'modules':counts,
                       'risk_ids':len({r for c in accepted for r in c['risk_ids']}),
                       'assessment_changes':0}}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--summary',action='store_true')
    args=parser.parse_args()
    result=build(args.root)
    print(json.dumps(result['metrics'] if args.summary else result,ensure_ascii=False,indent=2))
