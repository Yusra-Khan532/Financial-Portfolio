// @vitest-environment jsdom
// Task #957: My investments report draws the server's answer as the approved design, for each kind of member, in every state. The answer is the server's own
// for invented companies and amounts (__fixtures__/made.json).
import { bookOf } from "../portfolioPages/books";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { dataOf, linkOf, monthOf } from "./MyReport";
import { createMyReport, type Engine, type Host, type ReportAnswer, type ReportData } from "./engine";
import made from "./__fixtures__/made.json";

const HERE = __dirname, FRONTEND = join(HERE, "../.."), SHAPES = made as unknown as Record<"all" | "eq", ReportAnswer>;
const copy = (k: "all" | "eq" = "all") => JSON.parse(JSON.stringify(SHAPES[k])) as ReportAnswer & Record<string, any>;   // eslint-disable-line @typescript-eslint/no-explicit-any -- a test reaches into the answer's parts

beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as unknown as typeof window.matchMedia;
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  Element.prototype.scrollIntoView = () => {};
  const w = window as unknown as Record<string, unknown> & { CSS?: { escape?: (s: string) => string } };
  w.CSS = { ...w.CSS, escape: (v: string) => v.replace(/[^\w-]/g, (c) => "\\" + c) };
  w.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
  w.IntersectionObserver ??= class { observe() {} unobserve() {} disconnect() {} takeRecords() { return []; } };
  Range.prototype.getBoundingClientRect = () => ({ x: 0, y: 0, width: 0, height: 0, top: 0, left: 0, right: 0, bottom: 0, toJSON() {} });
});

type Drawn = { root: HTMLElement; layer: HTMLElement; engine: Engine; errors: unknown[]; calls: [string, unknown[]][]; text: () => string; press: (a: string, v?: string) => void };
let last: Drawn | null = null;
function draw(data: ReportData, over: Partial<Host> = {}): Drawn {
  last?.engine.destroy();
  document.body.innerHTML = '<div id="content" class="rpt"></div><div id="rpt-layer"></div>';
  const root = document.getElementById("content")!, layer = document.getElementById("rpt-layer")!, errors: unknown[] = [], calls: [string, unknown[]][] = [];
  const say = (n: string) => (...a: unknown[]) => { calls.push([n, a]); };
  const host = { root, layer, data, full0: false, top: () => 0, hidden: () => false, link: linkOf, report: (e: unknown) => { errors.push(e); },
    ...Object.fromEntries(["hide", "full", "go", "copy", "again", "download"].map((k) => [k, say(k)])), ...over } as unknown as Host;
  const engine = createMyReport(host);
  last = { root, layer, engine, errors, calls, text: () => (root.textContent ?? "").replace(/\s+/g, " "),
    press: (a, v) => { const e = [...document.querySelectorAll<HTMLElement>(`[data-a="${a}"]`)].find((x) => v === undefined || x.dataset.v === v); if (!e) throw new Error(`no button ${a} ${v ?? ""}`); e.click(); } };
  return last;
}
const shown = (a: ReportAnswer, over?: Partial<Host>) => draw({ st: "ok", a }, over);
afterEach(() => { last?.engine.destroy(); last = null; document.body.innerHTML = ""; localStorage.clear(); });

