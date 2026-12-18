// Task #753: the approved preview's own data (pack reference/source/data*.json, the 15 Dec 2026 snapshot) in the shape GET /api/sectors/pages answers,
// with the preview's sample portfolio and watchlist as a member's shares (symbols P0.., W0..), so the site build can be compared with the preview
// value for value (compare_live.py) without a server. The preview's own two hand fixes (D-04, the Sunday label) are applied as the preview applies them.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SRC = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../docs/design/sector-pages-753/pack/reference/source");
const j = (f) => JSON.parse(fs.readFileSync(path.join(SRC, f), "utf8"));

export function previewModel() {
  const D1 = j("data1.json"), D2 = j("data2.json"), D3 = j("data3.json"), D4 = j("data4.json");
  const D5 = [...j("data5a.json"), ...j("data5b.json")], D6 = [...j("data6a.json"), ...j("data6b.json"), ...j("data6c.json")], D7 = j("data7.json");
  const fix = (d) => (d === "2026-11-08" ? "2026-11-06" : d);
  D1.sectors.weeks = D1.sectors.weeks.map(fix); D1.sectors.tailDates = D1.sectors.tailDates.map(fix); D1.mood = D1.mood.map((m) => [fix(m[0]), ...m.slice(1)]);
  for (const r of D1.sectors.rows) if (r[1] === "healthcare" && r[12] === "2025-04-15") { r[12] = "2026-04-15"; r[10] = 166; }
  const pf = D2.pf, wl = D1.wl, pfPeer = D4.pfPeer, wlPeer = D4.wlPeer;
  D2.pf = []; D1.wl = []; D4.pfPeer = []; D4.wlPeer = [];
  const META = {
    last: "2026-12-15",
    market: { nifty: 25900.6, avg: 24313.74, pct: 6.5, date: "2026-12-15", monthAgoPct: 76.9 },
    tooFew: [["Diversified", 5, 18], ["Forest Materials", 2, null], ["Utilities", 6, null]],
    quarter: "Jul–Sep 2026 (Q2 FY27)", quarterMonths: "Jul–Sep 2026",
  };
  // the member: one share of each sample holding at its value as price; the watchlist's price as price
  const who = {}, quotes = [], holdings = [], watch = [];
  pf.forEach((r, k) => { const s = "P" + k; who[s] = [r[0], r[1], pfPeer[k] || "-"]; quotes.push([s, r[2], r[4], "2026-12-15", null, null]); holdings.push({ id: "h" + k, symbol: s, qty: 1, price: r[2], owned: true }); });
  wl.forEach((r, k) => { const s = "W" + k; who[s] = [r[0], r[1], wlPeer[k] || "-"]; quotes.push([s, r[2], r[4], "2026-12-15", null, null]); watch.push(s); });
  return { model: { v: 1, D1, D2, D3, D4, D5, D6, D7, META }, who, quotes, holdings, watch };
}

// Send-back of 18 Dec 2026: the live server sends the site's four company sizes (finlit/sizes.py: L, M, S and X for Micro), the preview's sample only
// three, so "undefined cap" on 117 of 227 live rows never showed in a test. This model is the preview's with the sizes the server sends: every other
// sample Small cap of each sector is a Micro cap. The tests (src/sectorPages/sectorPages753.test.ts) and the mock API (MODEL=live) use it;
// compare_live.py keeps the preview's own data, so it still compares value for value.
export function liveLikeModel() {
  const out = previewModel();
  for (const rows of Object.values(out.model.D2.top)) {
    let k = 0;
    for (const r of rows) if (r[4] === "S" && k++ % 2 === 1) r[4] = "X";
  }
  return out;
}
