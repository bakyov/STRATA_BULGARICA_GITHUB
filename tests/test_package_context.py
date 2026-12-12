"""Analyst packages are routed to instruments as context, never scored evidence."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class PackageContextTests(unittest.TestCase):
    def test_empty_archive_is_valid_for_isolated_workspaces(self):
        script="""
import {buildPackageContext} from './engine/package_context.mjs';
console.log(JSON.stringify(buildPackageContext(process.argv[1],[],[])));
"""
        with tempfile.TemporaryDirectory() as td:
            result=subprocess.run(['node','--input-type=module','-e',script,td],
                cwd=ROOT,check=True,capture_output=True,text=True)
            data=json.loads(result.stdout)
            self.assertEqual(data['packages'],0)
            self.assertEqual(data['rows'],[])

    def test_complete_source_coverage_and_no_unverified_evidence(self):
        script="""
import {readFileSync} from 'node:fs';
import {buildPackageContext} from './engine/package_context.mjs';
const read=p=>JSON.parse(readFileSync(p,'utf8'));
const topics=read('site/strategic-topics.json').topics;
const risks=read('site/data/observatory.json').analysis.risk_register;
const d=buildPackageContext(process.cwd(),topics,risks);
const western=d.rows.filter(r=>r.package==='2026-12-12-1110-claude-bgr-carnegie-western-balkans-enlargement.json');
console.log(JSON.stringify({
  schema:d.schema,packages:d.packages,record_types:d.record_types,
  candidates:d.candidates,risk_linked:d.risk_linked,
  bad_status:d.rows.filter(r=>r.status!=='unverified_context_only').length,
  document_candidates:d.rows.filter(r=>r.record_type==='document').length,
  western_count:western.length,
  western_north_macedonia:western.some(r=>r.risk_ids.includes('north-macedonia')),
  provenance_complete:d.rows.every(r=>r.package&&Number.isInteger(r.record_index)&&r.id)
}));
"""
        result=subprocess.run(['node','--input-type=module','-e',script],
            cwd=ROOT,check=True,capture_output=True,text=True)
        data=json.loads(result.stdout)
        self.assertEqual(data['schema'],'strata.package-context/1')
        self.assertGreaterEqual(data['packages'],21)
        self.assertGreaterEqual(data['record_types']['document'],167)
        self.assertGreaterEqual(data['record_types']['claim'],200)
        self.assertGreaterEqual(data['record_types']['analysis'],26)
        self.assertEqual(data['candidates'],data['record_types']['claim']+data['record_types']['analysis'])
        self.assertGreater(data['risk_linked'],0)
        self.assertEqual(data['bad_status'],0)
        self.assertEqual(data['document_candidates'],0)
        self.assertEqual(data['western_count'],3)
        self.assertTrue(data['western_north_macedonia'])
        self.assertTrue(data['provenance_complete'])

if __name__=='__main__':unittest.main()
