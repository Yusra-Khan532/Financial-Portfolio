// @vitest-environment jsdom
// Task #660, the list of 28 Dec 2026, part P: faults on a phone.
import { readFileSync } from "node:fs";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useRef, useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import OREV from "../forecastStudio/__fixtures__/ol722-TCS-revenue-mid.json";
import { GrowthModel } from "../forecastStudio/GrowthModel";
import SIP from "../sippulse/fixture550.json";
import { mountSipPulse, type SipPulseData } from "../sippulse/engine.js";
import { touchWords } from "./touchWords";
import { fabCovers } from "../components/mobile/MobileApp";
import { fmtDate } from "./format";
import { tabs, tiles } from "./glossaryPack";
import { useCloseOutside } from "./closeOutside";
import { fundListName } from "./displayName";
import { olderDate } from "./indices";
import { usefulRows } from "./marketEvents";

const src = (f: string) => readFileSync("src/" + f, "utf8");
afterEach(cleanup);

function Two() {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useCloseOutside(open, box, () => setOpen(false));
  return <><button>Filters</button><div ref={box}><button onClick={() => setOpen(!open)}>Columns</button>{open && <ul><li>Price</li></ul>}</div></>;
}

describe("P5: the Columns list", () => {
  it("closes when something else is tapped or focused, and on Escape; a tap inside keeps it open", () => {
    render(<Two />);
    const cols = screen.getByText("Columns"), list = () => screen.queryByText("Price");
    fireEvent.click(cols); fireEvent.pointerDown(list()!); expect(list()).toBeTruthy();
    fireEvent.pointerDown(screen.getByText("Filters")); expect(list()).toBeNull();
    fireEvent.click(cols); fireEvent.focusIn(screen.getByText("Filters")); expect(list()).toBeNull();
    fireEvent.click(cols); fireEvent.keyDown(document, { key: "Escape" }); expect(list()).toBeNull();
  });
  it("both screeners use it, with a Done button", () => {
    for (const f of ["pages/ScreenerPro.tsx", "pages/ScreenerLite.tsx"]) expect(src(f), f).toMatch(/useCloseOutside\(colMenu, colBox[\s\S]*onClick=\{\(\) => setColMenu\(false\)\}>Done</);
  });
});

describe("the rest of the phone list", () => {
  it("P3: one shared rule turns the iPhone's own look off for every date box and keeps it inside its card", () => {
    expect(src("styles/site.css")).toMatch(/^input\[type="date"\] \{ -webkit-appearance: none; appearance: none; display: block; box-sizing: border-box; min-width: 0; max-width: 100%;/m);
  });
  it("P4: the sector search box has 16 px text on a phone, and its list opens below it", () => {
    expect(src("sectorPages/sector-pages-site.css")).toMatch(/\(max-width:760px\),\(pointer:coarse\) \{[^}]*\.find input \{\s*font-size: var\(--fs-16\) !important;\s*\}[^}]*\.find \.flist \{\s*top: calc\(100% \+ 6px\);/);
  });
  it("P8: the chosen companies are listed once, with a drawn cross, and one Prism number", () => {
    const p = src("pages/Compare.tsx");
    expect(p).toContain("chipsBelow={showPeer}");
    expect(p).toMatch(/className=\{"cmp-chip c" \+ i\}[\s\S]{0,400}<CrossMark \/><\/button>/);
    expect(p).not.toContain("<Ring v={");
  });
  it("P15: no Ctrl K on a touch screen", () => { expect(src("styles/site.css")).toMatch(/@media \(hover: none\), \(max-width: 760px\) \{ \.bigsearch \.kbd \{ display: none; \} \}/); });
  it("P21: no old state name and no \"on the left\" in the texts", () => {
    expect(src("content/hubs.ts")).not.toContain("Washout"); expect(src("lib/glossaryPack.ts")).not.toContain("on the left");
  });
});

describe("lists on a phone, second half", () => {
  it("P7: a superinvestor card gives the company name its own line", () => { expect(src("styles/superinvestors.css")).toMatch(/\.sx-pc-h>a\{flex:1 0 100%\}/); });
  it("P10: the call window's summary comes before the facts and the files", () => {
    const w = src("concallMonitor/CallWindow.tsx"), at = (x: string) => w.indexOf(x);
    expect(at("<AiSummaryBox c={c} />")).toBeGreaterThan(0);
    expect(at("<AiSummaryBox c={c} />")).toBeLessThan(at('className="cdw-facts"'));
    expect(w.match(/<AiSummaryBox/g)).toHaveLength(1);
  });
  it("P17: a fund's name on a list leaves out the bracket about segregated portfolios, and nothing else", () => {
    expect(fundListName("Nippon India Credit Risk Fund (Existing Number of Segregated Portfolios - 1)")).toBe("Nippon India Credit Risk Fund");
    expect(fundListName("HDFC Balanced Advantage Fund (Direct)")).toBe("HDFC Balanced Advantage Fund (Direct)");
  });
  it("P18: announcements that say nothing are left out, and one event is one row", () => {
    const r = (symbol: string, what: string, date = "2026-12-28T10:00:00") => ({ symbol, date, category: "Updates", description: `${symbol} Limited has informed the Exchange about ${what}` });
    const rows = [r("AAA", "Of the company."), r("BBB", "Voting results."), r("CCC", "meeting with investors on 30 December"), r("CCC", "Meeting with investors on 30 December."), r("DDD", ""), r("CCC", "meeting with investors on 30 December", "2026-12-27T10:00:00"), r("EEE", "the company winning an order of Rs 20 crore")];
    expect(usefulRows(rows).map((x) => x.symbol)).toEqual(["CCC", "CCC", "EEE"]);
  });
});

describe("O1: a level never stands under a later day's date", () => {
  it("gives the row's own date only when it is older than the page's", () => {
    const feed = { items: [], key: [], asOf: "2026-12-28", marketOpen: false };
    expect(olderDate(feed, { date: "2026-12-23" })).toBe("2026-12-23");
    expect(olderDate(feed, { date: "2026-12-28" })).toBeNull();
    expect(olderDate(undefined, { date: "2026-12-23" })).toBeNull();
  });
});

describe("X6: nothing slides sideways at 320 px", () => {
  it("the layout guard checks 344 and 320 px, on the pages that failed", () => {
    const g = src("../e2e/layout_guard.mjs");
    expect(g).toMatch(/\[1440, 1055, 768, 390, 360, 344, 320\]/);
    for (const p of ["/dashboard", "/world/markets", "/superinvestors", "/sharpe-ratio-calculator", "/sortino-ratio-calculator", "/documents"]) expect(g).toContain(`"${p}"`);
    expect(src("styles/prism.css")).toContain("minmax(min(300px, 100%), 1fr)");
  });
});

describe("task #660, Group 4 (the owner's decisions of 27 Dec 2026)", () => {
  it("O8: no file of the page holds a weight or points a member to one", () => {
    expect(src("lib/outlook.ts")).not.toMatch(/co_1y: \d/);
    expect(src("forecastStudio/content.ts")).not.toContain("its weight");
    const forecast = src("content/pageFaqs.ts").split("\n").filter((l) => /growth model/i.test(l)).join(" ");
    expect(forecast).not.toMatch(/weight/i);
  });
  const props = (d: object) => ({ horizon: "mid" as const, model: { revenue: d as never, profit: undefined }, mine: { revenue: undefined, profit: undefined }, own: { revenue: {}, profit: {} }, loading: false, onRate: () => {}, onReset: () => {} });
  const wrap = (d: object) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><GrowthModel {...props(d)} /></MemoryRouter></QueryClientProvider>).container.textContent ?? "";
  it("O8: a member's table has the inputs, their figures and the final rate, and no weight; an administrator's is as it was", () => {
    const admin = wrap(OREV);
    expect(admin).toContain("Weight used"); expect(admin).toContain("Adds"); expect(admin).toContain("Weights shown"); expect(admin).toContain("The weights are the team's starting values");
    cleanup();
    const full = OREV as unknown as { rate: { ratePct: number; rows: Record<string, unknown>[] } };
    const rows = full.rate.rows.map(({ weightPct: _w, effectiveWeightPct: _e, contributionPts: _c, ...r }) => r);
    const mine = wrap({ ...full, weights: undefined, defaultWeights: undefined, rate: { ...full.rate, weightLeftPct: undefined, rows } });
    expect(mine).not.toMatch(/weight|Adds|NaN|undefined/i);
    expect(mine).toContain("Company or sector figure"); expect(mine).toContain("Your rate"); expect(mine).toContain("Growth rate used, a year");
    expect(mine).toContain(full.rate.ratePct.toFixed(2)); expect(mine).toContain(String(rows[0].label));
  });
});


describe("task #660, Group 4: other points", () => {
  it("O5: the company list and Compare's picker do not share a class, so opening one never changes the other", () => {
    expect(src("styles/companies.css")).not.toMatch(/\.cx-list/); expect(src("pages/Companies.tsx")).toContain('className="codir-list"');
    expect(src("styles/compare.css")).not.toContain("codir-list");
  });
  const pulse = (change: (d: SipPulseData) => void) => {
    const d = structuredClone(SIP) as unknown as SipPulseData; change(d);
    const h = document.createElement("div"); document.body.appendChild(h); const p = mountSipPulse(h, d, { tour: false });
    const tiles = Object.fromEntries([...h.querySelectorAll(".spl-kpi")].map((k) => [k.querySelector(".spl-kl")!.childNodes[0].textContent, k.querySelector(".spl-kv")!.textContent]));
    const text = ["#spl-groups", "#spl-hid", ".spl-head"].map((q) => h.querySelector(q)?.textContent ?? "").join(" "); p.destroy(); h.remove(); return { tiles, text };
  };
  type Flows = { cats: { id: string; g: string; v: (number | null)[] }[]; metrics: Record<string, number | null> };
  const flows = (d: SipPulseData) => d.flows as unknown as Flows;
  it("O3: in a month when a category lost money the tiles show rupees, never a share above 100% or below zero", () => {
    const nov: Record<string, number> = { sc: 4200, mc: 3800, fc: 3300, lmc: 2000, mlc: 1300, foc: 927, lc: -3521, thm: -2245, elss: -1283, val: 200, con: 150, dy: -50, sec: -2049 };
    const { tiles, text } = pulse((d) => { flows(d).cats.forEach((c) => { if (c.id in nov) c.v[c.v.length - 1] = nov[c.id]; }); Object.assign(flows(d).metrics, { equity: 6729, top3: 168, big: -22.6, smid: 118.9, sect: -63.8 }); });
    expect(tiles["Top 3, net"]).toBe("₹11,300 Cr"); expect(tiles["Big-company, net"]).toBe("−₹1,521 Cr");
    expect(tiles["Small + mid, net"]).toBe("₹8,000 Cr"); expect(tiles["Sector and theme, net"]).toBe("−₹4,294 Cr");
    expect(text.match(/.{0,60}(168%|168\.0%|118\.9%|−22\.6%|−63\.8%|NaN).{0,20}/)?.[0]).toBeUndefined();
  });
  it("O3: in a month when none did, the shares stay", () => {
    const { tiles } = pulse((d) => { flows(d).cats.filter((c) => c.g === "eq").forEach((c) => { c.v = c.v.map((x) => (x == null ? x : Math.abs(x))); }); flows(d).metrics.big = 12.5; });
    expect(tiles["Big-company share"]).toBe("12.5%"); expect(Object.keys(tiles)).toContain("Top-3 share");
  });
});

describe("task #660, F8: no words for a mouse on a touch screen", () => {
  const keep = window.matchMedia;
  const screenIs = (touch: boolean) => { window.matchMedia = ((q: string) => ({ matches: touch && q.includes("hover: none"), media: q, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia; };
  afterEach(() => { window.matchMedia = keep; });
  const HINTS = ["Hover a bar to find it in the table.", "Point at a week for its counts.", "Hover or use the arrow keys to read any year.", "Click a column heading to sort.",
    "Point at the chart, or focus it and use the arrow keys, to read values.", "₹ crore · hover a bar", "Hover the chart for detail."];
  it("each hint says tap on a touch screen and is unchanged with a mouse", () => {
    screenIs(true);
    for (const h of HINTS) { expect(touchWords(h), h).toMatch(/\btap\b/i); expect(touchWords(h), h).not.toMatch(/hover|click|point at|arrow keys/i); }
    expect(touchWords(HINTS[0])).toBe("Tap a bar to find it in the table."); expect(touchWords(HINTS[4])).toBe("Tap the chart to read values.");
    expect(touchWords("Click in the box and paste with Ctrl+V.", "Press and hold in the box, then choose Paste.")).toBe("Press and hold in the box, then choose Paste.");
    screenIs(false); for (const h of HINTS) expect(touchWords(h)).toBe(h);
  });
  it("the pages of the list go through it, or name no side and no mouse", () => {
    const files: Record<string, RegExp> = {
      "components/dashboard/fd/Flows.tsx": /hover a bar/i, "sippulse/engine.js": /point at/i, "pages/SipCalculator.tsx": /hover or use/i, "pages/RiskRatioCalculators.tsx": /paste with Ctrl/i,
      "ipoDashboard/Listed.tsx": /hover a bar/i, "pages/FundInsights.tsx": /point at the chart/i, "forecastStudio/ForecastStudioPage.tsx": /hover (the|a)/i, "sectorPages/engine.js": /point at a week/i, "stock/Sections.tsx": /hover the chart/i,
    };
    for (const [f, re] of Object.entries(files)) for (const l of src(f).split("\n").filter((x) => re.test(x) && !/^\s*(\/\/|\*|\/\*)/.test(x))) expect(l, `${f}: ${l.slice(0, 120)}`).toContain("touchWords(");
    expect(src("components/ChartHelp.tsx")).toContain("touchWords(entry.read)");
    expect(src("pages/Dcf.tsx")).not.toContain("assumptions on the left"); expect(src("pages/GraphStudio.tsx")).not.toContain("list on the left"); expect(src("pages/QueryBuilder.tsx")).not.toContain("Click Run this query");
  });
});

describe("task #660, Group 5: other screens", () => {
  it("F9: the + button is hidden when a control's corner or a line of text is under its edge", () => {
    const btn = document.createElement("button"), page = document.createElement("div"); document.body.append(page, btn);
    const box = { x: 100, y: 100, w: 48, h: 48 };
    expect(fabCovers(box, () => [page])).toBe(false);
    expect(fabCovers(box, (x) => (x < 101 ? [btn] : [page]))).toBe(true);          // 1 px of its left edge over a button: it was missed (the old ring stopped 5 px inside)
    page.remove(); btn.remove();
  });
  it("F10: the folded questions card keeps the page's margins", () => {
    expect(src("styles/pagefaqs.css")).toMatch(/main > \.pfq > \.pfq-card \{ width: min\(1220px, calc\(100% - 40px\)\); margin-inline: auto;/);
    expect(src("styles/pagefaqs.css")).toContain("main > .pfq > .pfq-card { width: calc(100% - 28px); }");
  });
  it("F12: a notice shown once does not come back; the summary shows once a day, under the title", () => {
    const n = src("components/Notifications.tsx");
    expect(n).toContain("localStorage.setItem(DISMISSED"); expect(n).not.toContain("sessionStorage");
    expect(n).toContain('if (fresh.length > 1 && !fresh.some((n) => n.kind === "alert")) { if (summaryShownToday()) return; markSummary(); }');
    expect(src("styles/toast660.css")).toContain("var(--alx-below, 0px)");
  });
  it("F7, G2: every box is 16 px on a touch screen up to 1024 px; G1: on a phone on its side only the header stays", () => {
    const m = src("styles/mobile-app.css");
    expect(m).toMatch(/@media \(max-width: 1024px\) and \(pointer: coarse\) \{\s*:root:root:root :is\(input:not\([^{]*select, textarea\) \{ font-size: var\(--fs-16\) !important; \}/);
    expect(m).toMatch(/@media \(max-height: 480px\) and \(orientation: landscape\)[^{]*\{\s*:root \.ma-hub, :root:root \.r7-tabs, [^{]*\.mast \{ position: static; \}/);
  });
  it("G7: an ETF fact that is a date reads like the site's other dates; G8 and M17: About on a phone", () => {
    expect(src("etf/Detail.tsx")).toContain("fmtDate(String(f.value))"); expect(fmtDate("2016-12-26")).toBe("26 Dec 2016");
    expect(src("styles/site.css")).toMatch(/@media \(max-width: 640px\) \{ \.feat:not\(:has\(\.fi\)\) \.num \{ position: static;/);
    expect(src("styles/site.css")).toContain("@media (min-width: 561px) and (max-width: 800px) { .founder img { max-width: 320px; } }");
  });
  it("M13: the glossary gives one count of what the update changed", () => {
    const c = { terms: 1287, topics: 20, added: 846, updated: 55, finlit: 48 };
    expect(tiles(c).map((x) => x.v)).toEqual([1287, 20, 901, 48]); expect(tabs(c)[2].sub).toContain("901");
  });
  it("G6: every step of the dashboard heatmap is readable, light and dark (4.5 to 1)", () => {
    const css = src("components/dashboard/fd/fd.css"), get = (n: string) => [...css.matchAll(new RegExp(`--${n}: (#[0-9a-f]{3,6});`, "g"))].map((m) => (m[1].length === 4 ? "#" + [...m[1].slice(1)].map((c) => c + c).join("") : m[1]));
    const lum = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((t, v, i) => t + v * [0.2126, 0.7152, 0.0722][i], 0);
    for (let k = 1; k <= 9; k++) { const bg = get("hm" + k), ink = get("hmf" + k); expect(bg).toHaveLength(2); bg.forEach((b, i) => { const [x, y] = [lum(b), lum(ink[i])].sort((m, n) => n - m); expect((x + 0.05) / (y + 0.05), `step ${k} ${b}`).toBeGreaterThanOrEqual(4.5); }); }
  });
  it("F6: Block deals and Discover have no text under 12 px; F4: small controls are 40 px for a finger", () => {
    expect(src("styles/block-bulk-deals751.css")).toContain("--ui-fs-10: 12px; --ui-fs-10-5: 12px; --ui-fs-11: 12px; --ui-fs-11-5: 12px;");
    expect(src("styles/discover715.css")).toContain("--ui-fs-11: 12px;");
    expect(src("styles/mobile-app.css")).toMatch(/\.mc-seg button, \.r7-links a,[^{]*\{ display: inline-flex; align-items: center; min-height: 40px; \}/);
    const more = src("styles/mobile-app.css").split("the live check of 2 January 2027")[1];
    for (const c of [".d7-tabs .d7-tab", ".sip-tabs button", ".etf-ranges-btns .chip-b", ".fn-sm", ".mfi-toggle"]) expect(more, c).toMatch(new RegExp(c.replace(/\./g, "\\.") + "[^{]*\\{ min-height: 40px; \\}"));
    expect(more).toMatch(/\.r7-unlock, \.spl-px\)::after \{ content: ""; position: absolute; inset: -12px -4px; \}/);
  });
  it("O6: the home page promises no WhatsApp and no email", () => {
    const h = src("landing/r926/page.html"); expect(h).not.toMatch(/WhatsApp/); expect(h).not.toMatch(/>[^<]*\b[Ee]mail\b[^<]*</);
  });
  it("M5, M6: guide words are drawn over the lines with an edge; the Stress Lab's first column is readable", () => {
    expect(src("styles/macro.css")).toContain(".mc-ref text, .mc-brk text { paint-order: stroke; stroke: var(--s1);");
    const m = src("pages/Macro.tsx"); expect(m.indexOf('className="mc-line"')).toBeLessThan(m.indexOf("{b.label}</text>"));
    expect(src("stress/stresslab.css")).toContain("#hist table.t td:first-child");
  });
});
