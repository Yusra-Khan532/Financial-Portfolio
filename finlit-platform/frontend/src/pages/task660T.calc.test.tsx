// @vitest-environment jsdom
// Task #660 part T, the calculator rows: 19-4 / 19-i1 / 19-i2 (the same help level on SIP and XIRR: the shared (i) on their fields and results),
// 19-g3 (XIRR: a field the calculation cannot use marks the result stale; an unusual yearly rate gets a note), 19-d6 (XIRR: the table of each cash
// flow shows the first 12 rows and "Show all"), 19-6 / 19-ph2 / 19-ph4 (phone sizes, in the page sheets).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: () => undefined }) }));
import { SipCalculator, SIP_HELP } from "./SipCalculator";
import { XirrCalculator, XIRR_HELP, CHECK_ROWS, staleNote } from "./XirrCalculator";

const wrap = (el: React.ReactElement, path: string) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={[path]}>{el}</MemoryRouter>
  </QueryClientProvider>);
const css = (p: string) => readFileSync(resolve(__dirname, "../styles", p), "utf8");
const type = (label: string, v: string) => { const b = screen.getByLabelText(label) as HTMLInputElement; fireEvent.focus(b); fireEvent.change(b, { target: { value: v } }); fireEvent.blur(b); return b; };
const infos = (root: ParentNode = document) => [...root.querySelectorAll("button.info")] as HTMLButtonElement[];

afterEach(() => { cleanup(); localStorage.clear(); });

