// DEMO MODE (VITE_DEMO=1): the site runs with no backend. Calls to /api/* are answered from saved files in
// /demo (real RELIANCE report exported from the research service, the real portfolio report, sample posts).
// Forms accept input but nothing is sent anywhere. Used to show the front end working before servers exist.
export const DEMO = import.meta.env.VITE_DEMO === "1";
const BASE = import.meta.env.BASE_URL;

const json = (body: unknown, status = 200, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });
const file = (path: string) => fetch(`${BASE}demo/${path}`).then((r) => r.text()).then((t) => new Response(t, { headers: { "Content-Type": "application/json" } }));

async function demoFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const url = new URL(typeof input === "string" ? input : input instanceof URL ? input.href : input.url, location.href);
  const path = url.pathname.replace(/^.*?(\/api\/)/, "/api/");
  const method = (init?.method || "GET").toUpperCase();

  if (method !== "GET") {
    if (path === "/api/contact" || path === "/api/service-enquiry") return json({ id: "demo" }, 201);
    if (path === "/api/me/all-investments") return file("my-investments.json");   // All my investments (task #137): a sample answer built with the server's calc (sample lists, not real data)
    if (path === "/api/content/admin/login") return json({ detail: "Admin sign-in is disabled in the demo." }, 401);
    return json({ detail: "Not available in the demo." }, 405);
  }
  if (path === "/api/discovery/changes") return file("discovery-changes.json");   // task #277: What changed at the companies you own: sample filings, marked (sample)
  if (/^\/api\/stocks\/[^/]+\/filing-scores$/.test(path)) return file("filing-scores.json");   // task #266: Tech Mahindra's Q2 FY27 presentation and results, scored by the real scorer (the transcript is a sample)
  if (path === "/api/stress/quick-picks") return json({ picks: [{ symbol: "ASIANPAINT", name: "Asian Paints" }] });   // Stress Lab: the demo holds one stored page
  if (/^\/api\/stress\/[^/]+\/page$/.test(path)) return file("stress-page.json");   // Stress Lab: Asian Paints on its own figures, whichever company is asked for
  if (/^\/api\/stress\/[^/]+\/peer$/.test(path)) return json({ symbol: path.split("/")[3], peer: null, peers: [] });
  if (path === "/api/superinvestors") return file("superinvestors/list.json");   // Superinvestor portfolios: fictional investors and sample (SMP-) companies, built by the real backend build()
  if (path === "/api/superinvestors/tracked") return json({ tiles: { tracked: 0, companies: 0, moves: 0, heldBy2: 0 }, moveCounts: {}, sourceErrors: 0, medians: { Large: null, Mid: null, Small: null, Micro: null },   // task #289: the demo holds no real investors
    investors: [], moves: [], agree: { held: [], added: [], cut: [] }, allCount: { names: 12, people: 12, firms: 0 }, since: "year", sinceText: "Since a year ago",
    trackedSource: "Tracked investors. The demo holds fictional investors only, so no tracked investor is listed here.", namedStakesNote: "", asOf: null, fetchedFrom: null, fetchedTo: null,
    source: "Sample data.", disclaimer: "Information only, not investment advice.", noteNames: "", rule: "" });
  { const k = /^\/api\/superinvestors\/(?:name\/)?(example-investor-[a-l])$/.exec(path)?.[1]; if (k) return file(`superinvestors/${k}.json`); }
  if (path.startsWith("/api/superinvestors/")) return json({ status: "not_found", detail: "No investor by that name in the stored filings." }, 404);
  if (path === "/api/sectors") return file("sectors-board.json");   // Sector Pulse board: the real nightly output of 29 Oct 2026
  if (path === "/api/sector-history") return file("sector-history.json");   // Sector Pulse state history: the 6 Nov close
  if (path === "/api/rotation") return file("rotation-map.json");   // Sector Rotation: the real nightly output of 29 Oct 2026, with the insight cards the server writes
  if (path === "/api/stocks/search-index") return file("search-index.json");
  if (path === "/api/screener/universe") return file("screener.json");
  if (path === "/api/search/quotes") return file("search-quotes.json");
  if (path === "/api/screener/presets") return file(url.searchParams.get("tab") === "basic" ? "presets-basic.json" : "presets-advanced.json");
  const presetId = /^\/api\/screener\/presets\/([a-z0-9-]+)$/.exec(path)?.[1];   // the screens the demo holds a saved result for; any other is "not found"
  if (presetId && ["basic-top-small", "sector-themes", "basic-sector-themes"].includes(presetId)) return file(`preset-${presetId}.json`);
  if (/^\/api\/screener\/presets\/for\//.test(path)) return json({ symbol: path.split("/").pop(), screens: [{ id: "emerging-tech", name: "Emerging tech", group: "themes", asOf: "2026-10-30" }, { id: "highest-rated-large", name: "Highest-rated large caps", group: "top-rated", asOf: "2026-10-30" }], ready: true, asOf: "2026-10-30" });
  if (/^\/api\/stocks\/[^/]+\/leadership$/.test(path)) return json(sampleLeadership());
  if (path === "/api/leadership/list") return json({ available: false, reason: "pending" });   // the demo holds no weekly peer check for a whole list: the Watchlists page says so
  if (path === "/api/prism/history") return json(sampleHistory(url.searchParams.get("symbol") || "RELIANCE", url.searchParams.get("statement") || "consolidated"));
  if (/^\/api\/(stocks|companies)\/[^/]+\/macro-outlook$/.test(path) || path === "/api/macro/sector-impact" || path === "/api/macro/methodology" || /^\/api\/macro\/sectors\/[a-z_]+\/history$/.test(path)) {
    // Macro & Sector Outlook: real responses of the engine on the recorded fixtures (public/demo/macro). ?macro=insufficient | stale picks the state shown.
    const variant = new URLSearchParams(location.search).get("macro") || "";
    const g = async (f: string) => JSON.parse(await (await file(`macro/${f}`)).text());
    if (path === "/api/macro/methodology") return json(await g("method.json"));
    if (path === "/api/macro/sector-impact") { const b = await g("impact.json"); if (variant === "stale") b.stale = { isStale: true, message: "Not refreshed for 61 hours. Showing the last successful snapshot.", reason: "overdue" }; return json(b); }
    if (path.endsWith("/history")) return json(await g(`history-${url.searchParams.get("period") || "6M"}.json`));
    const b = await g(variant === "insufficient" ? "company-insufficient.json" : "company-ok.json");
    b.symbol = "RELIANCE"; b.company = "Reliance Industries Ltd";
    if (variant === "stale") b.stale = { isStale: true, since: b.asOf, message: "Not refreshed for 61 hours. Showing the last successful snapshot from " + String(b.snapshotDate) + ".", reason: "overdue" };
    return json(b);
  }
  if (path === "/api/macro/sectors") return json(sampleMacroSectors(url.searchParams.get("symbol") || ""));
  if (path === "/api/macro") return file("macro.json");
  if (path === "/api/flows") return file("flows.json");
  if (path === "/api/indices") return file("indices.json");
  if (path === "/api/indices/NIF50/history") return file("index-nif50.json");
  if (path === "/api/screener/top") {
    const s = JSON.parse(await (await file("RELIANCE/summary.json")).text());
    return json({ rows: [{ symbol: "RELIANCE", band: s.score.band.key, overall: s.score.overall, price: s.quote.price, sector: s.profile.sector, pe: null, roe: null }] });
  }
  const m = path.match(/^\/api\/stocks\/([A-Za-z0-9&_.-]+)(?:\/([a-z0-9-]+))?$/);
  if (m) {
    const [, sym, section] = m;
    if (sym.toUpperCase() !== "RELIANCE") return json({ status: "demo", detail: "This preview includes the RELIANCE report only. The live site has every listed stock." }, 404);
    if (!section) return file("RELIANCE/summary.json");
    if (section === "intraday") return json({ status: "not_connected", detail: "Intraday prices are not available in the demo." }, 503);
    if (section === "price") return file(`RELIANCE/price-${(url.searchParams.get("range") || "1Y").toUpperCase()}.json`);
    return file(`RELIANCE/${section}.json`);
  }
  if (path === "/api/ipos") return json({ ipos: sampleIpos() });
  if (path === "/api/feed") return json({ items: sampleFeed(url.searchParams.get("kind") || "news", (url.searchParams.get("symbol") || "").split(",").filter(Boolean), (url.searchParams.get("q") || "").toLowerCase()) });
  if (path === "/api/portfolio/report") return file("portfolio.json");
  if (path === "/api/data-stories") { const s = JSON.parse(await (await file("data-story.json")).text()); return json({ stories: [s] }); }   // task #787: the public December 2026 story, as the live site answers it
  if (/^\/api\/data-stories\/[a-z0-9-]+$/.test(path)) return file("data-story.json");
  if (path === "/api/learn/hub") return file("learn-hub.json");   // task #671: the Learn hub as a signed-out visitor gets it (22 Dec 2026, fewer rows), so the accessibility audit sees its industry map
  if (path === "/api/content") return file("content.json");
  const c = path.match(/^\/api\/content\/([a-z0-9-]+)$/);
  if (c) {
    const items = JSON.parse(await (await file("content.json")).text());
    const hit = items.find((i: { slug: string }) => i.slug === c[1]);
    return hit ? json(hit) : json({ detail: "Published content was not found." }, 404);
  }
  if (path === "/api/market-ticker") return json({ detail: "Live prices are not available in the demo." }, 503);
  return json({ detail: "Not available in the demo." }, 404);
}

