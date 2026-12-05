import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
from source_priority import prioritise

class SourcePriorityTests(unittest.TestCase):
    def test_geographic_rotation(self):
        def row(code,category):
            return {'meta':{'entities':[code],'categories':[category],'dates':[]},
                    'first_seen':0,'last_attempt':0}
        rows=[('bg1',row('BGR','law')),('bg2',row('BGR','law')),
              ('us',row('USA','media')),('un',row('UN','doctrine'))]
        ordered=prioritise(rows,{'entities':{'BGR':{'tier':'A'}}},100)
        self.assertEqual(len(ordered),4)
        self.assertEqual({r['meta']['entities'][0] for _,r in ordered[:3]},{'BGR','USA','UN'})
    def test_age_prevents_permanent_exclusion(self):
        rows=[('new',{'meta':{'entities':['USA'],'categories':['law']},'first_seen':100*86400}),
              ('old',{'meta':{'entities':['USA'],'categories':['forum']},'first_seen':0})]
        self.assertEqual(prioritise(rows,{},100*86400)[0][0],'old')

    def test_multi_entity_does_not_create_empty_lane(self):
        rows=[('joint',{'meta':{'entities':['BGR','EUR','UN'],'categories':['intl']},'first_seen':0}),
              ('other',{'meta':{'entities':['USA'],'categories':['media']},'first_seen':0})]
        self.assertEqual({k for k,r in prioritise(rows,{},100)}, {'joint','other'})
