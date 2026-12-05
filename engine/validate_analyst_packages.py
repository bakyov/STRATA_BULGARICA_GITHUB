"""Validate additive analyst packages on a disposable copy of the real checkpoint."""
import argparse
import datetime as dt
import json
import re
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'vps'))
import knowledge
import update_queue
from public_analyses import build as build_analyses
from public_catalogue import build as build_catalogue

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def added_packages(base, head='HEAD'):
    raw = subprocess.check_output(
        ['git','diff','--name-status','--no-renames','-z',base,head,'--','vps/updates/'],
        cwd=ROOT).decode('utf-8').split('\0')
    files = []
    for status, name in zip(raw[0:-1:2],raw[1:-1:2]):
        if status != 'A' or not re.fullmatch(r'vps/updates/[A-Za-z0-9][A-Za-z0-9_.-]{0,150}\.json',name):
            raise ValueError('Analyst imports are append-only JSON: '+name)
        files.append(ROOT/name)
    return files

def counts(c):
    return {table:c.execute('SELECT count(*) FROM '+table).fetchone()[0]
            for table in ('items','evidence_notes','jobs','bibliography','votes')} | {
            'completed':c.execute("SELECT count(*) FROM jobs WHERE status='completed'").fetchone()[0]}

def validate(checkpoint, registry, candidates, existing=()):
    if not candidates:
        return {'candidates':{},'status':'no_new_packages'}
    if not Path(checkpoint).is_file():
        raise ValueError('Real SQLite checkpoint is missing')
    names=set()
    for p in candidates:
        if p.name in names or p.is_symlink() or not p.is_file() or p.stat().st_size>2_000_000:
            raise ValueError('Duplicate, unsafe or oversized package: '+p.name)
        names.add(p.name)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        with sqlite3.connect(Path(checkpoint).resolve().as_uri()+'?mode=ro',uri=True) as src, sqlite3.connect(tmp/'copy.sqlite') as c:
            src.backup(c)
            if c.execute('PRAGMA quick_check').fetchone()[0]!='ok':
                raise ValueError('Invalid checkpoint')
            knowledge.schema(c)
            # Apply independent, already committed packages first, using actual checkpoint semantics.
            prior=update_queue.apply_updates(c,registry,[p for p in existing if p.name not in names],knowledge.ingest,now)
            before=counts(c)
            originals=dict(c.execute("SELECT id,result FROM jobs WHERE status='completed'"))
            # Each package is atomic; a failure must not stop other independent files.
            applied=update_queue.apply_updates(c,registry,candidates,knowledge.ingest,now)
            after=counts(c)
            replay=update_queue.apply_updates(c,registry,candidates,knowledge.ingest,now)
            if counts(c)!=after:
                raise ValueError('Replay or immutable-result violation')
            for ident,result in originals.items():
                if c.execute('SELECT result FROM jobs WHERE id=?',(ident,)).fetchone()!=(result,):
                    raise ValueError('Original analysis changed')
            details={}
            for name in sorted(names):
                row=c.execute("SELECT status,attempts,error FROM knowledge_update_checkpoints WHERE name=? ORDER BY checked DESC LIMIT 1",(name,)).fetchone()
                details[name]={'status':applied.get(name),'replay':replay.get(name),'attempts':row[1] if row else None,'error':row[2] if row else None}
            catalogue=build_catalogue(c,registry,tmp/'catalogue')
            analyses=build_analyses(c,registry,tmp/'analyses')
            ok=all(s in ('applied','duplicate') and replay.get(n)==s for n,s in applied.items()) and set(applied)==names
            return {'status':'pass' if ok else 'fail','candidates':details,
                    'prior_blocked':{n:s for n,s in prior.items() if s not in ('applied','duplicate','legacy_observed')},
                    'net_new':{k:after[k]-before[k] for k in after},
                    'catalogue':catalogue,'analyses':analyses,
                    'note':'Structural import and publication eligibility only; not full-text or human review.'}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--base',required=True)
    parser.add_argument('--head',default='HEAD')
    args=parser.parse_args()
    candidates=added_packages(args.base,args.head)
    registry=json.loads((ROOT/'vps/registry.json').read_text(encoding='utf-8'))
    result=validate(ROOT/'github-state/strata.sqlite',registry,candidates,(ROOT/'vps/updates').glob('*.json'))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return int(result['status']=='fail')

if __name__=='__main__':
    raise SystemExit(main())
