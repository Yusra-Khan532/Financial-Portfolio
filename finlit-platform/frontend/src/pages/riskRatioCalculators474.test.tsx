// @vitest-environment jsdom
// Task #474: the Sharpe and Sortino ratio calculators as two pages in the Valuation & SIP calculators group: the method note's worked example on first
// visit, the conventions stated beside every result, a reason for every blank, prices or NAVs as input, the choices the note lists, the SIP
// calculator's disclaimer drop-down, free with no plan lock, and their place in the menus, the page tabs, /tools, the footer, the phone chips and the FAQs.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: () => undefined }) }));
import { RATIO_DISCLAIMER_LEAD, RATIO_DISCLAIMER_REST, SharpeRatioCalculator, SortinoRatioCalculator, defaults, fromQuery, readRate, toQuery, work } from "./RiskRatioCalculators";
import { NOTE_EXAMPLE } from "../lib/riskRatios";
import { HEADER_MENUS, MENU, SIBLINGS } from "../lib/nav";
import { HUBS, TOOL_GROUPS, toolsForPage } from "../lib/mobileNav";
import { PAGE_FAQS } from "../content/pageFaqs";
import { faqForPath } from "../lib/pageFaqs";

const SHARPE = "/sharpe-ratio-calculator", SORTINO = "/sortino-ratio-calculator";
// task #751 C1: the page opens with an empty Returns box; these checks open it on the note's example through its share link (?d=), the same state as before
const EX = "?d=" + NOTE_EXAMPLE.returnsPct.join(",");
const EXT = NOTE_EXAMPLE.returnsPct.join(", ");
const page = (kind: "sharpe" | "sortino", q = EX) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={[(kind === "sharpe" ? SHARPE : SORTINO) + q]}>{kind === "sharpe" ? <SharpeRatioCalculator /> : <SortinoRatioCalculator />}</MemoryRouter>
  </QueryClientProvider>);
const card = () => document.querySelector(".rrc-res") as HTMLElement;
const value = () => card().querySelector(".rrc-val")!.textContent;
const box = () => screen.getByLabelText(/^(Returns, one per period|Prices \/ NAVs, oldest first)/) as HTMLTextAreaElement;   // task #486: the visible label is "Returns" / "Prices / NAVs"
const rate = () => screen.getByLabelText(/\(annual\)$/) as HTMLInputElement;   // task #486: "Risk-free rate (annual)"
const src = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");

afterEach(() => { cleanup(); localStorage.clear(); });

