"""Full sweep of the preview: every page state, tab, chip, expander, drawer and modal.
usage: python3 sweep.py WIDTH THEME [deep]
"""
from live_go import GO
import sys, asyncio, json, collections
from playwright.async_api import async_playwright
import os as _os
# Target: the preview by default. Set TARGET to another page, e.g.
#   TARGET=file:///path/to/preview/index.html   or   TARGET=https://staging.example/sectors (view keys go after #)
TARGET=_os.environ.get('TARGET','file://'+_os.path.abspath(_os.path.join(_os.path.dirname(__file__),'..','preview','index.html')))
CHROME=_os.environ.get('CHROME')


LINT = r"""
(rootSel)=>{
 const out=[];const root=document.querySelector(rootSel)||document.body;
 const vis=el=>{const r=el.getBoundingClientRect();if(!r.width||!r.height)return false;const s=getComputedStyle(el);return s.visibility!=='hidden'&&s.display!=='none'};
 const txt=el=>[...el.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join('');
 const lab=el=>{const s=(el.className&&el.className.baseVal!==undefined)?el.className.baseVal:el.className;return el.tagName.toLowerCase()+(s?'.'+String(s).trim().split(/\s+/).slice(0,2).join('.'):'')};
 const where=el=>{const sec=el.closest('section,.drawer,#modal,#drawer,.fhead,#ttkPop');return sec?(sec.id||lab(sec)):'page'};
 // 1 bad tokens + text artifacts + plural errors + hyphen negatives
 const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let n;
 while(n=walker.nextNode()){const t=n.textContent;if(!t.trim())continue;const el=n.parentElement;if(!el||el.closest('script,style,svg title'))continue;if(!vis(el))continue;
  if(/\bundefined\b|\bNaN\b|\bnull\b|\[object|Infinity|\$\{|=>/.test(t))out.push(['BADTOKEN',where(el),t.trim().slice(0,80)]);
  if(/\b1 (weeks|stocks|sectors|industries|shares|days|sessions|places|companies)\b/.test(t))out.push(['PLURAL',where(el),t.trim().slice(0,80)]);
  if(/\s[,.;:](\s|$)/.test(t)&&!/\d\s\.\s\d/.test(t))out.push(['SPACEPUNCT',where(el),t.trim().slice(0,80)]);
  if(/ {2,}/.test(t.trim()))out.push(['DOUBLESPACE',where(el),t.trim().slice(0,80)]);
  if(/(^|[\s(])-\d/.test(t))out.push(['HYPHENMINUS',where(el),t.trim().slice(0,60)]);
  if(/\b(\w+) \1\b/i.test(t)&&!/\b(\d+) \1\b/.test(t))out.push(['REPEATWORD',where(el),t.trim().slice(0,80)]);
 }
 // 2 empty data cells
 root.querySelectorAll('table.tbl tbody td').forEach(td=>{if(!vis(td))return;if(td.closest('.fhead'))return;if(/xc0|empty|gap/.test(td.className))return;if(td.colSpan>1)return;
  if(td.textContent.trim()===''&&!td.querySelector('svg,button,i,img,.sq,.bar,.dvb')){const tb=td.closest('table');const idx=[...td.parentElement.children].indexOf(td);const hr=tb.tHead&&tb.tHead.rows[tb.tHead.rows.length-1];const h=hr&&hr.cells[idx]?hr.cells[idx].textContent.trim():'?';out.push(['EMPTYCELL',where(td),String(tb.className).replace('tbl ','')+' col "'+h+'"']);}});
 // 3 truncated text
 root.querySelectorAll('*').forEach(el=>{if(el.closest('.fhead,svg'))return;const s=getComputedStyle(el);if(s.textOverflow!=='ellipsis')return;if(!vis(el))return;if(el.scrollWidth>el.clientWidth+1)out.push(['TRUNC',where(el),lab(el)+': '+el.textContent.trim().slice(0,60)]);});
 // 4 page overflow
 if(document.documentElement.scrollWidth>innerWidth+1)out.push(['PAGEOVF','page',document.documentElement.scrollWidth+'>'+innerWidth]);
 // 5 unlabeled controls
 root.querySelectorAll('button,a,select,input').forEach(el=>{if(!vis(el))return;if(el.closest('.fhead'))return;const name=(el.getAttribute('aria-label')||el.getAttribute('title')||el.textContent||el.getAttribute('placeholder')||'').trim();if(!name&&!el.getAttribute('aria-labelledby'))out.push(['NOLABEL',where(el),lab(el)]);});
 // 6 duplicate ids
 const ids={};document.querySelectorAll('[id]').forEach(e=>{if(e.closest('.fhead'))return;ids[e.id]=(ids[e.id]||0)+1});Object.entries(ids).forEach(([k,v])=>{if(v>1)out.push(['DUPID','page',k+' x'+v])});
 // 7 out of card / out of viewport
 const W=innerWidth;
 root.querySelectorAll('.card').forEach(c=>{const cr=c.getBoundingClientRect();c.querySelectorAll('*').forEach(el=>{if(el.closest('.tw,.fhead,.sbin,.mapw,svg,.vtabs'))return;if(!vis(el))return;const r=el.getBoundingClientRect();if(r.right>cr.right+1||r.left<cr.left-1)out.push(['OUTCARD',where(el),lab(el)+' '+el.textContent.trim().slice(0,40)])})});
 // 8 tiny text
 root.querySelectorAll('*').forEach(el=>{if(el.closest('svg'))return;const t=txt(el).trim();if(!t)return;if(!vis(el))return;const fs=parseFloat(getComputedStyle(el).fontSize);if(fs<10.5)out.push(['TINY',where(el),lab(el)+' '+fs+'px "'+t.slice(0,30)+'"'])});
 // 9 text overlapping text (siblings with text, both visible)
 const boxes=[];root.querySelectorAll('b,span,p,button,em,small,h2,h3,td,th,div').forEach(el=>{if(el.closest('svg,.fhead,.tipbox'))return;const t=txt(el).trim();if(!t||!vis(el))return;const rg=document.createRange();rg.selectNodeContents(el);const rects=[...rg.getClientRects()].filter(r=>r.width>2&&r.height>2);if(!rects.length)return;boxes.push([el,rects[0]]);});
 for(let i=0;i<boxes.length&&i<2500;i++){for(let j=i+1;j<boxes.length&&j<i+40;j++){const [a,ra]=boxes[i],[b,rb]=boxes[j];if(a.contains(b)||b.contains(a))continue;const ix=Math.min(ra.right,rb.right)-Math.max(ra.left,rb.left),iy=Math.min(ra.bottom,rb.bottom)-Math.max(ra.top,rb.top);if(ix>3&&iy>3){const pa=getComputedStyle(a).position,pb=getComputedStyle(b).position;out.push(['OVERLAP',where(a),txt(a).trim().slice(0,25)+' / '+txt(b).trim().slice(0,25)]);}}}
 return out;
}
"""

