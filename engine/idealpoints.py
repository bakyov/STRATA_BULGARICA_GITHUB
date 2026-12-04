"""Import UN General Assembly ideal point estimates (Bailey, Strezhnev and Voeten 2017).

Usage:
    python engine/idealpoints.py --csv /path/to/IdealpointestimatesAll.csv

Download the CSV manually from the Harvard Dataverse record of the
"United Nations General Assembly Voting Data" (Erik Voeten), after checking its terms.
The importer keeps only the entities in engine/observatory_scope.json and fails closed:
if the expected columns are missing or Bulgaria has fewer than MIN_SESSIONS sessions,
site/data/idealpoints.json is left unchanged.
"""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIN_SESSIONS = 30
ISO_COLS = ['iso3c', 'iso3', 'ISO3', 'iso']
SESSION_COLS = ['session', 'Session']
YEAR_COLS = ['year', 'Year']
VALUE_COLS = ['IdealPointAll', 'idealpoint', 'IdealPoint', 'ideal_point', 'IdealPointAll.x']
CODE_ALIASES = {'YUG': 'SRB', 'SCG': 'SRB', 'SUN': 'RUS'}


class SchemaError(ValueError):
    pass


def pick(header, options):
    for o in options:
        if o in header:
            return o
    return None


def parse(path, scope):
    with open(path, newline='', encoding='utf-8-sig') as f:
        r = csv.DictReader(f)
        h = r.fieldnames or []
        iso, ses, yr, val = pick(h, ISO_COLS), pick(h, SESSION_COLS), pick(h, YEAR_COLS), pick(h, VALUE_COLS)
        if not iso or not val or not (ses or yr):
            raise SchemaError(f'Липсват очакваните колони (код на държава, сесия или година, стойност). Налични: {h[:12]}')
        series = {}
        for row in r:
            code = CODE_ALIASES.get((row.get(iso) or '').strip().upper(), (row.get(iso) or '').strip().upper())
            if code not in scope:
                continue
            try:
                v = float(row[val])
                y = int(row[yr]) if yr and row.get(yr) else int(float(row[ses])) + 1945
            except (TypeError, ValueError):
                continue
            series.setdefault(code, {})[y] = v
    return {k: [{'year': y, 'value': round(v, 4)} for y, v in sorted(d.items())] for k, d in series.items()}


def run(csv_path, root=ROOT, source_label='Voeten, United Nations General Assembly Voting Data, Harvard Dataverse'):
    root = Path(root)
    scope = set(json.loads((root / 'engine/observatory_scope.json').read_text(encoding='utf-8'))['entities'])
    series = parse(csv_path, scope)
    if len(series.get('BGR', [])) < MIN_SESSIONS:
        raise SchemaError(f'За България има {len(series.get("BGR", []))} сесии; изискват се поне {MIN_SESSIONS}. Файлът не е приет.')
    out = {'schema': 'strata.idealpoints/1', 'source': source_label, 'method': 'Bailey, Strezhnev and Voeten (2017), Journal of Conflict Resolution 61(2)', 'series': series, 'note': 'Година = сесия + 1945, когато файлът не съдържа отделна година.'}
    dest = root / 'site/data/idealpoints.json'
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--csv', required=True)
    p.add_argument('--root', default=str(ROOT))
    a = p.parse_args()
    o = run(a.csv, Path(a.root))
    print({k: len(v) for k, v in o['series'].items()})
