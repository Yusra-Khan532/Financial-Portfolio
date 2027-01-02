// @vitest-environment jsdom
// Task #929: the faults listed in the four packs (05_live_faults_and_fixes.md), one test each. Every company, fund and ETF is invented (__fixtures__/made.ts).
// Proven elsewhere: A1, E1 (backend test_myinvest_held_year.py, test_portfolio_score_once.py), M1 (test_portfolio_pages_929.py), A6, S1, S5, S7, A7, S3 (portfolioPages929.test.ts, books.test.ts, save.test.ts).
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { dataOf, draw, type Drawn } from "./__fixtures__/draw";
import { made, type Made } from "./__fixtures__/made";
import { search } from "./files";
import { dayOf, onDay } from "./shared";
import type { PageKey } from "./types";
import { askAgain } from "./usePageData";

beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as unknown as typeof window.matchMedia;
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  const w = window as unknown as Record<string, unknown> & { CSS?: { escape?: (s: string) => string } };
  w.CSS = { ...w.CSS, escape: (v: string) => v.replace(/[^\w-]/g, (c) => "\\" + c) };
  w.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
  w.IntersectionObserver ??= class { observe() {} unobserve() {} disconnect() {} takeRecords() { return []; } };
  Range.prototype.getBoundingClientRect = () => ({ x: 0, y: 0, width: 0, height: 0, top: 0, left: 0, right: 0, bottom: 0, toJSON() {} });
  const pen = new Proxy({} as Record<string, unknown>, { get: (t, k) => t[k as string] ?? (k === "measureText" ? () => ({ width: 0 }) : () => {}), set: (t, k, v) => { t[k as string] = v; return true; } });
  HTMLCanvasElement.prototype.getContext = (() => pen) as never;
});
type M = ReturnType<typeof made>;
let last: Drawn | null = null;
const show = (page: PageKey, o: Made, view = "", step = "all", change?: (m: M) => void) => { last?.engine.destroy(); const m = made(o); change?.(m); last = draw(page, dataOf(page, m), { view: view || null, step }); expect(last.errors).toEqual([]); return last; };
afterEach(() => { last?.engine.destroy(); last = null; });
const FULL: Made = { n: 9, funds: 4, etfs: 5 };
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const any = (v: unknown) => v as any;

describe("All my investments", () => {
  it("A2: leads with everything, and says what the gain covers when a price is missing", () => {
    const total = made(FULL).all.first.parts.all!.total!, d = show("all", FULL, "", "all", (x) => { delete any(x.state).portfolio.holdings[0].price; });
    expect(d.text()).toContain(`Value now₹${Math.round(total).toLocaleString("en-IN")}`); expect(d.text()).toContain("Gain covers 17 of 18 holdings.");
  });
  it("A3: the swing of shares, funds and ETFs is over the same three years", () => {
    expect(new Set(Object.values(dataOf("all", made(FULL)).all!.kinds).map((k) => k.yrs))).toEqual(new Set([3]));
  });
  it("A4: one line for each company, held directly and through a fund", () => {
    const L = dataOf("all", made(FULL)).all!.comp.map((c) => c.n);
    expect(new Set(L).size).toBe(L.length); expect(L.length).toBe(9);
  });
});

