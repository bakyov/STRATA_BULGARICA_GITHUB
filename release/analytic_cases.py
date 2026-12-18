"""An open-source teaching set for assessment and case review, checked 18 December 2026."""
COUNCIL='Council of the European Union'
EC='European Commission'
BG='Bulgarian Ministry of Finance'
MOD='Bulgarian Ministry of Defence'
TIER=['Official primary sources','Academic research','Strategic and specialist analysis','Professional media and commentary']
# Code, publisher, document title, document date, source locator, reviewed finding, public URL and tier.
SOURCES=[
('AMEND','European Union','Regulation (EU) 2026/2668','2026-12-08','Official Journal L, Article 1(7) and Article 3',
 'Published on 8 December, the amendment enters into force on 28 December 2026. Revised Article 6 provides for a further decision and a ceiling of 0.02% of the latest estimate of the preceding year’s GDP, with payment every six months subject to the statutory conditions.',
 'https://publications.europa.eu/resource/cellar/0ea09af0-f2a8-11f1-a9c0-01aa75ed71a1.0006.01/DOC_1',1),
('EURO',COUNCIL,'Council Decision (EU) 2025/1407','2025-07-08','Article 1',
 'The decision removed the Bulgarian derogation with effect from 1 January 2026.',
 'https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=CELEX%3A32025D1407',1),
('ECB','European Central Bank','Bulgaria introduces the euro','2026-01-01','Opening statement and institutional arrangements',
 'The ECB confirmed circulation, the rate of BGN 1.95583 per euro and the Bulgarian governor’s participation in its Governing Council.',
 'https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.pr260101~c830245e42.en.html',1),
('FORCE','European Union','Treaty on the Functioning of the European Union','2012-10-26','Article 288, consolidated text',
 'Decisions bind their addressees. Recommendations have no binding force.',
 'https://eur-lex.europa.eu/legal-content/EN/ALL/?uri=celex%3A12012E288',1),
('LIMIT',COUNCIL,'Council Recommendation C/2026/3913','2026-07-10','Points 1–5 and annex, OJ C of 1 September 2026',
 'Bulgaria faced a 15 October test of effective action. The 2026 net expenditure growth ceiling was 4.2%, with conditional flexibility for defence. The correction horizon was 2029.',
 'https://eur-lex.europa.eu/eli/C/2026/3913/oj/eng/pdf',1),
('DBP',BG,'Draft Budgetary Plan for 2027','2026-10-15','Section 4.6, page 33',
 'The Bulgarian submission treats the final 59 recovery milestones and targets as part of a September request, with payment anticipated by year end.',
 'https://economy-finance.ec.europa.eu/document/download/efafab61-9647-40f6-8912-6cda9c96964b_en?filename=2027_dbp_bg_en.pdf',1),
('IME','Petar Ganev, Institute for Market Economics','Bulgaria faces a possible budgetary fine from Brussels','2026-11-20','Opening analysis and discussion of expenditure, translated from Bulgarian',
 'Ganev argued that the expenditure response left Bulgaria exposed to a finding of ineffective action and a possible financial penalty. This is a domestic interpretation, drawing partly on Commission figures.',
 'https://ime.bg/articles/bylgariya-riskuva-byudzhetna-globa-ot-bryuksel/',3),
('RRF',EC,'Preliminary assessment of the fifth Bulgarian payment request','2026-11-20','IP/26/2531, findings and next steps',
 'The Commission preliminarily accepted 53 of 59 items. Six gaps included procurement competition and appointments to the anti-corruption body. The €1.82 billion request still required procedural steps.',
 'https://ec.europa.eu/commission/presscorner/api/files/document/print/en/ip_26_2531/IP_26_2531_EN.pdf',1),
('RRP',COUNCIL,'Record of Council acts adopted by written procedure','2026-08-27','ST 14943/26, acts of 27 August, 12334/26 and addenda',
 'The Council record identifies an amendment to the original Bulgarian recovery plan decision of 4 May 2022. The date shown is the adoption date of the amendment.',
 'https://data.consilium.europa.eu/doc/document/ST-14943-2026-INIT/en/pdf',1),
('COM',EC,'Autumn fiscal communication, COM(2026) 1050','2026-11-24','Bulgaria and Hungary, footnote 29',
 'The Commission envisaged a further fine recommendation for Bulgaria following a finding under Article 126(8), alongside notice under paragraph 9. It envisaged a different procedural route for Hungary.',
 'https://economy-finance.ec.europa.eu/document/download/5920a7eb-63f1-490d-9343-0ab43e3f9fde_en?filename=COM_2026_1050_1_EN_ACT_Fiscal-Communication_v3.pdf',1),
('NOTE',COUNCIL,'Council text on the adequacy of the Bulgarian response','2026-12-04','ST 16553/26, recitals 6–9, notes 8–11 and Article 1',
 'The text records submission on 15 October. For 2026 it compares a Commission projection of 10.7% net expenditure growth with a national projection of 9.6%. Estimated deviation after defence flexibility is 2.3% of GDP. The published preparatory text contains legislative placeholders.',
 'https://data.consilium.europa.eu/doc/document/ST-16553-2026-INIT/en/pdf',1),
('EDP',COUNCIL,'Excessive deficit decisions on Bulgaria and Hungary','2026-12-11','Release 1061/26, Bulgaria and next steps',
 'The Council announced its adoption of a finding of no effective action. It identified sanctions as a possible further step.',
 'https://www.consilium.europa.eu/en/press/press-releases/2026/12/11/stability-and-growth-pact-council-adopts-decisions-regarding-bulgaria-and-hungary-under-the-excessive-deficit-procedure/',1),
('DONEV','Bulgarian News Agency','Galab Donev on fiscal exposure in Parliament','2026-12-18','Question time, 13.07 local time',
 'BTA reported the finance minister’s view that EU funds were not at risk of suspension. A reported national assessment cannot bind EU institutions.',
 'https://www.bta.bg/en/news/economy/1270124-bulgaria-risks-no-suspension-of-eu-money-but-faces-fine-over-its-excessive-defic',4),
('TREATY','NATO','North Atlantic Treaty','1949-04-04','Article 3',
 'The parties undertake to maintain and develop individual and collective capacity to resist armed attack. The provision states no spending ratio.',
 'https://nato.int/en/about-us/official-texts-and-resources/official-texts/1949/04/04/the-north-atlantic-treaty',1),
('HAGUE','NATO','The Hague Summit Declaration','2025-06-25','Paragraphs 2–3',
 'Allies set an annual 5% of GDP objective by 2035, comprising at least 3.5% for core requirements and up to 1.5% for related purposes. They envisaged annual plans and a 2029 review.',
 'https://nato.int/en/about-us/official-texts-and-resources/official-texts/2025/06/25/the-hague-summit-declaration',1),
('SEA',MOD,'Defence cooperation with Türkiye','2026-11-24','Ministerial account, paragraphs 1–5, translated from Bulgarian',
 'Bulgaria reported a trilateral declaration, discussion of an early warning mechanism and Turkish support for the Bulgarian initiative on a moratorium. The source also described existing mine countermeasures cooperation.',
 'https://www.mod.bg/news9736',1),
('MFA','Bulgarian Ministry of Foreign Affairs','Joint efforts for peace in the Black Sea region','2026-12-10','Powers Summit statement',
 'The Bulgarian foreign minister linked a common Black Sea approach with Bulgarian, Romanian and Turkish cooperation and regional connectivity.',
 'https://www.mfa.bg/en/news/50021',1),
('BUD','Bulgarian News Agency','Second reading of the budget framework','2026-12-11','Parliamentary reporting, cash basis',
 'BTA reports parliamentary approval of a draft framework envisaging a 2027 cash deficit of 3.5% of GDP. This measure differs from net expenditure growth.',
 'https://www.bta.bg/en/news/economy/1265883-parliament-adopts-2027-draft-state-budget-framework-with-3-5-deficit-at-second-',4)]

