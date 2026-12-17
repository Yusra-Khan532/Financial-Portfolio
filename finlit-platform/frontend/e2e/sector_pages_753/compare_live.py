"""Compare the live Sector Pulse / Sector Rotation pages with the approved preview, section by section.

What it does, for each page state and screen width:
  1. Opens the preview and the live page in the same browser size and theme.
  2. Reads the computed styles of the key parts (same list as 03b_computed_style_reference.md)
     and lists every value that differs (sizes within 2 px are treated as equal).
  3. Saves side-by-side screenshots of every section (preview left, live right) so a person can
     compare them by eye. Numbers will differ when the data date differs; the layout must not.

Setup (once):
  pip install playwright pillow && playwright install chromium
  # the pages are Platinum-only, so save a signed-in session first:
  playwright codegen https://finlitventures.com/login --save-storage=auth.json   (sign in, then close the window)

Run:
  python3 compare_live.py --preview ../preview/index.html --storage auth.json --out compare_out
  python3 compare_live.py ... --widths 1440,390 --themes light,dark --page pulse

If the live build uses different class names, pass --map map.json with {"preview selector": "live selector"}.
The live URL must take the same view keys as the preview: show, view, sec, tab (see 01 spec, "Link to this view").
"""
import argparse, asyncio, json, os, re
from playwright.async_api import async_playwright
from PIL import Image

COMP = [
 ('Page header card','.phead'),('Page title (h1)','.phead h1'),('Page subtitle','.psub'),('Meta line','.meta'),
 ('Switch button, on','.pctl .seg button.on'),('Find box input','.find input'),('Section bar','.secbar'),('Section bar item, current','.sb.on'),
 ('Section card','.card.sec'),('Section number badge','.sh .sn'),('Section title (h2)','.sht h2'),('Section subtitle','.sht .sub'),
 ('View tab, on','.vtabs button.on'),('Chip','.chip:not(.on)'),('Chip, on','.chip.on'),('Control label','.cl'),('Legend item','.lg'),
 ('Table group header cell','.tbl thead tr.grp th'),('Table header cell','.tbl thead tr:last-child th'),('Table body cell','.tbl tbody td'),
 ('Second line in a cell','.tbl td .sub2'),('State / box pill','.pill.sm'),('Sector name link','.sname'),('Company name','.cname'),
 ('Show more button','.morebtn'),('Small button','.btn.sm'),('Matrix cell','.mx-c'),('Matrix cell count','.mx-c .mx-n'),
 ('Figures strip cell','.kstats.kc>div'),('Peer tag','.ptag'),('Prism ring cell','.pscore'),('Trend ring cell','.tcell'),('Insight box','.in1'),
]
PROPS = ['width','height','fontFamily','fontSize','fontWeight','lineHeight','letterSpacing','color','backgroundColor','borderTopWidth',
         'borderTopColor','borderRadius','paddingTop','paddingRight','paddingBottom','paddingLeft']
STATES = {
 'pulse': [('sectors-simple',{'show':'sectors','sec':'all'}),('sectors-full',{'show':'sectors','view':'full','sec':'all'}),
           ('industries-simple',{'show':'industries','sec':'all'}),('industries-full',{'show':'industries','view':'full','sec':'all'})],
 'rot':   [('sectors-simple',{'show':'sectors','sec':'all'}),('sectors-full',{'show':'sectors','view':'full','sec':'all'}),
           ('industries-simple',{'show':'industries','sec':'all'}),('industries-full',{'show':'industries','view':'full','sec':'all'})],
}
LIVE = {'pulse':'https://finlitventures.com/sectors','rot':'https://finlitventures.com/sectors/rotation'}
MEASURE = """([comp,props])=>{const out={};for(const [n,s] of comp){const el=[...document.querySelectorAll(s)].find(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0});if(!el){out[n]=null;continue}const cs=getComputedStyle(el),r=el.getBoundingClientRect(),o={};for(const p of props)o[p]=p==='width'?Math.round(r.width):p==='height'?Math.round(r.height):cs[p];o.fontFamily=String(o.fontFamily).split(',')[0].replace(/"/g,'').replace(/ Variable$/,'');out[n]=o}return out}"""
SECTIONS = "[...document.querySelectorAll('section.card.sec, section[data-section]')].map((s,i)=>({i,id:s.id||('s'+i),title:(s.querySelector('h2')||{}).textContent||''}))"

def px(v):
    m = re.match(r'^(-?[\d.]+)px$', str(v)); return float(m.group(1)) if m else None

def differs(a, b, prop):
    if prop in ('width','height'):
        return abs(float(a)-float(b)) > (6 if prop=='width' else 2)
    pa, pb = px(a), px(b)
    if pa is not None and pb is not None: return abs(pa-pb) > 0.5
    return str(a).strip() != str(b).strip()

