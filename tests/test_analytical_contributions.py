import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'engine'))
from analytical_contributions import build, SCHEMA

class ContributionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        aid='a'*16; sid='b'*24
        self.file=aid+'-'+'c'*64+'.json'
        self.entry={'id':aid,'availability':'analysis','file':self.file,'source_ids':[sid]}
        self.detail={'id':aid,'availability':'analysis','analysis':'Existing anchored assessment.',
                     'sources':[{'id':sid,'url':'https://example.org/source','title':'Source'}]}
        self.c={'id':'contribution-'+aid,'analysis_id':aid,'analysis_file':self.file,
                'status':'candidate','assessment_change':False,'risk_ids':['nat-energy'],
                'modules':['monitor','horizon'],'kind':'monitoring_question','deadline':'2027-03-05',
                'title':'Title','anchor':'anchored assessment','question':'Question',
                'criterion':'Criterion','limitation':'Limitation','source_ids':[sid]}
        self.obs={'analysis':{'risk_register':[{'id':'nat-energy','score':12}]}}
        self.write('site/data/observatory.json',self.obs)
        self.write('site/data/analyses/index.json',{'schema':'strata.analyses/1','entries':[self.entry]})
        self.write('site/data/analyses/'+self.file,self.detail)
    def write(self,path,value):
        f=self.root/path
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_text(json.dumps(value),encoding='utf-8')
    def run_candidates(self,*records):
        self.write('site/analytical-contributions.json',{'schema':SCHEMA,'records':list(records)})
        return build(self.root)
    def test_accept_and_do_not_mutate(self):
        before=(self.root/'site/data/observatory.json').read_bytes()
        result=self.run_candidates(self.c)
        self.assertEqual(result['metrics']['accepted_candidates'],1)
        self.assertEqual(result['metrics']['assessment_changes'],0)
        self.assertEqual(result['metrics']['modules'],{'monitor':1,'horizon':1})
        self.assertEqual((self.root/'site/data/observatory.json').read_bytes(),before)
        self.assertEqual(result,build(self.root))
    def test_stale_revision(self):
        self.entry['file']='a'*16+'-'+'d'*64+'.json'
        self.write('site/data/analyses/index.json',{'schema':'strata.analyses/1','entries':[self.entry]})
        self.assertEqual(self.run_candidates(self.c)['rejected'][0]['reason'],'stale_revision')
    def test_bad_anchor_and_source(self):
        self.assertEqual(self.run_candidates(dict(self.c,anchor='missing'))['rejected'][0]['reason'],'anchor_missing')
        self.assertEqual(self.run_candidates(dict(self.c,source_ids=['e'*24]))['rejected'][0]['reason'],'source_not_indexed')
    def test_never_change_assessment(self):
        self.assertEqual(self.run_candidates(dict(self.c,assessment_change=True))['rejected'][0]['reason'],'not_readonly_candidate')
    def test_duplicates_and_unknown_target(self):
        self.assertEqual(self.run_candidates(self.c,self.c)['metrics']['accepted_candidates'],1)
        self.assertEqual(self.run_candidates(dict(self.c,risk_ids=['missing']))['rejected'][0]['reason'],'unknown_risk')
    def test_archive_excluded(self):
        self.entry['availability']='bibliography_only'
        self.write('site/data/analyses/index.json',{'schema':'strata.analyses/1','entries':[self.entry]})
        self.assertEqual(self.run_candidates(self.c)['rejected'][0]['reason'],'not_published')
    def test_deadline(self):
        self.assertEqual(self.run_candidates(dict(self.c,deadline='2027-02-31'))['rejected'][0]['reason'],'invalid_deadline')
        self.assertEqual(self.run_candidates(dict(self.c,deadline=None))['rejected'][0]['reason'],'missing_deadline')

@unittest.skipUnless(shutil.which('node'), 'Node.js required for JavaScript tests')
class PublicContributionTests(unittest.TestCase):
    def test_browser_filter(self):
        script=r"""
import assert from 'node:assert/strict';
import {buildContributions,selectContributions} from './site/analytical-contributions.mjs';
const id='a'.repeat(16),source='b'.repeat(24),file=id+'-'+'c'.repeat(64)+'.json';
const entry={id,file,availability:'analysis',source_ids:[source]};
const record={id:'contribution-'+id,analysis_id:id,analysis_file:file,risk_ids:['nat-energy'],
modules:['monitor','horizon'],source_ids:[source],kind:'monitoring_question',status:'candidate',assessment_change:false,
title:'Title',anchor:'Anchor',question:'Question',criterion:'Criterion',limitation:'Limit',deadline:'2027-03-05'};
const risks=[{id:'nat-energy',score:12}];
const build=(records,entries=[entry])=>buildContributions({schema:'strata.analytical-contributions/1',records},entries,risks);
const original=JSON.stringify([record,entry,risks]);
assert.equal(build([record]).length,1);
assert.equal(build([record,record]).length,1);
assert.equal(build([record],[entry,entry]).length,0);
for(const c of [{...record,assessment_change:true},{...record,analysis_file:'wrong'},{...record,deadline:'2027-02-31'},{...record,source_ids:['f'.repeat(24)]},{...record,risk_ids:['unknown']}])assert.equal(build([c]).length,0);
assert.equal(build([record],[{...entry,availability:'bibliography_only'}]).length,0);
assert.equal(selectContributions(build([record]),'monitor',['nat-energy']).length,1);
assert.equal(selectContributions(build([record]),'riskmatrix',['nat-energy']).length,1);
assert.equal(selectContributions(build([record]),'intel',['nat-energy']).length,0);
assert.equal(selectContributions(build([record]),'monitor',['nat-other']).length,0);
assert.equal(JSON.stringify([record,entry,risks]),original);
"""
        run=subprocess.run(['node','--input-type=module','-e',script],cwd=ROOT,text=True,capture_output=True)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