def seed(base,fields):
    sources={}
    for code,publisher,title,day,locator,finding,url,tier in SOURCES:
        reference={'Publication date':day,'Locator':locator,'Tier':TIER[tier-1]}
        if publisher not in sources:
            sources[publisher]='SRC-'+code
            yield base(sources[publisher],'Source',publisher,TIER[tier-1],'Registered',origin=publisher,url=url)
        yield base('DOC-'+code,'Document',title,finding,'Analysed',[sources[publisher]],'High',reference,url,publisher)
        yield base('E-'+code,'Evidence',title,finding,'Used in assessment',['DOC-'+code],
                   'Moderate' if tier>1 else 'High',reference,url,publisher)
    def case(key,kind,title,summary,links,status='Analytical judgement',confidence='Moderate',
             details=None,review='2026-12-28'):
        return base(key,kind,title,summary,status,links.split(),confidence,details,review=review)
    def dossier(key,title,status,links,items,review='2026-12-28',confidence='High'):
        data=dict(zip(fields,items,strict=True))
        return case(key,'Commitment',title,items[1],links,status,confidence,data,review)

    yield case('CLAIM-1','Claim','Filing established, adequacy rejected',
               'The Council text confirms timely filing. The Council separately found that the action fell short. These are compatible findings.',
               'E-LIMIT E-NOTE E-EDP','Established fact','High')
    for key,kind,title,day,text,refs in [
            ('DATE-1','Event','Euro enters circulation','2026-01-01','The Bulgarian central bank joins the Eurosystem.','E-EURO E-ECB'),
            ('DATE-2','Decision','Council sets the corrective path','2026-07-10','The effective action test has an October deadline.','E-LIMIT'),
            ('DATE-3','Decision','Bulgaria submits the draft budgetary plan','2026-10-15','The submission contains a response to the July recommendation.','E-NOTE E-DBP CLAIM-1'),
            ('DATE-4','Event','Commission issues a partial preliminary assessment','2026-11-20','Six of the final 59 recovery items remain outside the positive group at this stage.','E-RRF E-RRP'),
            ('DATE-5','Event','Commission recommends escalation','2026-11-24','A Commission recommendation still requires a Council decision.','E-COM'),
            ('DATE-6','Decision','Council finds no effective action','2026-12-11','The adopted finding concerns the response to the July recommendation.','E-NOTE E-EDP CLAIM-1'),
            ('DATE-7','Decision','Parliament votes on the 2027 budget framework','2026-12-11','BTA reports a second-reading vote on the budget framework. No inference about enactment follows.','E-BUD')]:
        yield case(key,kind,title,text,refs,'Reported information' if key=='DATE-7' else 'Established fact',
                   'Moderate' if key=='DATE-7' else 'High',{'Event date':day})
    yield dossier('C-ACTION','Effective action under the July fiscal recommendation','Not implemented',
                  'E-LIMIT E-NOTE E-EDP E-FORCE DATE-3 DATE-6 CLAIM-1',[
        'Take effective action and present measures by 15 October 2026.',
        'Test the adequacy of the Bulgarian response independently of the date of filing.',
        'Council Recommendation C/2026/3913, point 3','European Union Law',
        'The recommendation supplies the benchmark within a Treaty procedure. The Council subsequently adopted a decision.',
        '2026-07-10','No separate commencement specified for this benchmark.',
        'Ministry of Finance and Council of Ministers','Council of the EU and European Commission','Fiscal sustainability',
        'A response the Council accepts as effective.','A Council assessment under the excessive deficit procedure.',
        '2026-10-15','July path, October filing, December decision.',
        'The Bulgarian plan projected net expenditure growth of 9.6% in 2026.',
        'The Council found the response ineffective. The Commission projected 10.7% growth.',
        'E-LIMIT, E-NOTE and E-EDP','Filing on time addresses a different test.',
        'Both projections exceed the original 4.2% ceiling. The Council took defence flexibility into account.',
        'The Council text gives inflation only a partial explanatory role. No single cause has been established.',
        'An EU fiscal finding does not by itself establish a separate international wrong.',
        'Request the spending bridge before relying on fiscal headroom for a bilateral programme.',
        'The 24 November recommendation became a Council finding on 11 December.',
        'DATE-3, DATE-6, LEG-FISC, R-FISC'])
    yield dossier('C-EURO','Introduction of the single currency','Implemented',
                  'E-EURO E-ECB E-FORCE DATE-1',[
        'Remove the derogation effective 1 January 2026.','Verify the transition in law and circulation on the designated day.',
        'Council Decision (EU) 2025/1407, Article 1','European Union Law','Binding Council decision',
        '2025-07-08','The derogation ceased on 1 January 2026.','Bulgarian National Bank and national authorities',
        'European Central Bank','Monetary integration','Use of the euro and participation in the Eurosystem.',
        'Match the legal effective date to the monetary authority’s operating account.','2026-01-01',
        'Council decision followed by changeover.','The ECB reported circulation on 1 January.',
        'The statutory and operational records agree. No retail survey is included.','E-EURO and E-ECB',
        'No contradictory record identified for this narrow test.','None identified for the changeover date.',
        'No delay established.','The change concerns participation in the EU monetary framework.',
        'The central bank can participate directly in the Governing Council.',
        'The effective date turned a prospective decision into an operating arrangement.','DATE-1, POS-EURO'],'2027-01-01')
    yield dossier('C-DEF','Alliance expenditure objective for 2035','Not yet due',
                  'E-TREATY E-HAGUE E-LIMIT',[
        'Reach an annual combined spending level of 5% of GDP by 2035.',
        'Assess the final objective separately from annual planning and procurement delivery.',
        'The Hague Summit Declaration, paragraphs 2–3','Political Commitments',
        'Political undertaking linked to the Article 3 treaty obligation on capacity.',
        '2025-06-25','No treaty entry into force for the declaration.','Council of Ministers and defence and finance ministries',
        'NATO Allies','Defence and military capabilities','At least 3.5% for core requirements, alongside up to 1.5% for related purposes.',
        'Reconcile annual national returns with NATO definitions and the allocation split at the end of the horizon.',
        '2035, no more precise date assigned','Annual planning, 2029 review, 2035 objective.',
        'The summit record establishes the common objective. National execution requires separate evidence.',
        'Insufficient evidence for a Bulgarian annual outturn in this record.','E-HAGUE and E-TREATY',
        'The EU defence allowance uses a different metric and cannot confirm the NATO ratio.',
        'A reconciled national series covering both categories is missing.','No conclusion on delay before the final test.',
        'Article 3 addresses capacity. The declaration supplies a separate spending benchmark.',
        'Partners should check appropriations and usable capabilities before inferring readiness.',
        'The 2025 declaration specifies a future review of the spending balance.','LEG-NATO, AUT-DEF'],'2027-03-31','Moderate')
    yield dossier('C-RRF','Fifth recovery instalment at the November preliminary stage','Partially implemented',
                  'E-RRP E-RRF E-DBP DATE-4',[
        'Complete the final set of recovery milestones and targets.','Reconstruct the initial Commission determination of 20 November only.',
        'Bulgarian recovery plan, amended Council implementing decision, August 2026 version',
        'European Union Law','Conditions for recovery financing under the applicable decision.',
        '2026-08-27','The procedural record confirms adoption. Notification date not established here.',
        'Bulgarian authorities responsible for the recovery plan','European Commission','Recovery and resilience',
        'Acceptance of all 59 items.','Identify the milestones covered by the positive preliminary assessment.',
        '2026-08-31','August implementation, September submission, November preliminary assessment.',
        'The October plan anticipated payment by the end of 2026.',
        'The Commission reported 53 satisfactory items at this stage. The remaining six required separate treatment.',
        'E-DBP, E-RRF and E-RRP','An administrative claim covers more items than the preliminary positive assessment.',
        'Six items remained outside the positive group. Their monetary weights cannot be inferred by counting them.',
        'The release identifies areas of incomplete delivery but cannot establish a common cause.',
        'An adverse preliminary assessment remains distinct from a final reduction decision.',
        'Request the signed implementing decision and treasury evidence before citing a payment.',
        'November reconstruction only. Subsequent authorisations require a fresh act-level check.',
        'DATE-4, CAP-RRF'],'2026-12-19')
    yield case('POS-EURO','Position','A new channel for monetary representation',
               'The Bulgarian governor’s seat gives Sofia access to a collective policy forum. A claim of influence would require evidence that a specific preference changed the outcome.',
               'C-EURO E-ECB E-EURO',details={'Institution':'European Central Bank','Test':'Compare an identified proposal with the adopted text.'})
    yield case('POS-FISC','Position','External scrutiny of the spending path',
               'The December finding makes expenditure assumptions a bilateral due-diligence question. The government still chooses the composition of its response.',
               'E-EDP C-ACTION E-COM R-FISC',details={'Actor':'Bulgarian Council of Ministers','Constraint':'Further assessment by EU institutions'})
    yield case('AUT-DEF','Autonomy','Defence commitments compete for domestic budget room',
               'A Bulgarian procurement commitment can support the Alliance objective while remaining only partly eligible for fiscal flexibility. Request the classification of each payment and the available margin.',
               'C-DEF E-LIMIT E-HAGUE',details={'Alternative':'Change procurement timing where the contract permits.','Cost':'Possible delay to capability delivery.'})
    yield case('INF-SEA','Influence','From a Bulgarian initiative to a shared text',
               'Sofia attributes Turkish support to its initiative. A matching Turkish text and subsequent joint measures would provide stronger evidence of agenda-setting.',
               'E-SEA E-MFA','Reported support','Low',{'Evidence needed':'Counterpart statement and adopted arrangement.'})
    yield case('DEP-RRF','Dependency','Recovery funding relies on a second institutional decision',
               'A domestic completion report cannot secure the amount requested. Separate project delivery, Commission authorisation and receipt in the national accounts.',
               'E-DBP E-RRF E-RRP',details={'Provider':'European Commission','Fallback':'Check availability and cost of domestic bridge funding.'})
    yield case('LEG-FISC','Legal','The legal effect of the December finding',
               'The Council moved from the recommended path to an Article 126(8) finding. A fine recommendation under Article 6 of Regulation 1173/2011 and notice under Article 126(9) require their own records. Check the law applicable on each date.',
               'E-COM E-EDP E-NOTE E-FORCE E-AMEND C-ACTION','Legal assessment','High',
               {'Framework':'European Union Law','Competence':'EU Council acting on a Commission recommendation.',
                'Legal consequence':'The operative finding does not specify a monetary penalty.',
                'Timing':'Regulation (EU) 2026/2668 enters into force on 28 December. Its revised ceiling is prospective as at this review. Read the actual recommendation and Council disposition before estimating costs.'})
    yield case('LEG-NATO','Legal','Capacity as a treaty obligation',
               'Article 3 requires the parties to develop defensive capacity. The Hague declaration adds a measurable political undertaking. A missed expenditure target alone would leave the treaty analysis incomplete.',
               'E-TREATY E-HAGUE C-DEF','Legal assessment','High',
               {'Framework':'Public International Law','Treaty':'North Atlantic Treaty, Article 3',
                'Competence':'Obligation of the contracting parties.','Practice':'Test actual capability measures and mutual assistance.',
                'Reservations and declarations':'No reservation analysis undertaken in this narrow textual comparison.',
                'Custom':'No claim of a customary expenditure rule.','Responsibility':'No finding of breach or attribution.',
                'Disputes':'No adjudication inferred.','Review':'Compare implementation evidence with the treaty standard and the 2029 political review separately.'})
    yield case('R-FISC','Risk','Further formal EU action on the spending path',
               'Further action is plausible because the Commission has specified two procedural routes and the Council has made the prerequisite finding. A subsequent act could change budget negotiations. No penalty amount is assigned.',
               'C-ACTION LEG-FISC E-COM E-EDP','Heightened','Moderate',
               {'Likelihood':'Elevated','Impact':'Material','Trend':'Escalating',
                'Trigger':'Publication of an Article 6 recommendation or a notice proposal.',
                'Reversal':'A revised official position withdrawing or materially changing the intended steps.'},'2026-12-21')
    yield case('R-SEA','Risk','A gap between regional support and operational arrangements',
               'The reported political agreement creates a coordination opportunity. Only joint operating arrangements would show how partners handle urgent warnings. The available statements leave the scale of that gap uncertain.',
               'E-SEA E-MFA INF-SEA','Watch','Low',
               {'Likelihood':'Unassessed','Impact':'Potentially material','Trend':'Uncertain',
                'Trigger':'Published joint procedures and evidence of use.'})
    yield case('I-EDP','Indicator','Formal warning threshold reached',
               'The 11 December finding satisfies the escalation test. Further action requires a different indicator.',
               'R-FISC E-EDP E-NOTE','Triggered','High',
               {'Trigger':'Article 126(8) finding','Observation':'Council adoption, 11 December 2026.'})
    yield case('I-FINE','Indicator','Check for a specific recommendation',
               'The Commission communication and ministerial remarks establish exposure. The reviewed texts do not establish adoption of a fine.',
               'E-COM E-DONEV E-EDP R-FISC','Monitoring','Moderate',
               {'Trigger':'A formal recommendation specifically addressing a Bulgarian fine.',
                'Observation':'An announced course of action. Obtain the subsequent instrument.'},'2026-12-21')
    yield case('S-FISC','Scenario','A corrective route with a revised benchmark',
               'If the Commission advances the notice route, the next discussion will focus on the new expenditure ceiling and the evidence of delivery. A partner can then test whether the nominal funding timetable still fits.',
               'I-FINE E-COM E-EDP R-FISC','Hypothesis','Moderate',
               {'Trigger':'Published proposal under Article 126(9).','Alternative':'A revised strategy or delay preserves uncertainty about the operative path.'})
    yield case('S-SEA','Scenario','A practical regional arrangement',
               'If partners publish a common reporting protocol, missions can ask whether operations and liaison channels match the political commitment.',
               'E-SEA E-MFA R-SEA','Hypothesis','Low',{'Trigger':'Trilateral operating document.','Alternative':'Dialogue continues without a common procedure.'})
    yield case('F-EDP','Forecast','Will the Commission publish a recommendation for notice to Bulgaria under Article 126(9) by 18 March 2027?',
               'The Commission indicated that it would recommend notice after the no-effective-action decision. The Council has since adopted the relevant finding. Procedural timing remains uncertain. A recommendation is judged more likely than deferral beyond this window.',
               'E-COM E-EDP S-FISC I-EDP','Open','Moderate',
               {'Horizon':'90 days','Yes':'A Commission recommendation for a Council notice under Article 126(9) addressed to Bulgaria appears in the official register after 18 December and by 18 March inclusive.',
                'No':'The complete official register records no such recommendation by the cut-off. Use Indeterminate if coverage is incomplete.',
                'Alternative':'A delayed revised path or different procedural response.',
                'Indicators':'Commission register, Council documents and ECOFIN agendas.',
                'Revision test':'A revised Commission communication or evidence that the act predated registration.',
                'Probability':None,'Parent':''},'2027-03-18')
    yield case('BIL-TR','Bilateral','Türkiye and Bulgaria on maritime security',
               'A Bulgarian account records bilateral exchanges and Turkish support. Obtain a matching Turkish record before describing the scope of any agreement.',
               'E-SEA E-MFA INF-SEA','Reported information','Moderate',{'Counterpart':'Türkiye','Channel':'Defence ministry and ambassador'})
    yield case('CMP-EDP','Comparison','One indicator, two projections',
               'For 2026 net expenditure growth the Commission’s 10.7% projection exceeds the Bulgarian projection of 9.6% by 1.1 percentage points. Neither figure is a year-end outturn. The 2.3% of GDP adjusted deviation uses a separate denominator.',
               'E-NOTE E-LIMIT E-BUD','Analytical judgement','High',
               {'National forecast (%)':9.6,'Commission forecast (%)':10.7,'Difference (percentage points)':round(10.7-9.6,1),
                'Period':'2026','Sources':'Draft Budgetary Plan and autumn projections as reported in ST 16553/26.'})
    yield case('GOV-EDP','Performance','A delivered filing and an adverse assessment',
               'The administration met a reporting deadline. Both growth projections nevertheless exceeded the recommended ceiling. The December budget vote concerns a different fiscal year and accounting measure.',
               'E-DONEV E-NOTE E-BUD E-LIMIT E-EDP C-ACTION','Analytical judgement','High',
               {'Minister':'Galab Donev','Institution':'Ministry of Finance','Policy':'Budget and European Union surveillance',
                'Period':'October–December 2026','Budget period':'2026 and 2027','Announced':'Draft adjustment path',
                'Adopted':'Framework vote reported by BTA','Financed':'Insufficient evidence of executed appropriations.',
                'Action':'Plan submitted on 15 October.','Outcome':'Council finding on 11 December.',
                'International consequence':'Further EU assessment of corrective measures.'})
    yield case('PER-EDP','Perception','Different questions in Sofia and Brussels',
               'Ganev warned of a possible fine. The EU institutions assessed the adequacy of action. The Bulgarian finance minister later addressed suspension of funding. A warning on a fine and reassurance on a separate funding issue can coexist.',
               'E-IME E-COM E-EDP E-DONEV','Analytical judgement','Moderate',
               {'Limit':'Government self-assessment, specialist commentary and institutional findings carry different evidential weight.'})
    yield case('OPP-SEA','Opportunity','Test a practical maritime liaison channel',
               'A mission could ask Sofia, Ankara and Bucharest for the same written procedure. Matching replies would give a firmer basis for liaison than further high-level endorsements.',
               'BIL-TR E-SEA E-MFA S-SEA','Hypothesis','Moderate',
               {'Window':'Next documented trilateral review.','Closure':'A common procedure is either published or explicitly rejected.'})
    yield case('CAP-RRF','Capacity','Testing delivery at project level',
               'The six unresolved items at preliminary review concern distinct administrative tasks. A project register should identify the accountable unit for each item before attributing failure to capacity across government.',
               'E-RRF C-RRF','Analytical judgement','Moderate',
               {'Institution':'Recovery plan implementing authorities','Benchmark':'November 2026 assessment','Evidence needed':'Project-level decisions and financial reconciliation.'})
    yield case('PUB-EDP','Publication','Research note on the October test',
               'The national plan was submitted on time. The Council later judged the action insufficient. Ask the finance ministry for an updated calculation that reconciles expenditure classifications and defence flexibility.',
               'E-NOTE E-LIMIT E-EDP GOV-EDP F-EDP','Research sample','High')
    yield case('REV-EDP','Review','Reassessment of the November recommendation',
               'December supplied the missing Council act. It resolved the question of adequacy. The amount and adoption of any monetary consequence remain separate research questions.',
               'PUB-EDP DATE-5 DATE-6 E-COM E-EDP','Subsequent review','High')

