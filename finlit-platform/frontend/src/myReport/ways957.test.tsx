// @vitest-environment jsdom
// Task #957: the ways to My investments report, each only while the server says the report is open to this member (the switch my_report).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { dataOf, draw, type Drawn } from "../portfolioPages/__fixtures__/draw";
import { made } from "../portfolioPages/__fixtures__/made";
import type { PageKey } from "../portfolioPages/types";

const who = vi.hoisted(() => ({ auth: { ready: true, user: null as unknown, features: [] as string[] }, plans: [] as string[] }));
vi.mock("../lib/auth", async (real) => ({ ...(await real<object>()), useAuth: () => who.auth, useAuthMaybe: () => who.auth }));
vi.mock("../lib/ui", async (real) => ({ ...(await real<object>()), useUI: () => ({ has: () => who.plans.length > 0 }) }));
vi.mock("./MyReport", () => ({ MyReport: ({ locked }: { locked: boolean }) => <p>{locked ? "the plans" : "the report"}</p> }));
import { ReportRoute } from "./routes";

const LINKS = { ai: "/ai", alerts: "/alerts", disclosures: "/d", discover: "/discover", learn: "/learn", plans: "/plans", sectors: "/sectors", terms: "/t", themes: "/discover", upstox: "", watchlist: "/watchlist" };
const at = (page: PageKey, report: string, n = 6, over = {}) => draw(page, { ...dataOf(page, made({ n, funds: page === "equity" ? 0 : n, etfs: page === "equity" ? 0 : n })), ...over }, {}, { links: { ...LINKS, report } as never });
const click = (e: Element | null | undefined) => (e as HTMLElement).click();
let last: Drawn | null = null;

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
beforeEach(() => { who.auth = { ready: true, user: null, features: [] }; who.plans = []; });
afterEach(() => { last?.engine.destroy(); last = null; cleanup(); document.body.innerHTML = ""; });

describe("the portfolio pages", () => {
  it.each(["all", "equity", "mf", "etf"] as PageKey[])("%s: the Report tab is the fifth, and only while the report is open", (p) => {
    last = at(p, ""); const tabs = () => [...document.querySelectorAll(".hd .tabs button")].map((b) => b.textContent);
    expect(tabs()).toEqual(["All my investments", "Equity", "Mutual funds", "ETFs"]); last.engine.destroy();
    last = at(p, "/my-investments/report"); expect(tabs()).toEqual(["All my investments", "Equity", "Mutual funds", "ETFs", "Report"]);
    click(document.querySelector('.hd .tabs [data-a="rep"]')); expect(last.calls).toContainEqual(["go", ["/my-investments/report"]]);
  });
  it("the AI summary ends with Read the full report, from five holdings on", () => {
    const pt = { id: "s1", quadrant: "S", text: "A point.", page: "holdings", severity: 2, score: 1, how: { metric: "Largest share", value: "18%", yardstick: "10% is the line", source: "Your list", date: "2026-12-24" } };
    const ai = { equity: { at: "24 Dec", data: { id: "x", status: "ok", headline: "A line.", snapshot: { text: "More." }, points: { S: [pt], W: [], O: [], T: [] }, skipped: [], notes: [], dates: [] } } };
    const line = (n: number, report: string) => { last?.engine.destroy(); last = at("equity", report, n, { ai }); if (!document.querySelector("#ai")) last.engine.open("pn", "a"); return document.querySelector("#ai")!.textContent!.trim().endsWith("Read the full report"); };
    expect([line(5, "/my-investments/report"), line(4, "/my-investments/report"), line(5, "")]).toEqual([true, false, false]);
  });
  it("clearing a list asks about the month-end copies; the answer is no unless the member ticks it", () => {
    const dropCopies = vi.fn(() => Promise.resolve());
    for (const tick of [false, true]) {
      last?.engine.destroy(); last = draw("equity", dataOf("equity", made({ n: 6 })), {}, { links: { ...LINKS, report: "/my-investments/report" } as never, dropCopies });
      last.engine.open("clear"); const box = document.querySelector<HTMLInputElement>("#clrcop")!; expect(box.checked).toBe(false); expect(box.parentElement!.textContent).toContain("cannot be undone");
      box.checked = tick; last.engine.open("clearok"); expect(dropCopies).toHaveBeenCalledTimes(tick ? 1 : 0);
    }
    last!.engine.destroy(); last = at("equity", ""); last.engine.open("clear"); expect(document.querySelector("#clrcop")).toBeNull();
  });
});

describe("/my-investments/report", () => {
  const Where = () => { const l = useLocation(); return <p>{l.pathname + l.search}</p>; };
  const open = () => { const r = render(<MemoryRouter initialEntries={["/my-investments/report"]}><Routes><Route path="my-investments/report" element={<ReportRoute />} /><Route path="*" element={<Where />} /></Routes></MemoryRouter>); return r.container; };
  it("a visitor signs in first and comes back to the report", () => { expect(open().textContent).toBe("/login?next=%2Fmy-investments%2Freport"); });
  it("a member it is not open to yet goes to All my investments", () => { who.auth.user = { id: "1" }; who.plans = ["gold"]; expect(open().textContent).toBe("/my-investments"); });
  it("a member with a portfolio plan reads it; the free plan sees what it covers", async () => {
    who.auth = { ready: true, user: { id: "1" }, features: ["my_report"] }; who.plans = ["gold"]; const a = open(); await waitFor(() => expect(a.textContent).toBe("the report"));
    cleanup(); who.plans = []; const b = open(); await waitFor(() => expect(b.textContent).toBe("the plans"));
  });
});

describe("the other ways in ask the same switch", () => {
  const src = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");
  it("the Dashboard from five holdings on, and the Monthly report setting", () => {
    expect(src("components/dashboard/fd/Money.tsx")).toContain("{report && d.counts.all >= 5 && <Link to={MY_REPORT_PATH}>Read the full report →</Link>}");
    expect(src("pages/Account.tsx")).toMatch(/\{withReport && [\s\S]{0,260}reportNotice[\s\S]{0,160}<b>Monthly report<\/b>/);
  });
});
