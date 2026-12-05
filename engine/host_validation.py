"""Automatic permission check for analysing a host's public documents with free AI models.

A host is approved when it answers over public HTTPS, its robots.txt admits the STRATA agent,
and it publishes no machine-readable reservation against AI or text-and-data mining:
AI crawlers refused at the site root while generic crawling is allowed, a TDMRep reservation
(/.well-known/tdmrep.json or <meta name="tdm-reservation" content="1">), or a "noai" robots meta tag.
No judgement on political orientation: the analysis labels the source type instead.
"""
import json, re, time
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser

# Agents whose refusal expresses a reservation against AI training or AI use. Refusing only
# aggressive scrapers (Bytespider, Diffbot and similar) is crawl hygiene, not an AI reservation.
AI_AGENTS=('GPTBot','ChatGPT-User','OAI-SearchBot','ClaudeBot','Claude-Web','anthropic-ai','CCBot',
           'Google-Extended','Applebot-Extended','meta-externalagent','cohere-ai','PerplexityBot')
DAY=86400
REVALIDATE=14*DAY
REVISION=2

def follow(fetch,url,limit):
    """Policy files may redirect (www variants, another domain of the same publisher): follow up to three hops."""
    for _ in range(4):
        try:return fetch(url,limit)
        except ValueError as exc:
            m=re.match(r'cross-host redirect: (https://\S+)',str(exc))
            if not m:raise
            url=m.group(1)
    raise ValueError('too_many_redirects')

def robots_rules(host,fetch):
    try:
        raw,*_=follow(fetch,'https://'+host+'/robots.txt',500_000)
        text=raw.decode('utf-8','replace')
    except HTTPError as exc:
        if exc.code in (404,410):text=''
        else:raise
    parser=RobotFileParser();parser.parse(text.splitlines())
    return parser

def tdm_reserved_file(host,fetch):
    try:raw,*_=follow(fetch,'https://'+host+'/.well-known/tdmrep.json',200_000)
    except HTTPError:return False
    except ValueError:return False
    try:data=json.loads(raw.decode('utf-8','replace'))
    except ValueError:return False
    rows=data if isinstance(data,list) else [data] if isinstance(data,dict) else []
    return any(str(r.get('tdm-reservation'))=='1' for r in rows if isinstance(r,dict))

META=re.compile(r'<meta\s[^>]*>',re.I)
def page_reservation(host,fetch):
    try:raw,kind,*_=follow(fetch,'https://'+host+'/',1_500_000)
    except (HTTPError,ValueError,OSError):return None
    head=raw[:300_000].decode('utf-8','replace')
    for tag in META.findall(head):
        low=tag.lower()
        if 'tdm-reservation' in low and re.search(r'content\s*=\s*["\']?1',low):return 'tdm_reserved_meta'
        if re.search(r'name\s*=\s*["\']?(robots|googlebot|ccbot|gptbot)',low) and re.search(r'noai|noimageai',low):return 'noai_meta'
    return None

def validate(host,fetch,agent,now=None):
    now=time.time() if now is None else now
    try:rules=robots_rules(host,fetch)
    except Exception as exc:
        detail=' '.join(str(exc).split())[:120]
        return {'status':'unreachable','reason':type(exc).__name__,'detail':detail,'checked':now,'due':now+DAY,'revision':REVISION}
    root='https://'+host+'/'
    if not rules.can_fetch(agent,root):
        return {'status':'blocked','reason':'robots_disallow','checked':now,'due':now+REVALIDATE,'revision':REVISION}
    if rules.can_fetch('*',root):
        refused=[a for a in AI_AGENTS if not rules.can_fetch(a,root)]
        if refused:
            return {'status':'blocked','reason':'ai_opt_out','agents':refused[:6],'checked':now,'due':now+REVALIDATE,'revision':REVISION}
    if tdm_reserved_file(host,fetch):
        return {'status':'blocked','reason':'tdm_reserved','checked':now,'due':now+REVALIDATE,'revision':REVISION}
    marker=page_reservation(host,fetch)
    if marker:
        return {'status':'blocked','reason':marker,'checked':now,'due':now+REVALIDATE,'revision':REVISION}
    return {'status':'approved','reason':'public_no_ai_reservation','checked':now,'due':now+REVALIDATE,'revision':REVISION}

def refresh(hosts,state,fetch,agent,limit,deadline,now=None,clock=time.monotonic):
    """Validate unknown or expired hosts, most documents first; bounded per run."""
    now=time.time() if now is None else now
    # Results of an earlier validator revision are checked again at once.
    todo=[h for h,_ in sorted(hosts.items(),key=lambda x:(-x[1],x[0]))
          if state.get(h,{}).get('due',0)<=now or state.get(h,{}).get('revision',1)<REVISION]
    done=0
    for h in todo:
        if done>=limit or clock()>=deadline:break
        state[h]=validate(h,fetch,agent,now);done+=1
    return done

def approved(state):
    return {h for h,v in state.items() if v.get('status')=='approved'}

def summary(state):
    out={}
    for v in state.values():
        key=v.get('status','unknown') if v.get('status')!='blocked' else 'blocked:'+v.get('reason','')
        out[key]=out.get(key,0)+1
    return out