STATES = []
for page in ('pulse', 'rot'):
    for show in ('sectors', 'industries'):
        STATES.append(f'page={page}&show={show}&sec=all')
        STATES.append(f'page={page}&show={show}&view=full&sec=all')

async def main():
    w, theme = int(sys.argv[1]), sys.argv[2]
    deep = len(sys.argv) > 3
    found = collections.OrderedDict()
    errs = []
    def add(state, step, items):
        for it in items:
            key = (it[0], it[1], it[2])
            if key not in found:
                found[key] = f'{state} | {step}'
    async with async_playwright() as p:
        b = await p.chromium.launch(**({'executable_path':CHROME} if CHROME else {}), args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': w, 'height': 900})
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        pg.on('console', lambda m: errs.append('console: ' + m.text[:200]) if m.type == 'error' and 'net::' not in m.text and 'Failed to load' not in m.text else None)
        await pg.route('**/*', lambda r: r.continue_() if (r.request.url.startswith('file:') or not TARGET.startswith('file:')) else r.abort())
        await pg.add_init_script(f"try{{localStorage.setItem('flp-theme',JSON.stringify('{theme}'))}}catch(e){{}}")
        for k, st in enumerate(STATES):
            await GO(pg, f'{TARGET}?s={k}#' + st, TARGET)
            await pg.wait_for_timeout(300)
            add(st, 'load', await pg.evaluate(LINT, 'body'))
            # every tab
            tabs = await pg.evaluate("[...document.querySelectorAll('#content [data-vt]')].map(b=>[b.dataset.vt,b.dataset.v])")
            for vt, v in tabs:
                if vt.startswith('fx'):
                    continue
                ok = await pg.evaluate(f"(()=>{{const b=document.querySelector('#content [data-vt=\"{vt}\"][data-v=\"{v}\"]');if(!b)return false;b.click();return true}})()")
                if ok:
                    await pg.wait_for_timeout(60)
                    sec = await pg.evaluate(f"(()=>{{const b=document.querySelector('#content [data-vt=\"{vt}\"][data-v=\"{v}\"]');const s=b&&b.closest('section');return s?'#'+s.id:'body'}})()")
                    add(st, f'tab {vt}={v}', await pg.evaluate(LINT, sec))
            if not deep:
                continue
            # every chip (filters)
            chips = await pg.evaluate("[...document.querySelectorAll('#content [data-f]')].map(b=>[b.dataset.f,b.dataset.v])")
            for f, v in chips[:120]:
                ok = await pg.evaluate(f"(()=>{{const b=document.querySelector('#content [data-f=\"{f}\"][data-v=\"{v}\"]');if(!b)return false;b.click();return true}})()")
                if ok:
                    await pg.wait_for_timeout(40)
                    sec = await pg.evaluate(f"(()=>{{const b=document.querySelector('#content [data-f=\"{f}\"]');const s=b&&b.closest('section');return s?'#'+s.id:'body'}})()")
                    add(st, f'chip {f}={v}', await pg.evaluate(LINT, sec))
            # every expander (first 40)
            mores = await pg.evaluate("[...new Set([...document.querySelectorAll('#content [data-more]')].map(b=>b.dataset.more))]")
            for m in mores[:40]:
                ok = await pg.evaluate(f"(()=>{{const b=document.querySelector('#content [data-more=\"{m}\"]');if(!b)return false;b.click();return true}})()")
                if ok:
                    await pg.wait_for_timeout(50)
                    sec = await pg.evaluate(f"(()=>{{const b=document.querySelector('#content [data-more=\"{m}\"]');const s=b&&b.closest('section');return s?'#'+s.id:'body'}})()")
                    add(st, f'open {m}', await pg.evaluate(LINT, sec))
                    await pg.evaluate(f"(()=>{{const b=document.querySelector('#content [data-more=\"{m}\"]');if(b)b.click()}})()")
                    await pg.wait_for_timeout(30)
            # sorting: every sortable header, check order changes and no error (fresh load so no filter is left on)
            await GO(pg, f'{TARGET}?t={k}#' + st, TARGET); await pg.wait_for_timeout(250)
            sorts = await pg.evaluate("[...new Set([...document.querySelectorAll('#content [data-sort]')].map(b=>b.dataset.sort))]")
            for s in sorts[:80]:
                r = await pg.evaluate(f"""(()=>{{const b=document.querySelector('#content [data-sort="{s}"]');if(!b)return 'gone';const t=b.closest('table');const before=t?[...t.tBodies[0].rows].map(r=>r.textContent).join('|'):'';b.click();const b2=document.querySelector('#content [data-sort="{s}"]');const t2=b2&&b2.closest('table');const after=t2?[...t2.tBodies[0].rows].map(r=>r.textContent).join('|'):'';const th=b2&&b2.closest('th');return (before===after?'SAME':'ok')+':'+(th?th.getAttribute('aria-sort'):'?')}})()""")
                if r.startswith('SAME'):
                    found[('SORTNOCHANGE', st.split('&')[0], s)] = st
                await pg.wait_for_timeout(30)
        # drawers and modals on one state
        await GO(pg, TARGET+'?d=1#page=pulse&show=sectors&sec=all', TARGET); await pg.wait_for_timeout(300)
        opens = await pg.evaluate("[...new Set([...document.querySelectorAll('[data-open]')].map(b=>b.dataset.open))]")
        for o in opens[:25]:
            await pg.evaluate(f"(()=>{{const b=document.querySelector('[data-open=\"{o}\"]');if(b)b.click()}})()")
            await pg.wait_for_timeout(80)
            add('drawer', o, await pg.evaluate(LINT, '#drawer'))
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(40)
        for g in ('use', 'labels', 'counted'):
            await pg.evaluate(f"(()=>{{const b=document.querySelector('[data-guide=\"{g}\"]');if(b)b.click()}})()")
            await pg.wait_for_timeout(80)
            add('modal', g, await pg.evaluate(LINT, '#modal'))
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(40)
        await pg.evaluate("(()=>{const b=document.querySelector('[data-alert]');if(b)b.click()})()")
        await pg.wait_for_timeout(80)
        add('modal', 'alert', await pg.evaluate(LINT, '#modal'))
        await b.close()
    by = collections.defaultdict(list)
    for (kind, where, what), st in found.items():
        by[kind].append(f'{where} :: {what}   [{st}]')
    print(f'== sweep {w} {theme} deep={deep}  errors={len(errs)}')
    for e in list(dict.fromkeys(errs))[:15]:
        print('  ERR', e)
    for kind, items in by.items():
        print(f'-- {kind} ({len(items)})')
        for it in items[:40]:
            print('   ', it)

asyncio.run(main())
