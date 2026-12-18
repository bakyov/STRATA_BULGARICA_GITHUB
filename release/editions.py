"""STRATA BULGARICA publication tools. Inputs are data, never templates or markup."""
import argparse
from datetime import date
from hashlib import sha256
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re
import threading
from urllib.parse import urlsplit

PRODUCTS = {
    'Strategic Review': ['Executive Summary','Key Judgements',"Bulgaria's International Position",
        'Global Strategic Environment','European Union and NATO','Black Sea Security',
        'Western Balkans','Relations with Major Powers','Economic, Fiscal and Energy Security',
        'International Legal Assessment','Government Commitments and Implementation','Strategic Risks',
        'Scenarios and Forecasts','Review of Previous Assessments','Implications for the Diplomatic Community',
        'Methodology and References'],
    'Sofia Brief': ['Decision this week','Evidence to request','What would change the advice'],
    'Strategic Alert': ['Trigger','Exposure','Action and expiry'],
    'Commitment Monitor': ['Obligation and authority','Implementation evidence','Gap and review date'],
    'Strategic Outlook': ['Baseline','Alternative paths','Indicators','Reassessment'],
    'Annual Assessment': ['Year in review','Change in international position','Delivery record','Implications for partners'],
    'Sofia Decision Review': ['Decision','Authority','Options considered','Consequences','Open questions'],
}
_lock = threading.Lock()
INK, BRASS, BODY, TEAL = '#102b40','#895d26','#243b4c','#12605c'
STYLE = """
*{box-sizing:border-box}html{background:#edece7;color:#243b4c;font:18px/1.53 Georgia,serif}
body{max-width:51rem;margin:auto;background:white;padding:clamp(1rem,5vw,4rem);overflow-wrap:anywhere}
header,footer,.eyebrow,small,h3,aside,table,figure,.sources{font-family:Arial,sans-serif}
header,footer{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;border-top:4px solid #102b40;padding:12px 0;font-size:.81rem}
footer{border-width:1px;color:#425563}header strong{letter-spacing:.11em}
h1,h2{color:#102b40;font-weight:400;line-height:1.08;margin:.6rem 0 1rem}
h1{font-size:clamp(1.9rem,5vw,3rem)}h2{font-size:clamp(1.6rem,4vw,2.1rem)}
.eyebrow,h3{font-size:.77rem;letter-spacing:.1em;color:#895d26;font-weight:700;text-transform:uppercase}
h3{margin:1.25rem 0 .4rem}p{margin:.5rem 0 1rem}a{color:#12605c;text-underline-offset:.18em}
section{margin-top:2rem;padding-top:1rem;border-top:1px solid #b2bfc4}
aside{background:#eef4f3;padding:.95rem 1.15rem;border-left:3px solid #12605c;font-weight:bold;margin:1.1rem 0;color:#102b40}
aside,table,figure,.sources,small{font-size:.84rem;line-height:1.5}
small,.refs{color:#476171} .refs{font:normal .78rem/1.5 Arial,sans-serif;margin:1rem 0}
table{width:100%;border-collapse:collapse;table-layout:fixed;margin:1.1rem 0}
td,th{padding:.52rem;text-align:left;vertical-align:top;border-bottom:1px solid #b2bfc4}th{background:#102b40;color:white}
figure{margin:1rem 0}figcaption{font-weight:bold}.bar{height:.64rem;background:#12605c;display:block;margin:.2rem 0 .55rem}
.sources{padding-left:0;list-style-type:none}.sources li{padding:.45rem 0;border-top:1px solid #dfe5e6}
@media print{html{background:white;font-size:11pt}body{max-width:none;padding:0}section.next{break-before:page}h2,h3{break-after:avoid}aside,tr,li,figure{break-inside:avoid}}
"""
def _safe_url(url):
    try:
        parts = urlsplit(url)
        if (parts.scheme=='https' and parts.hostname and not parts.username and
            re.fullmatch(r'[A-Za-z0-9.-]+(:443)?',parts.netloc) and
            not re.search(r'[\s\\<>"\x00-\x1f]',url)):
            return url
    except (ValueError,TypeError):
        pass
    return ''

