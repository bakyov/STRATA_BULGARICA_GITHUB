"""Local Chromium, fixture data isolated from production JSON."""
import json,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2]
real=json.loads((root/'site/data/research/index.json').read_text()); html=(root/'site/research.html').read_text()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox']);page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def show(x):
  page.goto('about:blank');mock='<script>window.fetch=async()=>({ok:true,json:async()=>('+json.dumps(x,ensure_ascii=True).replace('<','\\u003c')+')});</script>';page.set_content(html.replace('<head>','<head>'+mock,1));page.wait_for_selector('#tabs button')
 show(real);assert page.locator('#country option').count()==196;page.select_option('#country','DEU');assert 'Auswärtiges Amt' in page.locator('#content').inner_text();print('PASS registry filter')
 for t in ['votes','positions','law','media','forecast']:
  page.locator(f'[data-tab={t}]').click();assert 'Няма достатъчно' in page.locator('#content').inner_text()
 print('PASS empty tabs')
 real['votes']={'DEU':{'annual':[dict(year=2025,n=10,same=6,opposite=2,abstention_difference=2,partial_year=False)],'direct_opposition_examples':[]}}
 real['multilingual']=[dict(iso3='DEU',language='de',label='Подкрепа',excerpt='<script>bad</script>',url='javascript:alert(1)',title='Test')]
 real['legal']=[dict(iso3='DEU',norm='Устав на ООН, чл. 51',literal='Article 51',question='Проверка',url='https://example.org',norm_url='https://un.org')]
 real['media']['signals']=[dict(domain='example.org',frame='Риск',language='German',delta_pp=20,previous_n=30,recent_n=30,query='query',examples=[])]
 real['forecasts']=[dict(iso3='DEU',target_year=2026,holdout_mae=5,baseline_mae=10,holdout_covered=4,holdout_n=5,estimate=None,holdout_years=[2021,2022,2023,2024,2025],status='Потисната')]
 show(real);page.locator('[data-tab=votes]').click();assert '2025' in page.locator('#content').inner_text();print('PASS vote detail')
 page.locator('[data-tab=positions]').click();assert '<script>bad</script>' in page.locator('#content').inner_text() and page.locator('#content script').count()==0 and page.locator('#content a').count()==0;print('PASS escaped text and blocked unsafe link')
 page.locator('[data-tab=law]').click();assert 'чл. 51' in page.locator('#content').inner_text();page.fill('#query','notfound');assert 'Няма достатъчно' in page.locator('#content').inner_text();page.fill('#query','');print('PASS legal search')
 page.locator('[data-tab=media]').click();assert '+20' in page.locator('#content').inner_text();print('PASS media')
 page.locator('[data-tab=forecast]').click();assert 'не се публикува' in page.locator('#content').inner_text();print('PASS forecast suppression')
 page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');assert not errors,errors;print('PASS mobile');browser.close()
