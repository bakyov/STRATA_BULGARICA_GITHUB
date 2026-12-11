"""Risk monitors: validation, risk matrix placement, staleness and automatic signals.

Input: engine/monitors.json (analytical assessments on a calibrated verbal likelihood scale).
Output: the "analysis" section of site/data/observatory.json (called from observatory.build).

Automatic part (runs every cycle, no human input):
  * places each monitor on the 5 x 5 likelihood x impact matrix;
  * marks assessments older than STALE_DAYS as requiring update;
  * attaches recent documents and records whose titles match the monitor keywords
    as signals for the next update (they do not change the assessment by themselves);
  * builds the timeline of dated developments and the forward calendar.
"""
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STALE_DAYS = 30
SIGNAL_WINDOW_DAYS = 365
LIKELIHOOD_BAND = {1: 1, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 5}
REQUIRED = ('id', 'title', 'area', 'question', 'judgment', 'likelihood', 'impact', 'horizon', 'trend', 'confidence', 'updated', 'facts', 'indicators', 'scenarios', 'implications', 'law', 'sources')


class MonitorError(ValueError):
    pass


def read(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def validate(m, scales):
    miss = [k for k in REQUIRED if m.get(k) in (None, '', [])]
    if miss:
        raise MonitorError(f"{m.get('id')}: липсват полета {miss}")
    if m['likelihood'] not in LIKELIHOOD_BAND or not 1 <= m['impact'] <= 5:
        raise MonitorError(f"{m['id']}: недопустима стойност на вероятността или въздействието")
    if m['trend'] not in ('up', 'flat', 'down') or m['confidence'] not in scales['confidence']:
        raise MonitorError(f"{m['id']}: недопустима тенденция или увереност")
    ids = {s['id'] for s in m['sources']}
    for f in m['facts']:
        fs = f.get('sources') or [f.get('source')]
        if not fs or any(x not in ids for x in fs):
            raise MonitorError(f"{m['id']}: фактът „{f['text'][:40]}“ няма източник")
    for s in m['sources']:
        if not str(s.get('url', '')).startswith('https://'):
            raise MonitorError(f"{m['id']}: източник без https")
    for sc in m['scenarios']:
        if sc.get('likelihood') not in LIKELIHOOD_BAND:
            raise MonitorError(f"{m['id']}: сценарий без оценка на вероятността")
    names = {sc['name'] for sc in m['scenarios']}
    recs = m['law'].get('recommendations') or []
    covered = {r.get('scenario') for r in recs}
    if not recs or covered != names:
        raise MonitorError(f"{m['id']}: препоръките трябва да покриват всеки сценарий (липсват или са излишни: {sorted(names ^ covered)})")
    for r in recs:
        if r.get('severity') not in (1, 2, 3) or not r.get('consequence') or not r.get('prepare') or not r.get('trigger'):
            raise MonitorError(f"{m['id']}: непълна препоръка за сценарий „{r.get('scenario')}“")


def days_between(a, b):
    try:
        return (date.fromisoformat(b) - date.fromisoformat(a)).days
    except ValueError:
        return None


def signals(m, items, asof):
    keys = [k.lower() for k in m.get('keywords', [])]
    out = []
    for it in items:
        title = (it.get('title') or '').lower()
        d = it.get('date') or ''
        if len(d) == 10 and keys and any(k in title for k in keys):
            age = days_between(d, asof)
            if age is not None and 0 <= age <= SIGNAL_WINDOW_DAYS:
                out.append({'date': d, 'title': it.get('title'), 'url': it.get('url'), 'origin': it.get('origin')})
    out.sort(key=lambda x: x['date'], reverse=True)
    return out


ANALYSIS_ORIGIN = {'document': 'Документален анализ', 'synthesis': 'Сравнителен анализ', 'strategic': 'Тематичен анализ'}
CYRILLIC = re.compile('[а-яА-Я]{3}')


def analysis_links(root):
    """All routed analysis identities, including those without a usable excerpt."""
    routing = read(Path(root) / 'site/data/analysis-routing.json', {}) or {}
    out = {}
    for row in routing.get('rows', []):
        if not row.get('id'):continue
        for rid in row.get('risks') or []:
            out.setdefault(rid, set()).add(row['id'])
    return {rid: sorted(ids) for rid,ids in out.items()}


def analysis_signals(root):
    """Risk links of every analysed document, synthesis and thematic analysis.

    The links come from site/data/analysis-routing.json, produced by the same strict
    contextual rules that build the review queue (engine/contextual_review.mjs).
    They are displayed as evidence for the next update; they never change a rating."""
    root = Path(root)
    routing = read(root / 'site/data/analysis-routing.json', {}) or {}
    links = {}
    for row in routing.get('rows', []):
        for rid in row.get('risks') or []:
            links.setdefault(row.get('id'), set()).add(rid)
    if not links:
        return {}
    out = {}
    for name in ('mass', 'analyses'):
        for e in (read(root / 'site/data' / name / 'index.json', {}) or {}).get('entries', []):
            rids = links.get(e.get('id'))
            d = e.get('date') or ''
            if not rids or len(d) != 10:
                continue
            kind = e.get('mass_type') or 'strategic'
            preview = [x for x in (e.get('finding_preview') or []) if isinstance(x, str) and len(x.strip()) >= 40 and CYRILLIC.search(x)]
            if not preview and CYRILLIC.search(e.get('title') or ''):
                preview = [e['title']]
            if not preview:
                continue
            url = e.get('source_url') if str(e.get('source_url') or '').startswith('https://') else None
            if not url:
                srcs = [u for u in (e.get('source_urls') or []) if str(u).startswith('https://')]
                url = srcs[0] if srcs else None
            row = {'date': d, 'previews': preview, 'url': url, 'origin': ANALYSIS_ORIGIN.get(kind, 'Анализ'), 'analysis_id': e.get('id')}
            for rid in rids:
                out.setdefault(rid, []).append(row)
    return out


def for_risk(rows, keywords):
    """Expose directly matching findings as signals; the full analysis goes to review."""
    keys = [k.lower() for k in keywords or [] if isinstance(k, str) and len(k.strip()) >= 3]
    out = []
    for r in rows:
        scored = [(sum(k in p.lower() for k in keys), p) for p in r['previews']]
        for score, finding in sorted(scored, key=lambda x: -x[0]):
            if score:
                out.append({k: v for k, v in r.items() if k != 'previews'} | {'title': finding, 'keyword_matches': score})
    return out


def merge_signals(*lists, asof=None):
    seen, out = set(), []
    for row in sorted((r for l in lists for r in l), key=lambda x: x['date'], reverse=True):
        key = (row.get('analysis_id') or row.get('url') or '', row.get('title'))
        if key in seen:
            continue
        if asof:
            age = days_between(row['date'], asof)
            if age is None or not 0 <= age <= SIGNAL_WINDOW_DAYS:
                continue
        seen.add(key)
        out.append(row)
    return out


def build_section(root=ROOT, asof=None):
    root = Path(root)
    src = read(root / 'engine/monitors.json')
    if not src:
        return None
    explicit = asof is not None
    asof = asof or src.get('asof') or date.today().isoformat()
    # Signals and staleness are measured against the build date, not the assessment date:
    # otherwise every publication newer than the assessment is filtered out.
    today = asof if explicit else date.today().isoformat()
    scales = src['scales']
    items = [dict(d, origin='Официален документ') for d in read(root / 'site/data/pro.json', {}).get('documents', [])]
    items += [dict(r, origin='Индексиран запис') for r in read(root / 'site/data/command.json', {}).get('records', [])]
    linked = analysis_signals(root)
    monitors, timeline = [], []
    for m in src['monitors']:
        validate(m, scales)
        age = days_between(m['updated'], today)
        lk = next(x for x in scales['likelihood'] if x['level'] == m['likelihood'])
        im = next(x for x in scales['impact'] if x['level'] == m['impact'])
        monitors.append(dict(m, band=LIKELIHOOD_BAND[m['likelihood']], likelihood_term=lk['term'], likelihood_range=lk['range'],
                             impact_term=im['term'], score=LIKELIHOOD_BAND[m['likelihood']] * m['impact'],
                             stale=age is None or age > STALE_DAYS, age_days=age,
                             signals=merge_signals(signals(m, items, today), for_risk(linked.get(m['id'], []), m.get('keywords')), asof=today),
                             linked_analyses=len(linked.get(m['id'], []))))
        for f in m['facts']:
            s = next(x for x in m['sources'] if x['id'] == (f.get('sources') or [f.get('source')])[0])
            timeline.append({'date': f['date'], 'text': f['text'], 'monitor': m['id'], 'monitor_title': m['title'], 'source': s})
    monitors.sort(key=lambda x: (-x['score'], -x['likelihood'], x['title']))
    timeline.sort(key=lambda x: x['date'], reverse=True)
    calendar = sorted([c for c in src.get('calendar', []) if c['date'] >= asof], key=lambda c: c['date'])
    return {'asof': asof, 'provenance': src['provenance'], 'scales': scales, 'monitors': monitors, 'timeline': timeline, 'calendar': calendar,
            'stale': [m['id'] for m in monitors if m['stale']]}


if __name__ == '__main__':
    s = build_section()
    for m in s['monitors']:
        print(f"{m['score']:>2}  {m['likelihood_term']:<28} {m['impact_term']:<12} {m['title']}  сигнали: {len(m['signals'])}")