describe("Equity portfolio", () => {
  it("E2: each score part says whether it helps, and one sentence says why", () => {
    const d = show("equity", FULL); (d.root.querySelector('[data-a="six"]') as HTMLElement).click();
    const parts = [...d.root.querySelectorAll(".box.sx")].map((b) => b.textContent ?? ""); expect(parts.length).toBe(6);
    for (const t of parts) expect(t).toMatch(/Helps|Neutral|Holds it back|Not scored|Locked/);
    expect(parts.filter((t) => /Helps|Neutral|Holds it back/.test(t)).length).toBeGreaterThan(2);
  });
  it("E4: a provisional score says so under it, and a full one does not", () => {
    const n = (d: Drawn) => (d.text().match(/Provisional/g) ?? []).length, one = n(show("equity", { n: 8 }, "portfolio", "shares")), none = n(show("equity", { n: 7 }, "portfolio", "shares"));
    expect(one).toBeGreaterThan(none);
  });
  it("E5: a label waiting for its second week says it may change, and only then", () => {
    const set = (v: unknown) => (m: M) => { const r = any(m.equity.first.parts.leadership).rows; r[m.symbols[0]].pending = v; };
    expect(show("equity", { n: 6 }, "portfolio", "shares", set("laggard")).text()).toContain("may change");
    expect(show("equity", { n: 6 }, "portfolio", "shares", set(null)).text()).not.toContain("may change");
  });
  it("E11, S2: one scale of five words everywhere: 80 is Strong, 65 Healthy, 50 Average, 35 Weak", () => {
    const want: [number, string][] = [[80, "Strong"], [79, "Healthy"], [65, "Healthy"], [64, "Average"], [50, "Average"], [49, "Weak"], [35, "Weak"], [34, "Poor"]];
    const d = show("equity", { n: 8 }, "portfolio", "shares", (m) => any(m.equity.first.parts.overview).holdings.forEach((h: { prism: unknown }, i: number) => { h.prism = { ...any(h.prism), state: "rated", final: want[i][0] }; }));
    for (const w of ["Strong", "Healthy", "Average", "Weak", "Poor"]) expect(d.text(), w).toContain(w);
    for (const [n, w] of want) expect([...d.root.querySelectorAll("tr, .hc")].some((r) => { const t = (r.textContent ?? "").replace(/\s+/g, " "); return t.includes(`${n}${w}`) || t.includes(`${n} ${w}`); }), `${n} ${w}`).toBe(true);
  });
  it("E12: no question asks why FinLit does not ask for quantities", () => {
    expect(show("equity", FULL).text()).not.toMatch(/why (does|do).{0,20}not ask for quantit/i);
  });
});

describe("MF portfolio", () => {
  it("M2: a yearly rate only after a year held, never a huge one", () => {
    const d = show("mf", { n: 1, funds: 3 }, "funds", "funds", (m) => any(m.mf.first.parts.portfolio).holdings.forEach((h: { xirr: number; xirrDays: number; lines: { boughtOn: string }[] }) => { h.xirr = 6635501799670; h.xirrDays = 35; h.lines.forEach((l) => { l.boughtOn = "2026-11-20"; }); }));
    expect(d.text()).not.toMatch(/6635501799670|66,35/);
  });
  it("M3: a fund with years of NAVs never reads Under a year", () => {
    expect(show("mf", { n: 1, funds: 3 }, "risk").text()).not.toContain("Under a year");
  });
  it("M4: says first how much of the money the files cover", () => {
    const d = show("mf", { n: 1, funds: 3 }, "mix", "all", (m) => { const s = any(m.mf.rest.parts.spread); s.knownShares = 0.07; s.coverage = { ...s.coverage, disclosed: 1, missing: [s.funds[1].code, s.funds[2].code] }; s.funds.slice(1).forEach((f: { holdingsAsOf: null; assetSplit: null }) => { f.holdingsAsOf = null; f.assetSplit = null; }); });
    expect(d.text()).toMatch(/% of your fund money|cannot be read yet/);
  });
  it("M5: the fall is in the member's own rupees", () => {
    const d = show("mf", { n: 1, funds: 2 }, "risk", "fall"); expect(d.text()).toContain("₹"); expect(d.text()).not.toMatch(/₹10 lakh|₹10,00,000/);
  });
});

