"""Check literal local public navigation/asset paths and fragment destinations."""
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit, parse_qs

SITE=Path(__file__).resolve().parents[1]/'site'
PAGES=('index.html','participation.html','catalogue.html','analyses.html','live.html')
ROUTES={'overview','risk','intel','decide','treaties','briefs','brief','resources','about','keyfindings','developments','riskmatrix','entities','documents','horizon','topics','topic','zones','monitor','entity'}
class PublicNavigationTest(unittest.TestCase):
    def test_local_public_assets(self):
        for name in (*PAGES,'observatory.js','participation.js','catalogue.js','analyses.js','live.js'):
            content=(SITE/name).read_text(encoding='utf-8')
            for match in re.finditer(r"""(?:href|src)\s*=\s*["']([a-z][a-z0-9._/-]*\.(?:html|css|js|mjs|json))(?:[?#][^"' ]*)?["']""",content,re.I):
                self.assertTrue((SITE/match.group(1)).is_file(),f'{name}: {match.group(1)}')
    def test_literal_view_routes(self):
        for name in (*PAGES,'observatory.js'):
            text=(SITE/name).read_text(encoding='utf-8')
            for view in re.findall(r'index\.html\?view=([a-z]+)(?:[&"\'])',text):
                self.assertIn(view,ROUTES,f'{name}: {view}')
    def test_participation_fragments(self):
        text=(SITE/'participation.html').read_text(encoding='utf-8')
        for fragment in ('institutions','programmes','projects'):
            self.assertRegex(text,rf'id="{fragment}"')
        for name in ('catalogue.html','analyses.html','live.html'):
            self.assertIn('href="participation.html"',(SITE/name).read_text(encoding='utf-8'))
