import sys,unittest,tempfile,datetime as dt
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import collect as c,research as r,global_engine as g
D=dt.date(2026,11,30); C={'BGR':{'name':'България','iso2':'BG','iso3':'BGR'},'DEU':{'name':'Германия','iso2':'DE','iso3':'DEU'}}
class Research(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def test_multilingual(self):
  for key,text,title in [('fr-mfa','La France condamne cette action.','Déclaration'),('de-mfa','Deutschland unterstützt diese Initiative.','Erklärung'),('es-mfa','El Gobierno de España condena este acto.','Comunicado')]:
   x=g.multilingual([text],key,title);self.assertEqual(len(x),1);self.assertFalse(x[0]['object_key']);self.assertEqual(g.multilingual([text],key,title+' conjunta'),[])
 def test_negation_quote(self):
  self.assertEqual(g.multilingual(['«La France condamne cette action.'], 'fr-mfa','Déclaration'),[]);self.assertEqual(g.multilingual(['La France ne soutient pas cette action.'],'fr-mfa','Déclaration')[0]['stance'],'oppose')
 def test_post_negation_and_reference(self):
  self.assertEqual(g.multilingual(['Deutschland unterstützt nicht diese Initiative.'],'de-mfa','Erklärung')[0]['stance'],'oppose')
  self.assertEqual(g.references('article 51 de la Charte des Nations Unies')[0]['type'],'charter_article')
 def test_candidate(self):
  def row(iso,url):return {k:{'value':v} for k,v in dict(iso2=iso,website=url,entity='http://www.wikidata.org/entity/Q183',kind='country').items()}
  self.assertEqual(len(g.directory_rows([row('DE','https://example.org'),row('XX','https://example.org'),row('DE','http://example.org')],list(C.values()))),1)
 def test_votes(self):
  c.save(self.p/'votes-2025.json',[dict(date='2025-01-01',votes={'BGR':a,'DEU':b},url='https://example.org') for a,b in [('Y','Y'),('Y','N'),('N','A'),('Y','X')]])
  x=r.vote_detail(self.p,C,D)['DEU']['annual'][0];self.assertEqual((x['n'],x['same'],x['opposite'],x['abstention_difference']),(3,1,1,1))
 def test_law(self):
  c.save(self.p/'position-doc-test.json',[dict(url='https://example.org',date='2026-01-01',explicit_references=[dict(type='charter_article',literal='Article 51 of the UN Charter'),dict(type='charter_article',literal='Article 999 of the UN Charter')])]);self.assertEqual(len(r.law(self.p,D)),1)
 def test_media(self):
  c.save(self.p/'media-test.json',[dict(url=f'https://example.org/{i}',title='Bedrohung' if i>=20 else 'Other',date='2026-11-20' if i>=20 else '2026-10-20',topic='same query',language='German') for i in range(40)]);self.assertEqual(r.media(self.p,D)['signals'][0]['delta_pp'],100)
 def test_media_no_cross_query(self):
  c.save(self.p/'media-test.json',[dict(url=f'https://example.org/{i}',title='Bedrohung',date='2026-11-20' if i>=20 else '2026-10-20',topic='a' if i>=20 else 'b',language='German') for i in range(40)]);self.assertFalse(r.media(self.p,D)['signals'])
 def test_forecast(self):
  a=dict(first_date='2000-01-01',last_date='2026-09-01',rows=[dict(iso3='DEU',year=y,n=100,matched=40 if y%2 else 60) for y in range(2001,2026)]);c.save(self.p/'alignment.json',a);x=r.forecasts(self.p,C,D)[0];self.assertEqual(len(x['holdout_years']),5);self.assertLess(max(x['training_years']),min(x['holdout_years']));self.assertIsNotNone(x['estimate'])
 def test_collector_batch(self):
  base=g.SEEDS['fr-mfa'][3];url='https://www.diplomatie.gouv.fr/fr/node/12345';title='Déclaration officielle sur la paix'
  index=f'<a href="{url}">{title}</a>'.encode()
  article=f'<html><head><meta property="article:published_time" content="2026-11-20"></head><body><main><h1>{title}</h1><p>La France condamne cette action. Un deuxième paragraphe suffisamment long pour valider la page et son contenu.</p></main></body></html>'.encode()
  st={'tasks':{},'global':{'directory_checked':dt.date.today().isoformat()}}
  def run(key,fn):fn()
  with patch.object(c,'DATA',self.p),patch.object(c,'STATE',self.p/'state.json'),patch.object(g.p,'permitted',return_value=True),patch.object(g.p,'fetch',side_effect=lambda u,src:index if u==base else article):
   g.collect_sources(st,run)
  doc=c.load(self.p/'position-doc-fr-mfa.json',[])[0];self.assertEqual(doc['claims'][0]['stance'],'condemn');self.assertEqual(doc['date'],'2026-11-20');self.assertEqual(st['global']['next'],1)
 def test_empty(self):
  x=r.build(self.p,C,D);self.assertEqual(len(x['registry']),2);self.assertFalse(x['forecasts']);self.assertFalse(x['multilingual'])
