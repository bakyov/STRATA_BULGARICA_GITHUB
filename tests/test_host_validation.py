import sys, unittest
from pathlib import Path
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import host_validation as hv

def site(robots=None,tdm=None,home=b'<html></html>'):
    def fetch(url,limit):
        if url.endswith('/robots.txt'):
            if robots is None:raise HTTPError(url,404,'nf',None,None)
            return robots.encode(),'text/plain',url,'',''
        if url.endswith('/.well-known/tdmrep.json'):
            if tdm is None:raise HTTPError(url,404,'nf',None,None)
            return tdm.encode(),'application/json',url,'',''
        return home,'text/html',url,'',''
    return fetch

class HostValidation(unittest.TestCase):
    def test_open_site_is_approved(self):
        self.assertEqual(hv.validate('a.org',site(),'STRATAResearchBot/1.0',0)['status'],'approved')
    def test_ai_opt_out_is_respected(self):
        r=hv.validate('a.org',site('User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nAllow: /\n'),'STRATAResearchBot/1.0',0)
        self.assertEqual((r['status'],r['reason']),('blocked','ai_opt_out'))
        self.assertIn('GPTBot',r['agents'])
    def test_general_robots_refusal(self):
        r=hv.validate('a.org',site('User-agent: *\nDisallow: /\n'),'STRATAResearchBot/1.0',0)
        self.assertEqual(r['reason'],'robots_disallow')
    def test_tdm_reservation_file_and_meta(self):
        self.assertEqual(hv.validate('a.org',site(tdm='[{"location":"/","tdm-reservation":1}]'),'X',0)['reason'],'tdm_reserved')
        self.assertEqual(hv.validate('a.org',site(home=b'<meta name="tdm-reservation" content="1">'),'X',0)['reason'],'tdm_reserved_meta')
        self.assertEqual(hv.validate('a.org',site(home=b'<meta name="robots" content="noai, noimageai">'),'X',0)['reason'],'noai_meta')
    def test_unreachable_is_retried_soon(self):
        def down(url,limit):raise OSError('down')
        r=hv.validate('a.org',down,'X',0)
        self.assertEqual(r['status'],'unreachable');self.assertEqual(r['due'],hv.DAY)
    def test_refresh_is_bounded_and_prioritised(self):
        state={};n=hv.refresh({'small.org':1,'big.org':50},state,site(),'X',1,float('inf'),now=0)
        self.assertEqual(n,1);self.assertIn('big.org',state);self.assertNotIn('small.org',state)
        self.assertEqual(hv.approved(state),{'big.org'})

class Revisions(unittest.TestCase):
    def test_scraper_only_refusal_is_not_ai_reservation(self):
        r=hv.validate('a.org',site('User-agent: Bytespider\nDisallow: /\n\nUser-agent: *\nAllow: /\n'),'X',0)
        self.assertEqual(r['status'],'approved')
    def test_policy_files_follow_www_redirect(self):
        inner=site()
        def fetch(url,limit):
            if url.startswith('https://a.org/'):raise ValueError('cross-host redirect: '+url.replace('https://a.org/','https://www.a.org/'))
            return inner(url,limit)
        self.assertEqual(hv.validate('a.org',fetch,'X',0)['status'],'approved')
    def test_old_revision_is_rechecked(self):
        state={'a.org':{'status':'unreachable','due':10**12}}
        hv.refresh({'a.org':1},state,site(),'X',5,float('inf'),now=0)
        self.assertEqual(state['a.org']['status'],'approved')
