// Task #900: draws public/brand/finlit-lockup-{light,dark}.svg at the size of the PNGs attached to the task (4000 x 1354, on their own
// background) so scripts/check-logo-900.py can compare them pixel by pixel. Run from finlit-platform/frontend: node scripts/check-logo-900.mjs <outdir>
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");
import { readFileSync } from "node:fs";
const out = process.argv[2] || "/tmp";
const t = JSON.parse(readFileSync("../docs/design/logo-900/trace.json", "utf8"));
const S = t.pxPerUnit, [ox, oy] = t.offset;
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 4000, height: 1354 }, deviceScaleFactor: 1 });
for (const theme of ["light", "dark"]) {
  const svg = readFileSync(`public/brand/finlit-lockup-${theme}.svg`, "utf8")
    .replace(/width="\d+" height="\d+"/, 'width="4000" height="1354"')
    .replace(/viewBox="[^"]+"/, `viewBox="${-ox} ${-oy} ${4000 / S} ${1354 / S}"`);
  await p.setContent(`<html><body style="margin:0;background:${t.colours[theme].bg}">${svg}</body></html>`);
  await p.screenshot({ path: `${out}/render-${theme}.png`, clip: { x: 0, y: 0, width: 4000, height: 1354 } });
}
await b.close();
