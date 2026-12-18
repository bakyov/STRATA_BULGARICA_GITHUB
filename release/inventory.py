"""Audit an offline, quiescent STRATA archive. Never import or approve material."""
import argparse
from collections import Counter
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from urllib.parse import urlsplit, urlunsplit

if __package__:
    from .audit import examine
else:
    from audit import examine


HERE = Path(__file__).resolve().parent
RECEIPT = HERE / 'docs' / 'INVENTORY.json'
DATABASE = 'github-state/strata.sqlite'
FILES = (DATABASE, 'engine/forecast_registry.json', 'engine/monitors.json',
         'engine/priority_forecasts.json', 'engine/api_sources.json',
         'engine/source_registry.json', 'engine/config.json', 'vps/registry.json',
         'github-state/assimilation-audit.json', 'github-state/mass/syntheses.json')


def key(*parts):
    """Match the historical vps/knowledge.py identity rules."""
    return sha256('|'.join(map(str, parts)).encode()).hexdigest()[:24]


def document_key(entity, category, url):
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password:
        raise ValueError('Invalid document source')
    canonical = urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path or '/',
                            parts.query, ''))
    return key(entity, category, canonical)


def read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Missing or linked audit input')
    return json.loads(path.read_bytes())


@contextmanager
def archive(path):
    """An immutable connection is safe only on a stopped, self-contained copy."""
    if path.is_symlink() or not path.is_file():
        raise ValueError('Missing or linked database')
    if any(path.with_name(path.name + suffix).exists() for suffix in ('-wal', '-journal', '-shm')):
        raise ValueError('Audit a closed snapshot without journal files')
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('SQLite integrity check failed')
        if db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('Foreign key check failed')
        yield db


def packets(db, paths):
    """Test stored identities, evidence links, exact analysis bodies and byte receipts."""
    seen, claims, urls, jobs = set(), set(), set(), set()
    errors, counts, states = Counter(), Counter(), Counter()
    applied = {r[0] for r in db.execute('SELECT name FROM applied_knowledge_updates')}
    checkpoints = {(n, h): s for n, h, s in db.execute(
        'SELECT name,digest,status FROM knowledge_update_checkpoints')}
    paths = sorted(paths)
    if not paths:
        raise ValueError('No knowledge packets')
    for path in paths:
        packet = read(path)
        if packet.get('schema') != 'strata.knowledge/1' or not packet.get('records'):
            raise ValueError('Invalid knowledge packet')
        digest = sha256(path.read_bytes()).hexdigest()
        status = checkpoints.get((path.name, digest), 'absent')
        states[status] += 1
        if status not in ('legacy_observed', 'applied', 'duplicate') or path.name not in applied:
            errors['unreconciled_packets'] += 1
        counts['missing_asof'] += int(not packet.get('asof'))
        for x in packet['records']:
            kind, entity = x['type'], x['entity']
            counts[kind] += 1
            if kind == 'document':
                uid = document_key(entity, x['category'], x['url'])
                urls.add(x['url'])
                seen.add(uid)
                counts['undated_documents'] += int(not x.get('published'))
                if not db.execute('SELECT 1 FROM items WHERE id=? AND entity=? AND category=?',
                                  (uid, entity, x['category'])).fetchone():
                    errors['missing_documents'] += 1
            elif kind == 'claim':
                uid = x.get('evidence_id') or document_key(entity, x['evidence_category'],
                                                           x['evidence_url'])
                locator = x['locator'].strip()
                body = x['proposition'].strip()
                claim = key(entity, x['kind'], uid, body, locator, x.get('event_date') or None,
                            (x.get('actor') or entity).strip(), x.get('legal_status', '').strip(),
                            x.get('bg_relevance', '').strip())
                claims.add(claim)
                if not locator or not body:
                    errors['empty_claim_or_locator'] += 1
                found = db.execute(
                    'SELECT n.proposition,n.locator FROM evidence_notes n JOIN items i '
                    'ON i.id=n.evidence_id AND i.entity=n.entity '
                    'WHERE n.id=? AND n.entity=? AND n.evidence_id=?', (claim, entity, uid)
                ).fetchone()
                if found != (body, locator):
                    errors['missing_or_changed_claims'] += 1
            elif kind == 'analysis':
                ids = x['evidence_ids']
                question = x['question'].strip()
                job = x.get('job_id') or key('analysis', entity, question, *sorted(set(ids)))[:16]
                jobs.add(job)
                title = db.execute(
                    "SELECT result FROM jobs WHERE id=? AND entity=? AND question=? AND status='completed'",
                    (job, entity, question)).fetchone()
                stored = json.loads(title[0]) if title else {}
                if (not ids or stored.get('analysis') != x['analysis'].strip()
                        or stored.get('evidence_ids') != list(dict.fromkeys(ids))):
                    errors['missing_or_changed_analyses'] += 1
                for uid in ids:
                    counts['analysis_references'] += 1
                    if not db.execute('SELECT 1 FROM items WHERE id=? AND entity=?',
                                      (uid, entity)).fetchone():
                        errors['unresolved_analysis_references'] += 1
            else:
                raise ValueError('Unexpected packet record type')
    if applied - {p.name for p in paths}:
        errors['missing_applied_packets'] += len(applied - {p.name for p in paths})
    return dict(files=len(paths), records=dict(counts), unique_document_keys=len(seen),
                distinct_urls=len(urls), unique_claim_keys=len(claims), unique_job_keys=len(jobs),
                current_receipts=dict(states), all_receipts=dict(Counter(checkpoints.values())),
                errors=dict(errors))


