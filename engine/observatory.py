"""Build site/data/observatory.json: the narrowed, provenance-labelled public snapshot of STRATA.

The public interface shows only what this builder emits. Sections without data are omitted,
inherited model-generated texts are excluded, and every analytical brief carries its review status.
"""
import argparse
import json
import re
import monitors as monitors_mod
import national_risks
import recent_analysis_integration
import tools as tools_mod
import intel as intel_mod
import actors as actors_mod
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIND_ORDER = ['ratification', 'accession', 'succession', 'formal_confirmation', 'signature_only']
PARTY_KINDS = {'ratification', 'accession', 'succession', 'formal_confirmation'}
DOC_SCOPE_ALIASES = {'EU': 'EUR'}
DOC_SCOPE_EXTRA = {'GLOBAL', 'UN', 'NATO', 'COE', 'OECD'}
# Терминологична редакция на наследените текстове (официални наименования, без тирета).
TERMS = [(' — ', ', '), (' – ', ', '), ('Устав на ООН', 'Устав на Организацията на обединените нации'), ('Устава на ООН', 'Устава на Организацията на обединените нации'), ('Правна рамка за ', 'Договорна основа за '), ('правна рамка', 'договорна основа')]


def terms(text):
    text = text or ''
    for a, b in TERMS:
        text = text.replace(a, b)
    return text


