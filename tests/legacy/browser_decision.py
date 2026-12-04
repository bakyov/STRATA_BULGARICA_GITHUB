import json,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2];real=json.loads((root/'site/data/decision/index.json').read_text());html=(root/'site/decision.html').read_text()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox']);page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def show(x):
  page.goto('about:blank');mock='<script>window.fetch=async()=>({ok:true,json:async()=>('+json.dumps(x,ensure_ascii=True).replace('<','\\u003c')+')});</script>';page.set_content(html.replace('<head>','<head>'+mock,1));page.wait_for_selector('#stats b')
 show(real)
 for t in ['sem','law','pol','fore']:
  page.locator(f'[data-tab={t}]').click();assert 'Няма достатъчно данни' in page.locator('#body').inner_text()
 print('PASS empty tabs')
 bg=dict(country='България',date='2026-11-01',stance='support',excerpt='<script>bad</script>',url='javascript:alert(1)',concept='ceasefire',label='Test');fr=dict(bg,country='Франция',url='https://example.org')
 real['semantics']['comparisons']=[dict(concept='ceasefire',label='Прекратяване на огъня',relation='Test',bg=bg,other=fr,status='Test')];real['semantics']['claims']=[bg];real['semantics']['legal_candidates']=[dict(bg,signals=['opinio'],questions=['Проверка'],status='Test')];real['politics']['events']=[dict(title='Election',date='2026-12-01',status='Дата за проверка',stale=True,url='https://example.org',checks=['Проверка'])];real['forecasts']={'scored':1,'brier':.04,'items':[dict(question='Forecast',status='Оценена',due='2026-10-01',probability=.8,resolution_rule='Rule',source='https://example.org',outcome_source='https://example.org/result')]}
 show(real);page.locator('[data-tab=sem]').click();assert '<script>bad</script>' in page.locator('#body').inner_text();assert page.locator('#body script').count()==0 and page.locator('#body a[href^="javascript:"]').count()==0;page.select_option('#concept','two_state');assert 'Няма достатъчно' in page.locator('#body').inner_text();print('PASS comparison, filter and safe text')
 page.locator('[data-tab=law]').click();assert 'opinio' in page.locator('#body').inner_text();print('PASS law')
 page.locator('[data-tab=pol]').click();assert 'остаряла снимка' in page.locator('#body').inner_text();print('PASS politics')
 page.locator('[data-tab=fore]').click();assert '80%' in page.locator('#body').inner_text() and '0.04' in page.locator('#body').inner_text();print('PASS scoring')
 page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');assert not errors,errors;print('PASS mobile');browser.close()
