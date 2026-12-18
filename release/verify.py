"""Release gates for the English distribution and public boundary."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote,urlsplit
import json,re,sys

HERE=Path(__file__).parent.resolve()
class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
        self.ids=set()
        self.words=[]
        self.en=False
        self.hidden=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:
            assert a['id'] not in self.ids,a['id']
            self.ids.add(a['id'])
        if tag=='html':
            self.en=a.get('lang','').lower()=='en-gb'
        if tag in ['style','script']: self.hidden=True
        if tag=='img': assert 'alt' in a
        for key in ('href','src','action'):
            if a.get(key): self.links.append(a[key])
    def handle_endtag(self,tag):
        if tag in ['style','script']: self.hidden=False
    def handle_data(self,data):
        if not self.hidden: self.words.append(data)

def check():
    pages={}
    text_files=0
    external=set()
    for p in HERE.rglob('*'):
        if not p.is_file() or any(x in ('.venv','var','__pycache__','protected','node_modules','.git','.env') for x in p.relative_to(HERE).parts): continue
        if p.suffix.lower() not in ['.html','.js','.css','.py','.md','.svg','.json','.yaml','.txt']: continue
        src=p.read_text(encoding='utf-8')
        text_files+=1
        english=src
        if p.parent==HERE/'casebook':
            if p.suffix=='.txt':
                english=''  # Verbatim source extracts. Tests pin them to the citation paths.
            elif p.name=='schengen.json':
                book=json.loads(src)
                for item in book['items']:
                    for citation in item['citations']:
                        citation.pop('quote')
                english=json.dumps(book,ensure_ascii=False)
        assert not re.search(r'[\u0400-\u052f]',english),f'Check language in {p}'
        assert not re.search(r'(?:sk-or-v1-|ghp_|github_pat_|sk-proj-)[A-Za-z0-9_-]{18,}|-----BEGIN (?:RSA |EC )?PRIVATE KEY-----',src),f'Check secrets in {p}'
        if p.suffix=='.html':
            page=Document()
            page.feed(src)
            assert page.en,p
            pages[p]=page
            src=' '.join(page.words)
        if p.suffix in ('.html','.md') and p.name!='verify.py':
            assert not re.search(r'\b(organization|analyze|analyzed|behavior|prioritize|customize|authorization|summarize|center)\b',re.sub(r'https?://\S+','',src),re.I),p
        if p.suffix=='.json': json.loads(src)
    web=HERE/'public'
    for p in web.rglob('*'):
        assert not p.is_symlink() and (p.is_dir() or p.suffix.lower() in ('.css','.js','.svg','.html','.ico','.png','.woff2','.txt')),p
    for p,page in pages.items():
        for link in page.links:
            u=urlsplit(link)
            if u.scheme:
                assert u.scheme in ['https','mailto','http'],link
                external.add(link)
                continue
            if u.path in ('/portal','/api/access','/portal.js','/portal.css'):continue
            local=((web/u.path[1:] if u.path.startswith('/') else p.parent/unquote(u.path)) if u.path else p).resolve()
            if local.is_dir(): local/='index.html'
            assert local.is_relative_to(HERE) and local.is_file(),(p,link)
            if u.fragment and local in pages:
                assert unquote(u.fragment) in pages[local].ids,(local,link)
    for doc in ('ADMIN_GUIDE ANALYST_GUIDE API_DOCUMENTATION ARCHITECTURE AUTOMATION_GUIDE '
                'BACKUP_AND_RESTORE CHANGELOG CLIENT_GUIDE COMMITMENT_MONITOR_METHODOLOGY '
                'COST_CONTROL DATA_DICTIONARY DEPLOYMENT DOMAIN_SETUP EDITORIAL_GUIDE '
                'FORECASTING_METHODOLOGY INSTALLATION KNOWN_LIMITATIONS LOCAL_SETUP METHODOLOGY '
                'MIGRATION_REPORT PRODUCTION_READINESS RELEASE_NOTES SECURITY SERVER_MIGRATION '
                'SOURCE_POLICY TEST_REPORT').split():
        assert (HERE/'docs'/(doc+'.md')).stat().st_size>200,doc
    for required in ('README.md','PROJECT_STATE.md','app.py','portal.html','public/index.html','Dockerfile','compose.yaml','requirements.txt','analytics.py','bridge.py','editions.py','budget.py','register.json'):
        assert (HERE/required).stat().st_size>0
    print(f'{text_files} text files, {len(pages)} HTML pages, internal paths and anchors passed. {len(external)} external URLs require independent checks.')

if __name__=='__main__': check()
