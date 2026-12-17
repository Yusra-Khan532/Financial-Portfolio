// @vitest-environment jsdom
// Task #660 part R, FII & DII flows (/fii-dii): rows 22-3 (₹ Cr everywhere), 22-i1..22-i4 (the shared i on FII / FPI, DII, NSE provisional vs NSDL and
// Net / Combined / per session), 22-cr2 (the selected range is black, the site's --ui-on-bg), 22-cr3 (a range that gives the same chart as a shorter one
// is switched off), 22-4 (the Latest session box is not stretched), 22-5 / 22-ph3 (phone: lower sections folded, 44 px range buttons), 22-ph1 (24 px day
// cells in one sideways strip) and 22-ph2 (the first column of the wide tables stays put when swiping).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FlowDay, Flows } from "../lib/flows";
import { RANGES, rangeRows, sameAsShorter } from "../lib/flowsMath";
import { InfoProvider } from "../components/Info";
import sample from "../lib/fixtures/flows.sample.json";

const st = vi.hoisted(() => ({ data: null as unknown }));
vi.mock("../lib/flows", async (orig) => ({ ...(await orig<typeof import("../lib/flows")>()), useFlows: () => ({ data: st.data, isLoading: false, isError: false, error: null }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "basic" }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { FiiDiiPage } from "./FiiDii";

const css = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
const base = sample as unknown as Flows;
/** 136 weekday sessions from 29 May 2026, the live shape on 17 Dec 2026 (so 5Y and MAX hold every session, the same as 1Y). */
function series(n = 136): FlowDay[] {
  const out: FlowDay[] = []; let t = Date.UTC(2026, 4, 29);
  while (out.length < n) {
    const dt = new Date(t); t += 864e5;
    if (dt.getUTCDay() === 0 || dt.getUTCDay() === 6) continue;
    out.push({ d: dt.toISOString().slice(0, 10), fii: { buy: 100, sell: 110, net: -10 }, dii: { buy: 90, sell: 80, net: 10 } });
  }
  return out;
}
const days = series(), last = days[days.length - 1].d;
const payload = (): Flows => ({
  ...base, today: last, days, index: null, correlation: null, periods: [], monthly: [], yearly: [],
  latest: { d: last, fii: days[days.length - 1].fii, dii: days[days.length - 1].dii, combinedNet: 0, fiiShareOfSelling: null, mood: "Balanced" },
  streaks: { fii: null, dii: null }, last30: { fii: -300, dii: 300, days: 30 },
  coverage: { from: days[0].d, to: last, sessions: days.length, diiSessions: days.length, diiFrom: days[0].d, diiPublishedFrom: days[0].d, diiReason: undefined },
});
beforeEach(() => { st.data = payload(); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(cleanup);
const open = (path = "/fii-dii") => render(<MemoryRouter initialEntries={[path]}><InfoProvider><FiiDiiPage /></InfoProvider></MemoryRouter>);

describe("task #660 R: FII & DII flows", () => {
  it("22-cr3: sameAsShorter marks every range after the first one that already holds every session", () => {
    expect([...sameAsShorter(days)]).toEqual(["5Y", "MAX"]);
    expect(rangeRows(days, "1Y")).toHaveLength(days.length);
    expect([...sameAsShorter([])]).toEqual([]);
    // ten years of sessions: only MAX can repeat 5Y when the data is longer than five years; with 6 years, nothing is the same
    const long: FlowDay[] = []; for (let t = Date.UTC(2020, 0, 1); t < Date.UTC(2026, 11, 17); t += 864e5) long.push({ d: new Date(t).toISOString().slice(0, 10), fii: { buy: null, sell: null, net: 1 }, dii: null });
    expect([...sameAsShorter(long)]).toEqual([]);
    expect(RANGES.map((r) => r[0])).toEqual(["1M", "3M", "6M", "1Y", "5Y", "MAX"]);
  });
  it("22-cr3: 5Y and MAX are switched off and say why; the chart shows 1Y", () => {
    open();
    const seg = screen.getByRole("radiogroup", { name: "Range" });
    const b = (k: string) => within(seg).getByRole("radio", { name: k }) as HTMLButtonElement;
    expect(b("5Y").disabled).toBe(true); expect(b("MAX").disabled).toBe(true); expect(b("1Y").disabled).toBe(false);
    expect(b("MAX").title).toMatch(/^Data starts .*2026: the same chart as 1Y$/);
    expect(b("1Y").getAttribute("aria-checked")).toBe("true");
  });
  it("22-i1..22-i4: the shared i (button.info) on FII / FPI, DII, Net combined and NSE provisional vs NSDL, opening the row's words", () => {
    open();
    const names = [...document.querySelectorAll("button.info")].map((x) => x.getAttribute("aria-label"));
    for (const n of ["What is FII / FPI?", "What is DII?", "What is Net, Combined and per session?", "What is NSE provisional vs NSDL?"]) expect(names, n).toContain(n);
    fireEvent.click(screen.getAllByRole("button", { name: "What is NSE provisional vs NSDL?" })[0]);
    expect(screen.getByRole("tooltip").textContent).toContain("NSE publishes same-day provisional figures; NSDL confirms them next working day.");
    fireEvent.click(screen.getAllByRole("button", { name: "What is DII?" })[0]);
    expect(screen.getByRole("tooltip").textContent).toContain("Indian institutions: mutual funds, insurers, banks, pension funds.");
  });
  it("22-3: the page says ₹ Cr, never crore, in what it shows", () => {
    open();
    // the words a screen reader speaks may say "rupees crore"; what is drawn says Cr
    const shown = [...document.querySelectorAll("main, body")][0].cloneNode(true) as HTMLElement;
    shown.querySelectorAll(".sr-only, [aria-hidden=true], svg, caption").forEach((x) => x.remove());
    expect(shown.textContent).not.toMatch(/crore/i);
    expect(shown.textContent).toContain("₹ Cr");
    expect(css("content/pageFaqs.ts")).not.toMatch(/on a trading day, in ₹ crore|k is thousand crore/);
  });
  it("22-5 / 22-ph3: the lower sections fold with a Show / Hide button (shown on a phone only); a link to a section opens it", () => {
    open();
    const f = document.getElementById("flows-monthly")!;
    expect(f.className).toContain("fl-shut");
    const btn = within(f).getByRole("button", { name: "Show" });
    expect(btn.getAttribute("aria-expanded")).toBe("false"); expect(btn.getAttribute("aria-controls")).toBe("flows-monthly");
    fireEvent.click(btn);
    expect(f.className).not.toContain("fl-shut"); expect(btn.textContent).toBe("Hide");
    cleanup(); open("/fii-dii#table");
    expect(document.getElementById("table")!.className).not.toContain("fl-shut");
    const c = css("styles/flows.css");
    expect(c).toMatch(/\.fl-fold \{ display: none;/);
    expect(c).toMatch(/@media \(max-width: 640px\) \{[^@]*\.fl-panel\.fl-shut > :not\(\.fl-ph\) \{ display: none; \}/);
    expect(c).toMatch(/\.fl-seg button, \.fl-tog \{ min-height: var\(--ui-ctl-h, 44px\); \}/);
  });
  it("22-cr2: the selected range button is the site's selected colour (black in light), not the cream card colour", () => {
    expect(css("styles/flows.css")).toMatch(/\.fl-seg button\.on \{ background: var\(--ui-on-bg\); color: var\(--ui-on-fg\);/);
  });
  it("22-4: the Latest session box keeps its own height beside a taller neighbour", () => {
    expect(css("styles/flows.css")).toMatch(/\.fl-top \{[^}]*align-items: start;/);
  });
  it("22-ph1 / 22-ph2: phone day cells are 24 px in one strip that scrolls sideways; the first column of the flow tables is pinned", () => {
    const c = css("styles/flows.css");
    expect(c).toMatch(/\.fl-cal:not\(\.fit\) \.fl-cal-in \{ min-width: calc\(34px \+ var\(--fl-wk, 27\) \* 27px - 3px\) !important; \}/);
    expect(c).toMatch(/\.fl-tw \.fl-t th:first-child, \.fl-tw \.fl-t td:first-child \{ position: sticky; left: 0;/);
    open("/fii-dii#calendar");
    const inner = document.querySelector(".fl-cal-in") as HTMLElement;
    expect(inner.style.getPropertyValue("--fl-wk")).toMatch(/^\d+$/);
  });
});
