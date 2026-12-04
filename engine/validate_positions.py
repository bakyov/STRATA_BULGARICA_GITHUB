"""Validate the rule-based extraction of explicit state positions against a hand-annotated gold set.

Gold set: engine/annotations/positions_gold.jsonl, one JSON object per document:
    {"url": "...", "body_sha256": "...", "annotator": "...", "date": "YYYY-MM-DD",
     "claims": [{"stance": "support|oppose|condemn|call|welcome", "object_key": "..."}]}
An empty "claims" list means the annotator found no explicit position in the document.

The module compares the gold set with the extracted documents (site/data/**/position-doc-*.json)
and writes site/data/validation.json. The public interface shows the positions module only when
status == "passed": at least MIN_DOCS annotated documents and precision >= MIN_PRECISION.
"""
import argparse
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIN_DOCS = 200
MIN_PRECISION = 0.80


def key(stance, obj):
    return (str(stance or '').strip().lower(), re.sub(r'\s+', ' ', str(obj or '').strip().lower()))


def load_extracted(root):
    out = {}
    for p in (root / 'site/data').rglob('position-doc-*.json'):
        try:
            data = json.loads(p.read_text(encoding='utf-8'))
        except json.JSONDecodeError:
            continue
        docs = data if isinstance(data, list) else data.get('documents', [data])
        for d in docs:
            if isinstance(d, dict) and d.get('url'):
                out[d['url']] = d
    return out


def load_gold(path):
    rows = []
    if not path.exists():
        return rows
    for n, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if line.strip():
            g = json.loads(line)
            if 'url' not in g or 'claims' not in g:
                raise ValueError(f'Ред {n}: липсват полета url или claims')
            rows.append(g)
    return rows


def evaluate(gold, extracted):
    tp = fp = fn = 0
    used = stale = 0
    for g in gold:
        d = extracted.get(g['url'])
        if not d:
            continue
        if g.get('body_sha256') and d.get('body_sha256') and g['body_sha256'] != d['body_sha256']:
            stale += 1
            continue
        used += 1
        want = {key(c.get('stance'), c.get('object_key')) for c in g['claims']}
        got = {key(c.get('stance'), c.get('object_key')) for c in d.get('claims', []) if not c.get('truncated')}
        tp += len(want & got); fp += len(got - want); fn += len(want - got)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    return {'documents': used, 'stale_annotations': stale, 'tp': tp, 'fp': fp, 'fn': fn,
            'precision': round(precision, 3) if precision is not None else None,
            'recall': round(recall, 3) if recall is not None else None}


def run(root=ROOT):
    root = Path(root)
    gold = load_gold(root / 'engine/annotations/positions_gold.jsonl')
    res = evaluate(gold, load_extracted(root)) if gold else {'documents': 0}
    if not gold:
        status = 'not_started'
    elif res['documents'] < MIN_DOCS:
        status = 'insufficient'
    elif (res['precision'] or 0) >= MIN_PRECISION:
        status = 'passed'
    else:
        status = 'failed'
    out = dict(res, status=status, thresholds={'documents': MIN_DOCS, 'precision': MIN_PRECISION}, checked=date.today().isoformat())
    (root / 'site/data/validation.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root', default=str(ROOT))
    print(run(Path(p.parse_args().root)))
