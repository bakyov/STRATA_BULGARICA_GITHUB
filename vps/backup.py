import datetime,os,sqlite3
from pathlib import Path
p=Path(os.environ['STRATA_DATA']);dest=p/'backups';dest.mkdir(exist_ok=True)
f=dest/(datetime.date.today().isoformat()+'.sqlite');tmp=f.with_suffix('.tmp');a=sqlite3.connect(p/'strata.sqlite');b=sqlite3.connect(tmp);a.backup(b);b.close();a.close();tmp.replace(f)
for x in sorted(dest.glob('*.sqlite'),reverse=True)[7:]:x.unlink()
