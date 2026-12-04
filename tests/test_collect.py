import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import collect as c
class Test(unittest.TestCase):
 def test_feed(self):
  x=c.parse_feed(b'<rss><channel><item><title>A title</title><link>https://example.org/a</link><pubDate>Mon, 30 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>',{'url':'https://example.org/rss','name':'Test','country':'BG'})
  self.assertEqual(x[0]['date'],'2026-11-30')
 def test_archive(self):
  x=c.parse_archive(b'<a href="/bg/news/123">A long enough article title</a><a href="https://other.org/bg/news/123">Should never be accepted here</a>',{'url':'https://example.org/bg/news','pattern':r'^/bg/news/[0-9]+$','name':'Test','country':'BG'})
  self.assertEqual(len(x),1);self.assertEqual(x[0]['date'],'')
 def test_crossref(self):
  x=c.crossref_rows([{'DOI':'10.1/ABC','title':['Test'],'published':{'date-parts':[[2000]]}}],'test');self.assertEqual(x[0]['id'],'doi:10.1/abc')
 def test_wb(self):
  x=c.wb_rows([{'countryiso3code':'BGR','date':'2024','value':0},{'countryiso3code':'BGR','date':'2023','value':None},{'countryiso3code':'WLD','date':'2024','value':3}],'test','label',{'BGR':{'name':'България','iso2':'BG'}});self.assertEqual(len(x),1);self.assertEqual(x[0]['value'],0)
 def test_merge(self):
  old=c.DATA
  with tempfile.TemporaryDirectory() as d:
   try:
    c.DATA=Path(d); self.assertEqual(c.merge('test',[{'id':'1','title':'a'}]),1); self.assertEqual(c.merge('test',[{'id':'1','title':'a'}]),0); self.assertEqual(c.merge('test',[{'id':'1','title':'b'}]),1); self.assertEqual(c.load(c.DATA/'test.json',[])[0]['previous'][0]['title'],'a')
   finally:c.DATA=old
if __name__=='__main__':unittest.main()
