// One single load per page, signed out, analytics declined. 1270x760 at 1x.
const { chromium } = require('playwright');
const pages = JSON.parse(process.argv[2]);
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1270, height: 760 }, deviceScaleFactor: 1, colorScheme: process.argv[3] || 'light', reducedMotion: 'reduce' });
  await ctx.addInitScript(() => { try { localStorage.setItem('finlit:ui:consent-analytics', JSON.stringify({ v: 1, data: { choice: 'declined', at: '2026-12-18' } })); } catch {} });
  for (const [name, url, wait] of pages) {
    const p = await ctx.newPage();
    const t0 = Date.now();
    try { await p.goto(url, { waitUntil: 'networkidle', timeout: 90000 }); } catch (e) { console.log(name, 'goto', e.message.split('\n')[0]); }
    await p.waitForTimeout(wait || 4000);
    await p.screenshot({ path: `${name}.png` });
    console.log(name, url, Date.now() - t0, 'ms');
    await p.close();
  }
  await b.close();
})();
