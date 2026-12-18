"""One-command local installation. Supply no card, key or external account."""
from pathlib import Path
import subprocess, sys, os, venv
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
if sys.version_info<(3,11):
    sys.exit('Python 3.11 or later is required. Python 3.12 is the tested version.')
if sys.argv[1:] not in (['demo'],['owner'],['install'],['start']):
    sys.exit('Use python setup.py install, demo, owner or start.')
mode=sys.argv[1]
env=ROOT/'.venv'
python=env/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
if not python.exists() or mode=='install':
    venv.EnvBuilder(with_pip=True).create(env)
    import platform
    family={'Windows':'windows','Linux':'linux'}.get(platform.system())
    extra=[]
    if family and platform.machine().lower() in ('amd64','x86_64') and sys.version_info[:2]==(3,12):
        packages=ROOT/'wheels'/family
        if packages.is_dir():
            extra=['--no-index','--find-links',str(packages)]
    subprocess.run([python,'-m','pip','install',*extra,'-r','requirements.txt'],check=True)
    subprocess.run([python,'-m','pip','check'],check=True)
def run(*args):
    subprocess.run([python,'app.py',*args],check=True)
if mode=='install':
    run('init')
    sys.exit(0)
if mode=='demo':
    import tempfile
    (ROOT/'var').mkdir(mode=0o700,exist_ok=True)
    os.environ['STRATA_DB']=str(Path(tempfile.mkdtemp(dir=ROOT/'var',prefix='demo-'))/'demo.sqlite3')
    os.environ['STRATA_ORIGIN']='http://127.0.0.1:8000'
    print('Local demonstration only. New credentials and an isolated database for this run.',flush=True)
    run('demo')
if mode=='owner':
    run('owner',input('Owner email address > ').strip())
origin=urlsplit(os.environ.get('STRATA_ORIGIN','http://127.0.0.1:8000'))
if origin.hostname not in ['localhost','127.0.0.1']:
    sys.exit('Use the deployment guide for a remote origin.')
print('Open http://'+origin.netloc+'/portal in a browser. Stop with Ctrl+C.',flush=True)
run('serve')
