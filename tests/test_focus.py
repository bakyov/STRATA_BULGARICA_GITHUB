import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'engine'))
import focus
class FocusTests(unittest.TestCase):
 def test_scope(self):
  f=focus.config();self.assertEqual(len(focus.codes()),37);self.assertEqual({i['id'] for i in f['institutions']},{'UN','OECD','BRICS','COE','EU'});self.assertIn('BGR',focus.codes());self.assertNotIn('XK',focus.codes())
 def test_scheduled_sources(self):
  cs={'BGR':{'name':'България'},'JPN':{'name':'Япония'},'AUS':{'name':'Австралия'}};r=[{'country':n} for n in ('България','Япония','Австралия','ОИСР','БРИКС','Съвет на Европа','ООН','Европейски съюз')];self.assertEqual(len(focus.preferred_sources(r,cs)),7);self.assertNotIn({'country':'Австралия'},focus.preferred_sources(r,cs))
 def test_source_links(self):
  f=focus.config();ds=json.loads((ROOT/'engine/pro_sources.json').read_text())['documents'];ids={d['id'] for d in ds};self.assertTrue(all(set(i.get('docs',[]))<=ids for i in f['institutions']+f['regional_extra']+f['groups']))

 def test_regions(self):
  f=focus.config();g={x["id"]:x for x in f["groups"]};self.assertEqual(set(g["caucasus"]["countries"]),{"ARM","AZE","GEO"});self.assertEqual(len(g["middle-east"]["countries"]),16);self.assertEqual(set(g["balkans"]["countries"])&set(g["middle-east"]["countries"]),{"TUR"})
