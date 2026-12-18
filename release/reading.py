"""Generate the public reading copy from approved-for-demonstration inputs only."""
from pathlib import Path
import json
import calibration

HERE=Path(__file__).resolve().parent


def projection():
    case=json.loads((HERE/'casebook'/'schengen.json').read_bytes())
    for item in case['items']:
        for citation in item['citations']:
            citation.pop('quote')
    result=calibration.benchmark()
    data=dict(case=case,performance=result)
    return ('const readingCopy = '+json.dumps(data,ensure_ascii=False,indent=2).replace('<',r'\u003c')+';\n')


if __name__=='__main__':
    (HERE/'public'/'reading.js').write_text(projection(),encoding='utf-8')


def standalone():
    """Bundle the public journal for file:// reading, without an API or external assets."""
    import re
    from base64 import b64encode
    root=HERE/'public'
    def pack(name):
        page=(root/name).read_text(encoding='utf-8')
        scripts=[]
        def script(m):
            js=(root/m[1]).read_text(encoding='utf-8')
            # Standalone copies must always take the offline branch, even inside a viewer.
            js=js.replace('async function initialise(){','async function initialise(){button.disabled=false;return;')
            js=js.replace('async function detectPortal(){','async function detectPortal(){submit.disabled=false;return;')
            scripts.append('<script>'+js+'</script>')
            return ''
        def asset(m):
            return m[1]+'="data:image/svg+xml;base64,'+b64encode((root/m[2]).read_bytes()).decode()+'"'
        page=re.sub(r'<script [^>]*src="([\w.-]+)"[^>]*></script>',script,page)
        page=re.sub(r'<link [^>]*href="([\w.-]+\.css)"[^>]*>',
                    lambda m:'<style>'+(root/m[1]).read_text(encoding='utf-8')+'</style>',page)
        page=re.sub(r'(src|href)="([\w.-]+\.svg)"',asset,page)
        page=page.replace('href="/portal"','href="#access"')
        page=page.replace('<head>',"""<head><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; frame-src 'self' blob:; connect-src 'none'; form-action 'none'; base-uri 'none'">""",1)
        return page.replace('</body>',''.join(scripts)+'</body>')
    guide=pack('index.html')
    other={name:pack(name) for name in ('sofia-brief.html','commitment-note.html','research.html')}
    panel="""<dialog id="archivePreview" aria-label="Archive edition" style="width:100%;height:100%;max-width:100%">
    <div class="rail"><span>Research archive</span><button id="leaveArchive">Return to the journal ✕</button></div>
    <iframe title="Archive reading copy" style="border:0;width:100%;height:calc(100% - 88px)" sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox allow-downloads"></iframe>
    </dialog><script>
    (()=>{
      const pages=__ARCHIVE__;
      const dialog=document.getElementById('archivePreview'),frame=dialog.querySelector('iframe');
      document.getElementById('leaveArchive').onclick=()=>dialog.close();
      function read(name,save=false){
        const [file,fragment]=name.split('#');
        if(file==='index.html'){dialog.close();return}
        if(!Object.hasOwn(pages,file))return;
        if(save){
          const a=document.createElement('a');a.download=file;a.href=URL.createObjectURL(new Blob([pages[file]],{type:'text/html'}));
          a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);return;
        }
        const handler=()=>{
          document.addEventListener('click',e=>{
            const a=e.target.closest('a');if(!a)return;
            const href=a.getAttribute('href')||'';
            if(href.startsWith('https://')){a.target='_blank';a.rel='noreferrer';return}
            if(href.startsWith('#')){e.preventDefault();document.getElementById(href.slice(1))?.scrollIntoView();return}
            if(!href.includes('.html'))return;
            e.preventDefault();e.stopImmediatePropagation();
            parent.postMessage({archive:href,save:a.hasAttribute('download')},'*');
          },true);
        };
        const target=/^[a-z0-9-]+$/.test(fragment||'')?fragment:'';
        frame.srcdoc=pages[file]+'<script>('+handler.toString()+')();document.getElementById("'+target+'")?.scrollIntoView()<\\/script>';
        if(!dialog.open)dialog.showModal();
      }
      window.addEventListener('message',e=>{
        if(e.source===frame.contentWindow&&typeof e.data?.archive==='string')read(e.data.archive,!!e.data.save);
      });
      document.addEventListener('click',e=>{
        const href=e.target.closest('a')?.getAttribute('href');
        if(href&&Object.hasOwn(pages,href)){e.preventDefault();read(href)}
      });
    })();
    </script>"""
    return guide.replace('</body>',panel.replace('__ARCHIVE__',json.dumps(other,ensure_ascii=False).replace('<',r'\u003c'))+'</body>')
