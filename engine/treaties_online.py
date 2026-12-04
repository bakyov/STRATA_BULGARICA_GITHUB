"""Optional online adapter for the UN depositary (MTDSG XML) for additional multilateral treaties.

    python engine/treaties_online.py --online

Reads engine/treaty_watchlist.json (MTDSG references and XML addresses), downloads each XML status
file from treaties.un.org, extracts signature and consent dates for the entities in scope and writes
engine/treaty_online.json. The adapter fails closed: a treaty is accepted only if the parser finds
rows for at least MIN_ROWS entities and, where the curated seed already holds Bulgaria's record,
the parsed Bulgarian dates coincide with it. Records from this adapter carry method
"mtdsg_xml_auto" and stay unreviewed until the author checks them.
Not executed against the live service at the time of writing; the XML schema is handled generically.
"""
import argparse
import json
import re
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = 'https://treaties.un.org'
MIN_ROWS = 8
MAX_BYTES = 8_000_000
MONTHS = {m: i for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}
DATE = re.compile(r'^\s*(\d{1,2})\s+([A-Z][a-z]{2})\s+(\d{4})\s*(a|d|c|A|AA)?\s*$')
KIND = {'a': 'accession', 'd': 'succession', 'c': 'formal_confirmation', 'A': 'ratification', 'AA': 'ratification', None: 'ratification'}
NAMES = {'Bulgaria': 'BGR', 'Greece': 'GRC', 'Romania': 'ROU', 'Türkiye': 'TUR', 'Turkey': 'TUR', 'Serbia': 'SRB', 'North Macedonia': 'MKD',
         'The former Yugoslav Republic of Macedonia': 'MKD', 'United States of America': 'USA', 'Russian Federation': 'RUS', 'China': 'CHN',
         'United Kingdom of Great Britain and Northern Ireland': 'GBR', 'France': 'FRA', 'European Union': 'EUR'}


class AdapterError(RuntimeError):
    pass


def parse_date(text):
    m = DATE.match(text or '')
    if not m or m.group(2) not in MONTHS:
        return None, None
    return f'{m.group(3)}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}', m.group(4)


def clean_name(text):
    return re.sub(r'[\d,\s]+$', '', (text or '').strip())


def parse_xml(raw):
    """Return {iso3: {signature, date, action}} from an MTDSG status XML (generic row detection)."""
    root = ET.fromstring(raw)
    out = {}
    for parent in root.iter():
        kids = list(parent)
        texts = [''.join(k.itertext()).strip() for k in kids]
        for i, t in enumerate(texts):
            iso = NAMES.get(clean_name(t))
            if not iso or iso in out:
                continue
            cells = (texts[i + 1:i + 3] + ['', ''])[:2]
            (d1, s1), (d2, s2) = parse_date(cells[0]), parse_date(cells[1])
            if d1 and d2:            # signature column + consent column
                sig, dt, suf = d1, d2, s2
            elif d2:                 # empty signature column
                sig, dt, suf = None, d2, s2
            elif d1 and s1:          # single date with a/d/c suffix: consent without signature
                sig, dt, suf = None, d1, s1
            elif d1:                 # single plain date in the first column: signature only
                sig, dt, suf = d1, None, None
            else:
                continue
            out[iso] = {'signature': sig, 'date': dt, 'action': KIND.get(suf, 'ratification') if dt else 'signature_only'}
    return out


def fetch(url, timeout=60):
    if not url.startswith(HOST + '/'):
        raise AdapterError('Непозволен адрес')
    rp = urllib.robotparser.RobotFileParser(HOST + '/robots.txt')
    try:
        rp.read()
        if not rp.can_fetch('STRATA-research', url):
            raise AdapterError('robots.txt не разрешава достъпа')
    except OSError:
        pass
    req = urllib.request.Request(url, headers={'User-Agent': 'STRATA-research (academic, low volume)'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise AdapterError('Файлът надвишава допустимия размер')
    return data


def run(root=ROOT, online=False, fetcher=fetch):
    root = Path(root)
    watch = json.loads((root / 'engine/treaty_watchlist.json').read_text(encoding='utf-8'))
    seed = json.loads((root / 'engine/treaty_seed.json').read_text(encoding='utf-8'))
    seed_bg = {o['instrument']: o for o in seed['observations'] if o['iso3'] == 'BGR'}
    out = {'schema': 'strata.treaty_online/1', 'checked': date.today().isoformat(), 'instruments': [], 'observations': [], 'errors': []}
    if not online:
        out['errors'].append('Адаптерът не е стартиран в мрежов режим (--online).')
    for t in watch.get('treaties', []) if online else []:
        try:
            rows = parse_xml(fetcher(t['xml']))
            if len(rows) < MIN_ROWS:
                raise AdapterError(f'Разпознати {len(rows)} реда; изискват се поне {MIN_ROWS}.')
            s = seed_bg.get(t['id'])
            if s and rows.get('BGR', {}).get('date') != s.get('date'):
                raise AdapterError('Записът за България не съвпада с проверения масив; приемането е спряно.')
            out['instruments'].append({k: t[k] for k in ('id', 'ref', 'title', 'url', 'area') if k in t})
            for iso, r in rows.items():
                out['observations'].append(dict(r, id=f"{t['id']}:{iso}", instrument=t['id'], iso3=iso, source=t['url'], method='mtdsg_xml_auto', checked=out['checked'], author_review=None))
        except Exception as e:  # each treaty fails independently
            out['errors'].append(f"{t.get('ref')}: {e}")
    (root / 'engine/treaty_online.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--online', action='store_true')
    p.add_argument('--root', default=str(ROOT))
    a = p.parse_args()
    o = run(Path(a.root), a.online)
    print(len(o['observations']), 'записа;', 'грешки:', o['errors'])
