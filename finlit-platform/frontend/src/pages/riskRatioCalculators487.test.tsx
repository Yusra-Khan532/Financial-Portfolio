// @vitest-environment jsdom
// Task #487: the team's redesign brief for the Sortino ratio calculator ("do the same for sharpe calculator too"). One test per point that code can prove:
// the "Understanding the ..." guide (two parts, icons, six numbered steps, open the first time and remembered, "Learn the formula"), the header's four
// related pages as navigation buttons, the sticky section bar (Calculator, Results, Period-wise breakdown, Methodology, FAQ), the input groups (paste from
// the clipboard, the periods read, inline validation, the MAR shown as annual and per period), the results in the brief's order (ratio, what it means,
// the key risk figure, the supporting figures) with colour by sign, the brief's tooltip words, the period table with the periods below the MAR marked and
// a legend, the methodology cards, and the questions placed inside the page. The maths is untouched: the method note's 0.7464 and 0.4755 still show.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const toast = vi.fn();
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast }) }));
import { SECTIONS, SharpeRatioCalculator, SortinoRatioCalculator, TIPS, defaults, fromQuery, meaning, seriesProblem, toQuery, work } from "./RiskRatioCalculators";
import { NOTE_EXAMPLE } from "../lib/riskRatios";
import { PageFaqs } from "../components/PageFaqs";
import { SectionNav } from "../components/SectionNav";

const SHARPE = "/sharpe-ratio-calculator", SORTINO = "/sortino-ratio-calculator";
// task #751 C1: the page opens with an empty Returns box; these checks open it on the note's example through its share link (?d=), the same state as before
const EX = "?d=" + NOTE_EXAMPLE.returnsPct.join(",");
const EXT = NOTE_EXAMPLE.returnsPct.join(", ");
const page = (kind: "sharpe" | "sortino", q = EX) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={[(kind === "sharpe" ? SHARPE : SORTINO) + q]}>{kind === "sharpe" ? <SharpeRatioCalculator /> : <SortinoRatioCalculator />}</MemoryRouter>
  </QueryClientProvider>);
const res = () => document.querySelector(".rrc-res") as HTMLElement;
const box = () => screen.getByLabelText(/^(Returns, one per period|Prices \/ NAVs, oldest first)/) as HTMLTextAreaElement;
const rate = () => screen.getByLabelText(/\(annual\)$/) as HTMLInputElement;
const guide = () => document.querySelector(".rrc-guide") as HTMLElement;
const css = readFileSync(resolve(__dirname, "../styles/risk-ratios.css"), "utf8");

// task #732 (QA report, guided tour): the guide is closed the first time now that the tour exists; these tests read it open, as a member who opened it
beforeEach(() => { window.scrollTo = vi.fn() as never; toast.mockReset(); localStorage.setItem("finlit.ratios.guide.guest", "open"); });
afterEach(() => { cleanup(); localStorage.clear(); vi.restoreAllMocks(); });