def read(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    tmp.replace(path)


def norm_action(o):
    a = o.get('action')
    if a == 'signature' or (a is None and o.get('signature')):
        return 'signature_only'
    return a


def treaties(root, scope):
    seed = read(root / 'engine/treaty_seed.json', {})
    practice = read(root / 'site/data/practice.json', {})
    inst = {}
    for i in practice.get('instruments', []):
        inst[i['id']] = dict(i, area={'vclt': 'Право на международните договори', 'iccpr': 'Международно право в областта на правата на човека', 'rome': 'Международно наказателно право'}.get(i['id'], ''))
    for i in seed.get('instruments', []):
        inst[i['id']] = i
    obs = {}
    for o in practice.get('observations', []):
        if o.get('iso3') in scope:
            row = dict(o, action=norm_action(o), method='inherited_practice_dataset', author_review=o.get('author_review'))
            if row['action'] == 'signature_only':
                row['signature'] = row.get('signature') or row.get('date')
                row['date'] = None
            obs[(o['instrument'], o['iso3'])] = row
    for o in seed.get('observations', []):
        if o.get('iso3') in scope:
            row = dict(o)
            if row['action'] == 'signature_only':
                row['date'] = None
            obs[(o['instrument'], o['iso3'])] = row
    online = read(root / 'engine/treaty_online.json', {}) or {}
    for i in online.get('instruments', []):
        if i['id'] not in inst:
            inst[i['id']] = dict(i, auto=True)
    auto_ids = {i['id'] for i in online.get('instruments', [])}
    for o in online.get('observations', []):
        if o.get('iso3') in scope and o['instrument'] in auto_ids and (o['instrument'], o['iso3']) not in obs:
            obs[(o['instrument'], o['iso3'])] = dict(o)
    acts = {}
    for a in practice.get('actions', []) + seed.get('actions', []):
        if a.get('iso3') in scope:
            acts[a['id']] = a
    order = ['vclt', 'iccpr', 'icescr', 'genocide', 'cat', 'crc', 'vcdr', 'vccr', 'unclos', 'rome']
    instruments = [inst[k] for k in order if k in inst] + [v for k, v in inst.items() if k not in order]
    icj = seed.get('icj_instrument')
    return {
        'instruments': instruments,
        'observations': sorted(obs.values(), key=lambda r: (r['instrument'], r['iso3'])),
        'actions': sorted(acts.values(), key=lambda r: (r['iso3'], r['date'])),
        'succession_notes': seed.get('succession_notes', []),
        'icj_instrument': icj,
        'checked': seed.get('checked'),
        'online_errors': online.get('errors', []),
        'method': seed.get('method'),
        'limits': [
            'Записите показват депозитарни действия, не цялостния договорен статус. Резервите, декларациите и възраженията са отразени само избирателно.',
            'Датата е датата на депозитарното действие, не непременно датата на влизане в сила за съответната държава.',
            'Липсата на запис означава, че в регистъра на депозитаря няма действие от съответния вид, а не че държавата не прилага съответните норми като обичайно международно право.',
        ],
    }


def party_counts(t, scope):
    ids = [i['id'] for i in t['instruments'] if i['id'] != 'icj' and not i.get('auto')]
    out = {}
    for k in scope:
        rows = [o for o in t['observations'] if o['iso3'] == k and o['instrument'] in ids]
        out[k] = {'party': sum(o['action'] in PARTY_KINDS for o in rows),
                  'signed_only': sum(o['action'] == 'signature_only' for o in rows),
                  'of': len(ids) if k != 'EUR' else sum(1 for i in t['instruments'] if i.get('eu_open') and not i.get('auto'))}
    return out


def votes(root, scope):
    practice = read(root / 'site/data/practice.json', {})
    ballots = []
    for b in practice.get('ballots', []):
        ballots.append({'symbol': b['symbol'], 'title': b['title'], 'date': b['date'], 'url': b['url'],
                        'global_totals': b['global_totals'], 'votes': {k: v for k, v in b['votes'].items() if k in scope}})
    ideal = read(root / 'site/data/idealpoints.json')
    if ideal and not ideal.get('series'):
        ideal = None
    return {'pilot': ballots, 'idealpoints': ideal}


def documents(root, scope):
    pro = read(root / 'site/data/pro.json', {})
    keep = []
    for d in pro.get('documents', []):
        sc = [DOC_SCOPE_ALIASES.get(x, x) for x in d.get('scope', [])]
        if any(x in scope for x in sc):
            clean = {f: terms(re.sub(r'\s*Виж „[^“]+“\.?', '', d.get(f) or '').strip()) for f in ('title', 'summary', 'limit', 'status', 'anchor')}
            keep.append(dict(d, **clean, scope=[x for x in sc if x in scope or x in DOC_SCOPE_EXTRA]))
    keep.sort(key=lambda d: d.get('date') or '', reverse=True)
    return keep


def doctrine(root, scope, docs_index):
    d = read(root / 'site/data/doctrine.json', {})
    out = {}
    for k, p in d.get('profiles', {}).items():
        if k not in scope:
            continue
        obs = []
        for o in p.get('observations', []):
            obs.append({'doc': o.get('doc'), 'axis': o.get('axis'), 'position': o.get('position'), 'kind': o.get('kind'), 'date': o.get('date')})
        obs.sort(key=lambda o: o.get('date') or '')
        coded_to = max([o['date'] for o in obs if o.get('date')] or [None]) if obs else None
        out[k] = {'finding': p.get('finding'), 'gap': p.get('gap'), 'watch': p.get('watch', []), 'observations': obs, 'coded_to': coded_to}
    return out


def briefs(root, scope):
    b = read(root / 'engine/briefs.json', {'briefs': []})
    out = []
    for x in b.get('briefs', []):
        reviewed = x.get('status') == 'reviewed' and bool(x.get('reviewed_by')) and bool(x.get('reviewed_on'))
        out.append(dict(x, reviewed=reviewed, scope=[k for k in x.get('scope', []) if k in scope]))
    return out


def gates(root, scope_cfg, t, br, v):
    cycles = read(root / 'site/data/cycles.json', {'runs': []}).get('runs', [])
    validation = read(root / 'site/data/validation.json', {}) or {}
    terms = read(root / 'engine/source_terms.json', {'sources': []}).get('sources', [])
    tests = read(root / 'engine/user_tests.json', {'sessions': []}).get('sessions', [])
    ideal = v.get('idealpoints') or {}
    bgr_sessions = len((ideal.get('series') or {}).get('BGR', []))
    g = [
        ('treaties', 'Всички депозитарни записи са прегледани от автора', bool(t['observations']) and all(o.get('author_review') for o in t['observations'])),
        ('briefs', 'Поне три аналитични справки са прегледани и подписани от автора', sum(x['reviewed'] for x in br) >= 3),
        ('votes', 'Заредена е пълна серия от оценки на идеалните точки за България (поне 30 сесии)', bgr_sessions >= 30),
        ('positions', 'Разпознаването на държавни позиции е валидирано (поне 200 анотации, точност не под 0,80)', validation.get('status') == 'passed'),
        ('network', 'Два последователни успешни цикъла на събиране на данни', len(cycles) >= 2 and all(r.get('success') for r in cycles[-2:])),
        ('contact', 'Посочен е адрес за сигнали за грешки', bool((scope_cfg.get('author') or {}).get('contact'))),
        ('terms', 'Условията за повторно използване на всички източници са проверени', bool(terms) and all(s.get('status') == 'checked' for s in terms)),
        ('users', 'Проведено е изпитване с поне петима специалисти и поне трима биха се върнали', len(tests) >= 5 and sum(bool(s.get('would_return')) for s in tests) >= 3),
    ]
    return [{'id': i, 'label': l, 'passed': bool(p)} for i, l, p in g]


def attach_review_activity(root, analysis):
    """Expose the actual last evidence review separately from the assessment date."""
    ledger = read(root / 'engine/assessment-review-receipts.json', {}) or {}
    if ledger.get('schema') != 'strata.assessment-receipts/1':
        return
    latest = {}
    for receipt in ledger.get('receipts', []):
        rid, stamp = receipt.get('risk_id'), receipt.get('reviewed_at')
        if not rid or not isinstance(stamp, str) or receipt.get('outcome') not in ('retain', 'revised'):
            continue
        try:
            when = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
            if when.tzinfo is None:
                continue
        except ValueError:
            continue
        if rid not in latest or when > latest[rid][0]:
            latest[rid] = (when, receipt['outcome'])
    for key in ('monitors', 'risk_register'):
        for risk in analysis.get(key, []):
            if risk['id'] in latest:
                when, outcome = latest[risk['id']]
                risk['last_evidence_review'] = {'date': when.astimezone(timezone.utc).date().isoformat(),
                                                'outcome': outcome}


def attach_manual_integrations(root, analysis):
    """Attach manually curated, non-scoring context to every relevant instrument."""
    ledger = read(root / 'engine/manual_analytical_integrations.json', {}) or {}
    if ledger.get('schema') != 'strata.manual-integration/1':
        return
    entries = ledger.get('entries', [])
    if not isinstance(entries, list):
        raise ValueError('invalid manual integration entries')
    risks = {r['id']: r for r in analysis.get('risk_register', [])}
    forecasts = {f['id']: f for f in analysis.get('forecast_register', [])}
    scenarios = analysis.get('scenario_register', [])
    known = set()
    for entry in entries:
        ident = entry['id']
        if ident in known:
            raise ValueError('duplicate manual integration ' + ident)
        known.add(ident)
        if not entry.get('analysis_id') or not entry.get('source_url', '').startswith('https://'):
            raise ValueError('manual integration missing analysis or primary source')
        for risk_id in entry.get('risk_ids', []):
            if risk_id not in risks:
                raise ValueError('unknown manually linked risk ' + risk_id)
            risk = risks[risk_id]
            risk.setdefault('manual_analytical_context', []).append({
                'id': ident, 'analysis_id': entry['analysis_id'],
                'source_date': entry['source_date'], 'assessment_date': entry['assessment_date'],
                'source_url': entry['source_url'], 'finding': entry['finding'],
                'bg_implication': entry['bg_implication'], 'watch': entry['watch'],
                'warning_context': entry['warning_context'],
                'review_status': entry['review_status'],
            })
            risk.setdefault('linked_analysis_ids', [])
            if entry['analysis_id'] not in risk['linked_analysis_ids']:
                risk['linked_analysis_ids'].append(entry['analysis_id'])
            for forecast in forecasts.values():
                if risk_id in forecast.get('risk_ids', []):
                    forecast.setdefault('manual_analytical_context', []).append({
                        'id': ident, 'analysis_id': entry['analysis_id'],
                        'note': entry['forecast_context'], 'review_status': entry['review_status']
                    })
            for scenario in scenarios:
                if scenario.get('risk_id') == risk_id:
                    for lane in entry.get('scenario_paths', []):
                        if lane['type'] == scenario.get('type'):
                            scenario.setdefault('manual_analytical_context', []).append({
                                'id': ident, 'analysis_id': entry['analysis_id'],
                                'condition': lane['condition'], 'review_status': entry['review_status']
                            })
    analysis['manual_integrations'] = {
        'asof': ledger.get('asof'), 'count': len(entries),
        'status': 'context_only_no_score_or_alert_change',
        'entries': entries,
    }


def build(root=ROOT, today=None):
    root = Path(root)
    cfg = read(root / 'engine/observatory_scope.json', {})
    scope = list(cfg.get('entities', {}).keys())
    t = treaties(root, scope)
    v = votes(root, scope)
    docs = documents(root, scope)
    br = briefs(root, scope)
    doc_index = {d['id'] for d in docs}
    dt = doctrine(root, scope, doc_index)
    validation = read(root / 'site/data/validation.json', {}) or {}
    analysis = monitors_mod.build_section(root)
    tools = tools_mod.build_section(root, (analysis or {}).get('monitors', []), t)
    intel = intel_mod.build_section(root, (analysis or {}).get('monitors', []))
    if analysis and intel and tools:
        national_risks.integrate(root, analysis, intel, tools)
    if analysis:
        attach_review_activity(root, analysis)
        attach_manual_integrations(root, analysis)
        recent_analysis_integration.build(root, analysis, now=today or datetime.now(timezone.utc), intel=intel, tools=tools)
    g = gates(root, cfg, t, br, v)
    built = (today or datetime.now(timezone.utc)).strftime('%Y-%m-%d')
    out = {
        'schema': 'strata.observatory/1',
        'built': built,
        'asof': t.get('checked') or built,
        'scope': cfg,
        'analysis': analysis,
        'thematic_assessments': read(root / 'site/thematic-assessments.json', {}),
        'tools': tools,
        'intel': intel,
        'actors': actors_mod.build_section(root),
        'treaties': t,
        'party_counts': party_counts(t, scope),
        'votes': v,
        'briefs': br,
        'documents': docs,
        'doctrine': dt,
        'positions_module': {'visible': validation.get('status') == 'passed', 'validation': validation or {'status': 'not_started'}},
        'excluded': {
            'model_dossiers': 'Трите предварителни досиета, генерирани от ChatGPT върху наследени метаданни, не се показват в публичния интерфейс.',
            'inherited_corpus': 'Наследеният непроверен корпус (369 записа) не се показва публично.',
            'out_of_scope': 'Профилите извън дванадесетте субекта в обхвата не се показват публично; данните им се пазят в хранилището.',
        },
        'release': {'gates': g, 'passed': sum(x['passed'] for x in g), 'total': len(g), 'public_ready': all(x['passed'] for x in g)},
    }
    write(root / 'site/data/observatory.json', out)
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', default=str(ROOT))
    a = p.parse_args()
    o = build(Path(a.root))
    print(f"observatory.json: {len(o['treaties']['observations'])} записа, {len(o['briefs'])} справки, {len(o['documents'])} документа, готовност {o['release']['passed']}/{o['release']['total']}")
