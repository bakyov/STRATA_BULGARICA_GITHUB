import sqlite3,unittest,hashlib,base64,json
from pathlib import Path
import update,app,analytics

class Synchronisation(unittest.TestCase):
    def test_isolation(self):
        db=sqlite3.connect(':memory:')
        db.row_factory=sqlite3.Row
        db.executescript(app.SCHEMA)
        analytics.init(db,include_private=False)
        db.commit()
        good=next((app.ROOT/'intake').glob('*.json')).read_bytes()
        bad=b'{"action":"release"}'
        rows=[]
        data={}
        for name,blob in [('bad.json',bad),('release.json',good)]:
            sha=hashlib.sha1(b'blob '+str(len(blob)).encode()+b'\0'+blob).hexdigest()
            rows.append(dict(name=name,type='file',sha=sha,size=len(blob)))
            data['git/blobs/'+sha]={'content':base64.b64encode(blob)}
        data['git/ref/heads/main']={'object':{'sha':'0'*40}}
        data['contents/release/intake?ref='+'0'*40]=rows
        r=update.sync(db,data.__getitem__)
        self.assertEqual(len(r['failures']),1)
        self.assertEqual(r['new proposals'],1)
        self.assertEqual(update.sync(db,data.__getitem__)['new proposals'],0)
        self.assertEqual(db.execute("SELECT count(*) FROM an_objects WHERE kind='Proposal' AND released=1").fetchone()[0],0)
        db.execute("INSERT INTO portal_meta VALUES('demo','1')")
        with self.assertRaises(ValueError): update.sync(db,data.__getitem__)
