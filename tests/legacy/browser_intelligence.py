"""Optional browser test with local HTML and mocked fetch; no network needed."""
import sys,tempfile,shutil,datetime as dt,json
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root/'engine'))
import collect as c,intelligence as i
with tempfile.TemporaryDirectory() as d:
 data=Path(d);countries={'BGR':{'name':'България'},'DEU':{'name':'Германия'}}
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox']);page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  def show(payload):
   page.goto('about:blank');page.set_default_timeout(4000)
   html=(root/'site/intelligence.html').read_text();mock='<script>window.fetch=async()=>({ok:true,json:async()=>('+json.dumps(payload,ensure_ascii=True).replace('<','\\u003c')+')});</script>';page.set_content(html.replace('<head>','<head>'+mock,1))
  show(i.build(data,countries,{'tasks':{}},dt.date(2026,11,30)));page.wait_for_selector('#vectors .empty');assert 'няма внесен масив' in page.locator('#status').inner_text();print('PASS: empty-data state')
  c.save(data/'alignment.json',{'first_date':'2019-01-01','last_date':'2026-09-17','source':'https://example.org','rows':[{'iso3':'DEU','year':y,'matched':10 if y<2023 else 18,'n':20} for y in range(2020,2026)]});c.save(data/'feed-fixture.json',[{'id':'test','title':'Bulgaria and NATO','url':'https://example.org/test','date':'2026-11-20','country':'България','source':'Test'}]);show(i.build(data,countries,{'tasks':{}},dt.date(2026,11,30)));page.wait_for_selector('#vectors table');assert '+40' in page.locator('#vectors').inner_text();assert 'Bulgaria and NATO' in page.locator('#signals').inner_text();print('PASS: synthetic evidence and change')
  page.select_option('#direction','decrease');assert 'Няма съответстващи данни' in page.locator('#vectors').inner_text();page.select_option('#direction','all');page.select_option('#channel','media');assert 'Няма съответстващи записи' in page.locator('#signals').inner_text();print('PASS: direction and channel filters')
  page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');print('PASS: mobile layout')
  assert not errors,errors;browser.close()
