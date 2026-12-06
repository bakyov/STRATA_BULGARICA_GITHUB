import json
import sqlite3
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'engine'))
import strategic_packets as agenda

class StrategicAgendaTests(unittest.TestCase):
    def test_structure_and_source_registry(self):
        cfg,topics=agenda.load()
        self.assertEqual(len(topics),25)
        self.assertEqual(len(cfg['groups']),5)
        self.assertNotIn('demography',topics)
        self.assertEqual(len(cfg['directions']),12)
        self.assertTrue({'erasmus','cerv','horizon','ai-governance','ecb','global','obligations'} <= set(topics))
        self.assertTrue(all(t['source_ids'] for t in topics.values()))
        registry=json.loads((ROOT/'vps/registry.json').read_text(encoding='utf-8'))
        registered={s['url'] for s in registry['sources'] if s['entity']=='BGR'}
        self.assertTrue({s['url'] for s in cfg['sources'].values()} <= registered)

    def test_packet_filter_no_fake_evidence(self):
        cfg,topics=agenda.load()
        with sqlite3.connect(':memory:') as c:
            c.execute('CREATE TABLE items(id,entity,category,title,url,published,kind)')
            c.executemany('INSERT INTO items VALUES(?,?,?,?,?,?,?)',[
                ('a','BGR','strategy','Erasmus+ 2025','https://example.org/a','2026-01-01','link'),
                ('b','CHN','strategy','Erasmus+ China','https://example.org/b','2026-01-01','link'),
                ('c','BGR','law','Natural gas','https://example.org/c','2026-01-01','link')])
            p=agenda.packet(c,topics['erasmus'],cfg,1)
            self.assertEqual(p['candidate_count'],2)
            self.assertEqual([x['id'] for x in p['candidates']],['a'])
            self.assertEqual(p['status'],'metadata_discovery_only')
            self.assertEqual(agenda.packet(c,topics['erasmus'],cfg,30,'BGR')['candidate_count'],1)

    def test_real_checkpoint(self):
        db=ROOT/'github-state/strata.sqlite'
        if not db.is_file(): self.skipTest('no checkpoint')
        cfg,topics=agenda.load()
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as c:
            results={k:agenda.packet(c,t,cfg,5)['candidate_count'] for k,t in topics.items()}
        self.assertEqual(len(results),25)
        self.assertGreater(results['energy'],0)
        print('Thematic metadata candidates (overlapping):',results)
