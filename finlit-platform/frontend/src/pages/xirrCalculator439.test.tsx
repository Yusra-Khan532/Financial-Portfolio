// @vitest-environment jsdom
// Task #439: the XIRR calculator page in the Mutual funds / calculators area: the three ways in (SIP, lump sum, any cash flows), the result card
// laid out like the reference (a name, XIRR with its direction, the value, the weighted average days), a reason for every blank, the check table,
// the SIP calculator's disclaimer drop-down, free with no plan lock, and its place in the menus, the phone tools, the FAQs and the routes.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: () => undefined }) }));
import { XIRR_DISCLAIMER_LEAD, XIRR_DISCLAIMER_REST, XirrCalculator, defaults, flowsOf, fromQuery, toQuery } from "./XirrCalculator";
import { MENU, SIBLINGS } from "../lib/nav";
import { HUBS, TOOL_GROUPS, toolsForPage } from "../lib/mobileNav";
import { PAGE_FAQS } from "../content/pageFaqs";
import { faqForPath } from "../lib/pageFaqs";
import { xirr } from "../lib/xirr";

const page = (q = "") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={["/xirr-calculator" + q]}><XirrCalculator /></MemoryRouter>
  </QueryClientProvider>);
const card = () => document.querySelector(".xir-res") as HTMLElement;
const src = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");

afterEach(() => { cleanup(); localStorage.clear(); });

