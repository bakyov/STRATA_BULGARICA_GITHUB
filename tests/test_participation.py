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

    def test_funding_index_uses_explicit_country_and_role(self):
        import funding_projects as f
        m={'programId':['43251589'],'projectId':['101234567'],'title':['Example civic project'],
           'participants':[json.dumps([{'pic':1,'legalName':'BG NGO','role':'participant','countryCode':{'abbreviation':'BG'}},
                                      {'pic':2,'legalName':'Romanian NGO','role':'coordinator','countryCode':{'abbreviation':'RO'}}])]}
        row={'reference':'43251589101234567','url':'https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/opportunities/projects-details/43251589/101234567/CERV','metadata':m}
        records,coverage=f.collect('CERV','43251589',fetch=lambda pid,page:{'totalResults':1,'results':[row]},pause=lambda _:None)
        self.assertEqual(p.summary(records)['coordinated_projects'],0)
        self.assertEqual(records[0]['partner_countries'],['RO'])
        self.assertEqual(coverage['verified_results'],1)
        m['participants']=[json.dumps([{'legalName':'Bulgaria in title only','countryCode':{'abbreviation':'RO'}}])]
        with self.assertRaises(ValueError):f.collect('CERV','43251589',fetch=lambda pid,page:{'totalResults':1,'results':[row]},pause=lambda _:None)
    def test_funding_pagination_fails_closed(self):
        import funding_projects as f
        with self.assertRaises(ValueError):f.collect('CERV','43251589',fetch=lambda pid,page:{'totalResults':100,'results':[]},pause=lambda _:None)

    def test_postal_address_country(self):
        import funding_projects as f
        self.assertEqual(f.country_code({'postalAddress':{'countryCode':{'abbreviation':'BG'}}}),'BG')
        self.assertEqual(f.country_code({'postalAddress':{'country':'Bulgaria'}}),'BG')
        self.assertEqual(f.country_code({'legalName':'Bulgaria'}),'')