async def run(args):
    os.makedirs(args.out, exist_ok=True)
    LIVE['pulse'], LIVE['rot'] = args.live_pulse, args.live_rot
    smap = json.load(open(args.map)) if args.map else {}
    report = ['# Live vs preview', '']
    total = 0
    async with async_playwright() as p:
        b = await p.chromium.launch(**({'executable_path':os.environ['CHROME']} if os.environ.get('CHROME') else {}))
        for page in args.page.split(','):
            for w in [int(x) for x in args.widths.split(',')]:
                for theme in args.themes.split(','):
                    kw = dict(viewport={'width':w,'height':1000}, device_scale_factor=1)
                    cp = await b.new_context(**kw)
                    await cp.add_init_script(f"try{{localStorage.setItem('flp-theme',JSON.stringify('{theme}'))}}catch(e){{}}")
                    cl = await b.new_context(storage_state=args.storage, color_scheme=theme, **kw) if args.storage else await b.new_context(color_scheme=theme, **kw)
                    await cl.add_init_script(args.theme_js.replace('THEME', theme))
                    pp, lp = await cp.new_page(), await cl.new_page()
                    for name, q in STATES[page]:
                        prm = '&'.join(f'{k}={v}' for k,v in q.items())
                        await pp.goto('about:blank'); await pp.goto('file://'+os.path.abspath(args.preview)+f'#page={page}&'+prm); await pp.wait_for_timeout(400)
                        url = LIVE[page] + ('#' if args.hash else '?') + (f'page={page}&' if LIVE[page].startswith('file:') else '') + prm
                        await lp.goto(url, wait_until='load' if url.startswith('file:') else 'networkidle'); await lp.wait_for_timeout(int(args.settle))
                        comp_live = [(n, smap.get(s, s)) for n, s in COMP]
                        a = await pp.evaluate(MEASURE, [COMP, PROPS]); bb = await lp.evaluate(MEASURE, [comp_live, PROPS])
                        rows = []
                        for n, _ in COMP:
                            if a.get(n) is None: continue
                            if bb.get(n) is None: rows.append(f'| {n} | (not found on live) | | |'); continue
                            for prop in PROPS:
                                if differs(a[n][prop], bb[n][prop], prop): rows.append(f'| {n} | {prop} | {a[n][prop]} | {bb[n][prop]} |')
                        total += len(rows)
                        report += [f'## {page} · {name} · {w}px · {theme}  — {len(rows)} differences', '']
                        if rows: report += ['| Part | Property | Preview | Live |', '|---|---|---|---|'] + rows
                        report.append('')
                        # side-by-side section screenshots
                        sp = await pp.evaluate(SECTIONS); sl = await lp.evaluate(SECTIONS)
                        for k, s in enumerate(sp):
                            f1 = os.path.join(args.out, f'_p.png'); f2 = os.path.join(args.out, f'_l.png')
                            for _t in range(3):
                                try:
                                    e1 = (await pp.query_selector_all('section.card.sec, section[data-section]'))[k]
                                    await e1.screenshot(path=f1); break
                                except Exception:
                                    await pp.wait_for_timeout(300)
                            match = next((x for x in sl if x['title'].strip()[:20] == s['title'].strip()[:20]), None)
                            if match is None: continue
                            for _t in range(3):
                                try:
                                    e2 = (await lp.query_selector_all('section.card.sec, section[data-section]'))[match['i']]
                                    await e2.screenshot(path=f2); break
                                except Exception:
                                    await lp.wait_for_timeout(300)
                            i1, i2 = Image.open(f1).convert('RGB'), Image.open(f2).convert('RGB')
                            T = Image.new('RGB', (i1.width+i2.width+16, max(i1.height, i2.height)), 'white')
                            T.paste(i1, (0,0)); T.paste(i2, (i1.width+16, 0))
                            T.save(os.path.join(args.out, f'{page}_{name}_{w}_{theme}_{k+1:02d}.png'))
                    await cp.close(); await cl.close()
        await b.close()
    for f in ('_p.png','_l.png'):
        try: os.remove(os.path.join(args.out, f))
        except OSError: pass
    report.insert(1, f'Total differences: {total}. Aim: 0 (sizes within 2 px, widths within 6 px are treated as equal).')
    open(os.path.join(args.out, 'report.md'), 'w').write('\n'.join(report))
    print('report:', os.path.join(args.out, 'report.md'), 'differences:', total)

ap = argparse.ArgumentParser()
ap.add_argument('--preview', default='../preview/index.html')
ap.add_argument('--storage', default=None, help='signed-in session saved by playwright codegen --save-storage')
ap.add_argument('--out', default='compare_out')
ap.add_argument('--page', default='pulse,rot')
ap.add_argument('--widths', default='1440,1280,1024,390')
ap.add_argument('--themes', default='light,dark')
ap.add_argument('--map', default=None)
ap.add_argument('--live-pulse', default=LIVE['pulse'])
ap.add_argument('--live-rot', default=LIVE['rot'])
ap.add_argument('--hash', action='store_true', help='live page reads the view keys from #hash instead of ?query')
ap.add_argument('--settle', default='1500', help='ms to wait after the live page loads')
ap.add_argument('--theme-js', default="try{document.documentElement.dataset.theme='THEME';localStorage.setItem('theme','THEME')}catch(e){}",
                help='script that switches the live site to THEME before it loads')
asyncio.run(run(ap.parse_args()))
