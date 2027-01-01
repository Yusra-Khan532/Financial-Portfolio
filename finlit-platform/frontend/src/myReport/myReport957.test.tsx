// @vitest-environment jsdom
// Task #957: My investments report draws the server's answer as the approved design, for each kind of member, in every state. The answer is the server's own
// for invented companies and amounts (__fixtures__/made.json).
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
    ["failed", { st: "fail" }, "Your report could not be loaded"], ["the free plan", { st: "lock" }, "Your report comes with every portfolio plan"],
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
