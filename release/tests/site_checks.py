"""Public site verification. Run from the application directory with unittest discovery."""
from contextlib import closing
from html.parser import HTMLParser
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
from xml.etree import ElementTree
from starlette.testclient import TestClient
import app


SITE = Path(__file__).resolve().parents[1] / 'public'
MANIFEST = {
    'index.html','relief.js','reading.js','cover.js','symbol.svg','strata.svg','research.html','note.js','note.css','enquiry.txt', 'mark.svg', 'largo.svg', 'style.css', 'site.js',
    'sofia-brief.html', 'commitment-note.html', 'extract.css'
}


class Document(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def ids(self):
        return [attrs["id"] for _, attrs in self.tags if "id" in attrs]


class SiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = {p.name: Document(p) for p in SITE.glob("*.html")}

    def test_delivery_scope(self):
        self.assertEqual(MANIFEST, {p.name for p in SITE.iterdir()})
        for item in SITE.iterdir():
            self.assertTrue(item.is_file() and not item.is_symlink())
            text = item.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"[\u0400-\u04ff]")
            self.assertNotRegex(text, r"(?i)(private\.zip|\.sqlite3|api[_-]?key|/protected/|type=.password)")
            if item.suffix == ".svg":
                for node in ElementTree.fromstring(text).iter():
                    self.assertFalse(node.tag.endswith("script"))
                    for attr, value in node.attrib.items():
                        if attr.endswith("href"):
                            self.assertTrue(value.startswith("#"))

    def test_links_and_accessibility(self):
        hosts = set()
        for filename, doc in self.docs.items():
            ids = doc.ids()
            self.assertEqual(len(ids),len(set(ids)))
            tags = [t for t, _ in doc.tags]
            self.assertEqual(tags.count("h1"),1)
            self.assertEqual(tags.count("main"),1)
            self.assertIn(("html",{"lang":"en-GB"}),doc.tags)
            for tag, attrs in doc.tags:
                if tag == 'img':
                    self.assertIn("alt",attrs)
                if tag == 'progress':
                    self.assertTrue(attrs.get("aria-label"))
                    self.assertGreaterEqual(float(attrs['value']),0)
                    self.assertLessEqual(float(attrs['value']),float(attrs['max']))
                for ref in ('aria-controls','aria-describedby'):
                    if ref in attrs:
                        self.assertIn(attrs[ref],ids)
                for key in ('src','href'):
                    if key not in attrs:
                        continue
                    dest = urlsplit(attrs[key])
                    if dest.scheme or dest.netloc:
                        self.assertEqual(dest.scheme,'https')
                        self.assertEqual(tag,'a')
                        hosts.add(dest.hostname)
                    elif dest.path != '/portal':
                        target = dest.path or filename
                        self.assertIn(target,MANIFEST)
                        if dest.fragment:
                            self.assertIn(dest.fragment,self.docs[target].ids())
        self.assertEqual(hosts,{'www.consilium.europa.eu','www.mfa.bg',
            'economy-finance.ec.europa.eu','ec.europa.eu','reforms-investments.ec.europa.eu'})

    def test_public_measurements(self):
        doc = self.docs['research.html']
        self.assertEqual([a["datetime"] for t,a in doc.tags if t == 'time'],
                         ['2026-12-16','2026-12-14','2026-12-11'])
        self.assertEqual([float(a["value"]) for t,a in doc.tags if t=='progress'],
                         [4.3,4.0,33.3,35.0,53])
        self.assertEqual([int(a['max']) for t,a in doc.tags if t=='progress'][-1],59)
        decision = (SITE/'commitment-note.html').read_text(encoding='utf-8')
        self.assertIn('C(2026) 9410',decision)
        amounts = [int(x.replace(',','')) for x in re.findall(r'€([0-9,]+,[0-9]{3})',decision)]
        self.assertEqual(amounts,[1761953650,60796105])
        self.assertEqual(sum(amounts),1822749755)
        for value in amounts:
            self.assertIn(f'€{value:,}', (SITE/'research.html').read_text(encoding='utf-8'))

    def test_application_boundary(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        origin = "http://127.0.0.1:8000"
        self.enterContext(patch.multiple(app, DB=Path(temp)/"site.sqlite3",
                                         ORIGIN=origin,LOCAL=True,SECURE=False))
        client = self.enterContext(TestClient(app.app,base_url=origin))
        self.assertEqual(client.get('/health').json(),dict(status='ok',service='strata'))
        self.assertEqual(client.get('/').content,(SITE/'index.html').read_bytes())
        for name in MANIFEST:
            response = client.get('/'+name)
            self.assertEqual(response.content,(SITE/name).read_bytes())
            self.assertIn("default-src 'self'",response.headers['content-security-policy'])
        for name in ('/protected/','/docs/ADMIN_GUIDE.md','/app.py','/var/strata.sqlite3'):
            self.assertEqual(client.get(name).status_code,404)
        request = dict(institution="Interface test",email="example@example.invalid",
                       plan="Diplomatic Mission Access",note="Shipping")
        self.assertEqual(client.post('/api/access',json=request,
            headers={'origin':'https://else.invalid'}).status_code,403)
        self.assertEqual(client.post('/api/access',json=request,
            headers={'origin':origin}).json(),{'ok':True})
        with closing(app.connect()) as db:
            rows = db.execute('SELECT institution,email,plan,note FROM enquiries').fetchall()
            self.assertEqual([tuple(r) for r in rows],[tuple(request.values())])
            self.assertFalse(db.execute('SELECT 1 FROM payments').fetchone())


if __name__ == '__main__':
    unittest.main()

