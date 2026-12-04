import sys,unittest,tempfile,json,shutil,os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import bulk_corpus as b, memory as m, verify as v, release, cycle
class Revision(unittest.TestCase):
 def test_growing_import(self):
  with tempfile.TemporaryDirectory() as t:
   r=Path(t);(r/'engine').mkdir();(r/'site/data').mkdir(parents=True);shutil.copy(b.ROOT/'engine/bulk_seed.json',r/'engine/bulk_seed.json');(r/'site/data/command.json').write_text('{}');old=b.build(r)
   def fetch(u):
    if u==b.UN_DATA:return 'symbol,title,date\nA/RES/77/999,Fixture,2023-01-15\nA/RES/77/998,Future,2099-01-01\n'
    raise OSError('fixture offline')
   z=b.build(r,True,fetch);self.assertEqual(len(z['records']),len(old['records'])+1);self.assertNotIn('A/RES/77/998',{x['symbol'] for x in z['records']});self.assertEqual(len(b.build(r)['records']),len(z['records']))
 def test_date_session(self):
  self.assertFalse(b.valid_date('A/RES/77/1','2026-01-01'));self.assertFalse(b.valid_date('A/RES/77/1','2099-01-01'))
 def test_archive_version_and_hash(self):
  with tempfile.TemporaryDirectory() as t:
   r=Path(t);raw=('Official text. '*40).encode();a=m.archive(r,{},raw,'text/plain','https://example.org');q=r/'engine/private_archive'/(a['raw_sha256']+'.raw');self.assertEqual(m.sha(q.read_bytes()),a['raw_sha256']);a2=m.archive(r,{},raw+b'New.','text/plain','https://example.org');self.assertNotEqual(a2['raw_sha256'],a['raw_sha256'])
 def test_unsupported_content(self):
  with self.assertRaises(ValueError):m.extract(b'%PDF','application/pdf')
 def test_pdf_extract(self):
  if not shutil.which('pdftotext') or not shutil.which('pdfinfo'):self.skipTest('Poppler not installed')
  content=b'BT /F1 11 Tf 50 750 Td '+b' '.join(b'(Synthetic test document for text extraction only.) Tj 0 -18 Td' for _ in range(12))+b' ET'
  objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',b'<< /Length '+str(len(content)).encode()+b' >>\nstream\n'+content+b'\nendstream']
  raw=b'%PDF-1.4\n'; offsets=[0]
  for i,obj in enumerate(objects,1):offsets.append(len(raw));raw+=str(i).encode()+b' 0 obj\n'+obj+b'\nendobj\n'
  x=len(raw);raw+=b'xref\n0 6\n0000000000 65535 f \n'+b''.join(f'{o:010d} 00000 n \n'.encode() for o in offsets[1:])+b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n'+str(x).encode()+b'\n%%EOF\n'
  self.assertIn('[PDF page 1]',m.extract(raw,'application/pdf'));self.assertIn('Synthetic test document',m.extract(raw,'application/pdf'))
 def test_catalog(self):
  s=m.read(m.ROOT/'site/data/command.json',{});rows,groups=m.catalog(s);self.assertEqual(len(rows),len(s['records'])+len(s['pro']['documents'])+len(s['bulk_corpus']['records']));self.assertEqual(len({r['id'] for r in rows}),len(rows));self.assertTrue(all(r['origin']=='unverified_reference' for r in rows if r['level']=='reference'))
 def test_anchor_fabrication(self):
  c={'id':'1','claim':'Unsupported conclusion','kind':'reported_fact','anchors':[{'source_id':'s','quote':'A nonexistent source quotation.'}],'alternative':'Other','gap':'Unknown'}
  with self.assertRaises(ValueError):v.validate_claims({'claims':[c]},[{'id':'s','text':'Other information'}])
 def test_review_incomplete(self):
  with self.assertRaises(ValueError):v.validate_review({'reviews':[]},[{'id':'1'}])
 def test_review_reject(self):
  with tempfile.TemporaryDirectory() as t:
   r=Path(t);raw=('Official fixture text, not a real document. '*20).encode();cap=m.archive(r,{},raw,'text/plain','https://example.org');s={'asof':'2026-11-30','memory':{'records':[{'id':'s','date':'2024-01-01','title':'Fixture','url':'https://example.org','captures':[cap]}]}};m.write(r/'site/data/command.json',s)
   def call(ins,payload,model,key):
    if isinstance(payload,list):return {'claims':[{'id':'1','claim':'Unsupported inference','kind':'conditional_inference','anchors':[{'source_id':'s','quote':'Official fixture text, not a real document.'}],'alternative':'Other','gap':'Unknown'}]}
    return {'reviews':[{'id':'1','verdict':'unsupported','reason':'Does not follow'}]}
   with patch.dict(os.environ,{'OPENAI_API_KEY':'fake'}):out=v.build(r,call)
   self.assertEqual(out['rejected'],1);self.assertEqual(out['claims'],[])
 def test_release(self):
  with tempfile.TemporaryDirectory() as t:
   r=Path(t);m.write(r/'site/data/command.json',{'modules':{'strategic':{'vectors':[{'trade':{'latest':None,'history':[]}}]}}});s=release.build(r);self.assertFalse(s['operational_approved']);self.assertFalse(next(g for g in s['gates'] if g['id']=='trade')['passed'])
 def test_cycle_all_fast_lanes(self):
  with tempfile.TemporaryDirectory() as t:
   r=Path(t);seen=[]
   class R:returncode=0
   def run(args,**kw):seen.append(args[3]);return R()
   x=cycle.run(r,runner=run);self.assertTrue(set(cycle.FAST)<=set(seen));self.assertFalse(x['success'])
