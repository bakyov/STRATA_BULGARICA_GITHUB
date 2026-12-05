import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
from source_coverage import coverage

class SourceCoverageTests(unittest.TestCase):
    def test_all_current_records_and_overlapping_categories(self):
        def row(domain,state,categories,current=True):
            return {'current':current,'state':state,'meta':{
                'url':'https://'+domain+'/article','categories':categories,'entities':['BGR']}}
        records={'a':row('official.example','analysed',['law']),
                 'b':row('official.example','pending',['law','doctrine']),
                 'c':row('media.example','pending',['media']),
                 'd':row('old.example','pending',['media'],False)}
        result=coverage(records,{'official.example'},lambda u:urlsplit(u).hostname)
        self.assertEqual(sum(result['totals'].values()),3)
        self.assertEqual(result['totals'],{'analysed':1,'eligible_pending':1,'permission_pending':1})
        self.assertEqual(result['categories']['media']['permission_pending'],1)
        self.assertEqual(result['categories']['doctrine']['eligible_pending'],1)
        self.assertNotIn('old.example',result['hosts'])
