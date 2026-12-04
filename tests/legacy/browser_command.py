"""Local browser smoke test; no external API or synthetic data published."""
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2];site=root/'site'
html=(site/'ai-command.html').read_text().replace('<link rel="stylesheet" href="command.css">','<style>'+(site/'command.css').read_text()+'</style>').replace('<script src="command.js"></script>','<script type="application/json" id="commandData">'+(site/'data/command.json').read_text().replace('<','\\u003c')+'</script><script>'+(site/'command.js').read_text()+'</script>')
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':1000});err=[];page.on('pageerror',lambda e:err.append(str(e)));page.set_content(html,wait_until='domcontentloaded');page.locator('h1').wait_for();assert 'Стратегическа' in page.locator('h1').inner_text();assert page.locator('.ai-card').count()==3
 page.locator('nav [data-page=risk]').click();assert page.locator('#riskForm').count()==0;assert page.locator('.ai-card').count()==3;page.locator('[data-ai-evidence="0"]').click();assert page.locator('#evlist .doc').count()==1;page.locator('#closeDrawer').click()
 page.locator('nav [data-page=decision]').click();assert page.locator('[data-rating]').count()==0;assert page.locator('.ai-card').count()==3
 page.locator('nav [data-page=compare]').click();assert page.locator('#countryA option').count()==195
 page.locator('nav [data-page=scenario]').click();assert page.locator('#scenarioForm').count()==1;page.locator('[data-lab=risk]').click();assert page.locator('#riskForm').count()==1;page.locator('[name=title]').fill('Тестов риск');page.locator('[name=basis]').fill('Тестово основание');page.locator('[name=p]').select_option('4');page.locator('[name=i]').select_option('5');page.locator('#riskForm button.primary').click();assert page.locator('tr').filter(has_text='Тестов риск').locator('.score').inner_text()=='20';page.locator('[data-lab=decision]').click();assert page.locator('[data-rating]').count()==8
 page.locator('nav [data-page=risk]').click();assert page.locator('#riskForm').count()==0;assert 'Тестов риск' not in page.locator('main').inner_text();page.screenshot(path='/mnt/data/OBSERVA_AI_risk.png',full_page=True)
 page.locator('nav [data-page=overview]').click();page.screenshot(path='/mnt/data/OBSERVA_AI_preview.png',full_page=True);page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');assert not err,err;b.close()
 print('PASS: overview, exact evidence, automatic risk/decision, comparison, lab isolation, manual risk calculation, mobile, no JS errors')