describe("ETF portfolio", () => {
  it("T1: has the AI summary button of the other pages", () => {
    for (const p of ["all", "equity", "mf", "etf"] as const) expect(show(p, FULL).text(), p).toContain("AI summary");
  });
  it("T2: one yearly cost, by value, wherever it is told", () => {
    const d = show("etf", { n: 1, etfs: 4 }, "", "all", (m) => any(m.etf.first.parts.portfolio).items.forEach((e: { ter: unknown }, i: number) => { e.ter = { value: [0.05, 0.96, 0.5, 0.2][i] }; }));
    const F = d.engine && dataOf("etf", (() => { const m = made({ n: 1, etfs: 4 }); any(m.etf.first.parts.portfolio).items.forEach((e: { ter: unknown }, i: number) => { e.ter = { value: [0.05, 0.96, 0.5, 0.2][i] }; }); return m; })()).list.etf as unknown as { q: number; p: number; ter: number }[];
    const T = F.reduce((a, r) => a + r.q * r.p, 0), v = (F.reduce((a, r) => a + r.q * r.p * r.ter, 0) / T).toFixed(2);
    expect(d.text()).toContain(`${v}%`);
  });
  it("a gold ETF whose file lists only its cash still reads as gold, as the server counts it", () => {
    const rows = dataOf("etf", made({ n: 1, etfs: 5 })).eti!.rows, gold = rows.find((r) => r.ty === "Gold")!;
    expect(gold.mix).toEqual([["Gold", 100]]); expect(rows.find((r) => r.ty === "Indian shares")!.mix).toEqual([["Indian shares", 99], ["Overnight lending and debt", 1]]);
  });
  it("T3: an ETF the Nifty 500 hardly explains reads Own market, not calm", () => {
    const d = show("etf", { n: 1, etfs: 2 }, "risk"), gold = [...d.root.querySelectorAll("tr")].find((r) => /Gold/.test(r.textContent ?? "") && /Own market/.test(r.textContent ?? ""));
    expect(gold, "gold row").toBeTruthy(); expect(gold!.textContent).not.toMatch(/sensitive/);
  });
});

