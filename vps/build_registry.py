"""Build country monitoring registry from existing STRATA sources + proposed national seeds."""
import json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
# Candidate endpoints, not remotely tested. Category order: executive, law/parliament, foreign ministry, media, research.
raw='''AUT|bundeskanzleramt.gv.at|parlament.gv.at|bmeia.gv.at|orf.at|oiip.ac.at
BEL|belgium.be|dekamer.be|diplomatie.belgium.be|rtbf.be|egmontinstitute.be
HRV|vlada.gov.hr|sabor.hr|mvep.gov.hr|hrt.hr|irmo.hr
CYP|gov.cy|parliament.cy|mfa.gov.cy|cybc.com.cy|prio.org
CZE|vlada.gov.cz|psp.cz|mzv.gov.cz|irozhlas.cz|iir.cz
DNK|stm.dk|ft.dk|um.dk|dr.dk|diis.dk
EST|valitsus.ee|riigikogu.ee|vm.ee|err.ee|icds.ee
FIN|valtioneuvosto.fi|eduskunta.fi|um.fi|yle.fi|fiia.fi
FRA|gouvernement.fr|legifrance.gouv.fr|diplomatie.gouv.fr|france24.com|ifri.org
DEU|bundesregierung.de|bundestag.de|auswaertiges-amt.de|tagesschau.de|swp-berlin.org
GRC|government.gov.gr|hellenicparliament.gr|mfa.gr|ertnews.gr|eliamep.gr
HUN|kormany.hu|parlament.hu|kormany.hu|hirado.hu|hiia.hu
IRL|gov.ie|oireachtas.ie|dfa.ie|rte.ie|iiea.com
ITA|governo.it|camera.it|esteri.it|rainews.it|iai.it
LVA|mk.gov.lv|saeima.lv|mfa.gov.lv|lsm.lv|liia.lv
LTU|lrv.lt|lrs.lt|urm.lt|lrt.lt|eesc.lt
LUX|gouvernement.lu|chd.lu|mae.gouvernement.lu|rtl.lu|uni.lu
MLT|gov.mt|parlament.mt|foreign.gov.mt|tvmnews.mt|um.edu.mt
NLD|rijksoverheid.nl|tweedekamer.nl|government.nl|nos.nl|clingendael.org
POL|gov.pl|sejm.gov.pl|gov.pl/web/diplomacy|pap.pl|pism.pl
PRT|portugal.gov.pt|parlamento.pt|portaldiplomatico.mne.gov.pt|rtp.pt|idn.gov.pt
ROU|gov.ro|cdep.ro|mae.ro|agerpres.ro|ier.gov.ro
SVK|vlada.gov.sk|nrsr.sk|mzv.sk|stvr.sk|sfpa.sk
SVN|gov.si|dz-rs.si|gov.si/en/state-authorities/ministries/ministry-of-foreign-and-european-affairs/|rtvslo.si|fdv.uni-lj.si
ESP|lamoncloa.gob.es|boe.es|exteriores.gob.es|rtve.es|realinstitutoelcano.org
SWE|regeringen.se|riksdagen.se|government.se|svt.se|ui.se
BGR|gov.bg|dv.parliament.bg|mfa.bg|bta.bg|di.mfa.bg
TUR|tccb.gov.tr|resmigazete.gov.tr|mfa.gov.tr|aa.com.tr|setav.org
SRB|srbija.gov.rs|parlament.gov.rs|mfa.gov.rs|rts.rs|diplomacy.bg.ac.rs
MKD|vlada.mk|sobranie.mk|mfa.gov.mk|mia.mk|idscs.org.mk
ALB|kryeministria.al|parlament.al|punetejashtme.gov.al|ata.gov.al|aiis-albania.org
MNE|gov.me|skupstina.me|gov.me/mvp|rtcg.me|cemi.org.me
BIH|vijeceministara.gov.ba|parlament.ba|mvp.gov.ba|bhrt.ba|analitika.ba
XKX|kryeministri.rks-gov.net|kuvendikosoves.org|mfa-ks.net|rtklive.com|qkss.org
UKR|kmu.gov.ua|rada.gov.ua|mfa.gov.ua|ukrinform.ua|niss.gov.ua
MDA|gov.md|parlament.md|mfa.gov.md|moldpres.md|ipp.md
ARM|gov.am|parliament.am|mfa.am|armenpress.am|orbeli.am
AZE|president.az|meclis.gov.az|mfa.gov.az|azertag.az|aircenter.az
GEO|gov.ge|parliament.ge|mfa.gov.ge|1tv.ge|gfsis.org.ge
USA|whitehouse.gov|congress.gov|state.gov|voanews.com|cfr.org
RUS|government.ru|pravo.gov.ru|mid.ru|tass.ru|russiancouncil.ru
CHN|gov.cn|npc.gov.cn|mfa.gov.cn|xinhuanet.com|ciis.org.cn
GBR|gov.uk|legislation.gov.uk|gov.uk/government/organisations/foreign-commonwealth-development-office|bbc.co.uk/news|chathamhouse.org
IND|pmindia.gov.in|indiacode.nic.in|mea.gov.in|newsonair.gov.in|orfonline.org
JPN|kantei.go.jp|elaws.e-gov.go.jp|mofa.go.jp|nhk.or.jp|jiia.or.jp
ISR|gov.il|knesset.gov.il|gov.il/en/departments/ministry_of_foreign_affairs|kan.org.il|inss.org.il
PSE|pmo.pna.ps|muqtafi.birzeit.edu|mofa.pna.ps|wafa.ps|mas.ps
IRN|president.ir|majlis.ir|mfa.gov.ir|irna.ir|ipis.ir
IRQ|pmo.iq|parliament.iq|mofa.gov.iq|ina.iq|bayancenter.org
SYR|sana.sy|parliament.gov.sy|mofa.gov.sy|sana.sy|dohainstitute.org
LBN|pcm.gov.lb|lp.gov.lb|mfa.gov.lb|nna-leb.gov.lb|lcps-lebanon.org
SAU|my.gov.sa|boe.gov.sa|mofa.gov.sa|spa.gov.sa|kfcris.com
ARE|u.ae|uaelegislation.gov.ae|mofa.gov.ae|wam.ae|ecssr.ae
QAT|gco.gov.qa|almeezan.qa|mofa.gov.qa|qna.org.qa|dohainstitute.org
JOR|pm.gov.jo|representatives.jo|mfa.gov.jo|petra.gov.jo|css.ju.edu.jo
EGY|cabinet.gov.eg|parliament.gov.eg|mfa.gov.eg|sis.gov.eg|acpss.ahram.org.eg
KWT|e.gov.kw|kna.kw|mofa.gov.kw|kuna.net.kw|ku.edu.kw
OMN|oman.om|shura.om|fm.gov.om|omannews.gov.om|squ.edu.om
BHR|bahrain.bh|legalaffairs.gov.bh|mofa.gov.bh|bna.bh|derasat.org.bh
YEM|sabanew.net|yemenparliament.gov.ye|mofa-ye.org|sabanew.net|sanaacenter.org
EUR|commission.europa.eu|eur-lex.europa.eu|eeas.europa.eu|europarl.europa.eu|iss.europa.eu
UN|un.org|docs.un.org|press.un.org|news.un.org|unu.edu
NATO|nato.int|nato.int/cps/en/natohq/official_texts.htm|nato.int|nato.int/cps/en/natohq/news.htm|ndc.nato.int
COE|coe.int|hudoc.echr.coe.int|coe.int|coe.int/en/web/portal/newsroom|venice.coe.int
OECD|oecd.org|legalinstruments.oecd.org|oecd.org|oecd.org|oecd.org
OSCE|osce.org|osce.org/resources/documents|osce.org|osce.org/press-releases|osce.org
BRICS|brics.br|brics.br|brics.br|brics.br|ndb.int'''
EU=set('AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD POL PRT ROU SVK SVN ESP SWE'.split()); NEAR=set('BGR GRC ROU TUR SRB MKD USA RUS CHN EUR'.split()); ORG=set('EUR UN NATO COE OECD OSCE BRICS'.split())
labels={'XKX':'Косово','PSE':'Палестина','EUR':'Европейски съюз','UN':'ООН','NATO':'НАТО','COE':'Съвет на Европа','OECD':'ОИСР','OSCE':'ОССЕ','BRICS':'БРИКС'}
name={x['iso3']:x['name'] for x in json.load(open(R/'engine/countries.json'))};name.update(labels)
actors={a['id']:a for a in json.load(open(R/'engine/actors.json'))['actors']}
for k,a in actors.items():name[k]=a['name']
entities={};sources={}
def add(code,cat,title,url,origin):
 if not url.startswith('https://'):return
 url=url.rstrip('/');key=(code,cat,url)
 sources[key]={'entity':code,'category':cat,'name':title,'url':url,'origin':origin,'tier':'A' if code in NEAR else 'B'}
