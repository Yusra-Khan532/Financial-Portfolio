import os
PAGE = os.environ.get('PAGE', 'http://localhost:3000/dashboard')  # the page to test: live build URL or file:///…/reference/preview/index.html
import asyncio, sys, json
from playwright.async_api import async_playwright

JS = r"""() => {
  const parse = c => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const lum = ({ r, g, b }) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const blend = (top, bot) => ({ r: top.r * top.a + bot.r * (1 - top.a), g: top.g * top.a + bot.g * (1 - top.a), b: top.b * top.a + bot.b * (1 - top.a), a: 1 });
  const bgOf = el => { const stack = []; let e = el; while (e && e.nodeType === 1) { const cs = getComputedStyle(e); const c = parse(cs.backgroundColor); if (cs.backgroundImage && cs.backgroundImage !== 'none' && !/gradient/.test(cs.backgroundImage)) return null; if (c && c.a > 0) { stack.push(c); if (c.a >= 1) break; } e = e.parentElement; }
    let base = stack.length && stack[stack.length - 1].a >= 1 ? stack.pop() : parse(getComputedStyle(document.body).backgroundColor) || { r: 255, g: 255, b: 255, a: 1 };
    while (stack.length) base = blend(stack.pop(), base); return base; };
  const out = []; const seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) { const t = walker.currentNode; if (!t.textContent.trim()) continue; const el = t.parentElement; if (!el || seen.has(el)) continue; seen.add(el);
    if (el.closest('svg,.ticker .track,[hidden],.tile')) continue; if (window.__scope && !el.closest(window.__scope)) continue; if (!window.__scope && el.closest('#drawer,#modal,.sigpop,.menu-pop,.tip')) continue;
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue; const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || +cs.opacity === 0) continue;
    let fg = parse(cs.color); if (!fg) continue; const bg = bgOf(el); if (!bg) continue; if (fg.a < 1) fg = blend(fg, bg);
    const L1 = lum(fg), L2 = lum(bg); const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
    const size = parseFloat(cs.fontSize), bold = +cs.fontWeight >= 600; const need = (size >= 24 || (size >= 18.66 && bold)) ? 3 : 4.5;
    if (ratio < need) out.push({ sec: (el.closest('section.card,header,footer,.card-hero,#kpis,.secnav')?.id || el.closest('section.card,header,footer,.card-hero,#kpis,.secnav')?.className.split(' ')[0] || 'page'), txt: t.textContent.trim().slice(0, 40), ratio: Math.round(ratio * 100) / 100, need, cls: el.className.toString().slice(0, 30), fg: cs.color, bg: `rgb(${Math.round(bg.r)},${Math.round(bg.g)},${Math.round(bg.b)})` }); }
  return out; }"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        for theme in sys.argv[1].split(','):
            for w in [1440, 390]:
                pg = await b.new_page(viewport={'width': w, 'height': 900})
                errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:100]))
                await pg.add_init_script("localStorage.clear(); localStorage.setItem('flp-theme', JSON.stringify('%s'))" % theme)
                await pg.route('**/*', lambda r: r.continue_())
                await pg.goto(PAGE); await pg.wait_for_timeout(600)
                bad = await pg.evaluate(JS)
                for name, js, scope in [('modal', "document.querySelector('[data-expand=money]')?.click()", '#modal'), ('drawer-alerts', "document.querySelector('[data-alert]').click()", '#drawer'), ('drawer-sec', "document.querySelector('[data-see=allsec]').click()", '#drawer'), ('sigpop', "document.querySelector('.sigchip').classList.add('open')", '.sigpop'), ('pfmenu', "document.querySelector('#pfBtn').click()", '.menu-pop'), ('mf', "document.querySelector('[data-mt=mf]').click()", '#sec-money'), ('wl', "document.querySelector('[data-mt=wl]').click()", '#sec-money'), ('busy', "localStorage.setItem('flp-busy','true'); location.reload()", 'main')]:
                    await pg.goto(PAGE); await pg.wait_for_timeout(300)
                    await pg.evaluate(js); await pg.wait_for_timeout(400)
                    if name == 'busy': await pg.wait_for_timeout(300)
                    await pg.evaluate(f"window.__scope = '{scope}'")
                    extra = await pg.evaluate(JS); [x.update(sec=name) for x in extra]; bad += extra
                await pg.evaluate("localStorage.removeItem('flp-busy')")
                # group
                g = {}
                for x in bad: k = (x['cls'], x['fg'], x['bg']); g.setdefault(k, []).append(x)
                print(f"\n=== {theme} {w}: {len(bad)} text items below WCAG AA · {len(g)} distinct styles · errors {errs}")
                for k, v in sorted(g.items(), key=lambda kv: kv[1][0]['ratio'])[:30]:
                    x = v[0]; print(f"  {x['ratio']:>4} (need {x['need']}) ×{len(v):<3} {x['sec']:<12} .{x['cls']:<28} '{x['txt']}'  fg {x['fg']} on {x['bg']}")
                if w == 1440: await pg.screenshot(path=f'out_' + 'shot.png', full_page=True)
                else: await pg.screenshot(path=f'out_' + 'shot.png', full_page=True)
                await pg.close()
        await b.close()
asyncio.run(main())
