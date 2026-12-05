"""Publish bounded, content-addressed public metadata shards from durable SQLite.
No text archive, private working notes, job questions or auxiliary datasets.
"""
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl

OFFICIAL = {'exec', 'law', 'statements', 'strategy', 'parliament', 'intl'}
PUBLIC_METADATA = OFFICIAL | {'media', 'doctrine', 'forum', 'data'}

def source_class(category):
    return 'institutional' if category in OFFICIAL else {'media':'media','doctrine':'research','forum':'forum','data':'dataset'}.get(category,'other')
KINDS = {'feed', 'link', 'original_curated_metadata', 'analyst_imported_metadata'}
PAGE = 250

def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')

def atomic(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_bytes(data)
    tmp.replace(path)

def host(url):
    try:
        p = urlsplit(url)
        if p.scheme != 'https' or not p.hostname or p.username or p.password or p.port not in (None, 443):
            return ''
        if any(re.search(r'token|secret|password|signature|api.?key|auth|session', k, re.I) for k, _ in parse_qsl(p.query)):
            return ''
        return p.hostname.lower().removeprefix('www.')
    except (ValueError, TypeError):
        return ''

def build(c, registry, output, page_size=PAGE):
    if not 1 <= page_size <= 1000:
        raise ValueError('invalid shard size')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    # Metadata only, including registered public media, research, forums and data.
    # No article text, personal dossiers, private URLs or working notes.
    allowed = defaultdict(set)
    for s in registry['sources']:
        if s['category'] in PUBLIC_METADATA and host(s['url']):
            allowed[(s['entity'], s['category'])].add(host(s['url']))
    # A curated original document is already intended for public metadata use;
    # all other records need a matching registered institutional host.
    groups = defaultdict(list)
    total = excluded = 0
    urls = set()
    for ident, entity, category, url, title, day, kind in c.execute(
        'SELECT id,entity,category,url,title,published,kind FROM items ORDER BY entity,id'
    ):
        h = host(url)
        if (entity not in registry['entities'] or category not in PUBLIC_METADATA or kind not in KINDS
                or not h or not title or not re.fullmatch(r'[a-f0-9]{24}', ident)
                or (not (kind == 'original_curated_metadata' and category in OFFICIAL) and h not in allowed[(entity, category)])):
            excluded += 1
            continue
        groups[entity].append({'id': ident, 'entity': entity, 'category': category,
                              'url': url, 'title': title, 'date': day or '',
                              'source': h, 'kind': kind, 'source_class': source_class(category), 'content_status': 'metadata_only'})
        total += 1
        urls.add(url)
    # Bibliographic records are separate from collected document records.
    # Only public DOI resolver links or registered research hosts are eligible.
    item_total=total
    item_excluded=excluded
    bibliography_total=bibliography_excluded=0
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bibliography'").fetchone():
        for ident,entity,title,doi,url,day in c.execute('SELECT id,entity,title,doi,url,published FROM bibliography ORDER BY entity,id'):
            h=host(url)
            doi_ok=(h=='doi.org' and isinstance(doi,str) and re.fullmatch(r'10\.\d{4,9}/\S+',doi) and urlsplit(url).path.lstrip('/').casefold()==doi.casefold())
            if (entity not in registry['entities'] or not h or not isinstance(title,str) or not title.strip() or len(title)>1000
                    or not isinstance(ident,str) or not re.fullmatch(r'[a-f0-9]{24}',ident)
                    or not (doi_ok or h in allowed[(entity,'doctrine')])):
                bibliography_excluded+=1
                continue
            key=hashlib.sha256(('bibliography|'+ident).encode()).hexdigest()[:24]
            groups[entity].append({'id':key,'bibliography_id':ident,'entity':entity,'category':'bibliography',
                                   'url':url,'title':title,'date':day or '', 'source':h,'kind':'bibliography_metadata',
                                   'source_class':'research','content_status':'metadata_only'})
            bibliography_total+=1
            urls.add(url)
    total+=bibliography_total
    excluded+=bibliography_excluded
    shards = []
    for entity, rows in sorted(groups.items()):
        rows.sort(key=lambda row:row['id'])
        for start in range(0, len(rows), page_size):
            chunk = rows[start:start+page_size]
            data = encode(chunk)
            digest = hashlib.sha256(data).hexdigest()
            filename = entity + '-' + digest + '.json'
            target = output / filename
            if not target.exists() or target.read_bytes() != data:
                atomic(target, data)
            shards.append({'entity': entity, 'file': filename, 'count': len(chunk),
                           'first': chunk[0]['id'], 'last': chunk[-1]['id']})
    manifest = {'schema': 'strata.catalogue/1', 'count': total, 'unique_urls': len(urls),
                'entities': {k: v['name'] for k, v in registry['entities'].items()},
                'categories': {**{k: v for k, v in registry['categories'].items() if k in PUBLIC_METADATA},'bibliography':'Библиографски сведения'},
                'shards': shards}
    atomic(output / 'index.json', encode(manifest))
    keep = {s['file'] for s in shards}
    for path in output.glob('*.json'):
        if path.name != 'index.json' and path.name not in keep and re.fullmatch(r'[A-Z0-9]+-[a-f0-9]{64}\.json', path.name):
            path.unlink()
    return {'indexed_records': total, 'unique_urls': len(urls), 'excluded_records': excluded,
            'item_indexed_records':item_total,'item_excluded_records':item_excluded,
            'bibliography_indexed_records':bibliography_total,'bibliography_excluded_records':bibliography_excluded}
