"""Private, read-only search of catalogue titles, source-language notes and research jobs."""
import argparse
from contextlib import closing
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import unicodedata

if __package__:
    from . import inventory
else:
    import inventory

ORIGIN = {
    'commit': '0c0f814adec714aef2fe68303f067b6131c500b0',
    'blob': '5072df6d4ebb9425d4ae97bc17edbc0750200227',
    'sha256': '875fd1763aaa7f5970c14c71b75b6857985ae3106b920c069f8e540a9505db4c',
}
PROJECTION = '8ddb8bfbebc4dd79bd41bea5b99173e90f2e1c5bf69e78f5f9d628043d86a9c5'
SCHEMA = """
CREATE TABLE item(
    id TEXT PRIMARY KEY, source TEXT, entity TEXT, category TEXT, url TEXT,
    title TEXT, published TEXT, seen TEXT, source_kind TEXT,
    legacy_id TEXT NOT NULL UNIQUE, legacy_version BLOB NOT NULL) WITHOUT ROWID;
CREATE TABLE publisher(
    id TEXT PRIMARY KEY, name TEXT, url TEXT, tier TEXT, origin TEXT,
    status TEXT, checked TEXT) WITHOUT ROWID;
CREATE TABLE note(
    id TEXT PRIMARY KEY, entity TEXT, kind TEXT, evidence_id TEXT REFERENCES item(id),
    proposition TEXT, event_date TEXT, actor TEXT, legal_status TEXT, locator TEXT,
    bg_relevance TEXT, review TEXT, created TEXT) WITHOUT ROWID;
CREATE TABLE job(
    id TEXT PRIMARY KEY, entity TEXT, question TEXT, created TEXT, status TEXT,
    result TEXT, completed TEXT) WITHOUT ROWID;
CREATE TABLE citation(
    job TEXT REFERENCES job(id), ordinal INTEGER, item TEXT REFERENCES item(id),
    PRIMARY KEY(job,ordinal)) WITHOUT ROWID;
CREATE TABLE origin(commit_sha TEXT, blob_sha TEXT, sha256 TEXT);
"""


def _digest(obj):
    return sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def _seal(db):
    value = sha256()
    for table in ('item', 'publisher', 'note', 'job', 'citation', 'origin'):
        value.update(table.encode())
        for row in db.execute(f'SELECT * FROM {table} ORDER BY 1,2'):
            for field in row:
                if field is None:
                    value.update(b'N')
                else:
                    raw = field if isinstance(field, bytes) else str(field).encode()
                    value.update(b'V' + len(raw).to_bytes(4, 'big') + raw)
    return value.hexdigest()


def _counts(db):
    return {key: db.execute('SELECT count(*) FROM ' + source).fetchone()[0]
            for key, source in [('items', 'item'), ('notes', 'note'), ('jobs', 'job'),
                                ('completed', "job WHERE status='completed'"),
                                ('pending', "job WHERE status='pending'"),
                                ('linked_items', '(SELECT DISTINCT evidence_id FROM note)')]}


