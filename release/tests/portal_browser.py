"""Optional Chromium end-to-end checks for the public site and the isolated demo."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect

HERE=Path(__file__).resolve().parents[1]
OUT=Path('/tmp/strata-ui')
OUT.mkdir(exist_ok=True,parents=True)
SIZES=[(1440,1000),(1280,800),(768,1024),(390,844)]

def views(page,slug):
    for width,height in SIZES:
        page.set_viewport_size(dict(width=width,height=height))
        page.evaluate('window.scrollTo(0,0)')
        page.wait_for_timeout(80)
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'),(slug,width)
        assert page.evaluate('Array.from(document.querySelectorAll("img")).every(img=>img.alt!==undefined)')
        page.screenshot(path=OUT/f'{slug}-{width}.png')
    page.set_viewport_size(dict(width=1280,height=800))

def check(origin,credentials):
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(locale='en-GB')
        page.set_default_timeout(10000)
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.on('console',lambda msg:errors.append(msg.text) if 'Content Security Policy' in msg.text else None)
        page.goto(origin)
        expect(page.locator('h1')).to_contain_text('Danube')
        expect(page.locator('.folio')).to_contain_text('Bulgaria')
        expect(page.locator('#signin')).to_be_visible()
        views(page,'institution')
        for idx in [1,2,0]:
            page.locator(f'[data-slide="{idx}"]').click()
            page.locator('#read').click()
            expect(page.locator('#reader')).to_be_visible()
            page.keyboard.press('Escape')
        page.keyboard.press('/')
        page.locator('#reader input').fill('Schengen')
        expect(page.locator('#reader .case-row').first).to_be_visible()
        page.keyboard.press('Escape')
        page.select_option('#years','2022')
        expect(page.locator('#viewScores')).to_contain_text('0.633629')
        page.locator('[data-filter=rivals]').click()
        expect(page.locator('#caseList button')).to_have_count(4)
        page.locator('#expertise details').nth(1).locator('summary').click()
        expect(page.locator('#expertise details').nth(1).locator('p').first).to_be_visible()
        page.goto(origin+'/research.html')
        expect(page.locator('#local-login')).to_be_visible()
        views(page,'public')
        page.locator('[data-chart=debt]').click()
        expect(page.locator('#debt')).to_be_visible()
        page.locator('#counterpart').select_option(index=1)
        with page.expect_download():
            page.locator('#save-note').click()
        page.locator('#request input[name=institution]').fill('Demonstration only')
        page.locator('#request input[name=email]').fill('test@example.invalid')
        page.locator('#request button').click()
        expect(page.locator('#confirmation')).to_contain_text('Request received')
        page.locator('#local-login').click()
        expect(page.locator('main h1')).to_have_text('Sign in')
        views(page,'sign-in')
        page.locator('main form').first.locator('input[name=email]').fill(credentials[0])
        page.locator('main form').first.locator('input[name=password]').fill(credentials[1])
        def click(text):
            for shelf in page.locator('nav details').all():
                if text in shelf.locator('button').all_text_contents() and shelf.get_attribute('open') is None:
                    shelf.locator('summary').click()
            page.get_by_role('button',name=text,exact=True).first.click()
        click('Sign in')
        expect(page.get_by_text('Latest assessments',exact=True)).to_be_visible()
        views(page,'dashboard')
        click('Evidence lab')
        click('Run historical replay')
        expect(page.get_by_text('13 sources · 207 passages')).to_be_visible()
        views(page,'lab')
        page.locator('summary:text-is("Evidence gaps")').click()
        click('Trace unresolved files')
        expect(page.get_by_text('files without an eligible evidence chain')).to_be_visible()
        with page.expect_download():
            click('Save the gap register')
        page.locator('summary:text-is("Evidence gaps")').click()
        with page.expect_download():
            page.get_by_text('Save PDF',exact=True).first.click()
        page.locator('main button:text-is("Inspect source"):visible').first.click()
        expect(page.locator('dialog')).to_be_visible()
        click('Close')
        changes=page.locator('summary:text-is("What each new observation changed")')
        changes.click()
        page.locator('summary').filter(has_text='2025-12').first.click()
        click('Inspect incoming value')
        expect(page.locator('dialog')).to_contain_text('2025-10,')
        click('Close')
        changes.click()
        page.locator('summary:text-is("Search for contrary evidence")').click()
        page.get_by_role('textbox',name='Search',exact=True).or_(page.get_by_role('searchbox',name='Search',exact=True)).first.fill('Schengen')
        click('Search for counterpoints')
        expect(page.get_by_text('Use as passage 1',exact=True).first).to_be_visible()
        click('Instruments')
        expect(page.locator('main .grid button')).to_have_count(20)
        views(page,'instruments')
        for title in page.locator('main .grid button').all_text_contents():
            click(title)
            expect(page.locator('main h1')).to_have_text(title)
            expect(page.get_by_role('button',name='Export displayed records')).to_be_visible()
            if title=='Strategic Risk Observatory':
                views(page,'risk')
                page.locator('.matrix button').first.click()
                expect(page.locator('dialog')).to_be_visible()
                click('Close')
            if title=='Commitment and Implementation Monitor':
                views(page,'commitments')
                click('Open evidence and history')
                expect(page.locator('dialog')).to_be_visible()
                click('Close')
                with page.expect_download():
                    click('Export displayed records')
            click('All instruments')
        for title in ['Publications','Research desk','People','Subscriptions','Operations']:
            click(title)
            expect(page.locator('main h1')).to_have_text(title)
            views(page,title.lower().replace(' ','-'))
        click('Sign out')
        expect(page.locator('main h1')).to_have_text('Sign in')
        # The portable journal runs without an authenticated origin or outside connections.
        sys.path.insert(0,str(HERE))
        from reading import standalone
        with tempfile.TemporaryDirectory() as target:
            journal=Path(target)/'journal.html'
            journal.write_text(standalone(),encoding='utf-8')
            remote=[]
            page.on('request',lambda r:remote.append(r.url) if r.url.startswith(('http:', 'https:')) else None)
            page.goto(journal.as_uri())
            expect(page.locator('#signin')).to_be_hidden()
            page.locator('#sources').click()
            expect(page.locator('#reader .source')).to_have_count(11)
            page.locator('#close').click()
            page.locator('.library a').first.click()
            expect(page.frame_locator('#archivePreview iframe').locator('h1')).to_contain_text('safer shipping')
            page.locator('#leaveArchive').click()
            page.locator('.library a').last.click()
            expect(page.frame_locator('#archivePreview iframe').locator('#save-note')).to_be_visible()
            page.locator('#leaveArchive').click()
            assert not remote,remote
        browser.close()
        assert not errors,errors

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            origin='http://127.0.0.1:'+str(sock.getsockname()[1])
        env=dict(os.environ,STRATA_DB=str(Path(tmp)/'demo.db'),STRATA_ORIGIN=origin)
        cmd=[sys.executable,'app.py']
        result=subprocess.check_output(cmd+['demo'],env=env,cwd=HERE,text=True)
        service=subprocess.Popen(cmd+['serve'],env=env,cwd=HERE)
        try:
            for _ in range(100):
                if service.poll() is not None:
                    raise RuntimeError('Test server failed')
                try:
                    with urlopen(origin+'/health',timeout=2) as r:
                        if r.status==200:
                            break
                except OSError:
                    time.sleep(.05)
            check(origin,result.strip().splitlines()[-1].split()[-2:])
            print('Chromium checks passed at four viewport sizes.')
        finally:
            service.terminate()
            service.wait(timeout=10)
