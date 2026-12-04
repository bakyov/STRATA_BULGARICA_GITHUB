"""Регистър на наблюдаваните субекти (държави и международни организации).

Всеки субект има карта на източниците по осем стълба. Регистърът не събира данни сам: той определя
какво трябва да се наблюдава, показва празнините в покритието и води състоянието на всеки източник.
"""
import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
STATUSES = {'configured', 'planned'}
TIERS = {'A', 'B', 'C'}


def load(root=ROOT):
    return json.loads((Path(root) / 'engine/actors.json').read_text(encoding='utf-8'))


def validate(reg, iso3_known=None):
    errs = []
    pillars = {k: {p[0] for p in v} for k, v in reg.get('pillars', {}).items()}
    seen = set()
    for a in reg.get('actors', []):
        i = a.get('id', '?')
        if i in seen:
            errs.append(f'{i}: повтарящ се идентификатор')
        seen.add(i)
        if a.get('kind') not in pillars:
            errs.append(f'{i}: непознат вид')
            continue
        if a.get('tier') not in TIERS:
            errs.append(f'{i}: непозната степен')
        if not a.get('name') or not a.get('short'):
            errs.append(f'{i}: липсва наименование')
        if a['kind'] == 'state' and iso3_known is not None and a.get('iso3') not in iso3_known:
            errs.append(f'{i}: ISO3 не е в списъка на държавите')
        keys = set()
        for s in a.get('sources', []):
            u = urlparse(s.get('url', ''))
            if u.scheme != 'https' or not u.netloc:
                errs.append(f'{i}: адресът на „{s.get("name")}“ не е https')
            if s.get('pillar') not in pillars[a['kind']]:
                errs.append(f'{i}: непознат стълб {s.get("pillar")}')
            if s.get('status') not in STATUSES:
                errs.append(f'{i}: непознато състояние {s.get("status")}')
            k = (s.get('pillar'), s.get('url'))
            if k in keys:
                errs.append(f'{i}: повтарящ се източник {s.get("url")}')
            keys.add(k)
        if a['tier'] == 'A' and len({s['pillar'] for s in a.get('sources', [])}) < 4:
            errs.append(f'{i}: степен А изисква поне четири стълба с източник')
    return errs


AUTH = {'none', 'key', 'appname'}


def validate_apis(reg, actor_ids):
    import re
    errs, seen = [], set()
    for a in reg.get('apis', []):
        i = a.get('id', '?')
        if i in seen:
            errs.append(f'{i}: повтарящ се интерфейс')
        seen.add(i)
        for f in ('base', 'docs', 'probe'):
            if a.get(f) and urlparse(a[f]).scheme != 'https':
                errs.append(f'{i}: {f} не е https')
        if a.get('auth') not in AUTH:
            errs.append(f'{i}: непознат вид на достъп')
        if a.get('auth') != 'none' and not (a.get('secret') and a.get('key_param')):
            errs.append(f'{i}: липсва име на тайна или на параметър за ключ')
        if a.get('auth') == 'none' and a.get('secret'):
            errs.append(f'{i}: интерфейс без ключ не трябва да има тайна')
        if a.get('verified') and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', a['verified']):
            errs.append(f'{i}: невалидна дата на потвърждение')
        if a.get('verified') and not a.get('verified_via'):
            errs.append(f'{i}: потвърдено без посочен източник')
        bad = [x for x in a.get('actors', []) if x not in actor_ids]
        if bad:
            errs.append(f'{i}: непознати субекти {bad}')
        if not a.get('docs'):
            errs.append(f'{i}: липсва документация')
    return errs


def load_apis(root=ROOT):
    return json.loads((Path(root) / 'engine/api_sources.json').read_text(encoding='utf-8'))


def _read(root, rel, default):
    try:
        return json.loads((Path(root) / rel).read_text(encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def build_section(root=ROOT):
    reg = load(root)
    health = _read(root, 'site/data/actor_health.json', {})
    items = _read(root, 'site/data/actor_items.json', [])
    by_actor = {}
    for i in items:
        by_actor.setdefault(i['actor'], []).append(i)
    out = []
    live = {'ok': 0, 'bad': 0, 'unchecked': 0}
    for a in reg['actors']:
        have = {}
        srcs = []
        for s in a['sources']:
            h = health.get(a['id'] + '|' + s['pillar'] + '|' + s['url'])
            st = 'unchecked' if not h else ('ok' if h.get('state') == 'ok' else 'bad')
            live[st] += 1
            srcs.append(dict(s, health=dict(state=h['state'], feed=bool(h.get('feed')), checked=h['checked'][:10], fails=h.get('fails', 0), warn=sorted(set(h.get('warn', [])) | set(h.get('harvest_warn', []))), changed=h.get('changed', '')) if h else None))
            have.setdefault(s['pillar'], []).append(s)
        tpl = reg['pillars'][a['kind']]
        latest = sorted(by_actor.get(a['id'], []), key=lambda x: (x.get('date') or x['seen']), reverse=True)[:8]
        out.append(dict(a, sources=srcs, coverage={p: len(have.get(p, [])) for p, _ in tpl}, latest=[{k: i.get(k) for k in ('title', 'url', 'date', 'source', 'excerpt', 'topics')} for i in latest], items_total=len(by_actor.get(a['id'], []))))
    n = sum(len(a['sources']) for a in out)
    c = sum(1 for a in out for s in a['sources'] if s['status'] == 'configured')
    alerts = _read(root, 'site/data/actor_alerts.json', {'rows': []})
    apis = load_apis(root)
    ah = _read(root, 'site/data/api_health.json', {})
    api_rows = [dict(a, health=ah.get(a['id'])) for a in apis['apis']]
    return {'apis': api_rows, 'apis_note': apis.get('note', ''), 'apis_auth': apis.get('auth', {}), 'live': live, 'alerts': alerts.get('rows', [])[:30], 'warnings': alerts.get('warnings', [])[:60], 'items_total': len(items), 'generated': alerts.get('generated', ''), 'schema': reg['schema'], 'kinds': reg['kinds'], 'tiers': reg['tiers'], 'statuses': reg['statuses'], 'pillars': reg['pillars'], 'note': reg.get('note', ''), 'actors': out, 'totals': {'actors': len(out), 'sources': n, 'configured': c}}