def _plain(s):
    if not isinstance(s,str) or not s.strip() or re.search(r'[\u0400-\u052f\x00-\x08\x0b-\x1f]',s):
        raise ValueError('Use non-empty English text without control characters.')
    return s.strip()

def _day(s):
    d=date.fromisoformat(s)
    return f'{d.day} {d.strftime("%B %Y")}'

def check(d):
    if d['product'] not in PRODUCTS:
        raise ValueError('Unknown publication series.')
    _plain(d['title'])
    _plain(d['period'])
    if 'notes' in d:
        _plain(d['notes'])
    if not isinstance(d['version'],int) or d['version'] < 1:
        raise ValueError('Expected a positive version number.')
    cutoff=date.fromisoformat(d['cutoff'])
    if d.get('prepared') and date.fromisoformat(d['prepared'])<cutoff:
        raise ValueError('The preparation date must follow or equal the evidence cut-off.')
    registry=set()
    for s in d['sources']:
        if s['id'] in registry or not re.fullmatch(r'[A-Za-z0-9._-]{1,80}',s['id']):
            raise ValueError('Duplicate or malformed source identifier.')
        registry.add(s['id'])
        _plain(s['title'])
        if s.get('date') and date.fromisoformat(s['date'])>cutoff:
            raise ValueError('Evidence postdates the cut-off.')
        if s.get('url') and not _safe_url(s['url']):
            raise ValueError('The source link must use HTTPS.')
    if not d['sections'] or not registry:
        raise ValueError('Provide text and selected evidence.')
    used=set()
    for part in d['sections']:
        _plain(part['title'])
        if 'topic' in part:
            _plain(part['topic'])
        if not part['paragraphs'] or not part['references']:
            raise ValueError('Each section needs text and a reference.')
        used.update(part['references'])
        for t in part['paragraphs']:
            if isinstance(t,str):
                _plain(t)
            elif 'table' in t:
                rows=t['table']
                if len(rows)<2 or not (2 <= len(rows[0]) <= 4):
                    raise ValueError('Use two to four columns and at least one data row.')
                for row in rows:
                    if len(row)!=len(rows[0]):
                        raise ValueError('Ragged table.')
                    for v in row:
                        _plain(v)
            elif 'bars' in t:
                _plain(t['caption'])
                for label,value in t['bars']:
                    _plain(label)
                    if not (0 <= value <= 1e15):
                        raise ValueError('Chart values must be finite and non-negative.')
                if not any(v for _,v in t['bars']):
                    raise ValueError('Empty bar chart.')
            else:
                raise ValueError('Unsupported publication block.')
    if used!=registry:
        raise ValueError('Unresolved or unused references.')

def _caption(s):
    return '['+s['id']+']  '+s['title']+('  /  '+_day(s['date']) if s.get('date') else '')

def _meta(d):
    return f'{d["period"]}   /   Evidence to {_day(d["cutoff"])}   /   Version {d["version"]}'

