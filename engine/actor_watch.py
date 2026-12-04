"""Автоматично наблюдение на регистъра на субектите (engine/actors.json).

Работни режими, всички без външни пакети:
  health     проверка на всеки източник: достъпност, пренасочване към друг адрес, бавен отговор, срок на сертификата,
             промяна на страницата и откриване на емисия (RSS/Atom);
  harvest    изтегляне на заглавия, дати и кратки откъси от емисиите; проверка за остаряла, празна или неправилно датирана емисия;
  scheduled  и двете по разписание: степен А се събира при всяко пускане (на час), степен Б веднъж дневно; всеки изправен
             източник се проверява в свой ден и час, а повреденият при всяко пускане.
Спазват се robots.txt, ограничение на честотата и срок на изпълнението. Пазят се само метаданни и откъс до 240 знака.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import socket
import ssl
import sys
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

import collect

ROOT = Path(__file__).resolve().parents[1]
HEALTH = 'site/data/actor_health.json'
ITEMS = 'site/data/actor_items.json'
ALERTS = 'site/data/actor_alerts.json'
API_HEALTH = 'site/data/api_health.json'
API_HOUR_UTC = 4
KEEP_PER_ACTOR = 60
KEEP_DAYS = 180
EXCERPT = 240
FAIL_ALERT = 3
FEED_TYPES = ('application/rss+xml', 'application/atom+xml', 'application/rdf+xml', 'text/xml', 'application/xml')
KINDS_HARVEST = {'feed', 'site', 'agency', 'archive', 'gazette', 'registry'}

SLOW_SECONDS = 15
CERT_WARN_DAYS = 14
STALE_DAYS = {'A': 14, 'B': 45, 'C': 90}
FUTURE_DAYS = 2
B_HOUR_UTC = 3


def fetch_ex(url):
    """Връща съдържанието и крайния адрес след пренасочвания."""
    collect.check_deadline()
    if not collect.safe_url(url):
        raise ValueError('invalid URL')
    time.sleep(.65)
    with urlopen(Request(url, headers={'User-Agent': collect.AGENT, 'Accept': '*/*'}), timeout=25) as r:
        raw = r.read(collect.MAX_BYTES + 1)
        if len(raw) > collect.MAX_BYTES:
            raise ValueError('response exceeds limit')
        return raw, r.geturl()


def cert_days(host):
    """Оставащи дни до изтичане на сертификата; None, ако не може да се определи; -1 при невалиден сертификат."""
    try:
        with socket.create_connection((host, 443), timeout=10) as s:
            with ssl.create_default_context().wrap_socket(s, server_hostname=host) as ss:
                c = ss.getpeercert()
        return int((ssl.cert_time_to_seconds(c['notAfter']) - time.time()) // 86400)
    except ssl.SSLCertVerificationError:
        return -1
    except Exception:
        return None


fetch_ex_fn = fetch_ex
certs = cert_days
allowed = collect.robots_allowed


def now():
    return dt.datetime.now(dt.timezone.utc)


def key(actor, src):
    return actor + '|' + src['pillar'] + '|' + src['url']


def read(path, default):
    p = Path(path)
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else default


def write(path, data):
    collect.save(Path(path), data)


class Head(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.feeds = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'link' and 'alternate' in (a.get('rel') or '').lower() and (a.get('type') or '').lower() in FEED_TYPES and a.get('href'):
            self.feeds.append(a['href'])


def discover_feed(html, base):
    p = Head()
    try:
        p.feed(html[:400_000])
    except Exception:
        return ''
    for h in p.feeds:
        u = collect.safe_url(urljoin(base, h))
        if u:
            return u
    return ''


def clean(s, n):
    s = re.sub(r'<[^>]+>', ' ', s or '')
    s = re.sub(r'&nbsp;|\s+', ' ', s).strip()
    return s if len(s) <= n else s[:n - 1].rstrip() + '…'


def parse_feed(raw, base):
    root = ET.fromstring(raw)
    rows = []
    for node in root.iter():
        if node.tag.split('}')[-1] not in ('item', 'entry'):
            continue
        f, link = {}, ''
        for c in node:
            k = c.tag.split('}')[-1]
            v = ''.join(c.itertext()).strip()
            f.setdefault(k, v)
            if k == 'link' and c.get('rel', 'alternate') == 'alternate':
                link = c.get('href') or v
        link = collect.safe_url(urljoin(base, link)) if link else ''
        title = clean(f.get('title', ''), 300)
        if not title or not link:
            continue
        d = collect.date(f.get('pubDate') or f.get('published') or f.get('updated') or f.get('date') or '')
        rows.append({'title': title, 'url': link, 'date': d, 'excerpt': clean(f.get('description') or f.get('summary') or f.get('content') or '', EXCERPT)})
    return rows


def is_budget(exc):
    return isinstance(exc, TimeoutError) and 'budget' in str(exc)


def classify(exc):
    if isinstance(exc, HTTPError):
        return 'blocked' if exc.code in (401, 403, 451) else 'error'
    if isinstance(exc, PermissionError):
        return 'robots'
    if isinstance(exc, (TimeoutError, URLError, OSError)):
        return 'unreachable'
    return 'error'


def host_of(url):
    return collect.host(url)


def page_hash(raw):
    txt = re.sub(rb'(?is)<(script|style|noscript)[^>]*>.*?</\1>', b' ', raw[:600_000])
    txt = re.sub(rb'<[^>]+>', b' ', txt)
    return hashlib.sha1(re.sub(rb'\s+', b' ', txt).strip()).hexdigest()[:12]


def check(src, prev=None, hosts=None):
    """Запис за състоянието на източника: достъпност, предупреждения и брояч на последователните неуспехи."""
    prev = prev or {}
    hosts = hosts if hosts is not None else {}
    t0 = time.monotonic()
    rec = {'checked': now().isoformat(timespec='seconds'), 'state': 'ok', 'feed': prev.get('feed', ''), 'code': 200, 'error': '', 'warn': [], 'page': prev.get('page', ''), 'changed': prev.get('changed', '')}
    try:
        if not allowed(src['url']):
            raise PermissionError('robots.txt не позволява достъп')
        raw, final = fetch_ex_fn(src['url'])
        feed = discover_feed(raw.decode('utf-8', 'replace'), src['url'])
        if not feed and re.search(rb'<(rss|feed|rdf:RDF)\b', raw[:2000]):
            feed = src['url']
        rec['feed'] = feed or rec['feed']
        h = page_hash(raw)
        if prev.get('page') and prev['page'] != h:
            rec['changed'] = rec['checked'][:10]
        rec['page'] = h
        if host_of(final) != host_of(src['url']):
            rec['warn'].append('moved')
            rec['final'] = host_of(final)
    except Exception as e:
        if is_budget(e):
            raise
        rec['state'] = classify(e)
        rec['code'] = getattr(e, 'code', 0)
        rec['error'] = str(e)[:160]
    rec['seconds'] = round(time.monotonic() - t0, 2)
    if rec['state'] == 'ok' and rec['seconds'] > SLOW_SECONDS:
        rec['warn'].append('slow')
    host = host_of(src['url'])
    if host not in hosts:
        hosts[host] = certs(host) if rec['state'] in ('ok', 'blocked') else None
    d = hosts[host]
    if d is not None and d < 0:
        rec['warn'].append('cert_invalid')
    elif d is not None and d < CERT_WARN_DAYS:
        rec['warn'].append('cert_expiring')
    rec['fails'] = 0 if rec['state'] == 'ok' else int(prev.get('fails', 0)) + 1
    rec['since'] = prev.get('since') if rec['state'] == prev.get('state') and prev.get('since') else rec['checked']
    rec['harvest_warn'] = prev.get('harvest_warn', [])
    return rec


def probe_api(api, prev=None, env=None):
    """Проверка на програмен интерфейс на живо. Ключът се чете от тайна и не се записва нито в състоянието, нито в съобщенията."""
    env = os.environ if env is None else env
    prev = prev or {}
    rec = {'checked': now().isoformat(timespec='seconds'), 'state': 'ok', 'code': 200, 'error': '', 'seconds': 0, 'fails': 0, 'since': prev.get('since') or now().isoformat(timespec='seconds')}
    url = api.get('probe') or ''
    if not url:
        rec.update(state='no_probe', since=rec['checked'])
        return rec
    key = ''
    if api.get('auth') != 'none':
        key = env.get(api.get('secret', ''), '')
        if not key:
            rec.update(state='needs_key', since=rec['checked'])
            return rec
        url += ('&' if '?' in url else '?') + api['key_param'] + '=' + key
    t0 = time.monotonic()
    try:
        raw, _ = fetch_ex_fn(url)
        if api.get('expect') and api['expect'].lower().encode() not in raw[:300_000].lower():
            rec['state'] = 'unexpected'
            rec['error'] = 'отговорът не съдържа очакваното'
    except Exception as e:
        if is_budget(e):
            raise
        rec['state'] = classify(e)
        rec['code'] = getattr(e, 'code', 0)
        rec['error'] = str(e).replace(key, '***')[:160] if key else str(e)[:160]
    rec['seconds'] = round(time.monotonic() - t0, 2)
    bad = rec['state'] not in ('ok',)
    rec['fails'] = int(prev.get('fails', 0)) + 1 if bad else 0
    if prev.get('state') == rec['state'] and prev.get('since'):
        rec['since'] = prev['since']
    elif bad or prev.get('state') != rec['state']:
        rec['since'] = rec['checked']
    return rec


def tag(topics, text):
    t = (text or '').lower()
    return [m for m, words in topics.items() if any(w in t for w in words)]


def stagger(k, period):
    return int(hashlib.sha1(k.encode()).hexdigest()[:6], 16) % period


def check_due(actor, k, rec, hour, age_hours=None):
    """Изправните източници се проверяват в свой час (А на 6 часа, Б на денонощие), повредените при всяко пускане
    (степен А) или на 6 часа (степен Б); липсващ или твърде стар запис се проверява веднага."""
    if not rec:
        return True
    period = 6 if actor['tier'] == 'A' else 24
    if rec.get('fails'):
        return actor['tier'] == 'A' or (hour + stagger(k, 6)) % 6 == 0
    if age_hours is not None and age_hours >= 2 * period:
        return True
    return (hour + stagger(k, period)) % period == 0


def harvest_due(actor, hour):
    """Степен А при всяко пускане, степен Б веднъж дневно, степен В само ръчно."""
    return actor['tier'] == 'A' or (actor['tier'] == 'B' and hour == B_HOUR_UTC)


def harvest(src, actor, rec, topics, today=None):
    """Връща материали, състояние и предупреждения за емисията."""
    today = today or now()
    feed = rec.get('feed')
    if not feed or rec.get('state') != 'ok':
        return [], 'no_feed', []
    if not allowed(feed):
        return [], 'robots', []
    raw, _ = fetch_ex_fn(feed)
    rows = parse_feed(raw, feed)
    warn = []
    if not rows:
        return [], 'ok', ['empty_feed']
    limit = (today + dt.timedelta(days=FUTURE_DAYS)).strftime('%Y-%m-%d')
    future = [r for r in rows if r['date'] and r['date'] > limit]
    rows = [r for r in rows if not (r['date'] and r['date'] > limit)]
    if future:
        warn.append('future_dates')
    dates = [r['date'] for r in rows if r['date']]
    newest = max(dates) if dates else ''
    if newest and (today.date() - dt.date.fromisoformat(newest)).days > STALE_DAYS.get(actor['tier'], 90):
        warn.append('stale_feed')
    out = []
    for r in rows:
        rid = hashlib.sha256((actor['id'] + r['url']).encode()).hexdigest()[:24]
        out.append(dict(r, id=rid, actor=actor['id'], pillar=src['pillar'], source=src['name'], topics=tag(topics, r['title'] + ' ' + r['excerpt']), seen=today.strftime('%Y-%m-%d')))
    return out, 'ok', warn


def merge(old, new):
    cutoff = (now() - dt.timedelta(days=KEEP_DAYS)).strftime('%Y-%m-%d')
    by = {i['id']: i for i in old}
    for i in new:
        by.setdefault(i['id'], i)
    kept = [i for i in by.values() if (i.get('date') or i['seen']) >= cutoff]
    out = {}
    for i in sorted(kept, key=lambda x: (x.get('date') or x['seen'], x['id']), reverse=True):
        out.setdefault(i['actor'], [])
        if len(out[i['actor']]) < KEEP_PER_ACTOR:
            out[i['actor']].append(i)
    return [i for v in out.values() for i in v]


def alerts(health, reg, api_health=None, apis=None):
    names = {a['id']: a['short'] for a in reg['actors']}
    rows, warns = [], []
    for k, r in health.items():
        a, p, u = k.split('|', 2)
        base = {'actor': a, 'name': names.get(a, a), 'pillar': p, 'url': u, 'state': r.get('state'), 'since': r.get('since'), 'error': r.get('error', '')}
        if r.get('fails', 0) >= FAIL_ALERT:
            rows.append(dict(base, fails=r['fails']))
        w = sorted(set(r.get('warn', [])) | set(r.get('harvest_warn', [])))
        if w and r.get('state') == 'ok':
            warns.append(dict(base, warn=w))
    for a in (apis or []):
        r = (api_health or {}).get(a['id'])
        if r and r.get('fails', 0) >= FAIL_ALERT:
            rows.append({'actor': 'API', 'name': a['name'], 'pillar': 'API', 'url': a.get('probe') or a['base'], 'state': r['state'], 'fails': r['fails'], 'since': r.get('since'), 'error': r.get('error', '')})
    return sorted(rows, key=lambda x: (-x['fails'], x['actor'])), sorted(warns, key=lambda x: (x['actor'], x['url']))


def run(root=ROOT, lane='scheduled', budget=18, only=None, today=None):
    root = Path(root)
    today = today or now()
    hour = today.hour
    reg = json.loads((root / 'engine/actors.json').read_text(encoding='utf-8'))
    topics = json.loads((root / 'engine/actor_topics.json').read_text(encoding='utf-8'))['monitors']
    health = read(root / HEALTH, {})
    items = read(root / ITEMS, [])
    collect.DEADLINE = time.monotonic() + budget * 60
    stats = {'checked': 0, 'harvested': 0, 'new': 0, 'skipped': 0, 'lane': lane, 'hour': hour}
    pool = [a for a in reg['actors'] if (not only or a['id'] in only)]
    forced = bool(only) or lane in ('health', 'harvest')
    hosts = {}
    apis = json.loads((root / 'engine/api_sources.json').read_text(encoding='utf-8'))['apis']
    api_health = read(root / API_HEALTH, {})
    stats['apis'] = 0
    try:
        if lane in ('health', 'apis') or (lane == 'scheduled' and (hour == API_HOUR_UTC or any(a['id'] not in api_health for a in apis))):
            for a in apis:
                api_health[a['id']] = probe_api(a, api_health.get(a['id']))
                stats['apis'] += 1
        if lane in ('health', 'scheduled'):
            for a in pool:
                for s in a['sources']:
                    if s['kind'] not in KINDS_HARVEST:
                        continue
                    k = key(a['id'], s)
                    rec = health.get(k)
                    age = (today - dt.datetime.fromisoformat(rec['checked'])).total_seconds() / 3600 if rec else None
                    if lane == 'health' or only or check_due(a, k, rec, hour, age):
                        health[k] = check(s, rec, hosts)
                        stats['checked'] += 1
                    else:
                        stats['skipped'] += 1
        if lane in ('harvest', 'scheduled'):
            fresh = []
            for a in pool:
                if not (forced or harvest_due(a, hour)):
                    continue
                for s in a['sources']:
                    if s['kind'] not in KINDS_HARVEST:
                        continue
                    k = key(a['id'], s)
                    try:
                        rows, st, warn = harvest(s, a, health.get(k, {}), topics, today)
                    except Exception as e:
                        if is_budget(e):
                            raise
                        r = dict(health.get(k, {}))
                        r.update(state=classify(e), error=str(e)[:160], fails=r.get('fails', 0) + 1)
                        health[k] = r
                        continue
                    if k in health:
                        health[k]['harvest_warn'] = warn
                    fresh += rows
                    stats['harvested'] += st == 'ok'
            before = {i['id'] for i in items}
            items = merge(items, fresh)
            stats['new'] = len({i['id'] for i in items} - before)
    except TimeoutError:
        stats['timeout'] = True
    write(root / HEALTH, health)
    write(root / ITEMS, items)
    write(root / API_HEALTH, api_health)
    rows, warns = alerts(health, reg, api_health, apis)
    write(root / ALERTS, {'generated': now().isoformat(timespec='seconds'), 'threshold': FAIL_ALERT, 'rows': rows, 'warnings': warns})
    return stats


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--lane', choices=['scheduled', 'health', 'harvest', 'apis'], default='scheduled')
    ap.add_argument('--budget-minutes', type=int, default=18)
    ap.add_argument('--only', help='идентификатори на субекти, разделени със запетая')
    a = ap.parse_args()
    print(json.dumps(run(lane=a.lane, budget=a.budget_minutes, only=set(a.only.split(',')) if a.only else None), ensure_ascii=False))
