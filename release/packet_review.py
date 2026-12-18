"""Private, read-only search for pinned source packets. No import or publication path."""
import argparse
from collections import defaultdict
from contextlib import closing
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import unicodedata

if __package__:
    from . import inventory
else:
    import inventory

# SHA-256 binds scope, branch, revision, path and original packet bytes across the whole set.
PACKETS = 'fd6ffed3ed1eea883866f14c67a02494b4ccf486f64897cd822f5fc89de3c351'
RECEIPT_HASH = '2ea04e02cffca47dc3eeb66671cd00d6711a16f6721e375f9f18215c6c7ee91f'
CHECKPOINT = '875fd1763aaa7f5970c14c71b75b6857985ae3106b920c069f8e540a9505db4c'
SCHEMA = """
CREATE TABLE packet(
 id INTEGER PRIMARY KEY, scope TEXT NOT NULL CHECK(scope IN ('current','branch')),
 branch TEXT, commit_sha TEXT, path TEXT, blob_sha TEXT, sha256 TEXT, original BLOB,
 UNIQUE(commit_sha,path));
CREATE TABLE record(
 id INTEGER PRIMARY KEY, packet INTEGER REFERENCES packet(id), ordinal INTEGER,
 kind TEXT, entity TEXT, title TEXT, text TEXT, locator TEXT, raw TEXT, searchable TEXT,
 flags TEXT, state TEXT DEFAULT 'Unreviewed' CHECK(state='Unreviewed'), UNIQUE(packet,ordinal));
CREATE TABLE evidence(
 record INTEGER REFERENCES record(id), ordinal INTEGER, item TEXT, url TEXT, title TEXT,
 status TEXT, records TEXT, PRIMARY KEY(record,ordinal));
CREATE TABLE relation(
 record INTEGER REFERENCES record(id), other INTEGER REFERENCES record(id), reason TEXT,
 PRIMARY KEY(record,other,reason));
CREATE TABLE receipt(version TEXT, packet_hash TEXT, rows_hash TEXT, counts TEXT);
CREATE INDEX record_filter ON record(kind,packet);
"""
FIELDS = """SELECT r.id,p.scope,r.kind,r.entity,r.title,substr(r.text,1,260) AS excerpt,
            p.path,p.branch,p.sha256,r.locator,r.flags,r.state"""
FROM = " FROM record r JOIN packet p ON p.id=r.packet "
FLAGS = ('duplicate', 'attribution', 'context', 'unresolved')


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'), sort_keys=True, allow_nan=False)


def norm(text):
    return ' '.join(unicodedata.normalize('NFC', text).casefold().split())


def blob(raw):
    return sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def read_origin(repo, directory, commit, path, sha):
    """Use a local blob directory or a pinned commit in an existing offline Git clone."""
    if (not re.fullmatch('[a-f0-9]{40}', commit) or not re.fullmatch('[a-f0-9]{40}', sha)
            or not re.fullmatch(r'vps/updates/[a-zA-Z0-9._-]+\.json', path)):
        raise ValueError('Invalid packet origin')
    if directory is not None:
        source = Path(directory) / (sha + '.json')
        if source.is_symlink() or source.stat().st_size > 1_000_000:
            raise ValueError('Invalid packet file')
        raw = source.read_bytes()
    else:
        env = dict(os.environ, GIT_ALLOW_PROTOCOL='', GIT_NO_LAZY_FETCH='1', GIT_NO_REPLACE_OBJECTS='1')
        raw = subprocess.check_output(['git', '-C', str(repo), 'cat-file', 'blob', commit + ':' + path],
                                      env=env, timeout=30, stderr=subprocess.DEVNULL)
    if blob(raw) != sha:
        raise ValueError('Candidate packet does not match its pinned Git object')
    return raw


def origins(root, directory=None, repo=None):
    receipt = inventory.read(inventory.RECEIPT)
    heads = {r[0]: r[1] for r in receipt['branches']}
    base = 'release/3.0.0'
    for path in sorted((root / 'vps/updates').glob('*.json')):
        if path.resolve() != path or path.stat().st_size > 1_000_000:
            raise ValueError('Invalid archive input')
        yield 'current', base, heads[base], path.relative_to(root).as_posix(), path.read_bytes()
    for branch, path, oid, relation, *_ in receipt['other_packets']:
        if relation != 'absent path':
            continue  # The failed, superseded revision remains in the audit receipt.
        revision = heads[branch]
        yield 'branch', branch, revision, path, read_origin(repo or root, directory, revision, path, oid)


def check_set(packets):
    values = sorted([scope, branch, rev, path, sha256(data).hexdigest()]
                    for scope, branch, rev, path, data in packets)
    if sha256(encode(values).encode()).hexdigest() != PACKETS:
        raise ValueError('The packet set differs from the audit pin')