for line in raw.splitlines():
 code,*urls=line.split('|');entities[code]={'name':name.get(code,code),'group':'ЕС' if code in EU else 'Организации' if code in ORG else 'Балкани / Черно море' if code in 'TUR SRB MKD ALB MNE BIH XKX UKR MDA'.split() else 'Южен Кавказ' if code in ['ARM','AZE','GEO'] else 'Велики сили' if code in ['USA','RUS','CHN','GBR','IND','JPN'] else 'Близък изток','tier':'A' if code in NEAR else 'B'}
 for cat,url in zip(['exec','law','statements','media','doctrine'],urls):add(code,cat,url,'https://'+url,'candidate')
for code,a in actors.items():
 if code not in entities:continue
 for s in a['sources']:
  if s['kind']!='api':add(code,s['pillar'],s['name'],s['url'],'original_registry')
for doc in json.load(open(R/'engine/pro_sources.json'))['documents']:
 for code in doc.get('scope',[]):
  if code in entities:add(code,'strategy',doc['title'],doc.get('url',''),'original_document')
for s in json.load(open(R/'engine/source_registry.json')):
 for code,e in entities.items():
  if s['country'] in (e['name'],name.get(code),actors.get(code,{}).get('short')):add(code,'strategy',s['name'],s['url'],'original_registry')