def html(d,*,_approved=False):
    check(d)
    e=escape
    out=['<!doctype html><html lang="en-GB"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1">',
         '<meta name="referrer" content="no-referrer"><meta name="robots" content="noindex">',
         '<title>'+e(d['title'])+' | STRATA BULGARICA</title><style>'+STYLE+'</style></head><body>',
         '<header><strong>STRATA BULGARICA</strong><span>Bulgaria in International Affairs</span></header>',
         '<main><p class="eyebrow">'+e(d['product'])+(' / Subscriber edition / Approved' if _approved else ' / Private editorial review')+'</p>',
         '<h1>'+e(d['title'])+'</h1>'+('<p>Georgi Bakyov, PhD</p>' if _approved else '')+'<small>'+e(_meta(d))+'</small>']
    for i,part in enumerate(d['sections'],1):
        out.append('<section class="'+('next' if part.get('break') else '')+'"><div class="eyebrow">'+
                   f'{i:02} / '+e(part.get('topic','Assessment'))+'</div><h2>'+e(part['title'])+'</h2>')
        for t in part['paragraphs']:
            if isinstance(t,str):
                tag='h3' if t.startswith('## ') else 'aside' if t.startswith('> ') else 'p'
                out.append('<'+tag+'>'+e(t.removeprefix('## ').removeprefix('> '))+'</'+tag+'>')
            elif 'table' in t:
                out.append('<table>')
                for j,row in enumerate(t['table']):
                    tag='td' if j else 'th'
                    out.append('<tr>'+''.join('<'+tag+'>'+e(v)+'</'+tag+'>' for v in row)+'</tr>')
                out.append('</table>')
            else:
                mx=max(v for _,v in t['bars'])
                out.append('<figure><figcaption>'+e(t['caption'])+'</figcaption>')
                for k,v in t['bars']:
                    out.append(f'<div>{e(k)} &nbsp; <b>{v}</b><span class="bar" style="width:{v/mx*100:.3f}%"></span></div>')
                out.append('</figure>')
        out.append('<div class="refs">Evidence &nbsp; '+ ' &nbsp; '.join(
            f'<a href="#src-{k}">[{k}]</a>' for k in part['references'])+'</div></section>')
    out.append('<section class="'+('next' if d.get('new_bibliography') else '')+'"><h2>Sources and notes</h2><ul class="sources">')
    for s in d['sources']:
        title=e(_caption(s))
        if s.get('url'):
            title='<a rel="noopener noreferrer" href="'+e(s['url'])+'">'+title+'</a>'
        out.append('<li id="src-'+s['id']+'">'+title+'</li>')
    out.append('</ul><small>'+e(d.get('notes','Internal evidence references identify selected records.'))+
               '</small></section></main><footer>'+('<span>Subscriber edition / Approved</span><span>Georgi Bakyov, PhD</span>' if _approved else '<span>Private draft / Unsigned</span><span>Editorial approval pending</span>')+'</footer></body></html>')
    return '\n'.join(out)

