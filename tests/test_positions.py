import sys,unittest,tempfile,datetime as dt
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import collect as c, positions as p

def row(url='https://www.mfa.bg/bg/news/12345',title='Позиция на МВнР',date=''):
 return {'url':url,'title':title,'date':date}
def html(body,title='Позиция на МВнР',date='23 Март 2026'):
 return f'<html><body><nav><p>България подкрепя подвеждащо твърдение.</p></nav><main><header><h1>{title}</h1></header><div>{date}</div>{body}</main><footer><p>България подкрепя подвеждащ футър.</p></footer></body></html>'.encode()
class Positions(unittest.TestCase):
 def test_domains(self):
  src=p.SOURCES['bg-mfa'];self.assertTrue(p.allowed(row()['url'],src));self.assertFalse(p.allowed('https://mfa.bg.evil.example/bg/news/123',src));self.assertFalse(p.allowed('http://mfa.bg/bg/news/123',src));self.assertFalse(p.allowed('https://mfa.bg:444/bg/news/123',src));self.assertFalse(p.allowed('https://mfa.bg@evil.example/bg/news/123',src))
 def test_parse(self):
  r=p.parse_document(html('<p>България подкрепя проект за мирно уреждане.</p><p>Документът посочва Устава на ООН и Резолюция 1234.</p>'),row(),'bg-mfa');self.assertEqual(r['date'],'2026-03-23');self.assertEqual(len(r['claims']),1);self.assertEqual(r['claims'][0]['stance'],'support');self.assertEqual(r['claims'][0]['object_key'],'проект за мирно уреждане');self.assertIn('un_charter',[x['id'] for x in r['legal_mentions']]);self.assertEqual(r['paragraph_count'],2)
 def test_no_reported_claim(self):
  for s in ['Министърът заяви, че България подкрепя проект за мирно уреждане.','„България подкрепя проект за мирно уреждане.“','България подкрепя предложението, ако бъдат изпълнени условията.','Ние подкрепяме проект за мирно уреждане.']:
   self.assertEqual(p.claims([s],'bg-mfa','Позиция на МВнР'),[])
  self.assertEqual(p.claims(['България подкрепя проект за мирно уреждане.'],'bg-mfa','Интервю: позиция на МВнР'),[])
 def test_negative_and_limit(self):
  r=p.claims(['България не подкрепя проект за мирно уреждане.'],'bg-mfa','Позиция на МВнР');self.assertEqual(r[0]['stance'],'oppose');self.assertEqual(r[0]['object_key'],'проект за мирно уреждане');long='България подкрепя '+' '.join(['условие']*30)+'.';r=p.claims([long],'bg-mfa','Позиция на МВнР');self.assertTrue(r[0]['truncated']);self.assertEqual(len(r[0]['excerpt'].split()),24);self.assertEqual(r[0]['object_key'],'')
 def test_en(self):
  r=p.claims(['The EU strongly supports peaceful dispute settlement.'],'eu-council','Statement by the EU');self.assertEqual(r[0]['stance'],'support');self.assertEqual(r[0]['speaker_literal'],'The EU')
 def test_reject_wrong_body(self):
  with self.assertRaises(ValueError):p.parse_document(html('<p>България подкрепя проект за мирно уреждане.</p>','Other title'),row(),'bg-mfa')
 def test_empty(self):
  with tempfile.TemporaryDirectory() as d:
   r=p.build(Path(d),{},dt.date(2026,11,30));self.assertEqual(r['documents_total'],0);self.assertEqual(r['contrasts'],[])
 def test_contrast_same_actor_object(self):
  with tempfile.TemporaryDirectory() as d:
   path=Path(d);a=p.parse_document(html('<p>България подкрепя проект за мирно уреждане.</p><p>Документът разглежда международното право.</p>'),row(),'bg-mfa');b=p.parse_document(html('<p>България не подкрепя проект за мирно уреждане.</p><p>Документът разглежда международното право.</p>',date='24 Март 2026'),row('https://www.mfa.bg/bg/news/12346'),'bg-mfa');c.save(path/'position-doc-bg-mfa.json',[a,b]);r=p.build(path,{},dt.date(2026,11,30));self.assertEqual(len(r['contrasts']),1);self.assertEqual(r['legal_counts']['international_law'],2);self.assertEqual(r['publishers']['bg-mfa']['documents'],2);b['claims'][0]['speaker_literal']='МВнР';c.save(path/'position-doc-bg-mfa.json',[a,b]);self.assertEqual(p.build(path,{})['contrasts'],[])
 def test_batch_resume_and_retry(self):
  with tempfile.TemporaryDirectory() as d:
   data=Path(d);state={};r1=row();r2=row('https://www.mfa.bg/bg/news/12346');c.save(data/'feed-bg-mfa.json',[r1,r2]);calls=[]
   def run(key,fn):
    if key=='positions-bg-mfa':fn()
   def fetch(url,src):
    calls.append(url)
    if url==r2['url']:raise OSError('fixture offline')
    return html('<p>България подкрепя проект за мирно уреждане.</p><p>Документът разглежда международното право.</p>')
   with patch.object(c,'DATA',data),patch.object(c,'STATE',data/'state.json'),patch.object(p,'permitted',return_value=True),patch.object(p,'fetch',side_effect=fetch):
    p.collect(state,run,limit=6);self.assertEqual(len(c.load(data/'position-doc-bg-mfa.json',[])),1);self.assertIn(r2['url'],state['positions']['article_errors']);self.assertEqual(len(calls),2);p.collect(state,run,limit=6);self.assertEqual(len(calls),2)
   self.assertTrue((data/'state.json').exists())
if __name__=='__main__':unittest.main()
