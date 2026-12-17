import os
PAGE = os.environ.get('PAGE', 'http://localhost:3000/dashboard')  # the page to test: live build URL or file:///…/reference/preview/index.html
import asyncio, sys
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        for busy in [False, True]:
          for w in [1440,390]:
            pg = await b.new_page(viewport={'width':w,'height':900}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.add_init_script("localStorage.setItem('flp-busy', JSON.stringify(%s))" % ('true' if busy else 'false'))
            await pg.route('**/*', lambda r: r.continue_())
            await pg.goto(PAGE); await pg.wait_for_timeout(600)
            tag = ('busy' if busy else 'norm') + str(w)
            hs = await pg.evaluate("Object.fromEntries([...document.querySelectorAll('section.card[id^=sec-]')].map(s=>[s.id.slice(4), Math.round(s.getBoundingClientRect().height)]))")
            total = await pg.evaluate("document.documentElement.scrollHeight")
            for sid in ['alerts','week','news','divs']:
                el = await pg.query_selector('#sec-'+sid); await el.scroll_into_view_if_needed(); await el.screenshot(path=f'out_' + 'shot.png')
            # drawers
            res=[]
            for k in ['alerts','ind','wres','meets','wrec','rmkt','ipos','fil','mysec','div']:
                btn = await pg.query_selector(f'[data-see="{k}"]')
                if not btn: res.append(k+':-'); continue
                await btn.evaluate("b=>b.click()"); await pg.wait_for_timeout(150)
                n = await pg.evaluate("document.querySelectorAll('#dBody .nrow, #dBody .arow, #dBody tbody tr').length")
                res.append(f'{k}:{n}')
                if k=='alerts':
                    await pg.screenshot(path=f'out_' + 'shot.png')
                    q = await pg.query_selector('#listQ')
                    if q: await q.fill('bank'); await pg.wait_for_timeout(100); res.append('q:'+str(await pg.evaluate("document.querySelectorAll('#dBody .arow').length")))
                    a = await pg.query_selector('#dBody .arow'); 
                    if a: await a.evaluate('b=>b.click()'); await pg.wait_for_timeout(100); res.append('back:'+str(await pg.evaluate("!!document.querySelector('#dBody [data-see=alerts]')")))
                await pg.evaluate("document.querySelector('#drawer').classList.remove('open')")
            print(tag, 'page', total, hs, res, errs)
        await b.close()
asyncio.run(main())
