import os
PAGE = os.environ.get('PAGE', 'http://localhost:3000/dashboard')  # the page to test: live build URL or file:///…/reference/preview/index.html
import os
DENS=os.environ.get('DENS','detailed')
import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        for w,h in [(1440,900),(390,844)]:
            pg = await b.new_page(viewport={'width':w,'height':h})
            await pg.add_init_script("localStorage.setItem('flp-density', JSON.stringify('%s'))" % DENS)
            errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.route('**/*', lambda r: r.abort() if r.request.url.startswith('http') else r.continue_())
            await pg.goto(PAGE); await pg.wait_for_timeout(300)
            await pg.evaluate("window.__lt=0; new PerformanceObserver(l=>{for(const e of l.getEntries()) window.__lt=Math.max(window.__lt,e.duration)}).observe({type:'longtask',buffered:false})")
            bad=0; await pg.mouse.move(w/2,h/2)
            for i in range(60):
                before = await pg.evaluate('scrollY')
                await pg.mouse.wheel(0,300); await pg.wait_for_timeout(60)
                after = await pg.evaluate('scrollY')
                if after < before: bad+=1
            print(w, 'final', await pg.evaluate('scrollY'), 'of', await pg.evaluate('document.documentElement.scrollHeight-innerHeight'), 'backward jumps', bad, 'longest task ms', await pg.evaluate('window.__lt'), 'active', await pg.evaluate("document.querySelector('#secnavIn a.on')?.dataset.nav"), errs or '')
        await b.close()
asyncio.run(main())