def compare(claims):
    """Keep distinct entity records, even where an identical passage is reused."""
    bodies, locations = defaultdict(list), defaultdict(list)
    for rid, item, source in claims:
        wording = norm(item['proposition'])
        actor = norm(item.get('actor', ''))
        attribution = (source, actor, norm(item.get('legal_status', '')), item.get('event_date'))
        bodies[wording].append((rid, attribution))
        locator = norm(item['locator'])
        if locator:
            locations[source, locator].append((rid, wording, actor))
    for group in bodies.values():
        for rid, origin in group:
            for other, alternative in group:
                if rid != other:
                    yield rid, other, 'duplicate'
                    if origin != alternative:
                        yield rid, other, 'attribution'
    for group in locations.values():
        for rid, statement, actor in group:
            for other, alternative, other_actor in group:
                if rid != other and statement != alternative:
                    yield rid, other, 'context'
                    if actor != other_actor:
                        yield rid, other, 'attribution'


def populate(db, packets, items):
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript(SCHEMA)
    catalogue, linked, claims = defaultdict(list), [], []
    labels = defaultdict(set)
    counts = dict.fromkeys(('packets', 'branch_packets', 'records', 'analyses', 'branch_analyses',
                            'claims', 'documents', 'duplicates', 'attributions', 'contexts',
                            'unresolved'), 0)
    for pid, (scope, branch, rev, path, data) in enumerate(packets, 1):
        packet = json.loads(data)
        if packet.get('schema') != 'strata.knowledge/1' or not packet.get('records'):
            raise ValueError('Invalid knowledge packet')
        db.execute('INSERT INTO packet VALUES(?,?,?,?,?,?,?,?)',
                   (pid, scope, branch, rev, path, blob(data), sha256(data).hexdigest(), data))
        counts['packets'] += 1
        counts['branch_packets'] += scope == 'branch'
        for ordinal, obj in enumerate(packet['records'], 1):
            counts['records'] += 1
            rid, kind, entity = counts['records'], obj['type'], obj['entity']
            if kind == 'document':
                counts['documents'] += 1
                title, body = obj['title'], obj['url']
                uid = inventory.document_key(entity, obj['category'], body)
                catalogue[entity, uid].append((rid, title, body))
                ids = [uid]
            elif kind == 'claim':
                counts['claims'] += 1
                title, body = obj.get('actor') or entity, obj['proposition']
                uid = obj.get('evidence_id') or inventory.document_key(
                    entity, obj['evidence_category'], obj['evidence_url'])
                ids = [uid]
            elif kind == 'analysis':
                counts['analyses'] += 1
                counts['branch_analyses'] += scope == 'branch'
                title, body = obj['question'], obj['analysis']
                ids = obj['evidence_ids']
            else:
                raise ValueError('Unexpected packet record')
            if not body.strip() or not ids:
                raise ValueError('Missing source or text')
            raw = encode(obj)
            index = norm(' '.join([path, branch, *ids, *[str(v) for v in obj.values()]]))
            db.execute('''INSERT INTO record(id,packet,ordinal,kind,entity,title,text,locator,raw,
                        searchable,flags) VALUES(?,?,?,?,?,?,?,?,?,?,?)''',
                       (rid, pid, ordinal, kind, entity, title, body, obj.get('locator', ''), raw, index, '[]'))
            linked.append((rid, obj, ids))
    for rid, obj, ids in linked:
        for i, uid in enumerate(ids, 1):
            key = (obj['entity'], uid)
            docs = catalogue.get(key, [])
            if key in items:
                title, url = items[key]
                status = 'Archive and packet' if docs else 'Archive metadata only'
            elif docs:
                _, title, url = docs[0]
                status = 'Packet only'
            else:
                title, url, status = '', '', 'Unresolved'
                labels[rid].add('unresolved')
            db.execute('INSERT INTO evidence VALUES(?,?,?,?,?,?,?)',
                       (rid, i, uid, url, title, status, encode([r[0] for r in docs])))
            if obj['type'] == 'claim':
                claims.append((rid, obj, url or uid))
    for rid, other, reason in compare(claims):
        db.execute('INSERT INTO relation VALUES(?,?,?)', (rid, other, reason))
        labels[rid].add(reason)
    for rid, flags in labels.items():
        db.execute('UPDATE record SET flags=? WHERE id=?', (encode(sorted(flags)), rid))
        for flag in flags:
            counts[flag + ('s' if flag != 'unresolved' else '')] += 1
    return counts


def rows_hash(db):
    value = sha256()
    for table in ('packet', 'record', 'evidence', 'relation'):
        columns = 'id,scope,branch,commit_sha,path,blob_sha,sha256' if table == 'packet' else '*'
        for row in db.execute(f'SELECT {columns} FROM {table} ORDER BY 1,2,3'):
            value.update(encode(list(row)).encode() + b'\n')
    return value.hexdigest()