describe("task #487 section 2: Understanding the Sortino ratio", () => {
  it("sits directly under the page introduction (and its section bar), above the calculator, with the brief's heading", () => {
    page("sortino");
    const g = guide();
    expect(within(g).getByRole("heading", { level: 2 }).textContent).toBe("Understanding the Sortino ratio");
    const order = [document.querySelector(".ph"), document.querySelector(".rrc-wrap > nav"), g, document.querySelector('[data-snav="calc"]')];
    for (let i = 1; i < order.length; i++) expect(order[i - 1]!.compareDocumentPosition(order[i]!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
  it("has two clearly separated parts: What it is (five points, each with a small icon) and How to use it (six numbered steps)", () => {
    page("sortino");
    const cols = guide().querySelectorAll(".rrc-guide-c");
    expect(cols).toHaveLength(2);
    expect(cols[0].querySelector("h3")!.textContent).toBe("What it is");
    expect(cols[1].querySelector("h3")!.textContent).toBe("How to use it");
    const what = [...cols[0].querySelectorAll("li")];
    expect(what.map((l) => l.querySelector("b")!.textContent)).toEqual(["What it measures.", "Why downside risk matters.", "How it differs from the Sharpe ratio.", "What the MAR means.", "Reading the result."]);
    for (const l of what) expect(l.querySelector(".rrc-what-ic svg")).toBeTruthy();
    const steps = [...cols[1].querySelectorAll("ol.rrc-steps > li")];
    expect(steps.map((l) => l.querySelector(".rrc-step-n")!.textContent)).toEqual(["1", "2", "3", "4", "5", "6"]);
    expect(steps.map((l) => l.querySelector("p")!.textContent)).toEqual([
      "Enter your investment returns or paste a series of returns (or prices and NAVs).",
      "Select the return frequency: Monthly, Weekly or Daily.",
      "Enter your Minimum Acceptable Return (MAR), as a yearly figure.",
      "Choose the downside deviation calculation method: all periods, or only the periods below the MAR (under Advanced options).",
      "Review the Sortino ratio and the supporting metrics beside it.",
      "Inspect individual periods to understand which returns contribute to downside risk.",
    ]);
  });
  it("explains what it measures, why downside matters, how it differs from Sharpe, what the MAR means and how to read it, with (i) on the technical terms", () => {
    page("sortino");
    const t = guide().textContent!;
    expect(t).toMatch(/for each unit of downside risk/);
    expect(t).toMatch(/only the periods that fall below the minimum count/);
    expect(t).toMatch(/divides by all volatility, up and down\. The Sortino ratio divides only by the downside part/);
    expect(t).toMatch(/least return you would accept, for example 5% a year\. Any period that earns less counts as downside/);
    expect(t).toMatch(/Higher means more excess return for each unit of downside; near zero or negative means little or none/);
    const tips = within(guide()).getAllByRole("button", { name: /^What is / }).map((b) => b.getAttribute("aria-label"));
    // task #660 T (19-if2) changed this: "downside risk" is plain in the guide; Downside deviation keeps its one (i), on the result
    expect(tips).toEqual(["What is Sharpe ratio?", "What is MAR?"]);
  });
  it("is closed the first time (task #732: the tour explains the page now), opens with Show guide, collapses with Hide guide, and stays as the visitor left it", () => {
    localStorage.removeItem("finlit.ratios.guide.guest");
    page("sortino");
    expect(guide().querySelector(".rrc-guide-b")).toBeNull();
    fireEvent.click(within(guide()).getByRole("button", { name: /Show guide/ }));
    const tg = within(guide()).getByRole("button", { name: /Hide guide/ });
    expect(tg.getAttribute("aria-expanded")).toBe("true");
    expect(guide().querySelector(".rrc-guide-b")).toBeTruthy();
    fireEvent.click(tg);
    expect(guide().querySelector(".rrc-guide-b")).toBeNull();
    expect(within(guide()).getByRole("button", { name: /Show guide/ }).getAttribute("aria-expanded")).toBe("false");
    expect(localStorage.getItem("finlit.ratios.guide.guest")).toBe("closed");
    cleanup();
    page("sortino");
    expect(guide().querySelector(".rrc-guide-b")).toBeNull();   // remembered
  });
  it("has a Learn the formula link that opens the formula card and scrolls to it", () => {
    page("sortino");
    const f = document.getElementById("rrc-m-formula") as HTMLDetailsElement;
    f.open = false;
    fireEvent.click(within(guide()).getByRole("link", { name: "Learn the formula" }));
    expect(f.open).toBe(true);
    expect(window.scrollTo).toHaveBeenCalled();
  });
  it("two columns on a computer, one on a phone (720px and under), and not a huge block: the body is one grid of two parts", () => {
    expect(css).toMatch(/\.rrc-guide-b \{ display: grid; grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);/);
    expect(css).toMatch(/@media \(max-width: 720px\) \{[\s\S]*\.rrc-grid, \.rrc-guide-b \{ grid-template-columns: minmax\(0, 1fr\); \}/);
  });
});

describe("task #487 section 3: the header", () => {
  it("the brief's title and description; the four related pages are navigation buttons, the page you are on marked, the inputs carried to the other ratio", () => {
    page("sortino", "?k=r&f=12&y=5&d=1,-2,3");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Sortino ratio calculator");
    expect(document.querySelector(".ph-desc")!.textContent).toBe("Measure how much return an investment generates for each unit of downside risk.");
    const nav = screen.getByRole("navigation", { name: "Risk-adjusted return calculators and related pages" });
    const links = within(nav).getAllByRole("link");
    expect(links.map((l) => l.textContent)).toEqual(["Sharpe ratio calculator", "Sortino ratio calculator", "Mutual funds", "SIP calculator"]);
    for (const l of links) { expect(l.className).toMatch(/ui-btn/); expect(l.querySelector("svg")).toBeTruthy(); }
    expect(links[1].getAttribute("aria-current")).toBe("page");
    expect(links[0].getAttribute("href")).toMatch(/^\/sharpe-ratio-calculator\?k=r&f=12&y=5&d=1%2C-2%2C3/);
    expect(links[2].getAttribute("href")).toBe("/funds");
    expect(links[3].getAttribute("href")).toBe("/sip-calculator");
    expect(document.querySelector(".ph-learn")).toBeNull();   // the old "Learn more" duplicated the FAQ button of the section bar
  });
});

describe("task #487 section 7: the sticky section bar", () => {
  it("has Calculator, Results, Period-wise breakdown, Methodology and FAQ, each with a section on the page", () => {
    page("sortino");
    const bar = document.querySelector(".rrc-wrap > nav") as HTMLElement;
    const names = within(bar).getAllByRole("button").filter((b) => !b.classList.contains("info")).map((b) => b.textContent);
    expect(names).toEqual(["Calculator", "Results", "Period-wise breakdown", "Methodology", "FAQ"]);
    for (const n of SECTIONS("sortino")) expect(document.querySelector(`.rrc-page [data-snav="${n.id}"]`), n.id).toBeTruthy();
    expect(document.querySelector('[data-snav="faq"] #faq')).toBeTruthy();   // the page's questions, inside the page
  });
  it("a click scrolls to the section and marks it", () => {
    page("sortino");
    const b = screen.getByRole("button", { name: "Methodology" });
    fireEvent.click(b);
    expect(window.scrollTo).toHaveBeenCalled();
    expect(b.getAttribute("aria-current")).toBe("true");
  });
  it("Results sits beside Calculator on a wide screen: scrolling marks Calculator, a click on Results marks Results", async () => {
    const tops: Record<string, number> = { calc: 100, results: 140, far: 3000 };
    Object.defineProperty(document.documentElement, "scrollHeight", { configurable: true, value: 99999 });   // not at the end of the page
    render(<div className="pg"><SectionNav scope=".pg" items={[
      { id: "calc", label: "Calculator", about: "Inputs" }, { id: "results", label: "Results", about: "Result", beside: "calc" },
      { id: "far", label: "Far", about: "Far away" }, { id: "far2", label: "Far 2", about: "Far away too" }]} />
      {["calc", "results", "far", "far2"].map((id) => <section key={id} data-snav={id} ref={(el) => { if (el) el.getBoundingClientRect = () => ({ top: tops[id] ?? 4000 } as DOMRect); }} />)}
    </div>);
    await act(async () => { window.dispatchEvent(new Event("resize")); await new Promise((r) => setTimeout(r, 50)); });
    expect(screen.getByRole("button", { name: "Calculator" }).getAttribute("aria-current")).toBe("true");   // both in view, level: Calculator
    fireEvent.click(screen.getByRole("button", { name: "Results" }));
    await act(async () => { await new Promise((r) => setTimeout(r, 50)); });
    expect(screen.getByRole("button", { name: "Results" }).getAttribute("aria-current")).toBe("true");
    Object.defineProperty(document.documentElement, "scrollHeight", { configurable: true, value: 0 });
  });
  it("scrolls sideways on a narrow screen and sticks under the phone header and its hub chips", () => {
    const nav = readFileSync(resolve(__dirname, "../styles/section-nav.css"), "utf8");
    expect(nav).toMatch(/\.jumpbar-row \{ display: flex; gap: 2px; overflow-x: auto;/);
    expect(css).toMatch(/:root:has\(\.ma-hub\) \.rrc-wrap > nav \{ top: calc\(107px/);
  });
});

describe("task #487 section 4: the inputs (task #486's input card, kept as the team drew it, with this brief's additions)", () => {
  it("Returns (%) / Prices or NAVs as one switch, the accepted formats behind the Returns (i), a sample placeholder, and the periods read", () => {
    page("sortino");
    expect(within(document.querySelector(".rrc-modes") as HTMLElement).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Enter returns (%)", "Enter prices / NAVs"]);
    expect(box().placeholder).toBe("Enter returns (%) separated by commas, e.g. 1.5, -2, 3 (+ and - allowed)");   // task #751 C1: the hint replaced the sample placeholder
    expect(screen.getByRole("button", { name: "What is Returns?" })).toBeTruthy();
    expect(screen.getByText("12 returns read.")).toBeTruthy();
    expect(within(screen.getByRole("radiogroup", { name: "Frequency" })).getAllByRole("radio").map((o) => o.textContent)).toEqual(["Monthly", "Weekly", "Daily"]);
    expect(document.querySelector(".rrc-grid .rrc-f-msg")!.textContent).toBe("12 periods a year: each value is one month's return.");
  });
  it("Paste from the clipboard fills the box and says how many values it read, and says why when the browser does not allow it", async () => {
    page("sortino");
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { readText: vi.fn().mockResolvedValue("1\n2\n-3"), writeText: vi.fn().mockResolvedValue(undefined) } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Paste returns from the clipboard" })); });
    expect(box().value).toBe("1\n2\n-3");
    expect(toast).toHaveBeenLastCalledWith("Pasted from the clipboard: 3 returns read.");
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { readText: vi.fn().mockRejectedValue(new Error("denied")) } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Paste returns from the clipboard" })); });
    expect(toast.mock.lastCall![0]).toMatch(/^The browser did not allow reading the clipboard/);
  });
  it("a problem with the series is said under the box as well as in the results; an empty box only asks for returns", () => {
    page("sortino");
    fireEvent.change(box(), { target: { value: "1, abc, 2" } });
    expect(box().getAttribute("aria-invalid")).toBe("true");
    expect(document.querySelector(".rrc-in .rrc-err")!.textContent).toContain('One entry is not a number: item 2 ("abc")');
    fireEvent.change(box(), { target: { value: "" } });
    expect(box().getAttribute("aria-invalid")).toBeNull();
    expect(res().querySelector(".rrc-why")!.textContent).toContain("Enter the returns");
    // a fact of the data (no return below the MAR) is not an input error
    const s = { ...defaults(), text: "1, 2, 3" };
    expect(seriesProblem(s, work(s, "sortino"), "sortino")).toBeNull();
  });
  it("the MAR is labelled as annual, has its (i), keeps the 0% and 6% quick values, and shows the rate a period it becomes", () => {
    page("sortino");
    expect(rate().value).toBe("5");
    expect(screen.getByRole("button", { name: "What is Minimum acceptable return (MAR) (annual)?" })).toBeTruthy();
    expect(within(document.querySelector(".rrc-adv .rrc-quick") as HTMLElement).getAllByRole("button").map((b) => b.textContent)).toEqual(["0%", "6%"]);
    expect(document.querySelector(".rrc-conv-line")!.textContent).toBe("An annual figure. Used as 0.4074% a month, as (1 + MAR)1/12 − 1.");
    fireEvent.click(screen.getByRole("radio", { name: "Weekly" }));
    expect(document.querySelector(".rrc-conv-line")!.textContent).toMatch(/Used as 0\.0939% a week, as \(1 \+ MAR\)1\/52 − 1\./);
  });
  it("the two downside methods are explained by their own (i)", () => {
    page("sortino");
    const row = document.querySelector(".rrc-optrow") as HTMLElement;
    expect(within(row).getAllByRole("button", { name: /^What is / }).map((b) => b.getAttribute("aria-label"))).toEqual(["What is All periods?", "What is Dividing by the periods below the MAR?"]);   // task #660 T (19-if2): named for the method, apart from the count of periods below the MAR on the result
    expect(TIPS.all.what).toMatch(/every period \(n\)/);
    expect(TIPS.belowOnly.what).toMatch(/larger downside deviation, which pulls the ratio towards zero: lower when the ratio is above zero, higher \(less negative\) when it is below/);
  });
  it("Calculate is the one main button; the secondary actions are folded under Advanced options; each works", async () => {
    page("sortino");
    expect(screen.getByRole("button", { name: /Calculate Sortino ratio/ }).className).toMatch(/ui-btn--primary/);
    const adv = document.querySelector(".rrc-adv") as HTMLElement;
    const acts = adv.querySelector(".rrc-acts") as HTMLElement;
    expect(within(acts).getAllByRole("button").map((b) => b.textContent)).toEqual(["Use the worked example", "Copy link", "Download CSV"]);
    for (const b of within(acts).getAllByRole("button")) expect(b.className).toMatch(/ui-btn--secondary ui-btn--sm/);
    const url = vi.fn(() => "blob:x"); URL.createObjectURL = url as never; URL.revokeObjectURL = vi.fn() as never;
    fireEvent.click(within(acts).getByRole("button", { name: "Download CSV" }));
    expect(url).toHaveBeenCalled();
    const write = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: write } });
    await act(async () => { fireEvent.click(within(acts).getByRole("button", { name: "Copy link" })); });
    expect(write.mock.calls[0][0]).toMatch(/\?k=r&f=12&y=5&d=1%2C-2/);   // the address of the page in the browser, with the inputs
    fireEvent.click(screen.getByRole("button", { name: /^Clear$/ }));
    expect(box().value).toBe("");
    fireEvent.click(within(acts).getByRole("button", { name: "Use the worked example" }));
    expect(res().querySelector(".rrc-val")!.textContent).toBe("0.7464");
    fireEvent.click(screen.getByRole("button", { name: /Calculate Sortino ratio/ }));
    expect(window.scrollTo).toHaveBeenCalled();   // to the results, under the section bar
    expect(toast).not.toHaveBeenCalledWith("Sortino ratio: 0.7464 a year.");   // task #732 (Q36): no toast over the next section; the live region says it once
    expect(document.querySelector(".rrc-go")!.previousElementSibling!.textContent).toBe("Sortino ratio: 0.7464 a year.");
  });
});

describe("task #487 sections 4 and 5: the results", () => {
  it("in the brief's order: the ratio, what it means, the downside deviation (the key risk figure), then the supporting figures", () => {
    page("sortino");
    const order = [".rrc-val", ".rrc-means", ".rrc-m-card.key", ".rrc-m-card:not(.key)"].map((q) => res().querySelector(q)!);
    for (let i = 1; i < order.length; i++) expect(order[i - 1].compareDocumentPosition(order[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(res().querySelector(".rrc-m-card.key")!.textContent).toContain("Downside deviation a month");
    expect(res().querySelector(".rrc-m-card.key")!.textContent).toContain("1.0099%");
    // task #660 T (19-if2): the MAR card has no (i) of its own (the rate's input carries it), so its label is plain text
    const labels = [...res().querySelectorAll(".rrc-m-card dt")].map((d) => (d.querySelector(".rrc-term")?.firstChild ?? d).textContent);
    expect(labels).toEqual(["Downside deviation a month", "Mean return a month", "MAR a month", "Mean excess", "Ratio a month", "Below the MAR"]);
  });
  it("says what the result means, from the figures already worked out", () => {
    page("sortino");
    expect(res().querySelector(".rrc-means p")!.textContent).toBe("On average the returns beat the MAR by 0.2176% a month. Annualised, that is about 0.75 of excess return for every 1.00 of downside deviation. 4 of 12 months fell below the MAR; only those add to the downside deviation.");
    const w = work({ ...defaults(), text: "-1, 0.5, -0.4, 0.2" }, "sortino");
    expect(w.result?.ok && meaning("sortino", w.result)).toMatch(/^The mean return is below the MAR, so the ratio is negative: over this period the returns did not cover the MAR\. On average they fell short of it by /);
  });
  it("colour: green for a positive ratio and mean, red for a negative one, amber for the periods below the MAR, neutral for the rest; not green on every card", () => {
    page("sortino");
    expect(res().querySelector(".rrc-val")!.className).toContain("pos");
    const dd = [...res().querySelectorAll(".rrc-m-card > dd:not(.rrc-m-sub)")].map((d) => d.className);
    expect(dd).toEqual(["", "pos", "", "pos", "", "warn"]);
    fireEvent.change(box(), { target: { value: "-1, 0.5, -0.4, 0.2" } });
    expect(res().querySelector(".rrc-val")!.className).toContain("neg");
  });
  it("keeps the rule-of-thumb bands as conventions, not rules, and the Sharpe ratio on the same returns with a link", () => {
    page("sortino");
    expect(res().querySelector(".rrc-band-s.on")!.textContent).toBe("below 1weak");
    expect(res().textContent).toContain("These are conventions, not standards");
    expect(within(res()).getByRole("link", { name: /Open the Sharpe ratio calculator/ })).toBeTruthy();
  });
  it("the result stays next to the inputs: beside them on a computer (the input card stays in view), straight under them once they stack", () => {
    page("sortino");
    expect(document.querySelector(".rrc-in")!.nextElementSibling).toBe(res());
    expect(css).toMatch(/\.rrc-main \{ display: grid; grid-template-columns: minmax\(0, 56fr\) minmax\(0, 44fr\);/);
    expect(css).toMatch(/@media \(min-width: 1101px\) and \(min-height: 700px\) \{ \.rrc-page \.rrc-main > \.rrc-in \{ position: sticky; top: 126px;/);
    expect(css).toMatch(/@media \(max-width: 1100px\) \{\s*\.rrc-main \{ grid-template-columns: minmax\(0, 1fr\); \}/);   // the methodology is one column at every width since task #516
  });
});

describe("task #487 section 8: tooltips in the brief's words", () => {
  it("each technical term has its (i) with the brief's explanation", () => {
    expect(TIPS.sortino.what).toBe("Measures excess return relative to downside deviation.");
    expect(TIPS.minAcc.what).toBe("The minimum return considered acceptable for the investment.");
    expect(TIPS.dd.what).toBe("Measures the variability of returns falling below the selected MAR.");
    expect(TIPS.mean.what).toBe("The arithmetic average of the periodic returns.");
    expect(TIPS.excess.what).toBe("The return earned above the selected minimum acceptable return.");
    expect(TIPS.mar.what).toBe("Minimum Acceptable Return. The benchmark below which returns are treated as downside.");
    expect(TIPS.freq.what).toBe("Defines whether each observation represents a monthly, weekly or daily return.");
    page("sortino");
    // task #660 T (19-if2) changed this: "Minimum acceptable return" was the result card's second (i) for the MAR, which the rate's input already explains
    for (const n of ["Sortino ratio", "Downside deviation", "Mean return", "Excess return", "MAR", "Frequency", "Minimum acceptable return (MAR) (annual)"])
      expect(screen.getAllByRole("button", { name: `What is ${n}?` }).length, n).toBeGreaterThan(0);
    // task #486's (i) on Frequency and on the rate lead with the brief's words, task #486's explanation under them
    const page487 = readFileSync(resolve(__dirname, "RiskRatioCalculators.tsx"), "utf8");
    expect(page487).toContain('label: "Frequency", what: TIPS.freq.what, note:');
    expect(page487).toContain("what: (kind === \"sharpe\" ? TIPS.rf : TIPS.mar).what, note: RATE_HELP[kind]");
  });
  it("240px wide at most, with a fade-in that respects reduced motion", () => {
    expect(css).toMatch(/:root:has\(\.rrc-page\) \.pop \{ width: min\(240px, calc\(100vw - 32px\)\);/);
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\) \{\s*\.rrc-page \*, :root:has\(\.rrc-page\) \.pop \{ animation: none !important; transition: none !important; \}/);
  });
});

describe("task #487 section 6: the period-wise breakdown", () => {
  it("is its own section with a heading, a line on what it shows, a legend, and the periods below the MAR marked", () => {
    page("sortino");
    const sec = document.querySelector('[data-snav="periods"]') as HTMLElement;
    expect(within(sec).getByRole("heading", { level: 2 }).textContent).toBe("Period-wise breakdown");
    expect(sec.textContent).toContain("See which individual returns pull the ratio down");
    expect([...sec.querySelectorAll(".rrc-legend li")].map((l) => l.textContent)).toEqual(["Below the MAR (adds to the downside)", "Positive value", "Negative value", "▼ marks a period below the MAR"]);
    const below = [...sec.querySelectorAll("tbody tr.below")].map((r) => r.children[0].textContent);
    expect(below).toEqual(["2 ▼", "5 ▼", "7 ▼", "10 ▼"]);
    expect(sec.querySelector("tfoot")!.textContent).toBe("Sum (in %², as the column)12.2381");
  });
  it("sticky headers and summary row, right-aligned tabular figures, alternate rows, a thin scrollbar", () => {
    expect(css).toMatch(/\.rrc-t th \{ position: sticky; top: 0;/);
    expect(css).toMatch(/\.rrc-t tfoot th, \.rrc-t tfoot td \{ position: sticky; bottom: 0;/);
    expect(css).toMatch(/\.rrc-t td \{ padding: 6px 14px; text-align: right;/);
    expect(css).toMatch(/\.rrc-t \{[^}]*font-variant-numeric: tabular-nums;/);
    expect(css).toMatch(/\.rrc-t tbody tr:nth-child\(even\) td/);
    expect(css).toMatch(/scrollbar-width: thin;/);
  });
});

describe("task #487 sections 9 and 10: methodology, disclaimer and questions", () => {
  it("the methodology is cards that open, the formula first, with the method note's formula unchanged", () => {
    page("sortino");
    const cards = [...document.querySelectorAll('[data-snav="method"] details.rrc-mc')] as HTMLDetailsElement[];
    expect(cards.map((c) => c.querySelector("summary b")!.textContent)).toEqual(["Sortino ratio formula", "Excess return", "Downside deviation", "MAR, annualisation and periodic returns", "A worked example", "Things to know"]);
    expect(cards.map((c) => c.open)).toEqual([false, false, false, false, false, false]);   // all closed: a short page; "Learn the formula" opens the first
    expect(cards[0].textContent).toMatch(/Sortino = \(x̄ ÷ DD\) × √m,\s+DD = √\( Σ min\(0, xt\)² ÷ n \)/);
  });
  it("the disclaimer stays, then the page's questions directly under it; the layout does not add a second copy", () => {
    page("sortino");
    const d = document.querySelector("details.sip-dsc")!, f = document.querySelector(".rrc-faq")!;
    expect(d.nextElementSibling).toBe(f);
    expect(f.querySelector("#faq")).toBeTruthy();
    cleanup();
    render(<MemoryRouter initialEntries={[SORTINO]}><PageFaqs /></MemoryRouter>);
    expect(document.querySelector("#faq")).toBeNull();
  });
});

describe("task #487: the Sharpe page, the same way", () => {
  it("has Understanding the Sharpe ratio with its own six steps, its own (i), its own method tips, and still gives 0.4755", () => {
    page("sharpe", EX + "&y=5");   // task #732 (Q35): the page opens at 6% now; the note's 5% gives its 0.4755
    expect(within(guide()).getByRole("heading", { level: 2 }).textContent).toBe("Understanding the Sharpe ratio");
    const steps = [...guide().querySelectorAll("ol.rrc-steps > li p")].map((p) => p.textContent);
    expect(steps[2]).toBe("Enter the risk-free rate, as a yearly figure.");
    expect(steps[3]).toBe("Choose the standard deviation method: sample (n − 1) or population (n) (under Advanced options).");
    expect(screen.getByRole("button", { name: "What is Sample (n − 1)?" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "What is Population (n)?" })).toBeTruthy();
    expect(res().querySelector(".rrc-val")!.textContent).toBe("0.4755");
    expect(res().querySelector(".rrc-m-card.key")!.textContent).toContain("Standard deviation a month");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Sharpe ratio calculator");
    expect(within(screen.getByRole("navigation", { name: "Risk-adjusted return calculators and related pages" })).getAllByRole("link")[0].getAttribute("aria-current")).toBe("page");
  });
});

// The owner's decision of 3 Dec 2026 (follow-up to this task): the return frequency is buttons, a segmented control reading Monthly | Weekly | Daily, as the
// brief's section 4B asks ("Use a visually distinct segmented control"), not task #486's select. Same values, default, address parameter, MAR conversion and maths.
// Expected figures worked out independently from the method note's 12 returns and a 5% MAR / risk-free rate: (1.05)^(1/m) − 1 a period, ratio × √m.
const FREQ_CASES = [
  { label: "Monthly", m: 12, used: "Used as 0.4074% a month, as (1 + MAR)1/12 − 1.", sortino: "0.7464", sharpe: "0.4755", hint: "12 periods a year: each value is one month's return." },
  { label: "Weekly", m: 52, used: "Used as 0.0939% a week, as (1 + MAR)1/52 − 1.", sortino: "4.5577", sharpe: "2.4161", hint: "52 periods a year: each value is one week's return." },
  { label: "Daily", m: 252, used: "Used as 0.0194% a trading day, as (1 + MAR)1/252 − 1.", sortino: "12.0059", sharpe: "6.0649", hint: "252 periods a year: each value is one trading day's return." },
] as const;
describe("the return frequency as a segmented control (owner, 3 Dec 2026)", () => {
  const group = () => screen.getByRole("radiogroup", { name: "Frequency" });
  const radios = () => within(group()).getAllByRole("radio") as HTMLButtonElement[];
  const checked = () => radios().filter((r) => r.getAttribute("aria-checked") === "true").map((r) => r.textContent);
  it("is a radio group of three buttons, Monthly | Weekly | Daily, Monthly chosen by default, with no select left", () => {
    page("sortino");
    expect(radios().map((r) => [r.tagName, r.type, r.textContent])).toEqual([["BUTTON", "button", "Monthly"], ["BUTTON", "button", "Weekly"], ["BUTTON", "button", "Daily"]]);
    expect(checked()).toEqual(["Monthly"]);
    expect(document.querySelector(".rrc-in select")).toBeNull();
    expect(screen.queryByRole("combobox", { name: "Frequency" })).toBeNull();
    // the group is described by the line under it, and keeps the brief's (i)
    expect(document.getElementById(group().getAttribute("aria-describedby")!)!.textContent).toBe(FREQ_CASES[0].hint);
    expect(screen.getByRole("button", { name: "What is Frequency?" })).toBeTruthy();
  });
  for (const kind of ["sortino", "sharpe"] as const) {
    it(`on the ${kind} page, clicking each option changes the converted rate and the result, exactly as the maths says`, () => {
      page(kind, kind === "sharpe" ? EX + "&y=5" : EX);   // task #732 (Q35): the Sharpe page opens at 6%; these are the note's figures at 5%
      for (const c of [FREQ_CASES[1], FREQ_CASES[2], FREQ_CASES[0]]) {   // Weekly, Daily, then back to Monthly
        fireEvent.click(within(group()).getByRole("radio", { name: c.label }));
        expect(checked()).toEqual([c.label]);
        const used = kind === "sortino" ? c.used : c.used.replace("MAR", "risk-free rate");
        expect(document.querySelector(".rrc-conv-line")!.textContent).toBe("An annual figure. " + used);
        expect(document.querySelector(".rrc-grid .rrc-f-msg")!.textContent).toBe(c.hint);
        expect(res().querySelector(".rrc-val")!.textContent).toBe(kind === "sortino" ? c.sortino : c.sharpe);
        expect(res().querySelector(".rrc-conv")!.textContent).toContain(`12 ${c.label.toLowerCase()} returns (m = ${c.m})`);
        // the figure shown is the library's own for that frequency
        const w = work({ ...defaults(), text: EXT, m: c.m }, kind);
        expect(w.result?.ok && w.result.ratio.toFixed(4)).toBe(kind === "sortino" ? c.sortino : c.sharpe);
      }
    });
  }
  it("arrow keys move the choice and the focus (wrapping round), Home and End go to the ends, and only the chosen option is a tab stop", () => {
    page("sortino");
    const [mo, wk, dy] = radios();
    expect(radios().map((r) => r.tabIndex)).toEqual([0, -1, -1]);
    mo.focus();
    fireEvent.keyDown(mo, { key: "ArrowRight" });
    expect(checked()).toEqual(["Weekly"]); expect(document.activeElement).toBe(wk);
    expect(radios().map((r) => r.tabIndex)).toEqual([-1, 0, -1]);
    expect(document.querySelector(".rrc-conv-line")!.textContent).toContain("Used as 0.0939% a week");
    fireEvent.keyDown(wk, { key: "ArrowDown" });
    expect(checked()).toEqual(["Daily"]); expect(document.activeElement).toBe(dy);
    fireEvent.keyDown(dy, { key: "ArrowRight" });
    expect(checked()).toEqual(["Monthly"]); expect(document.activeElement).toBe(mo);   // wraps round
    fireEvent.keyDown(mo, { key: "ArrowLeft" });
    expect(checked()).toEqual(["Daily"]);
    fireEvent.keyDown(dy, { key: "ArrowUp" });
    expect(checked()).toEqual(["Weekly"]);
    fireEvent.keyDown(wk, { key: "Home" });
    expect(checked()).toEqual(["Monthly"]);
    fireEvent.keyDown(mo, { key: "End" });
    expect(checked()).toEqual(["Daily"]); expect(document.activeElement).toBe(dy);
    expect(res().querySelector(".rrc-val")!.textContent).toBe("12.0059");
    fireEvent.keyDown(dy, { key: "a" });   // other keys do nothing
    expect(checked()).toEqual(["Daily"]);
  });
  it("keeps the share link's f parameter: a link opens on its frequency, and an unknown one falls back to Monthly", () => {
    page("sortino", "?f=52");
    expect(checked()).toEqual(["Weekly"]);
    cleanup();
    page("sharpe", EX + "&f=252&y=5");
    expect(checked()).toEqual(["Daily"]);
    expect(res().querySelector(".rrc-val")!.textContent).toBe("6.0649");
    cleanup();
    page("sortino", "?f=7");
    expect(checked()).toEqual(["Monthly"]);
    for (const c of FREQ_CASES) {
      expect(toQuery({ ...defaults(), m: c.m }).q.f).toBe(String(c.m));
      expect(fromQuery(new URLSearchParams(toQuery({ ...defaults(), m: c.m }).q)).m).toBe(c.m);
    }
  });
  it("uses site tokens only: 36px options on a computer, 44px on a phone or touch screen, a visible focus ring, the chosen one filled", () => {
    const block = css.slice(css.indexOf(".rrc-seg {"), css.indexOf("@media (max-width: 860px), (pointer: coarse)") + 120);
    expect(block).toMatch(/\.rrc-page \.rrc-seg > button \{[^}]*min-height: var\(--ui-ctl-h-sm\);/);
    expect(block).toMatch(/@media \(max-width: 860px\), \(pointer: coarse\) \{ \.rrc-page \.rrc-seg > button \{ min-height: var\(--ui-ctl-h\); \} \}/);
    expect(block).toMatch(/\.rrc-page \.rrc-seg > button:focus-visible \{ outline: 2px solid var\(--focus\); outline-offset: 2px; \}/);
    expect(block).toMatch(/\.rrc-page \.rrc-seg > button\[aria-checked="true"\] \{ background: var\(--btn-bg\); color: var\(--btn-fg\); font-weight: var\(--ui-fw-semibold\);/);
    expect(block).not.toMatch(/#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(/);
    expect(css).not.toMatch(/\.rrc-sel\b/);
  });
});

describe("task #660 T (19-if1, 19-if2): one (i) per measure, none on the section bar", () => {
  for (const kind of ["sharpe", "sortino"] as const) {
    it(`${kind}: the section bar (Calculator, Results, Period-wise breakdown, Methodology, FAQ) has no (i), and no term has two`, () => {
      page(kind);                                                            // the guide is open here (beforeEach), so its terms count too
      expect(document.querySelectorAll(".rrc-wrap > nav .info")).toHaveLength(0);
      const names = [...document.querySelectorAll(".rrc-page button.info")].map((b) => b.getAttribute("aria-label"));
      expect(names.length).toBeGreaterThan(5);
      expect(names.filter((n, i) => names.indexOf(n) !== i), "repeated (i)").toEqual([]);
      for (const n of ["Calculator", "Results", "Period-wise breakdown", "Methodology", "FAQ"]) expect(screen.queryByRole("button", { name: `What is ${n}?` }), n).toBeNull();
    });
  }
});
