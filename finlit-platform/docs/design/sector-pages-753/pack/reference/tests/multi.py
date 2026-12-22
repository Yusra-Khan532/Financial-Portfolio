import sys, asyncio, json
from playwright.async_api import async_playwright
import os as _os
# Target: the preview by default. Set TARGET to another page, e.g.
#   TARGET=file:///path/to/preview/index.html   or   TARGET=https://staging.example/sectors (view keys go after #)
TARGET=_os.environ.get('TARGET','file://'+_os.path.abspath(_os.path.join(_os.path.dirname(__file__),'..','preview','index.html')))
CHROME=_os.environ.get('CHROME')

# usage: multi.py w h theme jobs.json   jobs: [[name, hash, js, selector]]
async def main():
    w,h,theme,jf=sys.argv[1:5]; jobs=json.load(open(jf))
    async with async_playwright() as p:
        b=await p.chromium.launch(**({'executable_path':CHROME} if CHROME else {}),args=['--no-sandbox'])
        pg=await b.new_page(viewport={'width':int(w),'height':int(h)},device_scale_factor=1)
        errs=[]
        pg.on('pageerror',lambda e: errs.append(str(e)))
        await pg.route('**/*',lambda r: r.continue_() if (r.request.url.startswith('file:') or not TARGET.startswith('file:')) else r.abort())
        await pg.add_init_script(f"localStorage.setItem('flp-theme',JSON.stringify('{theme}'))")
        for i,(name,hsh,js,sel) in enumerate(jobs):
            await pg.goto(f'{TARGET}?k={i}#'+hsh); await pg.wait_for_timeout(250)
            await pg.evaluate("location.reload()") if False else None
            if js: await pg.evaluate(js); await pg.wait_for_timeout(300)
            el=await pg.query_selector(sel or '#secs')
            if el: await el.screenshot(path=_os.path.join(_os.environ.get('OUT','shots'),f'{name}.png'))
            else: await pg.screenshot(path=_os.path.join(_os.environ.get('OUT','shots'),f'{name}.png'))
        print('errors:',errs[:8])
        await b.close()
asyncio.run(main())