describe("task #439: the XIRR calculator page", () => {
  it("opens on a monthly SIP example and shows the reference's three figures: XIRR with its direction, the value, the weighted average days", () => {
    page();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("XIRR calculator");
    expect(screen.getAllByRole("tab").slice(0, 3).map((t) => t.textContent)).toEqual(["Monthly SIP", "Lump sum", "Any cash flows"]);
    const r = within(card());
    expect(r.getByText("XIRR")).toBeTruthy();
    expect(r.getByText("Value now")).toBeTruthy();
    expect(r.getByText("Weighted average days")).toBeTruthy();
    expect(card().querySelector(".xir-rate.pos .xir-arr")).toBeTruthy();       // an upward arrow on a positive rate
    expect(card().querySelector(".xir-rate")!.textContent).toMatch(/^\d+\.\d{2}%a year$/);
    expect(card().textContent).toContain("₹4,60,000.00");
  });
  it("the shown rate is the solver's, to 2 decimals, for a link with a known spreadsheet answer", () => {
    // Excel's documentation example, opened by its link: 37.34%
    page("?m=flows&r=2008-01-01i10000,2008-03-01o2750,2008-10-30o4250,2009-02-15o3250,2009-04-01o2750&v=0&vd=2009-04-01");
    expect(card().querySelector(".xir-rate")!.textContent).toBe("37.34%a year");
    expect(card().textContent).toContain("₹0: everything was taken out");
    // the check table: each flow at the first date adds up to zero
    const t = document.querySelector(".xir-t") as HTMLTableElement;
    expect(t.querySelectorAll("tbody tr")).toHaveLength(5);
    expect(t.querySelector("tfoot td")!.textContent).toBe("₹0.00");
    expect(t.textContent).toContain("₹2,610.26");
  });
  it("a loss shows a downward arrow in the loss colour", () => {
    page("?m=lump&la=100000&ld=2024-01-01&v=80000&vd=2025-01-01");
    expect(card().querySelector(".xir-rate.neg .xir-arr")).toBeTruthy();
    expect(card().querySelector(".xir-rate")!.textContent).toBe("−19.95%a year");   // 2024 has 366 days, as in the document's -19.95%
  });
  it("every blank says why: no number when every cash flow goes the same way, with the reason", () => {
    page("?m=lump&la=100000&ld=2024-01-01&v=0&vd=2025-01-01");
    expect(card().querySelector(".xir-rate")!.textContent).toBe("—");
    expect(card().querySelector(".xir-why")!.textContent).toMatch(/No XIRR to show\. Enter at least two cash flows/);
    expect(card().textContent).toContain("Not entered");                        // no value and nothing taken out: a blank with its reason,
    expect(card().textContent).not.toMatch(/−100|everything was taken out/);    // never a −100% loss
    fireEvent.click(screen.getByRole("tab", { name: "Each cash flow" }));
    expect(document.querySelector('.xir-tpane')!.textContent).toMatch(/shows once there is an XIRR/);
    cleanup();
    page("?m=flows&r=2024-01-01i100,2024-06-01i100&v=0&vd=2025-01-01");
    expect(card().querySelector(".xir-rate")!.textContent).toBe("—");
    expect(card().querySelector(".xir-why")!.textContent).toMatch(/No XIRR to show\. Every cash flow goes the same way/);
  });
  it("a value dated before the last instalment is named as the problem, not computed", () => {
    page("?m=sip&a=5000&f=2024-01-05&l=2024-12-05&v=70000&vd=2024-06-30");
    expect(card().querySelector(".xir-why")!.textContent).toMatch(/before the last cash flow/);
  });
  it("under a year it says the rate is annualised and shows the absolute return beside it", () => {
    page("?m=lump&la=10000&ld=2024-03-01&v=10200&vd=2024-03-31");
    expect(card().querySelector(".xir-rate")!.textContent).toBe("27.24%a year");
    expect(card().textContent).toMatch(/Under a year \(30 days\)/);
    expect(card().textContent).toContain("2.00%");
  });
  it("Any cash flows: add, remove and paste rows; a SIP turns into rows to add a withdrawal", async () => {
    page("?m=sip&a=1000&f=2024-01-01&l=2024-12-01&v=13000&vd=2025-01-01");
    expect(card().querySelector(".xir-rate")!.textContent).toBe("15.66%a year");   // the document's 12 SIPs of 1,000 redeemed for 13,000 (15.655%)
    fireEvent.click(screen.getByRole("button", { name: "Add a top-up or a withdrawal" }));
    await waitFor(() => expect(screen.getByRole("tab", { name: "Any cash flows" }).getAttribute("aria-selected")).toBe("true"));
    expect(document.querySelectorAll(".xir-ft tbody tr")).toHaveLength(12);
    expect(card().querySelector(".xir-rate")!.textContent).toBe("15.66%a year");   // the same flows, the same answer
    fireEvent.click(screen.getByRole("button", { name: "Remove cash flow 12" }));
    expect(document.querySelectorAll(".xir-ft tbody tr")).toHaveLength(11);
    fireEvent.click(screen.getByRole("button", { name: "Paste from a spreadsheet" }));
    fireEvent.change(screen.getByLabelText(/One date and one amount per line/), { target: { value: "Date\tAmount\n01-12-2024\t-1,000\nnot a row 5" } });
    fireEvent.click(screen.getByRole("button", { name: "Add these rows" }));
    expect(document.querySelectorAll(".xir-ft tbody tr")).toHaveLength(12);
    expect(document.querySelector(".xir-flows")!.textContent).toMatch(/1 row added; line 3 could not be read/);
    expect(card().querySelector(".xir-rate")!.textContent).toBe("15.66%a year");
  });
  it("About XIRR has the definition, the formula and Excel's worked example, which loads into the calculator", () => {
    page();
    fireEvent.click(screen.getByRole("tab", { name: "About XIRR" }));
    const pane = document.querySelector(".xir-tpane") as HTMLElement;
    expect(pane.textContent).toMatch(/one yearly rate of return/);
    expect(pane.querySelector(".xir-formula")!.textContent).toMatch(/Σ cash flowi ÷ \(1 \+ r\)/);
    expect(pane.querySelector('a[href="/glossary/xirr"]')).toBeTruthy();
    fireEvent.click(within(pane).getByRole("button", { name: "Try this example" }));
    expect(card().querySelector(".xir-rate")!.textContent).toBe("37.34%a year");
    expect(card().querySelector(".xir-res-n")!.textContent).toBe("Excel's example");
  });
  it("the name given shows on the card with its initials, as in the reference", () => {
    page("?m=lump&la=100000&ld=2023-01-01&v=130000&vd=2025-01-01&n=Union%20Flexi%20Cap");
    expect(card().querySelector(".xir-res-n")!.textContent).toBe("Union Flexi Cap");
    expect(card().querySelector(".xir-ini")!.textContent).toBe("UF");
  });
  it("describes, never advises, and has no plan lock (free, as the SIP calculator in goliveData.js)", () => {
    const { container } = page();
    for (const t of screen.getAllByRole("tab")) fireEvent.click(t);
    expect(container.textContent).not.toMatch(/\b(buy|sell|hold|avoid|accumulate|target|best|multibagger|top pick)\b/i);
    expect(container.querySelector(".gate, .plan-gate, [data-gate]")).toBeNull();
    expect(src("pages/XirrCalculator.tsx")).not.toMatch(/<Gate\b|usePlanGate|PLAN_FOR/);
    expect(src("landing/goliveData.js")).toMatch(/"SIP calculator",\s*"Free"/);
  });
  it("the disclaimer is the SIP calculator's drop-down: closed row \"Disclaimer / Information only, not investment advice.\", remembered", async () => {
    page();
    const d = document.querySelector("details.sip-dsc") as HTMLDetailsElement;
    expect(d.open).toBe(false);
    const row = d.querySelector(":scope > summary") as HTMLElement;
    expect(row.querySelector("h2")!.textContent).toBe("Disclaimer");
    expect(row.querySelector(".sip-dsc-l")!.textContent).toBe("Information only, not investment advice.");
    expect(XIRR_DISCLAIMER_LEAD).toBe("Information only, not investment advice.");
    expect(d.querySelector(".sip-dsc-b")!.textContent).toBe(XIRR_DISCLAIMER_REST);
    fireEvent.click(row);
    await waitFor(() => expect(localStorage.getItem("finlit.xirr.disc.guest")).toBe("open"));
    expect(localStorage.getItem("finlit.sip.disc.guest")).toBeNull();   // its own key
  });
});

