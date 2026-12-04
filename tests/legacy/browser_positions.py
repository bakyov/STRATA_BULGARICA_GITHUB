"""Local Chromium test with injected fetch data; no real records are persisted."""
import sys,tempfile,shutil,json,datetime as dt
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root/'engine'));sys.path.insert(0,str(root/'tests'))
import collect as c,positions as p
from test_positions import row,html
with tempfile.TemporaryDirectory() as d:
 data=Path(d)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox']);page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  def show(payload):
   page.goto('about:blank');page.set_default_timeout(5000);mock='<script>window.fetch=async()=>({ok:true,json:async()=>('+json.dumps(payload,ensure_ascii=True).replace('<','\\u003c')+')});</script>';page.set_content((root/'site/positions.html').read_text().replace('<head>','<head>'+mock,1));page.wait_for_selector('#stats .card')
  show(p.build(data,{}));assert 'Няма съответстващи' in page.locator('#docs').inner_text();print('PASS: empty state')
  a=p.parse_document(html('<p>България подкрепя проект за мирно уреждане.</p><p>Документът разглежда международното право.</p>'),row(),'bg-mfa');b=p.parse_document(html('<p>България не подкрепя проект за мирно уреждане.</p><p>Документът разглежда международното право.</p>',date='24 Март 2026'),row('https://www.mfa.bg/bg/news/12346'),'bg-mfa');c.save(data/'position-doc-bg-mfa.json',[a,b]);show(p.build(data,{}));assert 'Текстово различие' in page.locator('#contrasts').inner_text();assert page.locator('#docs article').count()==2;print('PASS: evidence and contrast')
  page.select_option('#publisher','uk-fcdo');assert page.locator('#docs article').count()==0;page.select_option('#publisher','bg-mfa');page.select_option('#legal','international_law');assert page.locator('#docs article').count()==2;page.fill('#q','не подкрепя');assert page.locator('#docs article').count()==1;print('PASS: filters')
  page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');print('PASS: mobile layout');assert not errors,errors;browser.close()
