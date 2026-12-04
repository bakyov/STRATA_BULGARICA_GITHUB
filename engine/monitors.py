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
    return out[:6]


def build_section(root=ROOT, asof=None):
    root = Path(root)
    src = read(root / 'engine/monitors.json')
    if not src:
        return None
    asof = asof or src.get('asof') or date.today().isoformat()
    scales = src['scales']
    items = [dict(d, origin='Официален документ') for d in read(root / 'site/data/pro.json', {}).get('documents', [])]
    items += [dict(r, origin='Индексиран запис') for r in read(root / 'site/data/command.json', {}).get('records', [])]
    monitors, timeline = [], []
    for m in src['monitors']:
        validate(m, scales)
        age = days_between(m['updated'], asof)
        lk = next(x for x in scales['likelihood'] if x['level'] == m['likelihood'])
        im = next(x for x in scales['impact'] if x['level'] == m['impact'])
        monitors.append(dict(m, band=LIKELIHOOD_BAND[m['likelihood']], likelihood_term=lk['term'], likelihood_range=lk['range'],
                             impact_term=im['term'], score=LIKELIHOOD_BAND[m['likelihood']] * m['impact'],
                             stale=age is None or age > STALE_DAYS, age_days=age, signals=signals(m, items, asof)))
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