// Demo calendar content: clearly labelled sample entries with dates relative to today, so the pages always look alive.
const iso = (offset: number) => { const d = new Date(); d.setDate(d.getDate() + offset); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
function sampleIpos() {
  const mk = (id: number, name: string, sector: string, kind: string, o: number, c: number, l: number | null, lo: number, hi: number, lot: number, size: number, lp: number | null) => {
    const status = o > 0 ? "upcoming" : c >= 0 ? "open" : l !== null && l <= 0 ? "listed" : "closed";
    return { id, name: `${name} (sample)`, symbol: null, kind, sector, status, openDate: iso(o), closeDate: iso(c), listingDate: l === null ? null : iso(l), priceLow: lo, priceHigh: hi, lotSize: lot, issueSizeCr: size, listingPrice: lp, note: "Sample entry for the demo preview.", link: null };
  };
  return [mk(1, "Sample Aarav Foods Ltd", "FMCG", "mainboard", 2, 4, 9, 210, 221, 67, 640, null), mk(2, "Sample Nova Power Ltd", "Power", "mainboard", -1, 1, 6, 98, 104, 144, 1250, null), mk(3, "Sample Vedant Labs Ltd", "Pharma", "sme", 9, 11, 16, 62, 66, 2000, 48, null),
    mk(4, "Sample Orbit Systems Ltd", "IT Services", "mainboard", -9, -6, -1, 400, 420, 35, 880, 478), mk(5, "Sample Kaveri Motors Ltd", "Auto", "mainboard", -16, -13, -8, 150, 158, 94, 520, 149), mk(6, "Sample Prisma Retail Ltd", "Retail", "sme", -5, -3, 2, 90, 95, 1200, 72, null)];
}
function sampleFeed(kind: string, symbols: string[], q: string) {
  const co: [string, string][] = [["RELIANCE", "Reliance Industries Ltd"], ["SMP-BAN1", "Sample Bank Alpha Ltd"], ["SMP-SYS1", "Sample Systems Alpha Ltd"], ["SMP-MOT1", "Sample Motors Alpha Ltd"], ["SMP-PHA1", "Sample Pharma Alpha Ltd"], ["SMP-CON1", "Sample Consumer Alpha Ltd"]];
  let id = 1; const items: Record<string, unknown>[] = [];
  const add = (k: string, title: string, i: number, off: number, category: string, extra: Record<string, unknown> = {}) => items.push({ id: id++, kind: k, title, symbol: co[i][0], company: co[i][1], source: "Sample", link: k === "document" ? "https://example.com/sample.pdf" : null, date: iso(off), category, period: null, summary: null, auto: false, ...extra });
  co.forEach((_, i) => {
    add("result", "Board meeting to approve quarterly results", i, 2 + i * 3, "Board meeting", { period: "Q2 FY27" });
    add("result", "Outcome: financial results for the quarter", i, -3 - i * 4, "Financial Results", { period: "Q1 FY27", link: "https://example.com/sample.pdf" });
    add("news", "Credit rating reaffirmed by the rating agency", i, -i, "Credit Rating"); add("news", "Intimation of analyst and investor meet", i, -2 - i, "Analyst / Investor Meet");
    add("document", "Annual report for the year", i, -20 - i, "Annual Report"); add("document", "Investor presentation for the quarter", i, -4 - i, "Investor Presentation");
  });
  return items.filter((x) => x.kind === kind && (!symbols.length || symbols.includes(String(x.symbol))) && (!q || String(x.title).toLowerCase().includes(q) || String(x.company).toLowerCase().includes(q)))
    .sort((a, b) => String(b.date).localeCompare(String(a.date)));
}

export function installDemo() {
  if (!DEMO) return;
  const real = window.fetch.bind(window);
  window.fetch = (input, init) => {
    const u = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    return /\/api\//.test(u) && !u.includes("/demo/") ? demoFetch(input, init) : real(input, init);
  };
}


/** Sample Prism history for the demo build only: 14 weekly points with one model-version change, so the chart can be seen. Not real figures. */
function sampleHistory(symbol: string, statement: string) {
  // The shape of the live record: the technical views on every trading day, the four business scores only on the days Prism re-rated the company.
  const days: string[] = [];
  for (let n = 0, d = Date.UTC(2026, 8, 14); days.length < 40; n++, d += 86_400_000) { const dow = new Date(d).getUTCDay(); if (dow !== 0 && dow !== 6) days.push(new Date(d).toISOString().slice(0, 10)); }
  const rated = new Set([0, 9, 17, 31, 39]);
  const points = days.map((day, i) => {
    const w = (a: number, b: number) => Math.round((a + Math.sin(i / 6 + b) * 4 + i * 0.1) * 10) / 10;
    return { day, modelVersion: i < 31 ? "3.6.10" : "3.6.11", final: rated.has(i) ? w(58, 0) : null, label: "AVERAGE", status: "RATED",
      parts: rated.has(i) ? { fundamental: w(55, 1), valuation: w(42, 2), quality: w(79, 3), risk: w(88, 4) } : { fundamental: null, valuation: null, quality: null, risk: null },
      shortTerm: Math.round(Math.sin(i / 2.7) * 38), longTerm: Math.round(-20 + i * 1.2) };
  });
  return { symbol, statement, points, firstDay: days[0], note: "Sample data for the demo." };
}

/** Sample peer-leadership answer for the demo build only (the text of a Laggard company), so the header strip can be seen. Not real figures. */
function sampleLeadership() {
  return { available: true, asOf: "2026-10-30", stale: false, held: false, rank: 9, label: "laggard", rawLabel: "laggard", direction: "weakening", fundamentalNote: "stronger_than_price", fundamentalRank: 3, fundamentalOf: 10, labelSince: null,
    peerGroup: { id: "demo", name: "Trucks/Construction/Farm Machinery", short: "peers", kind: "industry", ranked: 10 }, benchmarks: { sector: { code: null, name: "peer average", kind: "peer_average", ret52: null }, market: { code: "MID150", name: "Nifty Midcap 150", ret52: null } },
    rel: { w13: null, w26: null, w52: -0.232, w52Market: -0.33 }, sectorReliability: { tier: "insufficient", hitRate6m: null, checks: 0, from: null, to: null, periods: [] }, peers: [],
    display: { chip: "Laggard", line: "9th of 10 Trucks/Construction/Farm Machinery peers", tooltip: "Sample data for the demo.",
      parts: { rank: "9th of 10 Trucks/Construction/Farm Machinery peers", sector: { pts: "\u221223.2", name: "peer average", v: -0.232 }, market: { pts: "\u221233.0", name: "Nifty Midcap 150", v: -0.33 }, direction: "weakening" },
      note: "Growth & Profitability score ranks 3rd of 10, stronger than the price", benchmarkNote: "There is no matching sector index, so the average return of the peers stands in for it." } };
}

/** Sample macro backdrop for the demo build only: the owner's spec table (1 Nov 2026), with RELIANCE in the oil-marketing sector. Not live figures. */
function sampleMacroSectors(symbol: string) {
  const S = (key: string, name: string, score: number, label: string, reasons: string[]) => ({ key, name, score, label, raw: 0, reasons });
  const sectors = [S("private_banks", "Private banks", 84.2, "Strong tailwind", ["Credit +", "Rate hikes +"]), S("metals", "Metals & mining", 74.9, "Strong tailwind", ["WPI-CPI +"]),
    S("psu_banks", "PSU banks", 73.2, "Strong tailwind", ["Rate hikes +", "Credit +"]), S("agri", "Agri inputs", 68, "Tailwind", ["Food CPI +"]), S("chemicals", "Specialty chemicals", 62.4, "Tailwind", ["WPI-CPI +"]),
    S("upstream", "Upstream oil & gas", 62.2, "Tailwind", ["WPI-CPI +"]), S("aviation", "Aviation", 54.49, "Neutral", ["No strong driver today"]), S("omc", "Oil marketing cos. (OMCs)", 52.3, "Neutral", ["No strong driver today"]),
    S("it", "IT services", 45.7, "Neutral", ["No strong driver today"]), S("capital_goods", "Capital goods & infra", 36.1, "Headwind", ["Rate hikes -", "Credit +"]), S("hotels", "Hotels & QSR", 34.3, "Headwind", ["Food CPI -", "CPI +"]),
    S("pharma", "Pharma (export-led)", 33.8, "Headwind", ["WPI-CPI -"]), S("paints", "Paints", 25.3, "Strong headwind", ["WPI-CPI -"]), S("realty", "Real estate", 22.3, "Strong headwind", ["Rate hikes -", "Credit +"]),
    S("cement", "Cement", 22.3, "Strong headwind", ["Rate hikes -", "WPI-CPI -"]), S("nbfc", "NBFCs & housing finance", 17, "Strong headwind", ["Rate hikes -", "Credit +"]), S("autos", "Autos", 14.8, "Strong headwind", ["Rate hikes -", "Credit +"]),
    S("fmcg", "FMCG", 4.7, "Strong headwind", ["Food CPI -", "WPI-CPI -"])];
  const sig = (key: string, label: string, signal: number | null, reading: string | null, reason: string | null = null) => ({ key, label, signal, reading, reason });
  const signals = [sig("cpi", "CPI", 0.89, "5.54%, +0.71 pp"), sig("wpi_cpi", "WPI-CPI", 0.88, "5.85 pp gap"), sig("rates", "Rate hikes", 1, "repo 5.5% (+0.25), real repo -0.29 pp"), sig("growth", "Growth", 0.01, "GDP 7.82%, IIP 6.70%"),
    sig("credit", "Credit", 1, "bank credit +18.2% y/y"), sig("funding", "Funding", 0.5, "credit 18.2% vs deposits 16.7%"), sig("rupee", "Rupee", -0.13, "Rs 95.25 per US$"), sig("food", "Food CPI", 1, "7.4%, from 5.7%"),
    sig("unemployment", "Unemployment", 0, "5.0%"), sig("crude", "Crude", null, null, "No three months of Brent prices are stored yet, so crude oil is left out.")];
  const disclaimer = "Describes the macro backdrop of the company's sector from official data (MoSPI, RBI); not a view on the company and not a recommendation. The sector sensitivities are starting estimates. Information only, not investment advice.";
  const omc = sectors.find((x) => x.key === "omc")!;
  return { asOf: "2026-11-01", signals, sectors, disclaimer, method: "signal = average of level and momentum, each capped at plus or minus 1; score = 50 + 50 x tanh(sum of sensitivity x signal / 3).", switchedOn: true,
    ...(symbol ? { company: { symbol, sectorKey: "omc", sector: omc, industry: "Refineries & Marketing", reason: null } } : {}) };
}