describe("task #660 T 19-4 / 19-i1: SIP has the shared (i) on its fields and results", () => {
  it("each input and each result figure carries one (i); before the fix the page had none", () => {
    const { container } = wrap(<SipCalculator />, "/sip-calculator");
    const names = infos(container).map((b) => b.getAttribute("aria-label") ?? "");
    expect(names.length).toBeGreaterThanOrEqual(7);
    for (const t of ["Monthly investment", "Expected annual return", "Investment period", "Invested amount", "Wealth gained", "Expected amount", "In today's money"]) expect(names.some((x) => x.includes(t))).toBe(true);
    for (const k of ["step", "years", "ret", "lump"] as const) expect(SIP_HELP[k].length).toBeGreaterThan(20);
    expect(SIP_HELP.step).toMatch(/raise/i);
    // the label stays the input's accessible name
    expect(screen.getByLabelText("Investment period")).toBeTruthy();
  });
  it("19-6 / 19-ph2: on phone the input fills a 44 px box, links get a 44 px tap area and both tables keep their first column", () => {
    const s = css("sip.css");
    expect(s).toMatch(/\.sip-page \.sip-f-h \.sip-box \{ width: 100%; height: var\(--ui-ctl-h\); \}/);
    expect(s).toMatch(/\.sip-page \.sip-link \{[^}]*min-height: var\(--ui-ctl-h\)/);
    expect(s).toMatch(/\.sip-page \.sip-t td:first-child, \.sip-page \.sip-t th:first-child, \.sip-page \.sip-about-tb td:first-child[^{]*\{ position: sticky; left: 0;/);
  });
});

describe("task #660 T 19-4 / 19-i2: XIRR has the shared (i) on its fields, the cash-flow sign and the result", () => {
  it("SIP way: five fields and three result terms carry one (i) each", () => {
    const { container } = wrap(<XirrCalculator />, "/xirr-calculator");
    expect(infos(container.querySelector(".xir-res")!).map((b) => b.getAttribute("aria-label"))).toEqual(
      expect.arrayContaining([expect.stringMatching(/XIRR/), expect.stringMatching(/Weighted average days/), expect.stringMatching(/Absolute return/)]));
    expect(infos(container).length).toBeGreaterThanOrEqual(8);
    expect(XIRR_HELP.sign).toMatch(/^Money you put in is negative, money you take out is positive\./);
    expect(XIRR_HELP.xirr).toMatch(/your yearly return counting each date/);
  });
  it("any cash flows: the sign line under the rows carries the (i), visible at every width (the table head is hidden on phone)", () => {
    const { container } = wrap(<XirrCalculator />, "/xirr-calculator?m=flows&r=2024-01-01i100,2024-06-01o150&v=0&vd=2025-01-01");
    const sign = container.querySelector(".xir-hint.xir-sign")!;
    expect(infos(sign)).toHaveLength(1);
    expect(container.querySelector(".xir-ft thead button.info")).toBeNull();
  });
});

describe("task #660 T 19-g3: XIRR says when the result still uses an older amount", () => {
  it("letters in Monthly instalment: the box says so and the result names the amount it still uses", () => {
    wrap(<XirrCalculator />, "/xirr-calculator");
    const rate = document.querySelector(".xir-rate")!.textContent;
    type("Monthly instalment", "abc");
    expect(screen.getByTestId("xir-stale").textContent).toMatch(/^These results still use ₹[\d,]+ a month: a box above holds an amount outside the range\./);
    expect(document.querySelector(".xir-res")!.classList.contains("xir-stale")).toBe(true);
    expect(document.querySelector(".xir-rate")!.textContent).toBe(rate);
    type("Monthly instalment", "5000");
    expect(screen.queryByTestId("xir-stale")).toBeNull();
  });
  it("a negative or 0 value now, and two bad boxes, are named", () => {
    expect(staleNote({ mode: "sip", sipAmt: 10000, lumpAmt: 0, value: 500000 }, { value: true })).toMatch(/^These results still use a value now of ₹5,00,000:/);
    expect(staleNote({ mode: "sip", sipAmt: 10000, lumpAmt: 0, value: 500000 }, { sipAmt: true, value: true })).toMatch(/^These results still use ₹10,000 a month and a value now of ₹5,00,000: boxes above hold amounts/);
    expect(staleNote({ mode: "lump", sipAmt: 10000, lumpAmt: 0, value: 1 }, { sipAmt: true })).toBeNull();   // a box not on screen does not count
  });
  it("a value now of 99,999,999,999 gives a very large yearly rate: a note says it is unusual", () => {
    wrap(<XirrCalculator />, "/xirr-calculator");
    type("Value now", "99999999999");
    expect(screen.getByTestId("xir-unusual").textContent).toMatch(/^Worth a second look: allowed, but unusual\./);
  });
});

describe("task #660 T 19-d6: the table of each cash flow shows the first rows, then Show all", () => {
  it("a 38-instalment SIP shows 12 rows and 'Show all 39'; the sum still counts every row", () => {
    wrap(<XirrCalculator />, "/xirr-calculator");
    fireEvent.click(screen.getByRole("tab", { name: "Each cash flow" }));
    const pane = document.querySelector(".xir-tpane") as HTMLElement;
    const total = pane.querySelector(".xir-t tfoot td")!.textContent;
    const n = pane.querySelectorAll(".xir-t tbody tr").length;
    expect(n).toBe(CHECK_ROWS);
    const more = within(pane).getByRole("button", { name: /^Show all \d+$/ });
    fireEvent.click(more);
    expect(pane.querySelectorAll(".xir-t tbody tr").length).toBeGreaterThan(CHECK_ROWS);
    expect(pane.querySelector(".xir-t tfoot td")!.textContent).toBe(total);
    expect(within(pane).getByRole("button", { name: `Show the first ${CHECK_ROWS}` }).getAttribute("aria-expanded")).toBe("true");
  });
});

describe("task #660 T 19-ph4: XIRR phone cash-flow rows are two lines", () => {
  it("date and amount share the first line, what happened and remove the second", () => {
    const s = css("xirr.css");
    expect(s).toMatch(/\.xir-ft tr \{ display: grid; grid-template-columns: minmax\(0, 1fr\) minmax\(0, 1fr\);/);
    expect(s).toMatch(/\.xir-ft td:nth-child\(3\) \{ grid-column: 2; grid-row: 1; \}/);
    expect(s).toMatch(/\.xir-ft td:nth-child\(4\) \{ grid-column: 2; grid-row: 2;/);
  });
});
