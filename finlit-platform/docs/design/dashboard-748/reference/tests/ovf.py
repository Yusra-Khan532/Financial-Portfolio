import os
PAGE = os.environ.get('PAGE', 'http://localhost:3000/dashboard')  # the page to test: live build URL or file:///…/reference/preview/index.html
import os
DENS=os.environ.get('DENS','detailed')
import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width':390,'height':844})
        await pg.add_init_script("localStorage.setItem('flp-density', JSON.stringify('%s'))" % DENS)
        await pg.route('**/*', lambda r: r.abort() if r.request.url.startswith('http') else r.continue_())
        await pg.goto(PAGE); await pg.wait_for_timeout(400)
        print(await pg.evaluate("""JSON.stringify([...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect();return r.right>391 && r.width>0 && !e.closest(".strip,.brieftiles,.strip-sm,.tbl,.ticker,.secnav .in,.drawer,.seg")}).slice(0,8).map(e=>[e.tagName,e.className.toString().slice(0,30),Math.round(e.getBoundingClientRect().right)]))"""))
        await b.close()
asyncio.run(main())
