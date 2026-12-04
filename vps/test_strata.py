import unittest,tempfile,sys,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent));import strata as s
class Test(unittest.TestCase):
 def test_feed(self):
  b=b'<rss><channel><item><title>Official statement</title><link>https://example.org/news/1</link><pubDate>2026-01-01</pubDate></item></channel></rss>'
  self.assertEqual(s.parse(b,'application/rss+xml','https://example.org')[0][0][1],'Official statement')
 def test_html(self):
  b=b'<html><head><link rel="alternate" type="application/rss+xml" href="/feed"/></head><body><a href="/news/2026/1">A long official statement</a></body></html>'
  a,b=s.parse(b,'text/html','https://example.org');self.assertEqual(len(a),1);self.assertEqual(b[0][0],'https://example.org/feed')
 def test_dtd(self):
  with self.assertRaises(ValueError):s.parse(b'<!DOCTYPE rss><rss/>','application/xml','https://example.org')
 def test_registry_and_storage(self):
  with tempfile.TemporaryDirectory() as td,patch.object(s,'DATA',Path(td)):
   c=s.db();r=s.seed(c);self.assertEqual(len(r['entities']),67);self.assertGreater(c.execute('SELECT count(*) FROM items').fetchone()[0],300)
   row=dict(c.execute('SELECT * FROM sources WHERE entity="BGR" LIMIT 1').fetchone());u=row['url'].rstrip('/')+'/news/1'
   result={'digest':'abc','etag':'','modified':'','items':[(u,'A statement','','link'),('https://unrelated.example/news','Other','','link')],'discovered':[]};s.store(c,row,result);c.commit();self.assertEqual(c.execute('SELECT count(*) FROM items WHERE url=?',(u,)).fetchone()[0],1);self.assertEqual(c.execute('SELECT count(*) FROM items WHERE url="https://unrelated.example/news"').fetchone()[0],0)
   row=dict(c.execute('SELECT * FROM sources WHERE id=?',(row['id'],)).fetchone());s.store(c,row,{'error':'timeout'});self.assertEqual(c.execute('SELECT fails FROM sources WHERE id=?',(row['id'],)).fetchone()[0],1)
 def test_private(self):
  with self.assertRaises(ValueError):s.safe('https://127.0.0.1/')
if __name__=='__main__':unittest.main()
