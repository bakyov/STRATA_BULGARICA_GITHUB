"""GitHub runner bridge: durable SQLite checkpoints, no daemon or paid API."""
import argparse, os, re, sqlite3, subprocess, sys, json, shutil, datetime as dt
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/'github-state'/'strata.sqlite'
MAX_DB=40*1024*1024
MAX_BATCH=96

def restore(state, data):
    data.mkdir(parents=True,exist_ok=True)
    target=data/'strata.sqlite'
    if target.exists(): raise ValueError('runtime must be fresh')
    if state.exists():
        if state.stat().st_size>MAX_DB: raise ValueError('checkpoint over size limit')
        shutil.copyfile(state,target)
    return target

def checkpoint(source,state):
    state.parent.mkdir(parents=True,exist_ok=True)
    tmp=state.with_suffix('.tmp')
    try:
        with sqlite3.connect(source) as a, sqlite3.connect(tmp) as b:
            a.backup(b)
            if b.execute('PRAGMA quick_check').fetchone()[0]!='ok': raise ValueError('database integrity check failed')
        if tmp.stat().st_size>MAX_DB: raise ValueError('40 MiB checkpoint limit; migrate storage before continuing')
        tmp.replace(state)
    finally: tmp.unlink(missing_ok=True)

def run(*args, env=None, capture=False):
    return subprocess.run([sys.executable,*args],cwd=ROOT,env=env,check=True,text=True,capture_output=capture)

def input_path(name):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}\.json',name): raise ValueError('use a JSON filename from github-inputs/')
    p=ROOT/'github-inputs'/name
    if not p.is_file() or p.is_symlink() or p.stat().st_size>2_000_000: raise ValueError('missing or oversized input')
    return str(p)

def legacy(env):
    # Original research lanes, without paid AI or full-text capture.
    run('engine/cycle.py','--mode','scheduled',env=env)
    for name in ('command_snapshot','pro','doctrine','focus','bulk_corpus','practice','memory','verify','tools_snapshot','release','validate_positions','observatory'):
        run('engine/'+name+'.py',env=env)

def analytical_progress(c, live):
    """Count durable records, not the bounded public snapshot lists."""
    count=lambda sql: c.execute(sql).fetchone()[0]
    totals={
        'analyses':count("SELECT count(*) FROM jobs WHERE status='completed'"),
        'pending_questions':count("SELECT count(*) FROM jobs WHERE status='pending'"),
        'claims':count("SELECT count(*) FROM evidence_notes"),
        'changes':count("SELECT count(*) FROM changes JOIN sources ON sources.id=changes.source WHERE previous IS NOT NULL"),
    }
    entities=live.get('knowledge',{}).get('entities',{})
    visible={'analyses':len(live.get('analyses',[])), 'pending_questions':len(live.get('pending',[])), 'claims':sum(len(e.get('claims',[])) for e in entities.values()), 'changes':len(live.get('changes',[]))}
    return totals,visible

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['build','collect','full','task','packet','import-analysis','import-knowledge']);p.add_argument('--entity',default='');p.add_argument('--question',default='');p.add_argument('--job',default='');p.add_argument('--file',default='');p.add_argument('--limit',type=int,default=MAX_BATCH);a=p.parse_args()
    env=os.environ.copy();env['OPENAI_API_KEY']='';env['STRATA_PRIORITY_ONLY']='1';data=Path(env['STRATA_DATA']);source=restore(STATE,data)
    def cli(*args,capture=False):return run('vps/strata.py',*args,env=env,capture=capture)
    if a.mode=='packet':
        if not re.fullmatch(r'[a-f0-9]{16}',a.job):raise ValueError('invalid job id')
        obj=json.loads(cli('packet',a.job,capture=True).stdout)
        out=ROOT/'github-output';out.mkdir(exist_ok=True);(out/'packet.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8');return
    if a.mode in ('collect','full'):
        cli('tick','--limit',str(max(1,min(MAX_BATCH,a.limit))))
        if a.mode=='full':
            run('engine/actor_watch.py','--lane','scheduled','--budget-minutes','5',env=env)
            legacy(env)
        else:run('engine/observatory.py',env=env)
    elif a.mode=='task':
        if not a.question.strip() or len(a.question)>2000:raise ValueError('question required, max 2000 chars')
        cli('task',a.entity,a.question)
    elif a.mode in ('import-analysis','import-knowledge'):cli(a.mode,input_path(a.file))
    else:
        cli('init')
        run('engine/observatory.py',env=env)
    from public_catalogue import build as build_catalogue
    with sqlite3.connect(source) as db:
        catalogue = build_catalogue(db, json.loads((ROOT/'vps/registry.json').read_text(encoding='utf-8')), ROOT/'site/data/catalogue')
        from public_analyses import build as build_analyses
        analyses = build_analyses(db, json.loads((ROOT/'vps/registry.json').read_text(encoding='utf-8')), ROOT/'site/data/analyses')
    # The analysis index can change during this phase. Rebuild exact routing
    # receipts before preflight, or a stale routing file blocks every cloud run.
    # This is local, zero-provider-cost bookkeeping; it never revises a risk.
    subprocess.run(['node','engine/contextual_review.mjs'],cwd=ROOT,env=env,check=True)
    run('engine/preflight.py',env=env)
    checkpoint(source,STATE)
    live=json.loads((ROOT/'site/data/vps-live.json').read_text(encoding='utf-8'))
    with sqlite3.connect(STATE) as c:
        stats=dict(c.execute('SELECT status,count(*) FROM sources GROUP BY status'));items=c.execute('SELECT count(*) FROM items').fetchone()[0]
        progress,visible=analytical_progress(c,live)
    info={'analytical_progress':progress,'snapshot_visible_progress':visible,'public_catalogue':catalogue,'public_analyses':analyses,'mode':a.mode,'generated':dt.datetime.now(dt.timezone.utc).isoformat(),'source_status':stats,'items':items,'paid_ai':False,'note':'Analytical progress counts durable database records; snapshot_visible_progress counts bounded exported lists. Neither proves full-text retrieval or human review.'}
    (ROOT/'site/data/github-status.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
    print(info)
if __name__=='__main__':main()
