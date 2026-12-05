import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
from preflight import inspect_analysis_indexes

class AnalysisIntegrationTests(unittest.TestCase):
    def fixture(self):
        a='a'*16
        doc='b'*64
        synth='c'*64
        af=a+'-'+'e'*64+'.json'
        df='documents-bb.json'
        group='topic:energy'
        return {
            'analyses/index.json':{'schema':'strata.analyses/1','count':1,'published_count':1,'archive_count':0,
                'entries':[{'id':a,'file':af,'availability':'analysis'}]},
            'analyses/'+af:{'id':a,'availability':'analysis','analysis':'Text'},
            'mass/index.json':{'schema':'strata.mass/1','shards':[{'file':df,'count':1}],
                'analysed_documents':1,'syntheses':1,'entries':[
                {'id':doc,'mass_type':'document','file':df,'availability':'analysis'},
                {'id':synth,'mass_type':'synthesis','file':'syntheses.json','group':group,'availability':'analysis'}]},
            'mass/'+df:[{'id':doc,'body_hash':'v1'}],
            'mass/syntheses.json':[{'group':group,'analysis':'Synthesis','evidence_ids':[doc],'versions':{doc:'v1'}}]
        }

    def test_complete_indexes(self):
        self.assertEqual(inspect_analysis_indexes(self.fixture()),[])

    def test_missing_detail(self):
        data=self.fixture()
        del data['mass/documents-bb.json']
        self.assertTrue(inspect_analysis_indexes(data))

    def test_duplicate_entry(self):
        data=self.fixture()
        data['mass/index.json']['entries'].append(data['mass/index.json']['entries'][0])
        self.assertTrue(inspect_analysis_indexes(data))

    def test_stale_synthesis(self):
        data=self.fixture()
        data['mass/documents-bb.json'][0]['body_hash']='v2'
        self.assertTrue(any('stale' in e for e in inspect_analysis_indexes(data)))

    def test_archived_body_is_not_exposed(self):
        data=self.fixture()
        index=data['analyses/index.json']
        index['published_count']=0
        index['archive_count']=1
        entry=index['entries'][0]
        entry['availability']='bibliography_only'
        data['analyses/'+entry['file']]['availability']='bibliography_only'
        self.assertTrue(any('archived narrative' in e for e in inspect_analysis_indexes(data)))
        del data['analyses/'+entry['file']]['analysis']
        self.assertEqual(inspect_analysis_indexes(data),[])