def _populate(source, db, mapping):
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript(SCHEMA)
    db.execute('INSERT INTO origin VALUES(?,?,?)', (ORIGIN['commit'], ORIGIN['blob'], ORIGIN['sha256']))
    db.executemany('INSERT INTO publisher VALUES(?,?,?,?,?,?,?)', source.execute(
        'SELECT id,name,url,tier,origin,status,checked FROM sources '
        'WHERE id IN (SELECT source FROM items) ORDER BY id'))
    records = source.execute(
        'SELECT id,source,entity,category,url,title,published,seen,kind FROM items ORDER BY id')
    db.executemany('INSERT INTO item VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                   ((*r, mapping[r[0]][0], bytes.fromhex(mapping[r[0]][1])) for r in records))
    db.executemany('INSERT INTO note VALUES(?,?,?,?,?,?,?,?,?,?,?,?)', source.execute(
        'SELECT id,entity,kind,evidence_id,proposition,event_date,actor,legal_status,locator,'
        'bg_relevance,review,created FROM evidence_notes ORDER BY id'))
    db.executemany('INSERT INTO job VALUES(?,?,?,?,?,?,?)', source.execute(
        'SELECT id,entity,question,created,status,result,completed FROM jobs ORDER BY id'))
    for job, result in db.execute('SELECT id,result FROM job WHERE result IS NOT NULL ORDER BY id'):
        ids = json.loads(result)['evidence_ids']
        db.executemany('INSERT INTO citation VALUES(?,?,?)',
                       ((job, n, item) for n, item in enumerate(ids, 1)))
    db.execute('CREATE INDEX by_item ON note(evidence_id)')
    db.execute('CREATE INDEX cited ON citation(item)')
    if (db.execute('SELECT 1 FROM note n JOIN item i ON i.id=n.evidence_id '
                   'WHERE n.entity!=i.entity LIMIT 1').fetchone()
            or db.execute('SELECT 1 FROM citation c JOIN job j ON j.id=c.job '
                          'JOIN item i ON i.id=c.item WHERE j.entity!=i.entity LIMIT 1').fetchone()):
        raise ValueError('The source and its reference disagree on the entity.')


def _mapping(root):
    import bridge
    import analytics
    return {r['id']: ('LEG-' + analytics._fingerprint(analytics._json(r))[:24], r['version'])
            for r in bridge.records(root) if r['origin'] == 'Source catalogue'}


def build(root, target):
    root, target = Path(root).resolve(), Path(target)
    checkpoint = root / inventory.DATABASE
    receipt = inventory.read(inventory.RECEIPT)
    if (receipt['base'] != ORIGIN['commit'] or receipt['audit']['inputs'] != inventory.fingerprint(root)
            or sha256(checkpoint.read_bytes()).hexdigest() != ORIGIN['sha256']):
        raise ValueError('The base archive differs from the verified pin.')
    if 'public' in target.resolve().parts or target.suffix != '.sqlite3':
        raise ValueError('Use a new private SQLite file.')
    target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    os.close(os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    try:
        with inventory.archive(checkpoint) as src, closing(sqlite3.connect(target)) as db:
            with db:
                _populate(src, db, _mapping(root))
            db.execute('VACUUM')
        if inventory.fingerprint(root) != receipt['audit']['inputs']:
            raise ValueError('The source changed during projection.')
        return verify(target)
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def verify(path):
    with inventory.archive(Path(path)) as db:
        if _seal(db) != PROJECTION:
            raise ValueError('The original-language index differs from the verified projection.')
        return _counts(db)


def _file_key(path):
    state = path.stat()
    if (path.is_symlink() or not path.is_file()
            or any(Path(str(path) + end).exists() for end in ('-wal', '-journal', '-shm'))):
        raise ValueError('A closed private snapshot is required.')
    return state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns, state.st_ctime_ns


@lru_cache(maxsize=4)
def _verified(path, key, pin):
    counts = verify(path)
    if _file_key(path) != key:
        raise ValueError('The archive changed during verification.')
    return counts


def _normal(text):
    return unicodedata.normalize('NFC', text or '').casefold()


def _note(row):
    note = dict(row)
    note['version'] = _digest(note)
    return note


def _detail(db, key):
    row = db.execute('SELECT * FROM item WHERE id=? OR legacy_id=?', (key, key)).fetchone()
    if row:
        result = dict(row)
        result['legacy_version'] = result['legacy_version'].hex()
        result['kind'] = 'item'
        original = {k: v for k, v in result.items() if k not in
                    ('legacy_id', 'legacy_version', 'source_kind', 'kind')}
        result['version'] = _digest(dict(original, kind=result['source_kind']))
        publisher = db.execute('SELECT * FROM publisher WHERE id=?', (result['source'],)).fetchone()
        result['source_status'] = publisher['status'] if publisher else 'No registry match'
        result['publisher'] = dict(publisher) if publisher else None
        result['notes'] = [_note(r) for r in db.execute(
            'SELECT * FROM note WHERE evidence_id=? ORDER BY id', (result['id'],))]
        result['jobs'] = [dict(r) for r in db.execute(
            'SELECT j.id,j.question,j.status,j.completed FROM job j JOIN citation c ON c.job=j.id '
            'WHERE c.item=? ORDER BY j.id', (result['id'],))]
        return result
    row = db.execute('SELECT * FROM note WHERE id=?', (key,)).fetchone()
    if row:
        note = _note(row)
        note['note_kind'] = note.pop('kind')
        return dict(note, kind='note')
    row = db.execute('SELECT * FROM job WHERE id=?', (key,)).fetchone()
    if row:
        job = dict(row)
        job['version'] = _digest(job)
        result = json.loads(job.pop('result') or '{}')
        references = [dict(r) for r in db.execute(
            'SELECT i.id,i.title,i.url FROM citation c JOIN item i ON i.id=c.item '
            'WHERE c.job=? ORDER BY c.ordinal', (key,))]
        return dict(job, kind='job', analysis=result.get('analysis') or '',
                    review=result.get('status') or 'No result', references=references)
    raise ValueError('Unknown archive identifier.')


def _page(db, kind, term, offset):
    where = ''
    if term:
        # Match literal substrings without treating user input as a search expression.
        db.create_function('has_term', -1, lambda *fields: any(term in _normal(f) for f in fields))
    if kind == 'item':
        sql = """SELECT i.id,'item' AS kind,i.entity,i.title,i.url AS excerpt,
                 coalesce(nullif(i.published,''),i.seen) AS date,
                 CASE WHEN nullif(i.published,'') IS NULL THEN 'Seen' ELSE 'Published' END AS date_basis,
                 i.source_kind AS status,
                 (SELECT count(*) FROM note n WHERE n.evidence_id=i.id) AS notes FROM item i"""
        if term:
            where = """ WHERE has_term(i.id,i.legacy_id,i.entity,i.category,i.title,i.url)
                         OR i.id IN (SELECT evidence_id FROM note WHERE
                           has_term(proposition,locator,actor,legal_status,bg_relevance,id))"""
    elif kind == 'note':
        sql = """SELECT id,'note' AS kind,entity,coalesce(nullif(actor,''),entity) AS title,
                 substr(proposition,1,260) AS excerpt,coalesce(nullif(event_date,''),created) AS date,
                 CASE WHEN nullif(event_date,'') IS NULL THEN 'Created' ELSE 'Event' END AS date_basis,
                 review AS status,1 AS notes FROM note"""
        if term:
            where = ' WHERE has_term(id,evidence_id,entity,kind,proposition,actor,locator,legal_status,bg_relevance)'
    else:
        sql = """SELECT id,'job' AS kind,entity,question AS title,
                 substr(coalesce(json_extract(result,'$.analysis'),''),1,260) AS excerpt,
                 coalesce(completed,created) AS date,
                 CASE WHEN completed IS NULL THEN 'Created' ELSE 'Completed' END AS date_basis,
                 status,0 AS notes FROM job"""
        if term:
            where = ' WHERE has_term(id,entity,question,result)'
    return [dict(row) for row in db.execute(sql + where + ' ORDER BY date DESC,id LIMIT 21 OFFSET ?',
                                            (offset,))]


def dashboard(path, query):
    """Call only from an authenticated staff route in an active private installation."""
    path = Path(path)
    if not path.is_file():
        raise ValueError('Private original-language archive unavailable.')
    kind = query.get('kind') or 'item'
    term = _normal(query.get('term', '')).strip()
    offset = int(query.get('offset', 0))
    key = query.get('record') or query.get('item')
    if kind not in ('item', 'note', 'job') or len(term) > 200 or not 0 <= offset <= 100000:
        raise ValueError('Invalid archive search options.')
    identity = _file_key(path)
    counts = _verified(path, identity, PROJECTION)
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.row_factory = sqlite3.Row
        rows = _page(db, kind, term, offset)
        selected = _detail(db, key) if key else None
        if _file_key(path) != identity:
            raise ValueError('The archive changed while reading.')
        return dict(counts=counts.copy(), origin=ORIGIN.copy(), rows=rows[:20], more=len(rows) > 20,
                    record=selected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['build', 'verify', 'search'])
    parser.add_argument('file', type=Path)
    parser.add_argument('--root', type=Path, default=inventory.HERE.parent)
    parser.add_argument('--term', default='')
    parser.add_argument('--kind', default='item')
    parser.add_argument('--record')
    parser.add_argument('--offset', type=int, default=0)
    args = parser.parse_args()
    if args.action == 'build':
        output = build(args.root, args.file)
    elif args.action == 'verify':
        output = verify(args.file)
    else:
        output = dashboard(args.file, vars(args))
    print(json.dumps(output, ensure_ascii=False, indent=2))