def build(root, target, directory=None, repo=None):
    root, target = Path(root).resolve(), Path(target)
    packets = list(origins(root, directory, repo))
    check_set(packets)
    dbpath = root / inventory.DATABASE
    if dbpath.resolve() != dbpath or sha256(dbpath.read_bytes()).hexdigest() != CHECKPOINT:
        raise ValueError('Archive differs from the audit pin')
    with inventory.archive(dbpath) as source:
        items = {(entity, uid): (title, url) for entity, uid, title, url in source.execute(
            'SELECT entity,id,title,url FROM items')}
    if sha256(dbpath.read_bytes()).hexdigest() != CHECKPOINT:
        raise ValueError('Archive changed during inspection')
    target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    if 'public' in target.resolve().parts or target.suffix != '.sqlite3':
        raise ValueError('Use a new private SQLite file')
    os.close(os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    try:
        with closing(sqlite3.connect(target)) as db, db:
            counts = populate(db, packets, items)
            db.execute("INSERT INTO receipt VALUES('packets/1',?,?,?)",
                       (PACKETS, rows_hash(db), encode(counts)))
        return verify(target)
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def _verify(db):
    data = db.execute('SELECT version,packet_hash,rows_hash,counts FROM receipt').fetchall()
    if (len(data) != 1 or sha256(encode(list(data[0])).encode()).hexdigest() != RECEIPT_HASH
            or tuple(data[0][:2]) != ('packets/1', PACKETS) or data[0][2] != rows_hash(db)):
        raise ValueError('Staging receipt mismatch')
    check_set(db.execute('SELECT scope,branch,commit_sha,path,original FROM packet'))
    for oid, sha, raw in db.execute('SELECT blob_sha,sha256,original FROM packet'):
        if blob(raw) != oid or sha256(raw).hexdigest() != sha:
            raise ValueError('Packet bytes differ from the stored reference')
    return json.loads(data[0][3])


def verify(path):
    with inventory.archive(Path(path)) as db:
        return _verify(db)


def _entry(row):
    result = dict(row)
    result['flags'] = json.loads(result['flags'])
    return result


def dashboard(path, query):
    """The caller enforces owner-package access and the authenticated staff role."""
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError('Private packet index unavailable.')
    offset = int(query.get('offset', 0))
    term = norm(query.get('term', ''))
    if len(term) > 200 or not 0 <= offset <= 100000:
        raise ValueError('Invalid packet search range.')
    where, params = [], []
    for field, column, choices in [('kind', 'r.kind', ('document', 'claim', 'analysis')),
                                   ('scope', 'p.scope', ('current', 'branch')),
                                   ('flag', 'r.flags', FLAGS)]:
        value = query.get(field)
        if not value:
            continue
        if value not in choices:
            raise ValueError('Invalid packet filter.')
        where.append('instr(r.flags,?)>0' if field == 'flag' else column + '=?')
        params.append(value)
    if term:
        where.append('instr(r.searchable,?)>0')
        params.append(term)
    cond = (' WHERE ' + ' AND '.join(where)) if where else ''
    with inventory.archive(path) as db:
        counts = _verify(db)
        db.row_factory = sqlite3.Row
        sql = FIELDS + FROM + cond + " ORDER BY r.kind,p.scope,r.id LIMIT 21 OFFSET ?"
        rows = [_entry(row) for row in db.execute(sql, [*params, offset])]
        result = dict(counts=counts, rows=rows[:20], more=len(rows) > 20, record=None)
        if query.get('record'):
            rid = int(query['record'])
            selected = db.execute(FIELDS + ',r.text,r.raw,r.ordinal,p.commit_sha,p.blob_sha' +
                                  FROM + ' WHERE r.id=?', (rid,)).fetchone()
            if not selected:
                raise ValueError('Unknown packet record.')
            r = _entry(selected)
            r['raw'] = json.loads(r['raw'])
            r['references'] = [dict(id=i, url=u, title=t, status=s, records=json.loads(records))
                               for i, u, t, s, records in db.execute(
                                   'SELECT item,url,title,status,records FROM evidence '
                                   'WHERE record=? ORDER BY ordinal', (rid,))]
            r['related'] = [dict(id=i, reason=why) for i, why in db.execute(
                'SELECT other,reason FROM relation WHERE record=? ORDER BY other,reason', (rid,))]
            result['record'] = r
        return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['build', 'verify', 'search'])
    parser.add_argument('file', type=Path)
    parser.add_argument('--root', type=Path, default=inventory.HERE.parent)
    location = parser.add_mutually_exclusive_group()
    location.add_argument('--directory', type=Path)
    location.add_argument('--repo', type=Path)
    parser.add_argument('--term', default='')
    parser.add_argument('--scope', default='')
    parser.add_argument('--kind', default='')
    parser.add_argument('--flag', default='')
    parser.add_argument('--record', type=int)
    parser.add_argument('--offset', type=int, default=0)
    args = parser.parse_args()
    if args.action == 'build':
        output = build(args.root, args.file, args.directory, args.repo)
    elif args.action == 'verify':
        output = verify(args.file)
    else:
        output = dashboard(args.file, vars(args))
    print(json.dumps(output, ensure_ascii=False, indent=2))
