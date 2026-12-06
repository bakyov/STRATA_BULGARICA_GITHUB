import unittest,sys,io,zipfile,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'engine'))
import participation as p
class ParticipationTests(unittest.TestCase):
    def test_bulk_join_and_counts(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            z.writestr('organization.csv','projectID;organisationID;name;country;role;activityType\n1;10;BG University;BG;coordinator;HES\n1;11;Partner;DE;participant;HES\n1;12;Partner2;DE;participant;HES\n2;13;Other;FR;coordinator;HES\n')
            z.writestr('project.csv','id;title;acronym;startDate;endDate;status\n1;Test project;T;2025-01-01;2027-01-01;SIGNED\n2;Other project;O;2025-01-01;2027-01-01;SIGNED\n')
        rows=p.parse(buf.getvalue(),'Horizon Europe')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['partner_countries'],['DE'])
        self.assertEqual(p.summary(rows)['coordinated_projects'],1)
        self.assertEqual(p.summary(rows)['partner_countries'],{'DE':1})
    def test_catalogue_links(self):
        cfg=json.loads((ROOT/'site/strategic-topics.json').read_text())
        data=json.loads((ROOT/'site/participation.json').read_text())
        for row in data['programmes']+data['institutions']:
            self.assertIn(row['source'],cfg['sources'])
