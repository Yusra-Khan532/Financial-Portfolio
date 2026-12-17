"""Fine layout checks: split labels, orphan rows, squeezed text, empty boxes, header wraps, widows.
usage: python3 layout.py WIDTH [THEME]
"""
from live_go import GO
import sys, asyncio, collections
from playwright.async_api import async_playwright
import os as _os
# Target: the preview by default. Set TARGET to another page, e.g.
#   TARGET=file:///path/to/preview/index.html   or   TARGET=https://staging.example/sectors (view keys go after #)
TARGET=_os.environ.get('TARGET','file://'+_os.path.abspath(_os.path.join(_os.path.dirname(__file__),'..','preview','index.html')))
CHROME=_os.environ.get('CHROME')


LINT = r"""
()=>{
 const out=[];
 const vis=el=>{const r=el.getBoundingClientRect();if(r.width<1||r.height<1)return false;const s=getComputedStyle(el);return s.visibility!=='hidden'&&s.display!=='none'&&s.opacity!=='0'};
 const lab=el=>{const s=(el.className&&el.className.baseVal!==undefined)?el.className.baseVal:el.className;return el.tagName.toLowerCase()+(s?'.'+String(s).trim().split(/\s+/).slice(0,2).join('.'):'')};
 const where=el=>{const sec=el.closest('section,#drawer,#modal,.drawer,.fhead,#ttkPop,header,.phead');return sec?(sec.id||lab(sec)):'page'};
 const T=el=>el.textContent.replace(/\s+/g,' ').trim().slice(0,50);
 const skip=el=>el.closest('.fhead,svg,.tipbox,[hidden],.sr');
 const tlines=(el,deep)=>{const fs=parseFloat(getComputedStyle(el).fontSize)||12;const tops=[];const nodes=[];if(deep){const w=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){if(n.textContent.trim()&&!n.parentElement.closest('svg,button.tip,.ti,.sr'))nodes.push(n)}}else nodes.push(...[...el.childNodes].filter(n=>n.nodeType===3&&n.textContent.trim()));nodes.forEach(n=>{const rg=document.createRange();rg.selectNodeContents(n);[...rg.getClientRects()].forEach(r=>{if(r.width<1||r.height<4)return;const c=(r.top+r.bottom)/2;let L=tops.find(t=>Math.abs(t.c-c)<fs*0.6);if(!L){L={c,w:0};tops.push(L)}L.w+=r.width})});return tops.sort((a,b)=>a.c-b.c)};
 // A. label split from its control
 document.querySelectorAll('.cl,label').forEach(l=>{if(skip(l)||!vis(l))return;let n=l.nextElementSibling;while(n&&!vis(n))n=n.nextElementSibling;if(!n)return;const a=l.getBoundingClientRect(),b=n.getBoundingClientRect();if(b.top>a.bottom-2&&!(l.parentElement&&getComputedStyle(l.parentElement).flexDirection==='column'))out.push(['LABELSPLIT',where(l),T(l)+' -> '+T(n)]);});
 // A2. label at end of a line (last item in its row, more items follow below)
 // B. orphan rows in wrapped flex rows
 document.querySelectorAll('*').forEach(c=>{if(skip(c)||!vis(c))return;const s=getComputedStyle(c);if(s.display.indexOf('flex')<0||s.flexWrap!=='wrap'||s.flexDirection.indexOf('column')===0)return;const kids=[...c.children].filter(vis);if(kids.length<4)return;const rows=[];kids.forEach(k=>{const r=k.getBoundingClientRect();let row=rows.find(x=>Math.abs(x.t-r.top)<6||(r.top<x.b-4&&r.bottom>x.t+4));if(!row){row={t:r.top,b:r.bottom,items:[],l:r.left,r:r.right};rows.push(row)}row.items.push(k);row.l=Math.min(row.l,r.left);row.r=Math.max(row.r,r.right)});if(rows.length<2)return;const cw=c.clientWidth;const last=rows[rows.length-1];const lw=last.r-last.l;if(last.items.length<=2&&lw<cw*0.3&&rows[0].items.length>=3)out.push(['ORPHANROW',where(c),lab(c)+' rows '+rows.length+' last: '+last.items.map(T).join(' | ').slice(0,60)]);});
 // C. squeezed text: wraps into 3+ lines while narrow, or one word per line
 document.querySelectorAll('span,b,em,a,button,p,div,td,th,small,label,strong,li').forEach(el=>{if(skip(el)||!vis(el))return;const L=tlines(el,false);if(L.length<2)return;const w=el.getBoundingClientRect().width;const words=[...el.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join(' ').trim().split(/\s+/).length;if((L.length>=3&&w<130)||(L.length>=2&&L.length>=words&&words>=2))out.push(['SQUEEZE',where(el),lab(el)+' w'+Math.round(w)+' lines'+L.length+': '+T(el)]);});
 // D. boxes in grids with large empty space at the bottom
 document.querySelectorAll('*').forEach(g=>{if(skip(g)||!vis(g))return;const s=getComputedStyle(g);if(s.display!=='grid')return;const kids=[...g.children].filter(vis);if(kids.length<2)return;kids.forEach(k=>{const r=k.getBoundingClientRect();if(r.height<70)return;let mb=r.top;k.querySelectorAll('*').forEach(d=>{if(!vis(d))return;const dr=d.getBoundingClientRect();if(dr.height>r.height*0.95)return;mb=Math.max(mb,dr.bottom)});const pb=parseFloat(getComputedStyle(k).paddingBottom)||0;const empty=r.bottom-pb-mb;if(empty>40&&empty/r.height>0.35)out.push(['EMPTYBOX',where(k),lab(k)+' h'+Math.round(r.height)+' empty'+Math.round(empty)+': '+T(k)]);});});
 // E. table header wraps 3+ lines
 document.querySelectorAll('th').forEach(th=>{if(skip(th)||!vis(th))return;const L=tlines(th,true);if(L.length>=3)out.push(['HEADWRAP',where(th),T(th)+' lines '+L.length]);});
 // F. widows in headings and short subtitles
 document.querySelectorAll('h1,h2,h3,.psub,.sh p,.shd p,.sub,.note,.mx-note,.ssub,p').forEach(el=>{if(skip(el)||!vis(el))return;const L=tlines(el,true);if(L.length<2)return;if(L[L.length-1].w<40)out.push(['WIDOW',where(el),lab(el)+': ...'+el.textContent.trim().slice(-30)]);});
 // G. separator dot starting a line
 document.querySelectorAll('*').forEach(el=>{if(skip(el)||!vis(el))return;const b=getComputedStyle(el,'::before').content;if(!/^"\s*·/.test(b||''))return;const p=el.parentElement;if(!p)return;const sibs=[...p.children].filter(vis);const i=sibs.indexOf(el);if(i<1)return;const r=el.getBoundingClientRect(),q=sibs[i-1].getBoundingClientRect();if(r.top>q.top+6)out.push(['DOTSTART',where(el),T(el)]);});
 // I. articles
 { const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){const t=n.textContent;if(!n.parentElement||skip(n.parentElement)||!vis(n.parentElement))continue;const m=t.match(/\b[Aa] (industry|industries|average|[aeiAEI][a-z]+|hour|ETF|IT\b|8\b|11\b|18\b)|\b[Aa]n (sector|stock|[bcdfgjklmnpqrstvwyz][a-z]+)/);if(m&&!/\ba (one|user|unit|usual|eu)/i.test(m[0]))out.push(['ARTICLE',where(n.parentElement),t.trim().slice(0,70)]);}}
 // H. icon/pill separated from its text (last word alone on a line next to an icon)
 return out;
}
"""