describe("task #474: the two calculator pages", () => {
  // task #732 (QA Q35): the Sharpe page opens on the note's twelve returns at the fund pages' 6% risk-free rate (independently: excess 0.1382% a month,
  // ratio 0.3021); "Use the worked example" loads the note's 5% and gives its 0.4755
  it("the Sharpe page opens on the note's returns at 6% (0.3021), the worked example gives 0.4755, with the conventions stated beside it", () => {
    page("sharpe");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Sharpe ratio calculator");   // task #487: the title the brief gives
    expect(value()).toBe("0.3021");
    expect(card().querySelector(".rrc-conv")!.textContent).toBe("Worked out with: 12 monthly returns (m = 12) · Risk-free rate 6.00% a year (0.4868% a month) · Sample standard deviation (n − 1) · Simple returns");
    expect(card().textContent).toContain("Sortino ratio on the same returns, with the same rate as the MAR: 0.4546");
    fireEvent.click(screen.getAllByRole("button", { name: "Use the worked example" })[0]);
    expect(value()).toBe("0.4755");
    expect(card().textContent).toContain("a year, from 12 monthly returns");
    expect(card().querySelector(".rrc-conv")!.textContent).toBe("Worked out with: 12 monthly returns (m = 12) · Risk-free rate 5.00% a year (0.4074% a month) · Sample standard deviation (n − 1) · Simple returns");
    expect(card().textContent).toContain("Sortino ratio on the same returns, with the same rate as the MAR: 0.7464");
    expect(card().textContent).toContain("A ratio from fewer than about 30 returns is very noisy");
    expect(card().querySelector(".rrc-band-s.on")!.textContent).toBe("below 1weak");
  });
  it("the Sortino page gives 0.7464 on the same example, and states its MAR and downside convention", () => {
    page("sortino");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Sortino ratio calculator");
    expect(value()).toBe("0.7464");
    expect(card().querySelector(".rrc-conv")!.textContent).toContain("MAR 5.00% a year (0.4074% a month) · Downside deviation over all n periods");
    expect(card().textContent).toContain("Sharpe ratio on the same returns, with the MAR as the risk-free rate: 0.4755");
  });
  it("population (n) gives the higher Sharpe; the note's five returns give 1.084 and 1.212", () => {
    page("sharpe");
    fireEvent.change(box(), { target: { value: "1, -2, 3, 1.5, -0.5" } });
    fireEvent.change(rate(), { target: { value: "0" } });
    expect(value()).toBe("1.0842");
    fireEvent.click(screen.getByRole("button", { name: "Population (n)" }));
    expect(value()).toBe("1.2122");
    expect(card().querySelector(".rrc-conv")!.textContent).toContain("Population standard deviation (n)");
  });
  it("Sortino over only the periods below the MAR is lower", () => {
    page("sortino");
    fireEvent.click(screen.getByRole("button", { name: "Periods below the MAR" }));
    expect(Number(value())).toBeLessThan(0.7464);
    expect(card().querySelector(".rrc-conv")!.textContent).toContain("Downside deviation over the periods below the MAR only");
  });
  it("prices or NAVs are turned into simple returns", () => {
    page("sharpe");
    fireEvent.click(screen.getByRole("tab", { name: "Enter prices / NAVs" }));
    fireEvent.change(box(), { target: { value: "2025-01-01\t100\n2025-01-02\t101\n2025-01-03\t99\n2025-01-06\t102\n2025-01-07\t104" } });
    expect(screen.getByText("5 prices read, giving 4 returns.")).toBeTruthy();
    const rows = [...document.querySelectorAll(".rrc-t tbody tr")].map((r) => r.children[1].textContent);
    expect(rows).toEqual(["1.00%", "−1.98%", "3.03%", "1.96%"]);
  });
  it("every blank says why", () => {
    page("sharpe");
    const why = () => card().querySelector(".rrc-why")!.textContent;
    fireEvent.change(box(), { target: { value: "1, 1, 1, 1" } });
    expect(value()).toBe("—");
    expect(why()).toBe("No Sharpe ratio to show. Every return is the same, so the returns do not vary: the standard deviation is zero and the Sharpe ratio is undefined, not infinite.");
    fireEvent.change(box(), { target: { value: "1.2" } });
    expect(why()).toContain("Enter at least two returns (one is entered)");
    fireEvent.change(box(), { target: { value: "" } });
    expect(why()).toContain("Enter the returns, one per period, oldest first.");
    fireEvent.change(box(), { target: { value: "1, abc, 2" } });
    expect(why()).toContain('One entry is not a number: item 2 ("abc").');
    fireEvent.change(box(), { target: { value: "1, -100, 2" } });
    expect(why()).toContain("Return 2 is −100.00%. A return cannot be −100% or lower");
    fireEvent.change(box(), { target: { value: "100, 101, 99" } });
    expect(document.querySelector(".rrc-warn")!.textContent).toContain('Every value is above 20%, so these may be prices or NAVs');
    fireEvent.change(box(), { target: { value: "1, 2500, 3" } });
    expect(why()).toContain('Return 2 reads 2500%. Returns are read in per cent (1.5 means 1.5%); if these are prices or NAVs, choose "Enter prices / NAVs" above.');
    fireEvent.change(box(), { target: { value: "1, 2, -1" } });
    fireEvent.change(rate(), { target: { value: "" } });
    expect(why()).toBe("No Sharpe ratio to show. Enter the risk-free rate a year; 0 is allowed.");
    expect(screen.getByRole("alert").textContent).toBe("Enter the risk-free rate a year; 0 is allowed.");
    fireEvent.change(rate(), { target: { value: "500" } });
    expect(why()).toContain("Enter a risk-free rate from −20% to 100% a year.");
    cleanup();
    page("sortino");
    fireEvent.change(box(), { target: { value: "1, 2, 3, 1.5" } });
    expect(card().querySelector(".rrc-why")!.textContent).toBe("No Sortino ratio to show. No return is below the MAR, so the downside deviation is zero and the Sortino ratio is undefined, not infinite.");
    fireEvent.click(screen.getByRole("tab", { name: "Enter prices / NAVs" }));
    fireEvent.change(box(), { target: { value: "100\n0\n101" } });
    expect(card().querySelector(".rrc-why")!.textContent).toContain("Price 2 is 0. A price or NAV has to be above zero");
  });
  it("a negative ratio is said in words", () => {
    page("sharpe");
    fireEvent.change(box(), { target: { value: "-1, 0.5, -0.4, 0.2" } });
    expect(value()!.startsWith("−")).toBe(true);
    expect(card().textContent).toContain("The mean return is below the risk-free rate, so the ratio is negative");
  });
  it("the frequency changes m and the stated period", () => {
    page("sharpe");
    fireEvent.click(screen.getByRole("radio", { name: "Daily" }));   // the owner's decision of 3 Dec 2026: buttons (task #486 had a select)
    expect(card().querySelector(".rrc-conv")!.textContent).toContain("12 daily returns (m = 252)");
    expect(card().textContent).toContain("Annualised by × √252");
  });
  it("Use the worked example puts the note's figures back", () => {
    page("sortino");
    fireEvent.change(box(), { target: { value: "1, -3, 2" } });
    fireEvent.click(screen.getByRole("button", { name: "Use the worked example" }));
    expect(value()).toBe("0.7464");
  });
  it("keeps the inputs in the address, so the page tabs carry the same returns to the other ratio", async () => {
    const s = { ...defaults(), text: "1, -2, 3", rate: "6", m: 52 as const, ddof: 0 as const };
    const { q } = toQuery(s);
    expect(q).toEqual({ k: "r", f: "52", y: "6", d: "1,-2,3", sd: "n" });
    expect(fromQuery(new URLSearchParams(q))).toMatchObject({ input: "r", text: "1, -2, 3", m: 52, rate: "6", ddof: 0 });
    page("sharpe", "?" + new URLSearchParams(q).toString());
    const tabs = within(screen.getByRole("navigation", { name: "Risk-adjusted return calculators and related pages" })).getAllByRole("link");   // task #487
    expect(tabs.map((t) => t.textContent)).toEqual(["Sharpe ratio calculator", "Sortino ratio calculator", "Mutual funds", "SIP calculator"]);
    await waitFor(() => expect(tabs[1].getAttribute("href")).toBe("/sortino-ratio-calculator?k=r&f=52&y=6&d=1%2C-2%2C3&sd=n"));
    expect(tabs[0].getAttribute("aria-current")).toBe("page");
  });
  it("work() and readRate() give the same reasons outside the page", () => {
    expect(readRate("abc", "sortino").problem).toBe('The minimum acceptable return (MAR) "abc" is not a number. Enter it in per cent a year, such as 6.');
    expect(work({ ...defaults(), text: "" }, "sharpe").problem).toMatch(/^Enter the returns/);
    const w = work({ ...defaults(), text: EXT }, "sharpe");
    expect(w.result?.ok && Number(w.result.ratio.toFixed(4))).toBe(0.4755);
  });
  it("has the SIP calculator's disclaimer drop-down, closed at first, with its lead visible", () => {
    page("sharpe");
    const d = document.querySelector("details.sip-dsc") as HTMLDetailsElement;
    expect(d.open).toBe(false);
    expect(d.querySelector("summary h2")!.textContent).toBe("Disclaimer");
    expect(d.querySelector(".sip-dsc-l")!.textContent).toBe(RATIO_DISCLAIMER_LEAD);
    expect(d.querySelector(".sip-dsc-b")!.textContent).toBe(RATIO_DISCLAIMER_REST);
    expect(RATIO_DISCLAIMER_LEAD).toBe("Information only, not investment advice.");
  });
  it("describes, never advises", () => {
    for (const kind of ["sharpe", "sortino"] as const) {
      page(kind);
      const text = document.body.textContent!;
      expect(text).not.toMatch(/\b(buy|sell|hold|reduce|avoid|accumulate|target|best|multibagger|top pick|recommend\w*|you should)\b/i);
      cleanup();
    }
    for (const it of MENU.find((g) => g.id === "calc")!.items.filter((i) => i.to === SHARPE || i.to === SORTINO)) expect(it.label + " " + it.sub).not.toMatch(/\b(buy|sell|hold|target|best|recommend\w*)\b/i);
    for (const id of ["sharpe-ratio-calculator", "sortino-ratio-calculator"]) {
      const f = PAGE_FAQS.find((x) => x.id === id)!;
      expect(JSON.stringify(f)).not.toMatch(/\b(buy|sell|hold|target|best|recommend\w*)\b/i);
    }
  });
});

