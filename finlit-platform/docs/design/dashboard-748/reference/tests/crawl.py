import os
PAGE = os.environ.get('PAGE', 'http://localhost:3000/dashboard')  # the page to test: live build URL or file:///…/reference/preview/index.html
import asyncio, json, sys
from playwright.async_api import async_playwright

SEL = "button, a[href], [data-go], [data-jump], [data-see], [data-alert], tr.click, .sigchip, select, input[type=search], summary, [role=button]"

OBSERVE = """() => {
  const t = document.querySelector('#toast'); const m = document.querySelector('#modal'); const d = document.querySelector('#drawer');
  return { toast: t && t.classList.contains('show') ? t.innerText.trim().slice(0,80) : '', modal: !!(m && (m.classList.contains('open') || m.open)), drawer: !!(d && d.classList.contains('open')),
    y: Math.round(scrollY), h: document.documentElement.scrollHeight, sig: document.body.innerHTML.length, pops: [...document.querySelectorAll('.menu-pop.open,.sigchip.open')].length,
    tip: (document.querySelector('#tip')||{}).className || '' };
}"""

async def run(w, dens):
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': w, 'height': 900})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:120]))
        await pg.add_init_script("localStorage.clear(); localStorage.setItem('flp-density', JSON.stringify('%s'))" % dens)
        await pg.route('**/*', lambda r: r.continue_())
        await pg.goto(PAGE); await pg.wait_for_timeout(600)
        # enumerate elements with a stable index
        items = await pg.evaluate("""(SEL) => [...document.querySelectorAll(SEL)].map((e,i) => { e.dataset.crawl = i; const r = e.getBoundingClientRect(); const sec = e.closest('section.card, header, .card-hero, #kpis, .secnav, footer, .bnav, #faq');
          const cs = getComputedStyle(e);
          return { i, tag: e.tagName, sec: sec ? (sec.id || sec.className.split(' ')[0]) : 'page', label: (e.getAttribute('aria-label') || e.innerText || e.value || e.placeholder || e.title || '').trim().replace(/\\s+/g,' ').slice(0,48),
            w: Math.round(r.width), h: Math.round(r.height), vis: r.width > 0 && r.height > 0 && cs.visibility !== 'hidden', go: e.dataset.go || e.dataset.see || e.dataset.jump || '' }; })""", SEL)
        results = []
        seen = {}
        keep = []
        for it in items:
            if not it['vis']: continue
            k = (it['sec'], it['tag'], it['go'].split(' ')[0] if it['go'] else it['label'][:6])
            seen[k] = seen.get(k, 0) + 1
            if seen[k] <= 2: keep.append(it)
        items = keep
        for it in items:
            await pg.goto(PAGE); await pg.wait_for_timeout(250)
            await pg.evaluate("(SEL) => [...document.querySelectorAll(SEL)].forEach((e,i) => e.dataset.crawl = i)", SEL)
            if not it['vis']: continue
            if it['tag'] in ('SELECT', 'INPUT'): results.append({**it, 'out': 'form control'}); continue
            if it['sec'] in ('page',) and it['tag'] == 'A' and not it['go']: pass
            before = await pg.evaluate(OBSERVE)
            try:
                el = pg.locator(f'[data-crawl="{it["i"]}"]')
                if await el.count() == 0: results.append({**it, 'out': 'gone (re-rendered)'}); continue
                await el.first.scroll_into_view_if_needed(timeout=2000)
                await el.first.click(timeout=2000)
            except Exception as ex:
                msg=str(ex); blk=[l for l in msg.split('\n') if 'intercepts' in l]; results.append({**it, 'out': 'CLICK FAILED ' + (blk[0].strip()[:110] if blk else msg.split('\n')[0][:70])}); continue
            await pg.wait_for_timeout(120)
            a = await pg.evaluate(OBSERVE)
            out = []
            if a['toast'] and a['toast'] != before['toast']: out.append('toast: ' + a['toast'])
            if a['modal'] and not before['modal']: out.append('modal')
            if a['drawer'] and not before['drawer']: out.append('drawer')
            if a['pops'] > before['pops']: out.append('popover')
            if abs(a['y'] - before['y']) > 40: out.append('scroll')
            if a['sig'] != before['sig'] and not out: out.append('content changed')
            if a['h'] != before['h']: out.append(f"page height {before['h']}->{a['h']}")
            results.append({**it, 'out': ', '.join(out) or 'NOTHING'})
            # reset overlays
            await pg.evaluate("document.querySelector('#drawer')?.classList.remove('open'); const m=document.querySelector('#modal'); if(m){m.classList.remove('open'); if(m.close) try{m.close()}catch(e){}}; document.querySelectorAll('.menu-pop.open,.sigchip.open').forEach(x=>x.classList.remove('open')); document.querySelector('#toast')?.classList.remove('show')")
        # static checks
        small = await pg.evaluate("""(SEL) => [...document.querySelectorAll(SEL)].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && (r.height < 28 || r.width < 28) && !e.closest('table') }).map(e => (e.closest('section.card')?.id || 'page') + ': ' + (e.getAttribute('aria-label') || e.innerText || e.className).trim().slice(0,30) + ` (${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)})`)""", SEL)
        noname = await pg.evaluate("""() => [...document.querySelectorAll('button, a[href]')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && !(e.getAttribute('aria-label') || e.innerText.trim() || e.title) }).map(e => (e.closest('section.card')?.id||'page') + ': ' + e.outerHTML.slice(0,80))""")
        await b.close()
        return results, errs, small, noname

async def main():
    out = {}
    for w, dens in [tuple([int(sys.argv[1]), sys.argv[2]])]:
        r, e, s, n = await run(w, dens)
        out[f'{w}-{dens}'] = {'results': r, 'errors': e, 'small': s, 'noname': n}
        dead = [x for x in r if x['out'] == 'NOTHING']
        fail = [x for x in r if x['out'].startswith('CLICK FAILED')]
        grow = [x for x in r if 'page height' in x['out']]
        print(f"\n=== {w} {dens}: {len(r)} clickables · {len(dead)} did nothing · {len(fail)} failed · {len(grow)} changed page height · {len(e)} JS errors")
        for x in dead: print('  NOTHING  ', x['sec'], '|', x['tag'], '|', x['label'], '|', x['go'])
        for x in fail: print('  FAILED   ', x['sec'], '|', x['label'], '|', x['out'])
        for x in grow: print('  HEIGHT   ', x['sec'], '|', x['label'], '|', x['out'])
        for x in e[:5]: print('  JSERR    ', x)
        print('  small targets:', len(s)); [print('    ', z) for z in s[:25]]
        print('  unlabeled:', len(n)); [print('    ', z) for z in n[:8]]
    json.dump(out, open(f'./crawl_{sys.argv[1]}_{sys.argv[2]}.json', 'w'), indent=1)
asyncio.run(main())