describe("all four pages", () => {
  it("every bar and dot has its colour: nothing is drawn with a colour that is not there", () => {
    for (const [p, V] of [["all", [""]], ["equity", ["portfolio", "diversification", "risk"]], ["mf", ["funds", "mix", "risk"]], ["etf", ["etfs", "inside", "risk"]]] as const)
      for (const v of V) expect(show(p, { n: 12, funds: 4, etfs: 5 }, v).root.innerHTML.match(/(background|color|fill|stroke)[:=]"?(undefined|null|NaN)|var\(undefined/g), `${p} ${v}`).toBeNull();
  });
  it("a very small holding says under 0.1%, short enough for its column", () => {
    const d = show("equity", { n: 3 }, "portfolio", "shares", (m) => { any(m.state).portfolio.holdings.forEach((h: { qty: number }, i: number) => { h.qty = i ? 100000 : 1; }); });
    expect(d.text()).toContain("under 0.1%"); expect(d.text()).not.toContain("under 0.1% of list");
  });
  it("six funds and their index are drawn so that a phone can lie them on their side", () => {
    expect(show("mf", { n: 1, funds: 9 }, "risk", "fall").root.querySelector(".ff.many .fallbars")!.children.length).toBe(8);
    expect(show("mf", { n: 1, funds: 3 }, "risk", "fall").root.querySelector(".ff.many")).toBeNull();
  });
  it("S6: counts and grammar follow the number", () => {
    for (const n of [1, 2]) for (const p of ["all", "equity", "mf", "etf"] as const) { const t = show(p, { n, funds: n, etfs: n }).text(); expect(t, p).not.toMatch(/(?<![\d.,])1 (shares|funds|ETFs|sizes|sectors|companies|holdings|things)\b(?! (hold|to))|same than|(?<![\d.,])[2-9] (share|fund|ETF|company)\b(?![- ’'])/); }
  });
});

// The live check of 1 Jan 2027: the latest prices did not come, and the page asked the member for buy prices that were there.
describe("when the latest prices did not come", () => {
  const noPrices = (m: M) => { any(m.all.first.parts.all).shares.forEach((s: { price: unknown; chg1d: unknown }) => { s.price = null; s.chg1d = null; }); any(m.equity.first.parts.overview).holdings.forEach((h: { price: unknown; changePct: unknown }) => { h.price = null; h.changePct = null; }); };
  const row = (d: Drawn, name: string) => [...d.root.querySelectorAll("tr")].find((r) => r.textContent?.trim().startsWith(name))!;
  it("All my investments shows what was paid, says the prices are missing and does not ask for buy prices", () => {
    const r = row(show("all", FULL, "", "all", noPrices), "Shares").textContent!;
    expect(r).toContain("Prices not loaded"); expect(r).not.toContain("Add prices"); expect(r).toMatch(/9 held₹[\d,]+–/);
    expect(row(show("all", FULL), "Shares").textContent).not.toContain("not loaded");
  });
  it("the total says what it covers, and no kind gets a part of a total that is not whole", () => {
    const d = show("all", FULL, "", "all", noPrices), lab = d.root.querySelector(".hcv .lab")!.textContent!;
    expect(lab).toMatch(/on \d+ of 18/); expect(d.root.querySelector(".sc .sc-h")!.textContent).toMatch(/on \d+ of 18/);
    const inv = (n: string) => Number((row(d, n).querySelectorAll("td, th")[1].textContent!.match(/₹([\d,]+)/) ?? ["", "0"])[1].replace(/,/g, ""));
    expect(Math.abs(inv("Shares") + inv("Mutual funds") + inv("ETFs") - inv("All together"))).toBeLessThan(3); expect(inv("Shares")).toBeGreaterThan(0); expect(row(d, "ETFs").textContent).not.toMatch(/\d%(?= of all)|100%/); expect(d.text()).toContain("without 9 holdings whose latest price could not be loaded just now");
    const w = show("all", FULL); expect(w.root.querySelector(".hcv .lab")!.textContent).not.toMatch(/ of 18/); expect(w.text()).not.toContain("could not be loaded just now");
  });
  it("a share that really has no buy price still gets the button", () => {
    expect(row(show("all", { ...FULL, bare: "price" }), "Shares").textContent).toContain("Add prices");
  });
  it("Equity portfolio: no line asks the member to add anything, and the invested money stays", () => {
    for (const o of [{ n: 9 }, { n: 1 }]) { const t = show("equity", o, "portfolio", "shares", noPrices).text(); expect(t).not.toMatch(/Add price|needs buy prices|No buy prices yet|with a quantity/); expect(t).toMatch(/Invested ?₹[\d,]+/); }
  });
  it("some prices missing: the gain says which holdings it covers", () => {
    const t = show("equity", { n: 9 }, "portfolio", "shares", (m) => { any(m.equity.first.parts.overview).holdings[0].price = null; }).text();
    expect(t).toContain("on 8 of 9"); expect(t).not.toMatch(/Add prices|8 with a quantity/);
  });
  it("a part the busy server did not give is asked for again a few times; a locked or complete one is not", () => {
    const a = (failed: object, parts: object = {}) => ({ page: "equity", part: "first", at: "", parts, failed }) as never;
    expect(askAgain(a({ overview: { status: "error", why: "" } }), 1)).toBe(20_000); expect(askAgain(a({ overview: { status: "error", why: "" } }), 6)).toBeNull();
    expect(askAgain(a({ overview: { status: "plan_required", why: "", plan: "gold" } }), 1)).toBeNull(); expect(askAgain(a({}), 1)).toBeNull(); expect(askAgain(undefined, 0)).toBeNull();
    expect(askAgain(a({}, { overview: { holdings: [{ status: "preparing" }] } }), 9)).toBe(20_000);
  });
  it("a search asks for the prices of what it found, and still answers when they do not come", async () => {
    const index = made(FULL).index, name = index!.rows[0][1].split(" ")[0], asked: string[][] = [], px = new Map<string, { price: number; cap: number }>();
    const k = { index, priceOf: (s: string) => px.get(s), look: async (L: string[]) => { asked.push(L); L.forEach((s) => px.set(s, { price: 123, cap: 5000 })); } };
    const got = await search(name, "eq", k); expect(got[0].p).toBe(123); expect(asked).toEqual([got.map((x) => x.s)]);
    const none = await search(name, "eq", { index, priceOf: () => undefined, look: () => Promise.reject(new Error("busy")) }); expect(none.map((x) => x.s)).toEqual(got.map((x) => x.s)); expect(none[0].p).toBeNull();
  });
});

// The live check of 2 Jan 2027: a list of names without quantities showed "0%" of everything, a "largest holding" and a button for buy prices.
describe("when the list has no quantities", () => {
  const row = (d: Drawn, name: string) => [...d.root.querySelectorAll("tr")].find((r) => r.textContent?.trim().startsWith(name))!;
  const shares: Made = { n: 9, bare: "qty" };
  it("All my investments gives no part, no largest holding and no value, and asks for the quantities", () => {
    const d = show("all", shares, "", "all"), r = row(d, "Shares"), c = [...r.querySelectorAll("td, th")].map((x) => x.textContent!.trim());
    expect(r.textContent).toContain("Add quantities"); expect(r.textContent).not.toMatch(/Add prices|\b0%|not loaded/); expect(c[2]).toBe("–"); expect(c[4]).toBe("–"); expect(c[c.length - 1]).toBe("–");
    expect(d.root.querySelector(".cov")!.textContent).toMatch(/No quantities yet, so your value and gain cannot be shown\. All 9 holdings are on the list by name only\..*Add quantities/); expect(d.text()).not.toMatch(/Worth now|under ₹1/);
  });
  it("says what its percentages count, in each section that has them; a list with quantities does not say it", () => {
    const line = "Until you add quantities, each share counts the same.", heads = (d: Drawn) => [...d.root.querySelectorAll(".sh .sub")].filter((x) => x.textContent!.includes(line)).length;
    expect(heads(show("all", shares, "", "all"))).toBe(5); expect(heads(show("all", { n: 9 }, "", "all"))).toBe(0);
    expect(show("all", { ...FULL, bare: "qty" }).text()).toContain("Your shares, mutual funds and ETFs have no quantities yet, so each kind counts as an equal part.");
  });
  it("one kind without quantities: the other kinds keep their value and no kind gets a part of everything", () => {
    const d = show("all", FULL, "", "all", (m) => { any(m.state).portfolio.holdings.forEach((h: { qty: number; price: number }) => { h.qty = 0; h.price = 0; }); any(m.all.first.parts.all).byValue = false; });
    expect(row(d, "Shares").textContent).toContain("Add quantities"); expect(row(d, "ETFs").textContent).toMatch(/₹[\d,]+/); for (const k of ["Shares", "Mutual funds", "ETFs"]) expect(row(d, k).querySelectorAll("td, th")[4].textContent!.trim(), k).toBe("–");
  });
  it("a quantity alone can be saved: the buy price can come later", () => {
    const d = show("all", shares, "", "all"); (d.root.querySelector('[data-a="fill"]') as HTMLElement).click();
    const save = () => document.querySelector('[data-a="fsave"]') as HTMLButtonElement, q = document.querySelector('[data-fq="0"]') as HTMLInputElement;
    expect(save().disabled).toBe(true); q.value = "10"; q.dispatchEvent(new Event("input", { bubbles: true })); expect(save().disabled).toBe(false);
  });
});

// The signed-in live check of 2 Jan 2027: "prices of NaN Jan" beside Your shares. A share's price carries a full time, not only a date.
describe("the date of the prices", () => {
  const at = (when: string | null) => (m: M) => { any(m.equity.first.parts.overview).holdings.forEach((h: { priceAsOf: string | null }) => { h.priceAsOf = when; }); };
  it("is read from a full time as well as from a date, as the day in India, the same as at the foot of the page", () => {
    for (const [when, day] of [["2026-12-30T10:00:00+00:00", "30 Dec"], ["2026-12-30T15:30:00+05:30", "30 Dec"], ["2026-12-30T20:00:00Z", "31 Dec"], ["2026-12-30", "30 Dec"]]) {
      expect(show("equity", { n: 9 }, "portfolio", "shares", at(when)).text(), when).toContain(`9 shares · prices of ${day}`); expect(onDay(when), when).toBe(`${day} 2026`); expect(dayOf(when), when).toBe(`2026-12-${day.slice(0, 2)}`);
    }
    expect(show("equity", { n: 9 }, "portfolio", "shares", at(null)).text()).not.toContain("prices of");
  });
  it("no page and no view says NaN, undefined or Invalid Date when its dates come with a time", () => {
    const timed = (m: M) => { at("2026-12-30T10:00:00+00:00")(m); const s = any(m.all.first.parts.all).sources, e = any(m.etf.first.parts.portfolio); s.pricesTo = s.navsTo = e.asOf = "2026-12-30T10:00:00+00:00"; };
    for (const [p, V] of [["all", [""]], ["equity", ["portfolio", "diversification", "risk"]], ["mf", ["funds", "mix", "risk"]], ["etf", ["etfs", "inside", "risk"]]] as const)
      for (const v of V) expect(show(p, FULL, v, "all", timed).text(), `${p} ${v}`).not.toMatch(/\bNaN\b|Invalid Date|\bundefined\b/);
  });
});

// The signed-in check of 2 Jan 2027, its other points.
describe("the live check of 2 January", () => {
  it("the bar of each Risk box is the figure above it, and its mark is the market, 1.00×", () => {
    const pages: [PageKey, string, string][] = [["equity", "portfolio", "the Nifty 50"], ["mf", "funds", "their markets"], ["etf", "etfs", "the Nifty 500"]];
    for (const [p, v, mark] of pages) {
      const box = [...show(p, FULL, v).root.querySelectorAll(".strip .sc, .sc")].find((b) => b.querySelector(".tt")?.textContent?.startsWith("Risk"))!;
      const beta = parseFloat(box.querySelector(".sc-f")!.textContent!), bar = parseFloat((box.querySelector(".sc-k i") as HTMLElement).style.width), at = parseFloat((box.querySelector(".sc-k u") as HTMLElement).style.left);
      expect(bar / at, p).toBeCloseTo(beta, 1); expect(box.innerHTML, p).toContain(`the mark is ${mark}, 1.00×`); expect(box.querySelector(".sc-p")!.textContent, p).toContain("1.00×");
    }
  });
  it("a list that moves far less than the market has a bar that stops far before the mark", () => {
    const d = show("etf", FULL, "etfs", "all", (m) => { any(m.etf.rest.parts.risk).own.list.betaOwn = 0.12; });
    const box = [...d.root.querySelectorAll(".sc")].find((b) => b.querySelector(".tt")?.textContent?.startsWith("Risk"))!;
    expect(box.textContent).toContain("0.12×"); expect(box.textContent).toContain("Less than the market"); expect(parseFloat((box.querySelector(".sc-k i") as HTMLElement).style.width)).toBeLessThan(10);
  });
  it("the ETF page says one figure everywhere, its own sum", () => {
    const r = dataOf("etf", made(FULL), ).etr!; expect(r.b500).toBe(r.beta);
  });
  it("the move of the last close is called today only while today's prices come in", () => {
    const at = (live: boolean) => { last?.engine.destroy(); const m = made({ n: 9 }); last = draw("equity", { ...dataOf("equity", m), live }, { view: "portfolio", step: "shares" }); return last; };
    const shut = at(false), money = shut.text(); expect(money).toContain("Last close"); expect(money).toContain("On the day"); expect(shut.root.innerHTML).not.toMatch(/\bToday\b|Best today|Worst today|Fell most today/);
    const open = at(true).text(); expect(open).toContain("Today"); expect(open).not.toContain("Last close");
  });
  it("a share without a report still shows its listed price and counts in the value", () => {
    const held = (price: number | null) => (m: M) => { const o = any(m.equity.first.parts.overview); o.holdings[0] = { symbol: o.holdings[0].symbol, status: "preparing", reason: "Held back.", price, changePct: -1.5, priceAsOf: "2026-12-30T10:00:00Z" }; };
    const none = made(FULL); held(null)(none); const some = made(FULL); held(50)(some); const s = some.symbols[0];
    expect(dataOf("equity", none).db[s].p).toBeNull(); expect(dataOf("equity", some).db[s]).toMatchObject({ p: 50, d: -1.5, pr: null, prw: "Held back." });
    expect(show("equity", FULL, "portfolio", "shares", held(50)).text()).toContain("₹50.00");
  });
});