describe("task #439: state, links and flows", () => {
  it("the address round-trips every way in", () => {
    const d = defaults("2026-11-28");
    expect(d).toMatchObject({ sipFirst: "2023-11-05", sipLast: "2026-11-05", valueDate: "2026-11-28" });
    for (const s of [d, { ...d, mode: "lump" as const }, { ...d, mode: "flows" as const, name: "My fund" }]) {
      const back = fromQuery(new URLSearchParams(toQuery(s)), "2026-11-28");
      expect(flowsOf(back)).toEqual(flowsOf(s));
      expect(back.name).toBe(s.name);
    }
    expect(fromQuery(new URLSearchParams("m=nope&a=-5&f=2024-02-30"), "2026-11-28")).toMatchObject({ mode: "sip", sipAmt: 10_000, sipFirst: "2023-11-05" });
  });
  it("the default SIP example has a real XIRR (37 instalments of ₹10,000, worth ₹4,60,000)", () => {
    const { flows, problem } = flowsOf(defaults("2026-11-28"));
    expect(problem).toBeNull();
    expect(flows).toHaveLength(38);
    const r = xirr(flows);
    expect(r.ok && r.rate > 0.05 && r.rate < 0.25).toBe(true);
  });
});

describe("task #439: where the calculator is (task #484: off every menu, the page still opens by its address)", () => {
  it("task #484: not in the Valuation & SIP calculators menu (desktop menus, Find a page, /tools), nor the menu group's line", () => {
    const calc = MENU.find((g) => g.id === "calc")!;
    expect(calc.items.map((i) => i.to)).not.toContain("/xirr-calculator");
    expect(calc.line).not.toMatch(/XIRR/);
    expect(TOOL_GROUPS.find((g) => g.title === "Valuation & SIP calculators")!.items.map((i) => i.to)).not.toContain("/xirr-calculator");
  });
  it("task #484: no phone shortcut, SIP page tab or Mutual funds quick link offers it; its own page keeps its tabs back to the SIP calculator", () => {
    expect(HUBS.discover.find((c) => c.label === "All tools")!.also).toContain("/xirr-calculator");   // the phone's tab bar still lights "All tools" on the page
    expect(toolsForPage("/funds/120503").map((t) => t.to)).not.toContain("/xirr-calculator");
    expect(toolsForPage("/sip-calculator").map((t) => t.to)).not.toContain("/xirr-calculator");
    expect(toolsForPage("/xirr-calculator").map((t) => t.to)).toEqual(["/sip-calculator", "/funds", "/mf-portfolio"]);
    expect(src("pages/Funds.tsx")).not.toContain('"/xirr-calculator"');
    expect(src("pages/SipCalculator.tsx")).not.toMatch(/<PageTabs/);
    expect(SIBLINGS.fundCalcs.items.map((i) => i.to)).toEqual(["/sip-calculator", "/xirr-calculator"]);
    page();
    const tabs = document.querySelector('nav[aria-label="Mutual fund calculators"]')!;
    expect([...tabs.querySelectorAll("a")].map((a) => [a.textContent, a.getAttribute("aria-current")])).toEqual([["SIP calculator", null], ["XIRR calculator", "page"]]);
  });
  it("its route is lazy-loaded inside the app shell, and its FAQ set is in both copies", () => {
    expect(src("App.tsx")).toMatch(/const XirrCalculator = lazy\(\(\) => import\("\.\/pages\/XirrCalculator"\)/);
    expect(src("App.tsx")).toMatch(/<Route path="xirr-calculator" element={<XirrCalculator \/>} \/>/);
    const f = faqForPath("/xirr-calculator")!;
    expect(f.id).toBe("xirr-calculator");
    expect(f.plan).toBe("Free, no sign-in");
    expect(f.items).toHaveLength(8);
    expect(PAGE_FAQS.findIndex((p) => p.id === "xirr-calculator")).toBe(PAGE_FAQS.findIndex((p) => p.id === "sip-calculator") + 1);
    const json = JSON.parse(readFileSync(resolve(__dirname, "../../../scripts/data/page-faqs.json"), "utf8")) as { id: string; declared: number }[];
    expect(json.find((p) => p.id === "xirr-calculator")!.declared).toBe(8);
    expect(JSON.stringify(f)).not.toMatch(/\b(buy|sell|hold|avoid|target|best)\b/i);
  });
});
