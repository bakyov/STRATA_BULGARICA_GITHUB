import sys,unittest,io,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import collect as c,advanced as a
COUNTRIES={'BGR':{'name':'България','iso2':'BG'},'DEU':{'name':'Германия','iso2':'DE'}}
CSV='undl_id,ms_code,ms_vote,date,resolution\n1,BGR,Y,2020-01-01,A/RES/1\n1,DEU,Y,2020-01-01,A/RES/1\n2,BG,A,2020-02-01,A/RES/2\n2,DE,N,2020-02-01,A/RES/2\n3,BGR,Y,2020-03-01,A/RES/3\n3,DEU,ABSENT,2020-03-01,A/RES/3\n'
class Advanced(unittest.TestCase):
 def test_vote_agreement(self):
  g,audit=a.read_votes(io.StringIO(CSV),COUNTRIES);ys,rows=a.vote_outputs(g,COUNTRIES);self.assertEqual(rows[0]['score'],50);self.assertEqual(rows[0]['n'],2);self.assertEqual(audit['excluded_rows'],1);self.assertEqual(len(ys[2020]),3)
 def test_conflict(self):
  g,audit=a.read_votes(io.StringIO(CSV+'1,DEU,N,2020-01-01,A/RES/1\n'),COUNTRIES);self.assertEqual(audit['conflicts'],1);self.assertNotIn('DEU',g['1']['votes']);self.assertEqual(a.vote_outputs(g,COUNTRIES)[1][0]['score'],0)
 def test_schema(self):
  with self.assertRaises(ValueError):a.read_votes(io.StringIO('foo,bar\na,b'),COUNTRIES)
 def test_legal(self):
  src={'url':'https://legal.un.org/ilc/texts/texts.shtml','pattern':r'/ilc/texts/\d+_\d+\.shtml$','name':'ILC','kind':'index'};rows=a.legal_rows(b'<a href="1_2.shtml">Law of treaties</a><a href="https://bad.org/ilc/texts/1_3.shtml">Fake</a>',src);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['date'],'')
 def test_media(self):
  rows=a.gdelt_rows({'articles':[{'url':'https://news.example/a','title':'Example','seendate':'20261130T100000Z','sourcecountry':'France'}]},'test');self.assertEqual(rows[0]['date'],'2026-11-30');self.assertEqual(rows[0]['country'],'France')
 def test_cellar(self):
  r=a.cellar_rows([{'celex':{'value':'22026A0001'},'date':{'value':'2026-01-01'}}]);self.assertEqual(r[0]['id'],'celex:22026A0001');self.assertIn('OFFSET 250',a.cellar_query(2026,250))
 def test_elections(self):
  raw=b'<table><tr><td>Country</td><td>Europe</td><td>General</td><td>Not yet scheduled.</td><td>2026-12-01</td><td>Upcoming</td></tr></table>';r=a.election_rows(raw,'https://example.org');self.assertEqual(len(r),1);self.assertIn('ориентировъчна',r[0]['note'])
 def test_import(self):
  old=c.DATA
  with tempfile.TemporaryDirectory() as d:
   try:
    c.DATA=Path(d);p=c.DATA/'input.csv';p.write_text(CSV);self.assertEqual(a.import_votes(p,COUNTRIES),3);j=json.loads((c.DATA/'alignment.json').read_text());self.assertEqual(j['rows'][0]['n'],2);self.assertTrue((c.DATA/'votes-2020.json').exists())
   finally:c.DATA=old
if __name__=='__main__':unittest.main()