describe("task #474: where the two calculators are listed", () => {
  it("in the Valuation & SIP calculators menu group, free (no Gold tag), with the New tag", () => {
    const calc = MENU.find((g) => g.id === "calc")!;
    expect(calc.title).toBe("Valuation & SIP calculators");
    const items = calc.items.filter((i) => i.to === SHARPE || i.to === SORTINO);
    expect(items.map((i) => i.label)).toEqual(["Sharpe ratio calculator", "Sortino ratio calculator"]);
    expect(items.every((i) => !i.gold && i.added === "2026-11-29")).toBe(true);   // task #542 item 17: New for 14 days from the day added
  });
  it("on /tools (built from the same groups), in the footer's Research column, and under the All tools chip", () => {
    const tools = TOOL_GROUPS.find((g) => g.title === "Valuation & SIP calculators")!.items.map((i) => i.to);
    expect(tools).toEqual(expect.arrayContaining([SHARPE, SORTINO]));
    const research = HEADER_MENUS.find((m) => m.id === "research")!.cols.flat().flatMap((g) => g.items.map((i) => i.to));
    expect(research).toEqual(expect.arrayContaining([SHARPE, SORTINO]));
    // the footer's Research column is that section (task #553: the header's Research menu); task #725 (changes 40 and 54): its calculators and tools
    // (these two included) are its second column, "Tools and calculators"
    expect(src("components/Layout.tsx")).toMatch(/\{ title: "Tools and calculators", items: once\(pick\("research"\)\)\.filter\(\(it\) => TOOL\.test\(it\.label\)\) \}/);
    const TOOL = /calculator|Reverse valuation|Chart builder|Correlation charts|Compare companies/i;
    expect(HEADER_MENUS.find((m) => m.id === "research")!.cols.flat().flatMap((g) => g.items).filter((i) => [SHARPE, SORTINO].includes(i.to)).every((i) => TOOL.test(i.label))).toBe(true);
    const all = HUBS.discover.find((c) => c.to === "/tools")!;
    expect(all.also).toEqual(expect.arrayContaining([SHARPE, SORTINO]));
  });
  it("as page tabs of each other, and in the phone's tools button", () => {
    expect(SIBLINGS.riskRatios.items.map((i) => i.to)).toEqual([SHARPE, SORTINO]);
    expect(toolsForPage(SHARPE).map((t) => t.to)).toEqual([SORTINO, "/funds/compare", "/sip-calculator"]);
    expect(toolsForPage(SORTINO).map((t) => t.to)).toEqual([SHARPE, "/funds/compare", "/sip-calculator"]);
  });
  it("routed in App.tsx, each with its FAQ set, free with no sign-in", () => {
    const app = src("App.tsx");
    expect(app).toContain('<Route path="sharpe-ratio-calculator" element={<SharpeRatioCalculator />} />');
    expect(app).toContain('<Route path="sortino-ratio-calculator" element={<SortinoRatioCalculator />} />');
    for (const [path, id] of [[SHARPE, "sharpe-ratio-calculator"], [SORTINO, "sortino-ratio-calculator"]]) {
      const f = faqForPath(path)!;
      expect(f.id).toBe(id);
      expect(f.plan).toBe("Free, no sign-in");
      expect(f.section).toBe("Investment calculators");
      expect(f.items).toHaveLength(6);
    }
  });
  it("no plan lock on the pages: the header says Free", () => {
    page("sharpe");
    expect(document.querySelector(".rrc-page")!.textContent).not.toMatch(/Unlock|Upgrade to/);
    expect(src("pages/RiskRatioCalculators.tsx")).toContain('<PageHeader wrap plan="free"');
  });
});
