"""Analytical tools: decision matrix, what-if rules and the international law navigator.

Reads engine/tools.json, validates it against the risk monitors and the treaty data,
computes the default ranking and the sensitivity of each decision, applies what-if rules,
and resolves Bulgaria's depositary status for each navigator situation.
The same calculations run live in the interface when the user changes weights or events.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTION_BG = {'ratification': 'Ратификация', 'accession': 'Присъединяване', 'succession': 'Правоприемство', 'formal_confirmation': 'Официално потвърждение', 'signature_only': 'Само подпис'}


class ToolError(ValueError):
    pass


def ranking(decision, weights):
    total = sum(weights.values()) or 1
    rows = [(round(sum(o['scores'][c] * w for c, w in weights.items()) / total, 2), o['id']) for o in decision['options']]
    rows.sort(key=lambda r: (-r[0], r[1]))
    return rows


def sensitivity(decision, weights):
    """For each criterion: the weights (0..5) at which the leading option changes, others fixed."""
    lead = ranking(decision, weights)[0][1]
    out = {}
    for c in weights:
        flips = []
        for w in range(0, 6):
            alt = dict(weights, **{c: w})
            top = ranking(decision, alt)[0][1]
            if top != lead:
                flips.append({'weight': w, 'leader': top})
        out[c] = flips
    return lead, out


def apply_whatif(monitors, rules, active):
    """Return {monitor_id: (likelihood, impact, [reasons])} after applying the active events."""
    state = {m['id']: [m['likelihood'], m['impact'], []] for m in monitors}
    for r in rules:
        if r['id'] not in active:
            continue
        for e in r['effects']:
            s = state[e['monitor']]
            if 'set' in e:
                s[0] = e['set']
            s[0] = max(1, min(7, s[0] + e.get('likelihood', 0)))
            s[1] = max(1, min(5, s[1] + e.get('impact', 0)))
            s[2].append(f"{r['name']}: {e['why']}")
    return {k: tuple(v) for k, v in state.items()}


def bg_status(instrument, treaties):
    if instrument == 'icj':
        return [{'instrument': 'Декларация по чл. 36, ал. 2 от Статута на Международния съд', 'text': a['description'], 'date': a['date'], 'url': a['source']}
                for a in treaties.get('actions', []) if a['instrument'] == 'icj' and a['iso3'] == 'BGR']
    inst = next((i for i in treaties.get('instruments', []) if i['id'] == instrument), None)
    o = next((x for x in treaties.get('observations', []) if x['instrument'] == instrument and x['iso3'] == 'BGR'), None)
    if not inst or not o:
        return []
    rows = [{'instrument': inst['title'], 'text': ACTION_BG.get(o['action'], o['action']), 'date': o.get('date') or o.get('signature'), 'url': o.get('source') or inst.get('url')}]
    rows += [{'instrument': inst['title'], 'text': a['description'], 'date': a['date'], 'url': a['source']}
             for a in treaties.get('actions', []) if a['instrument'] == instrument and a['iso3'] == 'BGR']
    return rows


def build_section(root=ROOT, monitors=None, treaties=None):
    root = Path(root)
    try:
        src = json.loads((root / 'engine/tools.json').read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None
    mon_ids = {m['id'] for m in monitors or []}
    crit = [c['id'] for c in src['criteria']]
    weights = {c['id']: c['weight'] for c in src['criteria']}
    decisions = []
    for d in src['decisions']:
        if set(d['monitors']) - mon_ids:
            raise ToolError(f"{d['id']}: непознат монитор")
        for o in d['options']:
            if set(o['scores']) != set(crit) or not all(1 <= v <= 5 for v in o['scores'].values()):
                raise ToolError(f"{d['id']}/{o['id']}: оценките трябва да покриват всички критерии със стойности от 1 до 5")
            if not o.get('rationale'):
                raise ToolError(f"{d['id']}/{o['id']}: липсва обосновка")
        lead, sens = sensitivity(d, weights)
        decisions.append(dict(d, default_ranking=ranking(d, weights), default_leader=lead, sensitivity=sens))
    for r in src['whatif']:
        for e in r['effects']:
            if e['monitor'] not in mon_ids or not e.get('why'):
                raise ToolError(f"{r['id']}: невалидно правило")
    nav = []
    for n in src['navigator']:
        if set(n['monitors']) - mon_ids:
            raise ToolError(f"{n['id']}: непознат монитор")
        status = [row for i in n.get('instruments', []) for row in bg_status(i, treaties or {})]
        status += [{'instrument': '', 'text': s['text'], 'date': None, 'url': s['url']} for s in n.get('status_notes', [])]
        nav.append(dict(n, bg_status=status))
    return {'asof': src['asof'], 'provenance': src['provenance'], 'criteria': src['criteria'], 'decisions': decisions, 'whatif': src['whatif'], 'navigator': nav}


if __name__ == '__main__':
    import monitors as m
    mon = m.build_section()['monitors']
    t = json.loads((ROOT / 'site/data/observatory.json').read_text(encoding='utf-8'))['treaties']
    s = build_section(ROOT, mon, t)
    for d in s['decisions']:
        print(d['id'], d['default_ranking'], {k: v for k, v in d['sensitivity'].items() if v})
    for n in s['navigator']:
        print(n['id'], [x['text'] for x in n['bg_status']])
