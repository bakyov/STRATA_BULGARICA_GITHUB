"""Bounded Crossref bibliography discovery; one entity per collector cycle.
Bibliographic query matches are candidates, not national doctrine or author nationality.
"""
import json,datetime as dt
from urllib.parse import urlencode
from knowledge import utc,key
COUNTRY={'BGR':'Bulgaria','TUR':'Turkey','GRC':'Greece','SRB':'Serbia','MKD':'North Macedonia','ROU':'Romania','CHN':'China','RUS':'Russia','USA':'United States','GBR':'United Kingdom','DEU':'Germany','FRA':'France','IRN':'Iran','ISR':'Israel','UKR':'Ukraine','GEO':'Georgia','ARM':'Armenia','AZE':'Azerbaijan','EUR':'European Union','CZE':'Czech Republic','NLD':'Netherlands','ARE':'United Arab Emirates','PSE':'Palestine','XKX':'Kosovo','BIH':'Bosnia and Herzegovina','MDA':'Moldova','SAU':'Saudi Arabia','KOR':'South Korea'}
COUNTRY.update(dict(zip('AUT BEL HRV CYP DNK EST FIN HUN IRL ITA LVA LTU LUX MLT POL PRT SVK SVN ESP SWE ALB MNE IND JPN IRQ SYR LBN QAT JOR EGY KWT OMN BHR YEM UN NATO COE OECD OSCE BRICS'.split(), 'Austria|Belgium|Croatia|Cyprus|Denmark|Estonia|Finland|Hungary|Ireland|Italy|Latvia|Lithuania|Luxembourg|Malta|Poland|Portugal|Slovakia|Slovenia|Spain|Sweden|Albania|Montenegro|India|Japan|Iraq|Syria|Lebanon|Qatar|Jordan|Egypt|Kuwait|Oman|Bahrain|Yemen|United Nations|NATO|Council of Europe|OECD|OSCE|BRICS'.split('|'))))
def run(c,reg,fetch,robots):
 # One request per cycle, at most 20 bibliographic candidates; repeat after seven days.
 candidates=[e for e in reg['entities'] if e in COUNTRY]
 if not candidates:return
 last={r[0]:r[1] for r in c.execute("SELECT entity,max(checked) FROM adapter_runs WHERE adapter='crossref' GROUP BY entity")}
 e=min(candidates,key=lambda x:(last.get(x,''),x))
 if last.get(e,'')> (dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=7)).isoformat(timespec='seconds'):return
 round_no=c.execute("SELECT count(*) FROM adapter_runs WHERE adapter='crossref' AND entity=? AND status='ok'",(e,)).fetchone()[0]
 topics=['international law','foreign policy','international relations','national security strategy','international treaties','constitutional law']
 u='https://api.crossref.org/works?'+urlencode({'query.bibliographic':COUNTRY[e]+' '+topics[round_no%len(topics)],'filter':'from-pub-date:2020-01-01','rows':20,'select':'DOI,title,published,URL','sort':'score'})
 try:
  robots(u); b,*_=fetch(u,1_000_000); data=json.loads(b); works=data['message']['items']; count=0
  with c:
   for w in works:
    title=(w.get('title') or [''])[0]; doi=w.get('DOI',''); url=w.get('URL',''); parts=(w.get('published',{}).get('date-parts') or [[]])[0]
    if not title or not doi or not url.startswith('https://'):continue
    c.execute('INSERT OR IGNORE INTO bibliography VALUES(?,?,?,?,?,?,?,?,?)',(key(e,doi.lower()),e,title[:1000],doi,url,'-'.join(str(x).zfill(2) for x in parts),'Crossref','Кандидат по библиографска заявка; не е проверена релевантност',utc()));count+=1
   c.execute('INSERT INTO adapter_runs(adapter,entity,checked,status,detail) VALUES(?,?,?,?,?)',('crossref',e,utc(),'ok',str(count)+' candidates'))
 except Exception as ex:
  with c:c.execute('INSERT INTO adapter_runs(adapter,entity,checked,status,detail) VALUES(?,?,?,?,?)',('crossref',e,utc(),'error',str(ex)[:300]))