# Distinct source categories for the initial priority dossiers.
for row in '''BGR|media|bnr.bg|bntnews.bg|dnevnik.bg|mediapool.bg|capital.bg
BGR|doctrine|bas.bg|law.bas.bg|csd.eu|ecfr.eu/sofia/
BGR|forum|sofiaforum.org|di.mfa.bg
TUR|media|trtworld.com|hurriyet.com.tr|bianet.org
TUR|doctrine|tepav.org.tr|orsam.org.tr|edam.org.tr
TUR|forum|antalyadf.org
SRB|media|n1info.rs|politika.rs|danas.rs
SRB|doctrine|bezbednost.org|cep.org.rs
CHN|media|people.com.cn|cgtn.com|scmp.com
CHN|doctrine|cass.cn|siis.org.cn
CHN|forum|boao-forum.org
RUS|media|ria.ru|kommersant.ru|meduza.io
RUS|doctrine|imemo.ru|mgimo.ru
RUS|forum|valdaiclub.com
USA|media|apnews.com|npr.org|foxnews.com
USA|doctrine|brookings.edu|csis.org|rand.org
USA|forum|aspeninstitute.org
IRN|media|tasnimnews.com|mehrnews.com
ISR|media|haaretz.com|timesofisrael.com|jpost.com
EUR|doctrine|ceps.eu|ecfr.eu|bruegel.org
EUR|forum|globsec.org|munichsecurityconference.org
GRC|media|ekathimerini.com|amna.gr
ROU|media|hotnews.ro|digi24.ro
MKD|media|sdk.mk|meta.mk
ARM|media|news.am|civilnet.am
AZE|media|trend.az|apa.az
GEO|media|civil.ge|agenda.ge'''.splitlines():
 code,cat,*urls=row.split('|')
 for url in urls:add(code,cat,url,'https://'+url,'candidate')
result={'entities':entities,'sources':list(sources.values()),'categories':{'exec':'Изпълнителна власт','law':'Законодателство и съдебна практика','statements':'Официални позиции','media':'Медии','doctrine':'Научна доктрина и експертиза','strategy':'Стратегии и документи','forum':'Форуми','parliament':'Парламент и опозиция','persons':'Публични длъжностни лица','intl':'Международноправна практика','data':'Данни'}}
(R/'vps/registry.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(len(entities),len(sources))