const BROKEN = /undefined|NaN|\[object|Infinity|\bnull\b|&amp;/;

describe("the report draws", () => {
  for (const k of ["all", "eq"] as const) for (const full of [false, true]) it(`${k}, ${full ? "Full" : "Short"}: every section, no gap in a sentence`, () => {
    const d = shown(copy(k), { full0: full }), t = d.text();
    expect(d.errors).toEqual([]);
    expect(t).not.toMatch(BROKEN);
    const nums = [...d.root.querySelectorAll("section[id^='s-'] .no, section[id^='s-'] h2")].length;
    expect(nums).toBeGreaterThan(6);
    expect(t).toMatch(/Please read/);
  });
  it("only a member with shares and funds gets the section on funds and ETFs", () => {
    expect(shown(copy("all")).root.querySelector("#s-funds")).not.toBeNull();
    expect(shown(copy("eq")).root.querySelector("#s-funds")).toBeNull();
  });
  it("a part that could not be worked out empties only its own place", () => {
    for (const part of ["full", "own", "did", "tax", "strong", "price", "risk", "funds", "month"]) {
      const a = copy(); a[part] = { error: "failed" };
      const d = shown(a, { full0: true });
      expect(d.errors, part).toEqual([]); expect(d.text(), part).not.toMatch(BROKEN);
      expect(d.root.querySelectorAll("section[id^='s-']").length, part).toBeGreaterThan(5);
    }
  }, 30_000);
  it("names carry no Ltd or Limited", () => {
    const a = copy("all"); a.all.rows[0].n = "Inventa Alpha Limited";
    expect(shown(copy("all"), { full0: true }).text()).not.toMatch(/\b(Ltd|Limited)\b/);
    expect(shown(copy("eq"), { full0: true }).text()).not.toMatch(/\b(Ltd|Limited)\b/);
  });
  it("describes and never advises", () => {
    for (const k of ["all", "eq"] as const) expect(shown(copy(k), { full0: true }).text()).not.toMatch(/\b(you should|we recommend|recommended|must buy|target price|multibagger|best stock)\b/i);
  });
});

/** The same answer as the server cuts it for a plan without Prism (build.cut): the portfolio score stands where Strength was, the funds keep their score. */
function plain(k: "all" | "eq" | "fd") {
  const a = copy(k === "fd" ? "all" : k), gone = ["pr", "pil", "st", "lt"];
  a.prism = false; a.view = k; delete a.strong.prism;
  a.all.rows = a.all.rows.filter((r: { k: string }) => k !== "fd" || r.k !== "Share").map((r: Record<string, unknown>) => Object.fromEntries(Object.entries(r).filter(([x]) => !gone.includes(x))));
  a.own.companies.forEach((c: { pr: unknown }) => { c.pr = null; });
  a.full.scores = [...(k === "fd" ? [] : [{ key: "portfolio", v: 71, word: "Healthy" }]), ...a.full.scores.filter((x: { key: string }) => x.key !== "strength" && x.key !== "portfolio")];
  if (k === "fd") for (const part of ["tax", "strong", "price"]) delete a[part];
  return a;
}

describe("the scores of a plan without Prism (01_spec, Who sees what)", () => {
  const cols = (d: Drawn) => [...d.root.querySelectorAll("#s-all th, #s-funds th")].map((x) => x.textContent!.trim());
  it("Combined: the portfolio score and the Mutual Fund Score, no Prism", () => {
    const d = shown(plain("all"), { full0: true }), t = d.text();
    expect(d.errors).toEqual([]); expect(t).not.toMatch(BROKEN);
    expect(t).toContain("Portfolio score"); expect(t).not.toContain("Strength of your shares"); expect(d.root.querySelector("#s-funds")!.textContent).toMatch(/Score/);
  });
  it("Equity Portfolio: the portfolio score, and no Mutual Fund Score", () => {
    const t = shown(plain("eq"), { full0: true }).text(); expect(t).toContain("Portfolio score"); expect(t).not.toContain("Mutual Fund Score");
  });
  it("Mutual Fund + ETF: each fund's score, in the funds table and in Scores and cost", () => {
    const a = plain("fd"), fund = a.funds.funds[0], row = a.all.rows.find((r: { k: string }) => r.k === "Fund"); fund.sc = row.sc = 76.2;
    const d = shown(a, { full0: true }); expect(d.errors).toEqual([]); expect(d.text()).not.toMatch(BROKEN);
    expect(d.root.querySelector("#s-funds")!.textContent).toMatch(/76Healthy/); expect(d.text()).not.toContain("Portfolio score");
    d.press("hv1", "score"); expect(cols(d).join("|")).toContain("Mutual Fund Score");
    delete row.sc; fund.sc = null; fund.why = "Not scored yet: the daily score run has not reached this scheme.";
    expect(shown(a, { full0: true }).root.querySelector("#s-funds [data-tip^='Not scored yet']")!.textContent).toBe("Not rated");
  });
  it("the plans page promises what the server gives", () => {
    const t = draw({ st: "lock" }).text();
    for (const w of ["Mutual Fund Score", "All of these, Prism Fundamental and price trends"]) expect(t).toContain(w);
    expect(t).not.toMatch(/Equity Portfolio|Combined/);   // task #959: no longer offered
  });
});

describe("what a member presses", () => {
  it("Short and Full is kept on the account", () => {
    const d = shown(copy()); d.press("det", "1");
    expect(d.calls).toContainEqual(["full", [true]]);
    expect(d.text()).not.toMatch(BROKEN);
  });
  it("hidden amounts hide every rupee figure of the member, and keep percentages", () => {
    const open = shown(copy(), { full0: true }).text(), worth = open.match(/Value now\s*(₹[\d,]+)/)![1];
    const d = shown(copy(), { full0: true, hidden: () => true }), t = d.text();
    expect(t).toContain("••••"); expect(t).not.toContain(worth); expect(t).toMatch(/\d%/);
  });
  it("another month's copy is asked for by its month, and an old copy says so", () => {
    const a = copy(); a.copies = [{ month: "2026-12", asOf: "2026-12-31" }]; a.firstCopy = null;
    const now = shown(a); now.press("mon"); now.press("cp", "2026-12");
    expect(now.calls).toContainEqual(["copy", ["2026-12"]]);
    const old = shown({ ...a, copy: "2026-12" } as ReportAnswer);
    expect(old.text()).toContain("You are reading the copy of 31 December"); expect(old.text()).toContain("It stays as it was that day.");
  });
  for (const k of ["all", "eq"] as const) it(`${k}: every button can be pressed without an error`, () => {
      const d = shown(copy(k), { full0: true }), all = [...new Set([...d.root.querySelectorAll<HTMLElement>("[data-a]")].map((e) => `${e.dataset.a}|${e.dataset.v ?? ""}`))];
      expect(all.length).toBeGreaterThan(30);
      for (const x of all) {
        const [a, ...v] = x.split("|"); if (a === "print" || a === "live") continue;
        [...document.querySelectorAll<HTMLElement>(`[data-a="${a}"]`)].find((e) => (e.dataset.v ?? "") === v.join("|"))?.click();
        expect(d.errors, x).toEqual([]); expect(d.text(), x).not.toMatch(BROKEN);
      }
  }, 60_000);
});

describe("no report to draw", () => {
  it.each<[string, ReportData, string]>([
    ["failed", { st: "fail" }, "Your report could not be loaded"], ["the free plan", { st: "lock" }, "Your report comes with every paid plan"],
    ["nothing added", { st: "ok", a: { view: "eq", ready: false, held: 0, needs: 5, prism: true, copies: [] } }, "No report yet"],
  ])("%s", (_n, data, words) => { const d = draw(data); expect(d.text()).toContain(words); expect(d.text()).not.toMatch(BROKEN); expect(d.errors).toEqual([]); });
  it("fewer than five holdings: what can already be read, and how many are missing", () => {
    const a = copy(); a.ready = false; a.held = 3; delete a.full; a.all.rows = a.all.rows.slice(0, 3);
    expect(shown(a).text()).toMatch(/Your report starts at five holdings ?You have three so far.*Add two more/);
  });
  it("waiting shows the page's frame, and says so when it takes long", () => {
    const d = draw({ st: "wait" }); expect(d.text()).toContain("Your report is on its way."); expect(d.root.querySelectorAll("section[aria-hidden]").length).toBe(3);
    expect(draw({ st: "wait", slow: true }).text()).toContain("Still working on your report.");
  });
});

describe("the page around it", () => {
  it("reads the month of a copy from the address, and nothing else", () => {
    expect([monthOf("?copy=2026-12"), monthOf("?copy=2026-13"), monthOf("?copy=x"), monthOf("")]).toEqual(["2026-12", "", "", ""]);
  });
  it("an answer on screen stays when a later read fails; the plan, a missing copy and too many requests each say their own thing", () => {
    const err = (status: number, body = {}) => ({ status, body }) as never;
    expect(dataOf({ data: copy(), error: err(500), isFetching: false }, false, null).st).toBe("ok");
    expect(dataOf({ error: err(403, { status: "plan_required" }), isFetching: false }, false, null).st).toBe("lock");
    expect(dataOf({ error: err(404, { detail: "No copy of that month." }), isFetching: false }, false, null).st).toBe("nocopy");
    expect(dataOf({ error: err(429), isFetching: false }, false, null)).toMatchObject({ st: "fail", why: expect.stringContaining("Too many requests") });
    expect(dataOf({ error: null, isFetching: true }, true, null)).toEqual({ st: "wait", slow: true });
  });
  it("links go to the company, the ETF and the fund", () => { expect([linkOf("eq", "M&M"), linkOf("etf", "GOLDBEES"), linkOf("mf", "118955")]).toEqual(["/stocks/M%26M", "/etfs/GOLDBEES", "/funds/118955"]); });
  it("report.css is what the port script makes of the pack's stylesheet, and touches only the report", () => {
    expect(() => execFileSync("node", ["scripts/port-report-pack-css.mjs", "--check"], { cwd: FRONTEND, stdio: "pipe" })).not.toThrow();
    const css = readFileSync(join(HERE, "report.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    expect(css).not.toMatch(/(^|[},])\s*(html|body|\*)\s*[{,]/);
  });
  it("the repository holds no sample holding of the design pack, and the page code names no weight", () => {
    expect(existsSync(join(FRONTEND, "../docs/design/my-investments-report-957/reference"))).toBe(false);
    expect(readFileSync(join(HERE, "engine.js"), "utf8")).not.toMatch(/weights?\s*[:=]\s*[\[{]/i);
  });
});

describe("the words of the approved design", () => {
  const TURNS = [
    [{ from: "Rising together", to: "Below trend", rising: 17, stocks: 51, first: null }, "Slipped below its long-term trend. 17 of its 51 companies are still rising."],
    [{ from: "Bouncing back", to: "Losing steam", rising: 9, stocks: 33, first: null }, "Stopped bouncing back and is losing steam. 9 of its 33 companies are rising."],
    [{ from: "Rising together", to: "Below trend", rising: 5, stocks: 20, first: 37 }, "Went from rising together to below trend, though it is still the strongest of 37 industries over six months."],
    [{ from: "Losing steam", to: "Rising together", rising: 1, stocks: 12, first: 37 }, "Went from losing steam to rising together. 1 of its 12 companies is rising."],
    [{ from: "No clear signal", to: "Losing steam", rising: null, stocks: null, first: null }, "Went from no clear signal to losing steam. "],
  ] as const;
  for (const k of ["all", "eq"] as const) it(`an industry that turned, with and without Prism (${k})`, () => {
    for (const make of [copy, plain]) for (const [x, want] of TURNS) {
      const a = make(k), who = [a.all.rows.find((r: { k: string }) => r.k === "Share").n];
      a.month.industries = [{ n: "Pumps", slug: "pumps", week: "2026-12-11", who, of: 4.2, ...x }];
      const t = shown(a, { full0: true }).text();
      expect(t).toContain(want); expect(t).toMatch(/Their industries.{0,20}1 (weakened|strengthened)/);
    }
  });
  it("the strength is an average by how much is held, whatever its band", () => {
    for (const v of [30, 55, 68, 90]) {
      const a = copy("eq"); a.full.scores = a.full.scores.map((s: { key: string }) => s.key === "strength" ? { ...s, v, word: "x" } : s);
      for (const s of [a.strong.prism?.strength].filter(Boolean)) s.v = v;
      expect(shown(a).text()).toContain("average, by how much you hold");
    }
  });
  it("names two or more files that are not loaded, and one alone", () => {
    const tip = (L: string[]) => { const a = copy("all"); a.full.notLoaded = L; a.full.mix = [{ key: "indian", label: "Indian shares", of: 80 }, { key: "notLoaded", label: "File not loaded", of: 20 }]; shown(a); return document.body.innerHTML; };
    expect(tip(["Fund One", "Fund Two", "ETF Three"])).toContain("Three hold Indian shares: Fund One, Fund Two and ETF Three. Their monthly files are not loaded yet");
    expect(tip(["Fund One"])).toContain("Fund One holds Indian shares. Its monthly file is not loaded yet");
  });
  it("holdings without units are called what they are", () => {
    const words = (kinds: string[]) => { const a = copy("all"), rows = kinds.map((k, i) => ({ k, n: `Bare ${i}`, ...(k === "ETF" ? { s: `BARE${i}` } : { c: 900 + i }), q: null, v: null, i: null }));
      a.all.rows = a.all.rows.filter((r: { k: string; q?: number }) => r.k === "Share" || r.q).concat(rows); return shown(a, { full0: true }).text(); };
    expect(words(["Fund", "Fund"])).toMatch(/Two more funds are on your list without units.*Two mutual funds are listed without units/);
    expect(words(["ETF"])).toMatch(/One more ETF is on your list without units.*One ETF is listed without units/);
    expect(words(["ETF", "Fund"])).toMatch(/Two more holdings are on your list without units/);
  });
  it("a fund with a short history is too new, any other reason is not rated, and both say why", () => {
    const cell = (why: string) => { const a = copy("all"), f = a.funds.funds[0]; Object.assign(f, { sc: null, why }); const r = a.all.rows.find((x: { c?: number }) => x.c === f.c); r.sc = null;
      const e = [...shown(a, { full0: true }).root.querySelectorAll<HTMLElement>("#s-funds .fa.sm")].find((x) => /new|rated/.test(x.textContent ?? ""))!; return [e.textContent, e.outerHTML.includes(why)]; };
    expect(cell("under 12 months of NAV history (5 months)")).toEqual(["Too new", true]);
    expect(cell("Not scored: this scheme has stopped publishing NAVs.")).toEqual(["Not rated", true]);
  });
  it("the Equity portfolio page books the same profit and holds the same buys as the report's server part", () => {
    const d = JSON.parse(readFileSync(join(FRONTEND, "../backend/tests/data/myreport_same_book.json"), "utf8")), b = bookOf(d.rows, "eq", (k) => k);
    expect(b.sales.filter((x) => x.sd >= d.since).reduce((a, x) => a + x.q * (x.p - (x.b as number)), 0)).toBeCloseTo(d.booked, 6);
    const held = [...b.held].map(([k, h]) => [k, h.q as number, (h.q as number) * (h.b as number)] as const);
    expect(Object.fromEntries(held.map(([k, q]) => [k, q]))).toEqual(d.left);
    for (const [k, , paid] of held) expect(paid).toBeCloseTo(d.paid[k], 6);
    expect(held.reduce((a, [k, q, paid]) => a + q * d.prices[k] - paid, 0)).toBeCloseTo(d.gain, 6);
  });
  it("the ring prints the amount it is given, not one worked out from a rounded percentage", () => {
    const a = copy("all"); a.top.value = 10_000_000; a.full.mix = [{ key: "indian", label: "Indian shares", of: 64.46, v: 6_445_554 }, { key: "notLoaded", label: "File not loaded", of: 35.54, v: 3_554_446 }];
    const t = shown(a).text(); expect(t).toContain("64,45,554"); expect(t).toContain("35,54,446"); expect(t).not.toContain("64,46,000");
  });
  it("on a phone, the peer label of Combined and a buy of long ago have room", () => {
    const table = (a: unknown) => shown(a as never, { full0: true }).root.querySelector("#s-own .tw.stk")!.classList.contains("cmb");
    expect([table(copy("all")), table(plain("all")), table(plain("eq"))]).toEqual([false, true, false]);
    const a = copy("all"), w = a.did.when[0]; a.did.when = [{ ...w, label: "Before January 2026" }, { ...w, label: "Jul to Dec 2026" }];
    expect([...shown(a).root.querySelectorAll(".whn tbody tr:not(.tot) td:first-child")].map((t) => t.className)).toEqual(["bfr", "nw"]);
    const css = readFileSync(join(FRONTEND, "src/myReport/report-site.css"), "utf8"); expect(css).toMatch(/\.whn td\.bfr \{ white-space: normal/); expect(css).toMatch(/\.tw\.cmb td \.pill \{ width: 62px !important/);
  });
  it("the report's sorted column keeps the approved weight", () => {
    const css = readFileSync(join(FRONTEND, "src/styles/finlit-premium.css"), "utf8").split("\n").filter((l) => /tbody > tr > :is\(td, th\):nth-child/.test(l));
    expect(css.length).toBeGreaterThan(10);
    for (const l of css) expect(l).toContain(":not(:where(.rpt table))");
  });
});
