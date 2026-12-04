"""Chromium with injected local data; fixtures never enter the shipped corpus."""
import sys,tempfile,shutil,json,datetime as dt
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root/'engine'));sys.path.insert(0,str(root/'tests'))
import collect as c, strategic as s
from test_strategic import C,ASOF,doc,URL
with tempfile.TemporaryDirectory() as d:
 data=Path(d)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox']);page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_default_timeout(5000)
  def show(payload):
   page.goto('about:blank');mock='<script>window.fetch=async()=>({ok:true,json:async()=>('+json.dumps(payload,ensure_ascii=True).replace('<','\\u003c')+')});</script>';page.set_content((root/'site/strategic.html').read_text().replace('<head>','<head>'+mock,1));page.wait_for_selector('#metrics .metric')
  show(s.build(data,C,ASOF));assert 'Няма достатъчно данни' in page.locator('#content').inner_text();print('PASS: empty vectors')
  for tab in ['legal','media','forecast']:
   page.locator(f'[data-tab={tab}]').click();assert 'Няма' in page.locator('#content').inner_text()
  print('PASS: empty modules')
  for y,v in [(2024,100),(2025,200)]:c.save(data/f'trade-{y}.json',[dict(iso3='DEU',exports=v,imports=100,url=URL),dict(iso3='WLD',exports=1000,imports=1000,url=URL)])
  c.save(data/'position-doc-test.json',[doc(),doc('GBR','oppose','https://example.org/b')]);c.save(data/'media-test.json',[dict(url=f'https://example.org/{i}',title='Threat' if i>=20 else 'Other',date='2026-11-20' if i>=20 else '2026-10-20') for i in range(40)])
  c.save(data/'alignment.json',dict(first_date='2000-01-01',last_date='2026-09-01',source=URL,rows=[dict(iso3='DEU',year=y,n=100,matched=40 if y%2 else 60) for y in range(2001,2026)]))
  show(s.build(data,C,ASOF));assert '15%' in page.locator('#content').inner_text();page.select_option('select','GBR');assert '0 сходни / 1 различни' in page.locator('#content').inner_text();print('PASS: trade and position comparison')
  page.locator('[data-tab=legal]').click();assert page.locator('#content article').count()==2;page.fill('#filter','zzzz');assert page.locator('#content article').count()==0;print('PASS: legal queue and search')
  page.locator('[data-tab=media]').click();assert '100' in page.locator('#content table').inner_text();assert 'Threat' in page.locator('#content').inner_text();print('PASS: media comparison')
  page.locator('[data-tab=forecast]').click();assert 'Германия' in page.locator('#content table').inner_text();assert 'Ако промяната се повтори' in page.locator('#content').inner_text();print('PASS: forecast and conditional scenarios')
  page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');print('PASS: mobile layout');assert not errors,errors;browser.close()
