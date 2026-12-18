"""Back up the operational database, protected input and editorial files together."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib, json, os, shutil, sys, sqlite3
import app

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def members(root):
    for name in ['protected','editions']:
        for p in (root/name).rglob('*'):
            if p.is_symlink(): raise ValueError('Refusing symbolic links')
            if p.is_file(): yield p

def backup(out):
    if not app.DB.is_file(): raise FileNotFoundError(app.DB)
    with TemporaryDirectory() as name:
        t=Path(name)
        app.snapshot(t/'strata.sqlite3')
        for src,dst in [(app.ROOT/'protected',t/'protected'),(app.DB.parent/'editions',t/'editions')]:
            if src.is_dir():
                if any(p.is_symlink() for p in [src,*src.rglob('*')]): raise ValueError('No links allowed')
                shutil.copytree(src,dst)
        paths=[t/'strata.sqlite3',*members(t)]
        receipt={p.relative_to(t).as_posix():digest(p) for p in paths}
        with ZipFile(out,'x',ZIP_DEFLATED) as z:
            for p in paths: z.write(p,p.relative_to(t))
            z.writestr('manifest.json',json.dumps(receipt,sort_keys=True))
    os.chmod(out,0o600)
    with TemporaryDirectory() as root:
        restore(out,Path(root)/'verification')

def restore(archive,dest):
    dest=Path(dest).resolve()
    dest.mkdir(mode=0o700,parents=True,exist_ok=False)
    with ZipFile(archive) as z:
        records=json.loads(z.read('manifest.json'))
        if len(set(z.namelist()))!=len(z.namelist()) or set(z.namelist())!=set(records)|{'manifest.json'}:
            raise ValueError('Manifest membership failure')
        for name,value in records.items():
            p=(dest/name).resolve()
            if not p.is_relative_to(dest) or '..' in Path(name).parts or '\\' in name or not (name=='strata.sqlite3' or name.startswith(('editions/','protected/'))):
                raise ValueError('Invalid member')
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f: f.write(z.read(name))
            if digest(p)!=value: raise ValueError('Checksum failure')
    with sqlite3.connect((dest/'strata.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
        if db.execute('pragma integrity_check').fetchall()!=[('ok',)] or db.execute('pragma foreign_key_check').fetchall():
            raise ValueError('SQLite integrity failure')
        if not db.execute("SELECT value FROM portal_meta WHERE name='schema'").fetchone(): raise ValueError('Missing schema')
    return len(records)

if __name__=='__main__':
    os.umask(0o077)
    if len(sys.argv)==3 and sys.argv[1]=='create':
        backup(Path(sys.argv[2]))
        print('Backup verified',digest(Path(sys.argv[2])))
    elif len(sys.argv)==4 and sys.argv[1]=='restore':
        print('Verified files restored to a new directory',restore(sys.argv[2],sys.argv[3]))
    else: raise SystemExit('Use create <new.zip> or restore <trusted.zip> <new directory>')