STATES = []
for page in ('pulse', 'rot'):
    for show in ('sectors', 'industries'):
        STATES.append(f'page={page}&show={show}&sec=all')
        STATES.append(f'page={page}&show={show}&view=full&sec=all')

async def main():
    w = int(sys.argv[1]); theme = sys.argv[2] if len(sys.argv) > 2 else 'light'
    found = collections.OrderedDict(); errs = []
    def add(st, step, items):
        for it in items:
            key = tuple(it)
            if key not in found: found[key] = f'{st} | {step}'
    async with async_playwright() as p:
        b = await p.chromium.launch(**({'executable_path':CHROME} if CHROME else {}), args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': w, 'height': 900})
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        await pg.route('**/*', lambda r: r.continue_() if (r.request.url.startswith('file:') or not TARGET.startswith('file:')) else r.abort())
        await pg.add_init_script(f"try{{localStorage.setItem('flp-theme',JSON.stringify('{theme}'))}}catch(e){{}}")
        for k, st in enumerate(STATES):
            await GO(pg, f'{TARGET}?l={k}#' + st, TARGET)
            await pg.wait_for_timeout(300)
            add(st, 'load', await pg.evaluate(LINT))
            tabs = await pg.evaluate("[...document.querySelectorAll('#content [data-vt]')].map(b=>[b.dataset.vt,b.dataset.v])")
            for vt, v in tabs:
                if vt.startswith('fx'): continue
                ok = await pg.evaluate(f"(()=>{{const b=document.querySelector('#content [data-vt=\"{vt}\"][data-v=\"{v}\"]');if(!b)return false;b.click();return true}})()")
                if ok:
                    await pg.wait_for_timeout(120)
                    add(st, f'tab {vt}={v}', await pg.evaluate(LINT))
            # open first two expanders
            n = await pg.evaluate("document.querySelectorAll('#content [data-more^=\"fx\"]').length")
            for i in range(min(n, 2)):
                await pg.evaluate(f"(()=>{{const b=document.querySelectorAll('#content [data-more^=\"fx\"]')[{i}];b&&b.click()}})()")
                await pg.wait_for_timeout(150)
                add(st, f'expander {i}', await pg.evaluate(LINT))
                tabs2 = await pg.evaluate("[...document.querySelectorAll('#content [data-fxtab]')].map(b=>b.dataset.fxtab)")
                for t in tabs2[:3]:
                    await pg.evaluate(f"(()=>{{const b=document.querySelector('#content [data-fxtab=\"{t}\"]');b&&b.click()}})()")
                    await pg.wait_for_timeout(120)
                    add(st, f'fxtab {t}', await pg.evaluate(LINT))
            # drawer and guide
            for js, name in [("drawer('sector',0)", 'drawer'), ("typeof guide==='function'&&guide()", 'guide'), ("typeof alertWin==='function'&&alertWin('sector:0')", 'alert')]:
                try:
                    await pg.evaluate(js); await pg.wait_for_timeout(200)
                    add(st, name, await pg.evaluate(LINT))
                    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(100)
                except Exception as e:
                    errs.append(name + ': ' + str(e)[:120])
        await b.close()
    by = collections.defaultdict(list)
    for key, where in found.items(): by[key[0]].append((key, where))
    for kind, items in by.items():
        print(f'== {kind} ({len(items)})')
        for key, where in items[:40]:
            print('  ', key[1], '|', key[2], '   <', where, '>')
    print('errors', len(errs), errs[:5])

asyncio.run(main())
