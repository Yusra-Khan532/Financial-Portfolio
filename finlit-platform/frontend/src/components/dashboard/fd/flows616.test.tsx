// @vitest-environment jsdom
// Task #616 (pack 09): FII / DII flows. README: half card. FII/FPI net and DII net (₹ crore, days of buying/selling), 30-session bars (₹ crore · hover a bar),
// totals for 30 sessions, link to full data. Chip "NSE provisional · <date>". qa: bars hover; totals add up.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { chip, cr, lastN, readout, runWords, things, totals } from "../../../lib/fdFlows";
import { FD_BY, FD_OWN } from "../../../lib/fdLayout";
import type { FlowDay, Flows } from "../../../lib/flows";
import { FdDrawerProvider } from "./Kit";

const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
// 32 weekday sessions to 4 Dec 2026: FII buys 5,000 a day, then sells 1,096 on 3 Dec and 456 on 4 Dec; DII sells 1,500 a day, then buys 600 and 743.
function weekdays(to: string, n: number): string[] { const out: string[] = [], d = new Date(to + "T00:00:00Z"); while (out.length < n) { if (d.getUTCDay() % 6) out.unshift(d.toISOString().slice(0, 10)); d.setUTCDate(d.getUTCDate() - 1); } return out; }
const DAYS: FlowDay[] = weekdays("2026-12-04", 32).map((d, i, a) => {
  const last = i >= a.length - 2, k = i - (a.length - 2);
  return { d, fii: { buy: null, sell: null, net: last ? [-1096, -456][k] : 5000, src: "nse" }, dii: { buy: null, sell: null, net: last ? [600, 743][k] : -1500, src: "nse" } };
});
const FLOWS = (over: Partial<Flows> = {}): Flows => ({
  updatedAt: "2026-12-04T18:00:00Z", today: "2026-12-05", days: DAYS,
  latest: { d: "2026-12-04", fii: DAYS[31].fii, dii: DAYS[31].dii, combinedNet: 287, fiiShareOfSelling: null, mood: "Balanced" },
  streaks: { fii: { side: "selling", days: 2, since: "2026-12-03", sum: -1552, velocity: null }, dii: { side: "buying", days: 2, since: "2026-12-03", sum: 1343, velocity: null } },
  last30: { fii: 0, dii: 0, days: 30 }, periods: [], monthly: [], yearly: [], derivatives: null, fpi: null, correlation: null,
  coverage: { from: DAYS[0].d, to: DAYS[31].d, sessions: 32, diiSessions: 32 }, sources: [], disclaimer: "", ...over } as Flows);
let answer: Flows | Error = FLOWS();
vi.mock("../../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../../lib/api")>()),
  apiGet: async (url: string) => { if (url !== "/api/flows") throw new Error("unexpected " + url); if (answer instanceof Error) throw answer; return answer; } }));
const { FlowsBody, FlowsTools, FLOWS_NOTE } = await import("./Flows");
const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>
  <FdDrawerProvider><section id="fd-flows"><FlowsTools menu={<a href="/fii-dii">Open</a>} /><FlowsBody /></section></FdDrawerProvider></MemoryRouter></QueryClientProvider>);

beforeEach(() => { answer = FLOWS(); });
afterEach(cleanup);

describe("task #616 pack 09 · the helpers", () => {
  it("days of buying or selling", () => {
    expect(runWords({ side: "selling", days: 2, since: null, sum: 0, velocity: null })).toBe("2 days of selling");
    expect(runWords({ side: "buying", days: 1, since: null, sum: 0, velocity: null })).toBe("1 day of buying");
    expect(runWords(null)).toBe("No run of buying or selling");
  });
  it("totals add up to exactly the 30 bars shown, leaving out a session with no figure (and saying how many have one)", () => {
    const bars = lastN(DAYS);
    expect(bars).toHaveLength(30); expect(bars[0].d).toBe(DAYS[2].d);
    expect(totals(bars)).toEqual({ fii: 28 * 5000 - 1096 - 456, dii: 28 * -1500 + 600 + 743, fiiDays: 30, diiDays: 30 });
    const gap = bars.map((d, i) => (i === 3 ? { ...d, dii: null } : d));
    expect(totals(gap)).toMatchObject({ dii: 27 * -1500 + 600 + 743, diiDays: 29 });
  });
  it("the chip names the source and day; the readout names one session", () => {
    expect(chip(FLOWS())).toBe("NSE provisional · 4 Dec");
    expect(chip(FLOWS({ latest: { ...FLOWS().latest!, fii: { ...DAYS[31].fii, src: "nsdl" } } }))).toBe("NSDL · 4 Dec");
    expect(chip({ latest: null })).toBeNull();
    expect(readout(DAYS[31])).toBe("4 Dec · FII −₹456 Cr · DII +₹743 Cr");
    expect(cr(138448)).toBe("+₹1,38,448 Cr");
  });
  it("things to know: who was the buyer over the 30 sessions, and the latest run when it goes the other way", () => {
    const t = things(FLOWS());
    expect(t.map((x) => x.title)).toEqual(["Foreign money has been the buyer", "The last two days turned to foreign selling"]);
    expect(t[0].text).toBe("From 26 Oct to 4 Dec (30 sessions) foreign investors bought a net ₹1,38,448 Cr and domestic institutions sold ₹40,657 Cr.");
    expect(t[1].text).toBe("FIIs sold ₹1,096 Cr on 3 Dec and ₹456 Cr on 4 Dec; DIIs bought on both days.");
    expect(t[1].kind).toBe("watch");
    expect(things(undefined)).toEqual([]);
  });
});