def fingerprint(root):
    """Bind the receipt to all audited inputs, including the complete queue shard set."""
    fixed = [root / p for p in FILES]
    queue = root / 'github-state/mass'
    shards = sorted(queue.glob('queue-*.json'))
    if {p.name for p in shards} != {f'queue-{n:02x}.json' for n in range(256)}:
        raise ValueError('Incomplete or unexpected queue shards')
    sources = fixed + shards + sorted(queue.glob('quota*.json')) + sorted((root / 'vps/updates').glob('*.json'))
    digest = sha256()
    for path in sources:
        rel = path.relative_to(root)
        if path.resolve() != path or not path.is_file():
            raise ValueError('Missing or linked audit input')
        digest.update(rel.as_posix().encode() + b'\0')
        digest.update(sha256(path.read_bytes()).digest())
    return {'files': len(sources), 'sha256': digest.hexdigest()}


def inspect(root):
    root = Path(root).resolve()
    inputs = fingerprint(root)
    with archive(root / DATABASE) as db:
        reconciliation = packets(db, (root / 'vps/updates').glob('*.json'))
        def groups(query):
            return dict(db.execute(query))
        notes = db.execute(
            "SELECT count(DISTINCT evidence_id),count(DISTINCT proposition),"
            "sum(trim(coalesce(event_date,''))='') FROM evidence_notes").fetchone()
        missing = db.execute('SELECT count(*) FROM evidence_notes n LEFT JOIN items i '
                             'ON n.evidence_id=i.id AND n.entity=i.entity WHERE i.id IS NULL').fetchone()[0]
        if missing:
            reconciliation['errors']['unlinked_notes'] = missing
        ledger = dict(distinct_items_with_notes=notes[0], distinct_propositions=notes[1],
                      undated_notes=notes[2],
                      note_review=groups('SELECT review,count(*) FROM evidence_notes GROUP BY review'),
                      work=groups('SELECT status,count(*) FROM analysis_work GROUP BY status'),
                      jobs=groups('SELECT status,count(*) FROM jobs GROUP BY status'))
    summary = examine(root)
    forecasts = read(root / 'engine/forecast_registry.json')
    source = read(root / 'vps/registry.json')
    routing = read(root / 'github-state/assimilation-audit.json')
    config = read(root / 'engine/config.json')
    scoreable = [f for f in forecasts if f.get('eligible_for_evaluation') is True
                 and f.get('outcome') in (0, 1) and f.get('probability') is not None]
    summary.update(inputs=inputs, ledger=ledger, packets=reconciliation,
                   sources_configured={'registry': len(read(root / 'engine/source_registry.json')),
                                       'apis': len(read(root / 'engine/api_sources.json')['apis']),
                                       'vps': {k: len(v) for k, v in source.items()},
                                       'lanes': {k: len(config[k]) for k in (
                                           'feeds', 'archives', 'indicators', 'legal_sources',
                                           'media_queries', 'crossref_topics')}},
                   syntheses=dict(Counter(x.get('status') for x in
                                          read(root / 'github-state/mass/syntheses.json').values())),
                   review={k: len(routing[k]) if k == 'no_context' else routing[k]
                           for k in ('eligible', 'routed', 'no_context',
                                                    'risk_pairs', 'verified_pairs', 'pending_pairs')},
                   monitors=len(read(root / 'engine/monitors.json')['monitors']),
                   priority_forecasts=len(read(root / 'engine/priority_forecasts.json')['forecasts']),
                   forecast_registry={'questions': len(forecasts),
                                      'without_outcome': sum(f.get('outcome') is None for f in forecasts),
                                      'eligible_resolved_point_predictions': len(scoreable)})
    if inputs != fingerprint(root):
        raise ValueError('Audit inputs changed while reading')
    return json.loads(json.dumps(summary, allow_nan=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', default=HERE.parent, type=Path)
    parser.add_argument('--check', action='store_true', help='Require the pinned analytical receipt')
    args = parser.parse_args(argv)
    try:
        report = inspect(args.root)
        drift = args.check and report != read(RECEIPT)['audit']
        print(json.dumps(report, indent=2, sort_keys=True))
        if drift:
            print('Inputs or metrics differ from the pinned audit.', file=sys.stderr)
        return int(bool(drift or report['packets']['errors']))
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, AttributeError, AssertionError) as exc:
        print(f'Incomplete audit ({type(exc).__name__}). Check the offline snapshot.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
