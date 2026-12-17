from live_go import GO
import sys, asyncio, json
from playwright.async_api import async_playwright
import os as _os
# Target: the preview by default. Set TARGET to another page, e.g.
#   TARGET=file:///path/to/preview/index.html   or   TARGET=https://staging.example/sectors (view keys go after #)
TARGET=_os.environ.get('TARGET','file://'+_os.path.abspath(_os.path.join(_os.path.dirname(__file__),'..','preview','index.html')))
CHROME=_os.environ.get('CHROME')

W=int(sys.argv[1]) if len(sys.argv)>1 else 1440
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(**({'executable_path':CHROME} if CHROME else {}),args=['--no-sandbox'])
        pg=await b.new_page(viewport={'width':W,'height':900})
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        await pg.route('**/*',lambda r: r.continue_() if (r.request.url.startswith('file:') or not TARGET.startswith('file:')) else r.abort())
        combos=[]
        for page,n in (('pulse',6),('rot',6)):
            for s in range(1,n+1): combos.append(f'page={page}&sec={s}')
        combos+= ['page=pulse&view=full&sec=1','page=pulse&view=full&sec=2','page=pulse&view=full&sec=3','page=rot&view=full&sec=1','page=rot&view=full&sec=2',
                  'page=pulse&show=industries&sec=1','page=pulse&show=industries&sec=3','page=pulse&show=industries&sec=4','page=rot&show=industries&sec=1','page=rot&show=industries&sec=3','page=rot&show=industries&sec=4','page=rot&show=industries&sec=5','page=pulse&show=industries&view=full&sec=1','page=rot&show=industries&view=full&sec=1']
        total=0; dead=[]
        for k,c in enumerate(combos):
            await GO(pg, f'{TARGET}?c={k}#'+c, TARGET); await pg.wait_for_timeout(200)
            n=await pg.evaluate("document.querySelectorAll('#secs button, #secs [data-open], #secs select, #secs input').length")
            for i in range(n):
                info=await pg.evaluate(f"""(()=>{{const el=[...document.querySelectorAll('#secs button, #secs [data-open], #secs select, #secs input')][{i}]; if(!el) return null; if(el.offsetParent===null && el.tagName!=='g') return 'hidden'; const before=document.querySelector('#content').innerHTML.length+'|'+document.body.className+'|'+(!document.querySelector('#modal').hidden)+'|'+(!document.querySelector('#drawer').hidden)+'|'+document.querySelector('#toast').className+'|'+(document.querySelector('#tipbox').hidden); window.__b=before; window.__h=document.querySelector('#content').innerHTML; return (el.dataset? JSON.stringify(el.dataset):'')+el.tagName}})()""")
                if info in (None,'hidden'): continue
                try:
                    if 'SELECT' in info:
                        await pg.evaluate(f"(()=>{{const el=[...document.querySelectorAll('#secs button, #secs [data-open], #secs select, #secs input')][{i}]; el.selectedIndex=(el.selectedIndex+1)%el.options.length; el.dispatchEvent(new Event('change',{{bubbles:true}}));}})()")
                    elif 'INPUT' in info:
                        await pg.evaluate(f"(()=>{{const el=[...document.querySelectorAll('#secs button, #secs [data-open], #secs select, #secs input')][{i}]; el.value=3; el.dispatchEvent(new Event('input',{{bubbles:true}}));}})()")
                    else:
                        await pg.evaluate(f"(()=>{{const el=[...document.querySelectorAll('#secs button, #secs [data-open], #secs select, #secs input')][{i}]; el.dispatchEvent(new MouseEvent('click',{{bubbles:true}}));}})()")
                    await pg.wait_for_timeout(30)
                    changed=await pg.evaluate("(()=>{const after=document.querySelector('#content').innerHTML.length+'|'+document.body.className+'|'+(!document.querySelector('#modal').hidden)+'|'+(!document.querySelector('#drawer').hidden)+'|'+document.querySelector('#toast').className+'|'+(document.querySelector('#tipbox').hidden); return after!==window.__b || document.querySelector('#content').innerHTML!==window.__h})()")
                    if not changed: dead.append((c,info[:90]))
                    total+=1
                    await pg.keyboard.press('Escape'); await pg.evaluate("document.querySelector('#modal').hidden=true;document.querySelector('#drawer').hidden=true;document.body.classList.remove('lock');document.querySelector('#toast').className='toast';document.querySelector('#tipbox').hidden=true")
                except Exception as e:
                    errs.append('click '+c+' '+info[:60]+' '+str(e)[:80])
        # header controls
        await GO(pg, TARGET+'?h=1#page=pulse&sec=1', TARGET); await pg.wait_for_timeout(200)
        for sel in ['#moreBtn','[data-guide="use"]','[data-gt="labels"]','[data-gt="counted"]','[data-close]','#moreBtn','[data-copy]','#moreBtn','[data-guide="counted"]','[data-close]','[data-sec="3"]','[data-all]','[data-all]','[data-seg="show"][data-v="industries"]','[data-seg="view"][data-v="full"]','.ptabs [data-page="rot"]','[data-seg="view"][data-v="simple"]','[data-seg="show"][data-v="sectors"]','#themeBtn','#themeBtn']:
            try:
                await pg.click(sel,timeout=2000); await pg.wait_for_timeout(80); total+=1
            except Exception as e: errs.append('hdr '+sel+' '+str(e)[:100])
        await pg.fill('#findIn','hdfc'); await pg.wait_for_timeout(100); nres=await pg.evaluate("document.querySelectorAll('.fr').length"); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200)
        await pg.fill('#findIn','bank'); await pg.wait_for_timeout(100); await pg.keyboard.press('ArrowDown'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200)
        print('clicked',total,'find results',nres)
        print('errors',errs[:10])
        print('dead',len(dead)); [print(' ',d) for d in dead[:40]]
        await b.close()
asyncio.run(main())
