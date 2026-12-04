"""Разузнавателен модул на STRATA: оценка на източниците, ранно предупреждение и анализ на конкуриращи се хипотези.

Оценката на източниците следва двубуквената система (надеждност A–F, достоверност 1–6).
Всички правила са детерминирани и описани в engine/intel.json.
"""
import json
from pathlib import Path
from urllib.parse import urlparse

RATINGS = {'CC': 2, 'C': 1, 'N': 0, 'I': -1, 'II': -2}
RELIAB_WEIGHT = {'A': 1.0, 'B': 1.0, 'C': 0.8, 'D': 0.5, 'E': 0.3, 'F': 0.5}


class IntelError(ValueError):
    pass


def source_grade(url, classes, via=None, agencies=None):
    if via and via in (agencies or {}):
        return 'B', f'информационна агенция ({agencies[via]}), препубликувано'
    host = (urlparse(url).hostname or '').lower()
    for c in classes:
        if any(host == d or host.endswith('.' + d) for d in c['domains']):
            return c['grade'], c['label']
    fallback = classes[-1]
    return fallback['grade'], fallback['label']


def fact_grade(fact, sources_by_id, classes, agencies=None):
    ids = fact.get('sources') or [fact['source']]
    grades, hosts = [], set()
    for sid in ids:
        s = sources_by_id[sid]
        grades.append(source_grade(s['url'], classes, s.get('via'), agencies)[0])
        hosts.add(s.get('via') or urlparse(s['url']).hostname)
    best = min(grades)
    cred = '1' if len(hosts) >= 2 else {'A': '2', 'B': '2', 'C': '3'}.get(best, '6')
    return best + cred


def warning(m):
    score = m['band'] * m['impact']
    level = 3 if score >= 12 else 2 if score >= 6 else 1
    val = {'observed': 1.0, 'partial': 0.5, 'not_observed': 0.0}
    up = [val[i['status']] for i in m['indicators'] if i.get('direction') == 'up']
    down = [val[i['status']] for i in m['indicators'] if i.get('direction') == 'down']
    pressure = sum(up) / len(up) if up else 0.0
    relief = sum(down) / len(down) if down else 0.0
    if pressure >= 0.5:
        level += 1
    if relief >= 0.75:
        level -= 1
    return max(1, min(4, level)), round(pressure, 2), round(relief, 2)


def ach_scores(case):
    """Претеглени несъвместимости по хипотеза (по-малко означава по-добре подкрепена)."""
    out = {}
    for h in case['hypotheses']:
        tot = 0.0
        for e in case['evidence']:
            r = RATINGS[e['ratings'].get(h['id'], 'N')]
            if r < 0 and e.get('diagnostic', True):
                tot += -r * RELIAB_WEIGHT.get(e.get('grade', 'F')[0], 0.5)
        out[h['id']] = round(tot, 2)
    return out


def build_section(root, monitors):
    path = Path(root) / 'engine/intel.json'
    if not path.exists():
        return None
    cfg = json.loads(path.read_text(encoding='utf-8'))
    classes = cfg['source_classes']
    agencies = cfg.get('agencies', {})
    terms = {x['level']: x['term'] for x in cfg['warning_levels']}
    by_id = {m['id']: m for m in monitors}
    for m in monitors:
        sources = {s['id']: s for s in m['sources']}
        for s in m['sources']:
            s['grade'], s['grade_label'] = source_grade(s['url'], classes, s.get('via'), agencies)
        for f in m['facts']:
            f['grade'] = fact_grade(f, sources, classes, agencies)
        for i in m['indicators']:
            if i.get('direction') not in ('up', 'down', 'watch'):
                raise IntelError(f"{m['id']}: индикаторът „{i['text']}“ няма посока (up, down или watch)")
        lvl, p, r = warning(m)
        m['warning'] = {'level': lvl, 'term': terms[lvl], 'pressure': p, 'relief': r}
    cases = []
    for c in cfg.get('ach', []):
        m = by_id.get(c['monitor'])
        if not m:
            raise IntelError(f"{c['id']}: неизвестен монитор {c['monitor']}")
        hids = {h['id'] for h in c['hypotheses']}
        if len(hids) < 2:
            raise IntelError(f"{c['id']}: нужни са поне две хипотези")
        ev = []
        for e in c['evidence']:
            if set(e['ratings']) != hids or any(v not in RATINGS for v in e['ratings'].values()):
                raise IntelError(f"{c['id']}/{e['id']}: оценките трябва да покриват всички хипотези със стойности {sorted(RATINGS)}")
            if 'fact' in e:
                f = m['facts'][e['fact']]
                src = next(s for s in m['sources'] if s['id'] == (f.get('sources') or [f['source']])[0])
                item = {'id': e['id'], 'text': f['text'], 'date': f['date'], 'grade': f['grade'], 'source': src['title'], 'url': src['url']}
            elif 'indicator' in e:
                i = m['indicators'][e['indicator']]
                item = {'id': e['id'], 'text': f"Индикатор: {i['text']}. {i.get('note', '')}".strip(), 'date': m['updated'], 'grade': 'F3', 'source': 'Индикатор от монитора', 'url': ''}
            else:
                raise IntelError(f"{c['id']}/{e['id']}: доказателството трябва да сочи факт или индикатор")
            item['ratings'] = e['ratings']
            item['diagnostic'] = len(set(e['ratings'].values())) > 1
            ev.append(item)
        case = {k: c[k] for k in ('id', 'monitor', 'title', 'question', 'hypotheses', 'discriminators', 'provenance')}
        case['evidence'] = ev
        case['scores'] = ach_scores(case)
        cases.append(case)
    national = max(monitors, key=lambda m: (m['warning']['level'], m['score'])) if monitors else None
    return {
        'provenance': cfg['provenance'], 'reliability': cfg['reliability'], 'credibility': cfg['credibility'],
        'source_classes': [{'grade': c['grade'], 'label': c['label']} for c in classes],
        'warning_levels': cfg['warning_levels'], 'warning_rule': cfg['warning_rule'],
        'national': {'level': national['warning']['level'], 'term': national['warning']['term'], 'driver': national['id']} if national else None,
        'ach': cases,
    }