describe("task #616 pack 09 · the section", () => {
  it("the two nets with their runs, the chip, the 30 bars, the totals and the link", async () => {
    show();
    expect(await screen.findByText("NSE provisional · 4 Dec")).toBeTruthy();
    expect([...document.querySelectorAll(".fd-fl-big b")].map((e) => e.textContent)).toEqual(["▼ −₹456 Cr", "▲ +₹743 Cr"]);
    expect(screen.getAllByText("2 days of selling")).toHaveLength(1); expect(screen.getByText("2 days of buying")).toBeTruthy();
    expect(document.querySelectorAll("svg rect.fd-fl-fii")).toHaveLength(30); expect(document.querySelectorAll("svg rect.fd-fl-dii")).toHaveLength(30);
    expect(screen.getByText("26 Oct")).toBeTruthy();
    const tot = document.querySelector(".fd-fl-tot")!.textContent;
    expect(tot).toBe("Last 30 sessions: FII +₹1,38,448 Cr · DII −₹40,657 Cri");   // task #748: the (i) on the totals
    expect(screen.getByRole("button", { name: /the session totals/ })).toBeTruthy();
    // task #748 (pack 01 §09): the 10 / 30 sessions switch, remembered
    expect(screen.getByRole("button", { name: "30 sessions" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "10 sessions" }));
    expect(document.querySelector(".fd-fl-tot")!.textContent).toMatch(/^Last 10 sessions: /);
    expect(document.querySelectorAll(".fd-fl-svg rect.fd-fl-fii").length).toBeLessThanOrEqual(10);
    expect(localStorage.getItem("fd748-flowN")).toBe("10");
    fireEvent.click(screen.getByRole("button", { name: "30 sessions" }));
    expect(screen.getByRole("link", { name: "Full FII/DII data and history →" }).getAttribute("href")).toBe("/fii-dii");
    expect(FLOWS_NOTE).toBe("Net buying (+) or selling (−), ₹ crore, cash market");
  });
  it("a bar is read by hover or the arrow keys; leaving brings the hint back", async () => {
    show();
    const svg = await screen.findByRole("img", { name: /FII and DII net flows, last 30 sessions from 26 Oct to 4 Dec: FII \+₹1,38,448 Cr, DII −₹40,657 Cr/ });
    expect(screen.getByText("₹ crore · hover a bar")).toBeTruthy();
    fireEvent.keyDown(svg, { key: "ArrowLeft" });
    expect(screen.getByText("4 Dec · FII −₹456 Cr · DII +₹743 Cr")).toBeTruthy();
    fireEvent.keyDown(svg, { key: "ArrowLeft" });
    expect(screen.getByText("3 Dec · FII −₹1,096 Cr · DII +₹600 Cr")).toBeTruthy();
    expect(document.querySelectorAll(".fd-fl-dim")).toHaveLength(29);
    fireEvent.keyDown(svg, { key: "Escape" });
    expect(screen.getByText("₹ crore · hover a bar")).toBeTruthy();
  });
  it("the things to know open from the pill", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: /2 things to know/ }));
    // task 748 P7: the cards open in the side panel, not in place
    expect(screen.getByRole("dialog", { name: "Things to know · 2" }).textContent).toContain("The last two days turned to foreign selling");
  });
  it("a day without a DII figure says why; a failed load says so and links to the page", async () => {
    answer = FLOWS({ latest: { ...FLOWS().latest!, dii: null } });
    const { unmount } = show();
    expect(await screen.findByText("Not published for this day")).toBeTruthy();
    unmount();
    answer = new Error("down");
    show();
    expect(await screen.findByText(/FII \/ DII figures are not available right now/, undefined, { timeout: 5000 })).toBeTruthy();   // useFlows retries once
  });
});

describe("task #616 pack 09 · wiring and styles", () => {
  it("a half card that replaces the old FII / DII card", () => {
    expect(FD_BY.flows.half).toBe(true);
    expect([...FD_OWN.flows!]).toEqual(["flows"]);
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toContain('{r.id === "flows" && <FlowsBody compact={L.density === "compact"} />}');
    expect(dash).toContain('flows: FLOWS_NOTE');   // task #748: the line shows on the folded section (sums)
  });
  it("its rules sit under .fd and its classes are fd-fl- prefixed, with the theme's chart colours", () => {
    const css = read("components/dashboard/fd/fd.css"), from = css.indexOf("(pack 09): FII / DII flows"), next = css.indexOf("/* ---------- Task #616 (pack", from), block = css.slice(from, next < 0 ? undefined : next);
    const rules = block.split("\n").filter((l) => l.includes("{") && !l.startsWith("@media") && !l.startsWith("/*"));
    expect(rules.length).toBeGreaterThan(20);
    for (const r of rules) for (const sel of r.split("{")[0].split(",")) expect(sel.trim(), sel).toMatch(/^\.fd \.fd-fl/);
    expect(block).not.toMatch(/#[0-9a-f]{3,6}\b/i);
  });
  it("on a phone a figure never breaks from its Cr, and a total never breaks from its name", async () => {
    show();
    await screen.findByText("NSE provisional · 4 Dec");
    expect([...document.querySelectorAll(".fd-fl-big .fd-fl-nw")].map((e) => e.textContent)).toEqual(["−₹456 Cr", "+₹743 Cr"]);
    expect([...document.querySelectorAll(".fd-fl-tot .fd-fl-nw")].map((e) => e.textContent)).toEqual(["FII +₹1,38,448 Cr", "DII −₹40,657 Cr"]);
    expect(read("components/dashboard/fd/fd.css")).toContain(".fd .fd-fl-nw { white-space: nowrap; }");
    expect(read("components/dashboard/fd/fd.css")).toContain(".fd .fd-fl-big > span {");   // the small run line only, not the figure's own span
  });
});