def pdf(d,*,_approved=False):
    """Render in memory. ReportLab carries its own Bitstream Vera sans fonts."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (Paragraph, PageBreak, SimpleDocTemplate, Table,
                                    TableStyle, KeepTogether, Spacer)
    from reportlab.graphics.shapes import Drawing, Rect
    import reportlab
    check(d)
    fonts=Path(reportlab.__file__).parent/'fonts'
    for font,suffix in [('SBRegular',''),('SBStrong','Bd')]:
        if font not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(font,str(fonts/f'Vera{suffix}.ttf')))
    faces={}
    for face,weight in [('Times-Roman','Regular'),('Times-Bold','Bold'),('Times-Italic','Italic')]:
        for family in ['liberation','liberation2']:
            path=Path('/usr/share/fonts/truetype')/family/f'LiberationSerif-{weight}.ttf'
            if path.exists():
                name='SBSerif'+weight
                if name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(name,str(path)))
                faces[face]=name
                break
    ink,brass,body,teal=map(colors.HexColor,(INK,BRASS,BODY,TEAL))
    file=BytesIO()
    width,height=A4
    left=51
    doc=SimpleDocTemplate(file,pagesize=A4,leftMargin=left-6,rightMargin=left-6,
        topMargin=66,bottomMargin=61,title=d['title'],author='Georgi Bakyov, PhD' if _approved else 'STRATA BULGARICA',
        subject=d['product']+(' | Subscriber edition | Approved' if _approved else ' | Private draft | Unsigned'))
    def edge(c,document):
        c.saveState()
        c.setFillColor(ink)
        c.setFont('SBStrong',10)
        c.drawString(left,height-35,'STRATA BULGARICA')
        c.setFont(faces.get('Times-Italic','Times-Italic'),11)
        c.drawRightString(width-left,height-35,'Bulgaria in International Affairs')
        c.setStrokeColor(ink)
        c.setLineWidth(1.6)
        c.line(left,height-45,width-left,height-45)
        c.setFillColor(brass)
        c.rect(left,height-47,45,3.8,stroke=0,fill=1)
        c.setStrokeColor(colors.HexColor('#b2bfc4'))
        c.setLineWidth(.6)
        c.line(left,46,width-left,46)
        c.setFont('SBRegular',7.4)
        c.setFillColor(ink)
        c.drawString(left,30,d['product'].upper()+('   /   SUBSCRIBER EDITION   /   APPROVED' if _approved else '   /   PRIVATE DRAFT   /   UNSIGNED'))
        c.drawRightString(width-left,30,d['cutoff']+f'    /    v{d["version"]}    /    {document.page:02}')
        c.restoreState()
    w=width-2*left
    def p(value,size=12.7,leading=17.3,colour=body,font='Times-Roman',before=0,after=7,hold=False,raw=False):
        return Paragraph(value if raw else escape(value),ParagraphStyle('ed',fontName=faces.get(font,font),fontSize=size,
            textColor=colour,leading=leading,spaceAfter=after,spaceBefore=before,keepWithNext=hold,
            allowOrphans=0,allowWidows=0,splitLongWords=True))
    def label(t,before=6):
        return p(t.upper(),8.3,11,brass,'SBStrong',before,4,True)
    items=[label(d['product']+('   /   Subscriber edition   /   Approved' if _approved else '   /   Private editorial review'),0),p(d['title'],28,31,ink,'Times-Bold',0,8,True),
           p(_meta(d),8.6,12,teal,'SBRegular',0,13,True)]
    if _approved:
        items.insert(2,p('Georgi Bakyov, PhD',12,16,ink,'Times-Italic',0,6,True))
    for i,part in enumerate(d['sections'],1):
        if i>1 and part.get('break'):
            items.append(PageBreak())
        items.extend([label(f'{i:02}   /   '+part.get('topic','Assessment'),0 if part.get('break') else 6),
                      p(part['title'],20,23,ink,'Times-Bold',0,9,True)])
        for t in part['paragraphs']:
            if isinstance(t,str):
                if t.startswith('## '):
                    items.append(label(t[3:]))
                elif t.startswith('> '):
                    if len(t)>650:
                        items.append(p(t[2:],12,16,teal,'Times-Italic'))
                    else:
                        items.append(Table([[p(t[2:],10.3,14.4,ink,'SBStrong',0,0)]],[w],spaceBefore=5,
                              spaceAfter=11,style=TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#eef4f3')),
                              ('LINEBEFORE',(0,0),(0,0),2.7,teal),('TOPPADDING',(0,0),(-1,-1),10),
                              ('BOTTOMPADDING',(0,0),(-1,-1),10),('LEFTPADDING',(0,0),(-1,-1),12),
                              ('RIGHTPADDING',(0,0),(-1,-1),12)])))
                else:
                    items.append(p(t))
            elif 'table' in t:
                rows=[[p(v,9.1,12.3,body if j else colors.white,'SBRegular' if j else 'SBStrong',0,0)
                       for v in row] for j,row in enumerate(t['table'])]
                col={2:[.34,.66],3:[.24,.34,.42],4:[.21,.26,.26,.27]}[len(rows[0])]
                items.append(Table(rows,[w*x for x in col],repeatRows=1,spaceBefore=5,spaceAfter=10,
                    style=TableStyle([('BACKGROUND',(0,0),(-1,0),ink),('VALIGN',(0,0),(-1,-1),'TOP'),
                        ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),
                        ('LINEBELOW',(0,1),(-1,-1),.5,colors.HexColor('#b2bfc4'))])))
            else:
                mx=max(v for _,v in t['bars'])
                bars=[label(t['caption'])]
                for k,v in t['bars']:
                    plot=Drawing(w,11)
                    plot.add(Rect(0,4,w,6,fillColor=colors.HexColor('#e5eeee'),strokeColor=None))
                    plot.add(Rect(0,4,w*v/mx,6,fillColor=teal,strokeColor=None))
                    bars.extend([p(f'{k}     {v}',9,12,ink,'SBRegular',2,2),plot])
                items.append(KeepTogether(bars+[Spacer(1,6)]))
        items.append(p('Evidence     '+'   '.join('['+r+']' for r in part['references']),8,11,teal,'SBStrong',3,10))
    if d.get('new_bibliography'):
        items.append(PageBreak())
    items.append(p('Sources and notes',18,21,ink,'Times-Bold',10,7,True))
    for index,s in enumerate(d['sources']):
        if d.get('new_bibliography') and len(d['sources'])>26 and index==(len(d['sources'])+1)//2:
            items.extend([PageBreak(),p('Sources and notes, continued',18,21,ink,'Times-Bold',0,10,True)])
        a=escape(_caption(s))
        if s.get('url'):
            a='<link href="'+escape(s['url'])+'">'+a+'</link>'
        items.append(p(a,9.1,12.8,teal,'SBRegular',1,5,raw=True))
    items.append(p(d.get('notes','Internal evidence references identify selected records.'),9.2,13,body,'SBRegular',8,6))
    doc.build(items,onFirstPage=edge,onLaterPages=edge)
    return file.getvalue()

def render(data,outdir,stem=None,*,_approved=False):
    """Never overwrite a prior edition. A separate destination is required for a reprint."""
    markup=html(data,_approved=_approved)
    if stem is None:
        digest=sha256(json.dumps([data,_approved],sort_keys=True).encode()).hexdigest()[:16]
        stem=f'{data["product"].replace(" ","-")}-{digest}-v{data["version"]}'
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{1,125}',stem):
        raise ValueError('Unsafe edition name.')
    root=Path(outdir)
    root.mkdir(exist_ok=True,parents=True,mode=0o700)
    pair=(root/(stem+'.pdf'),root/(stem+'.html'))
    made=[]
    with _lock:
        try:
            for path,payload in zip(pair,(pdf(data,_approved=_approved),markup.encode('utf-8'))):
                with path.open('xb') as f:
                    made.append(path)
                    f.write(payload)
        except Exception:
            for path in made:
                path.unlink(missing_ok=True)
            raise
    return pair

def prepare(product,title,period,version,body,evidence,cutoff=None):
    """Assemble a working copy from the chosen evidence and plain editorial text."""
    sections=[]
    refs=[]
    names=PRODUCTS[product]
    current=None
    for line in body.splitlines():
        line=line.strip()
        if line.startswith('# '):
            current={'title':line[2:],'paragraphs':[],'references':[]}
            sections.append(current)
        elif line:
            if current is None:
                current={'title':names[0],'paragraphs':[],'references':[]}
                sections.append(current)
            current['paragraphs'].append(line)
    for i,row in enumerate(evidence,1):
        code='E'+str(i)
        entry=dict(id=code,title=f'{row["id"]} / {row["title"]}',url=_safe_url(row.get('url') or ''))
        seen=row.get('last_checked')
        if seen and re.fullmatch(r'\d{4}-\d\d-\d\d',seen[:10]):
            entry['date']=seen[:10]
        refs.append(entry)
        if not body.strip():
            key=(i-1)%len(names)
            if key>=len(sections):
                sections.append({'title':names[key],'paragraphs':[],'references':[]})
            sections[key]['references'].append(code)
            sections[key]['paragraphs'].extend(['## '+row['title'],
               row.get('summary') or 'Insufficient evidence. Request a reviewed extract.',
               f'[{code}]  Status  /  {row.get("status") or "Pending review"}   ·   Confidence  /  {row.get("confidence") or "Unassessed"}'])
    for s in sections:
        if not s['references']:
            explicit=set(re.findall(r'\[(E\d+)\]',' '.join(s['paragraphs'])))
            if explicit-set(x['id'] for x in refs):
                raise ValueError('Unresolved evidence marker in editorial text.')
            s['references']=[x['id'] for x in refs if not explicit or x['id'] in explicit]
    return dict(product=product,title=title,period=period,version=int(version),cutoff=cutoff or date.today().isoformat(),
        sections=sections,sources=refs,notes='Evidence dates refer to register checks. References are an editorial selection. Confirm each claim against the original before circulation. AI-assisted material requires human review.')

def draft(product,title,period,version,body,evidence,outdir,signed=False,cutoff=None):
    data=prepare(product,title,period,version,body,evidence,cutoff)
    if signed is True:
        data['notes']='Dates on register references indicate the last evidence check. The byline indicates editorial approval and carries no electronic certificate.'
    return render(data,outdir,_approved=(signed is True))

def import_private(db,root):
    """Attach private source notes and original edition hashes to the analytical archive."""
    import analytics
    root=Path(root)
    if not root.is_dir() or root.is_symlink():
        return 0
    known={}
    for (raw,) in db.execute("SELECT data FROM an_objects WHERE kind IN ('Evidence','Document','Commitment')"):
        record=json.loads(raw)
        if record.get('url'):
            known.setdefault(record['url'],[]).append(record['id'])
    imported=0
    for path in sorted(root.glob('*.json')):
        if path.is_symlink() or not re.fullmatch(r'[A-Za-z0-9_-]+',path.stem):
            continue
        data=path.read_bytes()
        sourcehash=sha256(data).hexdigest()
        d=json.loads(data)
        check(d)
        files=[root.parent/(path.stem+ext) for ext in ('.pdf','.html')]
        if any(f.is_symlink() or not f.is_file() for f in files):
            continue
        digests={f.suffix[1:].upper()+' SHA-256':sha256(f.read_bytes()).hexdigest() for f in files}
        key='PR-PUB-'+sha256((sourcehash+''.join(digests.values())).encode()).hexdigest()[:20]
        if db.execute('SELECT 1 FROM an_objects WHERE id=?',(key,)).fetchone():
            continue
        links={}
        for src in d['sources']:
            url=src.get('url') or ''
            title=src['title']
            note=src.get('finding')
            sid='PR-DOC-'+sha256(json.dumps([title,url,src.get('date'),note],sort_keys=True).encode()).hexdigest()[:20]
            if not db.execute('SELECT 1 FROM an_objects WHERE id=?',(sid,)).fetchone():
                obj=analytics._base(sid,'Document',title,
                    _plain(note) if note else 'Publication reference. Check the original before relying on it.',
                    'Reviewed' if note else 'Pending review',sorted(set(known.get(url,[]))),
                    'Moderate' if note else 'Insufficient evidence',
                    {'Publication date':src.get('date') or src.get('date_or_version') or 'Unknown',
                     'Tier':src.get('tier','Unclassified'),
                     'Access':src.get('access_status','See edition notes for access limitations.'),
                     'Scope':'Editorial source note. Matching URLs do not confer independent corroboration.'},
                    url,'Publication desk',d.get('prepared',d['cutoff']),review='',released=False)
                if not note:
                    obj['last_checked']=obj['last_evidence']=obj['last_change']=''
                analytics._write(db,obj,'Publication desk','Source used in private edition')
            links[src['id']]=sid
        evidence={'Section '+str(i)+' / '+s['title']: ', '.join(links[r] for r in s['references'])
                  for i,s in enumerate(d['sections'],1)}
        publication=analytics._base(key,'Publication',d['title'],d['product']+' / '+d['period'],
            'Internal draft',list(links.values()),'Moderate',{'Edition':path.stem,
            'Version':str(d['version']),'Input SHA-256':sourcehash,'Evidence cut-off':d['cutoff'],**digests,**evidence},
            origin='Publication desk',checked=d.get('prepared',d['cutoff']),review='',released=False)
        analytics._write(db,publication,'Publication desk','Archived unsigned review copy')
        imported+=1
    return imported

if __name__=='__main__':
    cli=argparse.ArgumentParser(description='Build a private STRATA edition.')
    cli.add_argument('source',type=Path)
    cli.add_argument('destination',type=Path)
    cli.add_argument('--stem',help='Optional file stem')
    args=cli.parse_args()
    data=json.loads(args.source.read_text(encoding='utf-8'))
    if 'evidence' in data:
        data=prepare(**data)
    for result in render(data,args.destination,args.stem):
        print(result)

