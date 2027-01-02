// @vitest-environment jsdom
// Task #630: the team's 20 UI points on the P/E, EPS & PEG calculator (finlitventures.com/eps-calculator). One test (or more) per point, named by its number.
// Points 8, 16 and 17 (the side menu's Calculators flyout) are in components/nav/flyout630.test.tsx; the formatting rules in lib/epsFormat.test.ts.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
// the (i) as a plain button that carries what it would explain, so each field's term can be read
vi.mock("../components/Info", () => ({
  Info: ({ g }: { g?: { label: string; what: string; formula?: string } }) => (g ? <button type="button" className="info" aria-label={`What is ${g.label}?`} data-what={g.what} data-formula={g.formula ?? ""}>i</button> : null),
}));
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title, titleAside }: { title: string; titleAside?: React.ReactNode }) => <header><h1>{title}</h1>{titleAside}</header> }));
vi.mock("../components/ChartZoom", () => ({ ChartZoom: ({ children }: { children: React.ReactNode }) => <>{children}</> }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: () => undefined }) }));
vi.mock("../components/SearchFilters", () => ({
  SearchFilters: () => null, FilterNote: () => null,
  useIndexFilter: () => ({ idx: { data: undefined }, search: () => [], facets: [], filter: {}, setFilter: () => undefined, count: 0, on: false, hidden: () => 0 }),
}));
vi.mock("../lib/api", () => ({ useSummary: () => ({ data: undefined }), useSection: () => ({ data: undefined }) }));
import { EpsCalculatorPage } from "./EpsCalculator";
import { PAGE_FAQS } from "../content/pageFaqs";
import { Icon } from "../lib/icons";

afterEach(cleanup);
const css = readFileSync(join(__dirname, "../styles/eps.css"), "utf8");
const open = (q = "?np=100&pd=0&sh=10&px=300&g=12") => render(<MemoryRouter initialEntries={["/eps-calculator" + q]}><EpsCalculatorPage /></MemoryRouter>);
const tile = (name: RegExp) => [...document.querySelectorAll<HTMLElement>(".eps-tile")].find((t) => name.test(t.querySelector("span:not(.eps-ti)")?.textContent ?? ""))!;
const fig = (name: RegExp) => tile(name).querySelector("b")!.textContent;
const work = (name: RegExp) => tile(name).querySelector("small")!.textContent;
const kpi = (k: string) => [...document.querySelectorAll(".eps-kpis li")].find((li) => li.querySelector("span")?.textContent === k)?.querySelector("b")?.textContent;
const field = (id: string) => (document.getElementById("eps-" + id) as HTMLInputElement).closest(".eps-f") as HTMLElement;
const infoOf = (id: string) => field(id).querySelector<HTMLButtonElement>(".info");
const tab = (name: RegExp) => fireEvent.click(screen.getByRole("tab", { name }));
const peRows = () => [...(screen.getByRole("heading", { name: /P\/E and implied price/, hidden: true }).closest("section") as HTMLElement).querySelectorAll("tbody tr")];

describe("task #630, HIGH", () => {
  it("1. Net profit's (i) explains net profit (its own entry and aria-label), and every field's (i) points to its own term", () => {
    open();
    expect(infoOf("np")!.getAttribute("aria-label")).toBe("What is Net profit (attributable to owners)?");
    expect(infoOf("np")!.dataset.what).toMatch(/belongs to the owners of the company/);
    expect(infoOf("np")!.getAttribute("aria-label")).not.toMatch(/Earnings per share/);
    const want: Record<string, string> = { np: "Net profit (attributable to owners)", pd: "Preference dividends", sh: "Weighted average shares", px: "Current share price", g5: "Expected EPS growth (CAGR)", g: "Annual EPS growth", pe: "Target P/E" };
    for (const [id, term] of Object.entries(want)) expect(infoOf(id)!.getAttribute("aria-label"), id).toBe(`What is ${term}?`);
    fireEvent.click(screen.getByRole("button", { name: "Diluted" }));
    expect(infoOf("ds")!.getAttribute("aria-label")).toBe("What is Diluted weighted average shares?");
    const labels = [...document.querySelectorAll(".eps-f .info")].map((b) => b.getAttribute("aria-label"));
    expect(new Set(labels).size).toBe(labels.length);   // no two fields share an explanation
  });

  it("2. growth outside −50%…100% (500): PEG shows the same — empty state as Implied 5Y EPS (one isGrowthValid check)", () => {
    open("?np=100&pd=0&sh=10&px=300&g=500");
    expect(fig(/PEG ratio/)).toBe("—");
    expect(fig(/Implied 5Y EPS/)).toBe("—");
    expect(work(/PEG ratio/)).toBe("Growth must be between −50% and 100% a year.");
    expect(work(/PEG ratio/)).toBe(work(/Implied 5Y EPS/));
    expect([kpi("PEG"), kpi("5Y EPS")]).toEqual(["—Check the growth", "—Check the growth"]);
    expect(screen.getAllByText("Growth must be between −50% and 100% a year.", { selector: ".dcf-err" }).length).toBeGreaterThan(0);
    // the Bear / Base / Bull cards ask the same check: no PEG for the Base case at 500%
    tab(/Charts/);
    expect(document.querySelectorAll(".eps-case").length).toBe(0);   // the whole projection waits for a valid growth
    cleanup(); open("?np=100&pd=0&sh=10&px=300&g=-60");
    expect(fig(/PEG ratio/)).toBe("—"); expect(work(/PEG ratio/)).toBe(work(/Implied 5Y EPS/));
  });

  // task #660 T (19-if4) changed this: the tabs no longer carry an (i), so only the tab names and the FAQ are checked
  it("3. the tabs are \"Inputs\" and \"Scenarios & valuation\"; the FAQ says the same", () => {
    open();
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["1Inputs", "2Scenarios & valuation", "3Sensitivity", "4Charts", "5Export"]);
    // the scenario tables are in the tab whose name says so
    tab(/Scenarios & valuation/);
    const p2 = document.getElementById("eps-p-valuation") as HTMLElement;
    expect(within(p2).getByRole("heading", { name: /Scenario analysis: EPS growth and PEG/ })).toBeTruthy();
    expect(within(p2).getByRole("heading", { name: /Scenario analysis: P\/E and implied price/ })).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/Inputs & scenarios|Valuation tab|section 3/);
    const faq = JSON.stringify(PAGE_FAQS.find((f) => f.routes.includes("/eps-calculator")));
    expect(faq).not.toMatch(/section [23]|Inputs & scenarios/);
    expect(faq).toMatch(/Both are in the Scenarios & valuation tab/);
    expect(faq).toMatch(/entered in the Scenarios & valuation tab/);
    expect(faq).toMatch(/you assumed in the Inputs tab/);
  });

  it("4. the P/E table: a short header, table-layout fixed, and today's 30.00x P/E is the grid step marked Current (no second 30.00x row)", () => {
    open();   // EPS 10, price 300: P/E 30.00x, a grid step
    tab(/Scenarios & valuation/);
    const rows = peRows().map((r) => [...r.children].map((c) => c.textContent));
    expect(rows.map((r) => r[0])).toEqual(["15.00x", "20.00x", "25.00x", "30.00x (Current)", "35.00x"]);
    expect(rows.filter((r) => r[0]!.startsWith("30.00x"))).toHaveLength(1);
    expect(peRows()[3].className).toBe("cur");
    const head = [...(peRows()[0].closest("table") as HTMLElement).querySelectorAll("thead th")].map((th) => th.textContent);
    expect(head[2]).toBe("vs current ₹300.00");
    expect(head.join(" ")).not.toMatch(/Upside \/ downside/);
    expect(css).toMatch(/\.eps \.eps-st \{ table-layout: fixed; \}/);
    expect(css).toMatch(/:root \.eps \.eps-st thead th \{[^}]*white-space: normal/);
    // a P/E between steps still gets its own Current row
    cleanup(); open("?np=110&pd=0&sh=10&px=300&g=12");
    tab(/Scenarios & valuation/);
    expect(peRows().map((r) => r.firstElementChild!.textContent)).toEqual(["15.00x", "20.00x", "25.00x", "27.27x (Current)", "30.00x", "35.00x"]);
  });
});

describe("task #630, MEDIUM", () => {
  it("5. the explainer counts from the rows it shows (2 of 4: PEG and 5Y EPS) and says the comparison is against 0% growth", () => {
    open("?np=100&pd=0&sh=10&px=300&g=12.3");
    fireEvent.click(screen.getByRole("button", { name: /What your growth assumption tells you/ }));
    expect(document.querySelector(".eps-gth")!.textContent).toBe("Growth raised from 0% to 12.3%: 2 of 4 results change; EPS and P/E stay the same.");
    expect(document.querySelector(".eps-gtbase")!.textContent).toMatch(/The comparison is against 0% growth/);
    const changed = [...document.querySelectorAll(".eps-gtr")].filter((r) => /→/.test(r.querySelector(".eps-gtn")!.textContent ?? "")).map((r) => r.querySelector(".eps-gtm b")!.textContent);
    expect(changed).toEqual(["PEG ratio", "Implied 5Y EPS"]);   // the same two the headline counts
  });

  // Task #732 (the team's QA report, Q07 and "One standard"): under ₹1 a rupee figure has 3 decimals (it had 4 significant digits, "₹0.3125" next to
  // "₹6.25"); the working still uses the card's own precision
  it("6. EPS under ₹1 has 3 decimals (₹0.100) and the working uses the same precision", () => {
    open("?np=100&pd=0&sh=1000.5&px=300&g=12");
    expect(fig(/^EPS/)).toBe("₹0.100");
    expect(fig(/P\/E ratio/)).toBe("3,001.50x");
    expect(work(/P\/E ratio/)).toBe("Price ÷ EPS (300.00 ÷ 0.100)");
    expect(work(/Implied 5Y EPS/)).toBe("0.100 × (1 + 12.00%)5");
    expect(kpi("EPS")).toBe("₹0.100");
  });

  it("7. a max per field (stated in the error), compact ₹ for big results, <0.01 instead of 0.00, en-IN grouping, no break inside a number", () => {
    open("?np=999999999999&pd=0&sh=10&px=300&g=12");
    expect(field("np").querySelector(".dcf-err")!.textContent).toBe("Net profit must be within ±₹10,00,000 crore.");
    cleanup(); open("?np=100&pd=2000000&sh=10&px=300&g=12");
    expect(field("pd").querySelector(".dcf-err")!.textContent).toBe("Preference dividends can be at most ₹10,00,000 crore.");
    cleanup(); open("?np=100&pd=0&sh=20000&px=300&g=12");
    expect(field("sh").querySelector(".dcf-err")!.textContent).toBe("Shares can be at most 10,000 crore.");
    cleanup(); open("?np=100&pd=0&sh=10&px=2000000&g=12");
    expect(field("px").querySelector(".dcf-err")!.textContent).toBe("The share price can be at most ₹10,00,000.");
    // the largest allowed profit over a tiny share count: compact rupees, and ratios that would read 0.00 read <0.01
    cleanup(); open("?np=1000000&pd=0&sh=0.0001&px=300&g=12");
    expect(fig(/^EPS/)).toBe("₹1,000.00 Cr");
    expect(fig(/P\/E ratio/)).toBe("<0.01x");
    expect(fig(/PEG ratio/)).toBe("<0.01");
    expect(fig(/Implied 5Y EPS/)).toBe("₹1,762.34 Cr");
    expect(work(/^EPS/)).toBe("(10.00 L − 0.00) ÷ 0.000100 · Basic");   // en-IN grouping; task #732: lakh is "L" on every calculator, an input under 1 keeps 3 significant digits
    expect(document.querySelector(".eps-res")!.textContent).not.toMatch(/0\.00x|(^|[^\d.,])\d{4,}\.\d/);   // no 0.00 multiple, no ungrouped whole number (was "99999999999.90")
    expect(css).toMatch(/\.eps \.eps-tile b \{ overflow-wrap: normal; word-break: normal; \}/);
    expect(css).toMatch(/\.eps \.eps-kpis b \{[^}]*white-space: nowrap/);
  });

  it("9. inputs share a baseline (subgrid rows), * and (i) follow the label text, and Current share price has an (i)", () => {
    open();
    for (const id of ["np", "pd", "sh", "px"]) {
      const lab = field(id).querySelector(".eps-lab")!;
      expect(lab.firstElementChild!.tagName).toBe("LABEL");
      expect(lab.lastElementChild!.className).toBe("info");   // straight after the label (and its *), joined to its last word
      expect(lab.textContent).toMatch(/⁠i$/);
    }
    expect(field("np").querySelector("label")!.textContent).toBe("Net profit (₹ crore)*");
    expect(infoOf("px")!.getAttribute("aria-label")).toBe("What is Current share price?");
    expect(css).toMatch(/\.eps \.dcf-grid > \.eps-f \{ grid-row: span 3; display: grid; grid-template-rows: subgrid;/);
    expect(css).toMatch(/\.eps \.dcf-grid:has\(> \.eps-f\) \{ align-items: end; \}/);   // the fallback where subgrid is missing
  });

  it("10. the tooltip formula box is full width, and the field an (i) explains (its input included) is what the tooltip keeps clear of", async () => {
    expect(css).toMatch(/:root:has\(\.wrap\.eps\) \.pop \.fx \{ display: block; width: 100%; max-width: none;/);
    const { ownField } = await import("../lib/floating");
    open();
    const own = ownField(infoOf("sh")!)!;
    expect(own.classList.contains("eps-f")).toBe(true);
    expect(own.contains(document.getElementById("eps-sh"))).toBe(true);   // it used to be the <label> only, so the input could be covered
  });

  it("11. the sticky tab bar stays inside the calculator; the side menu spans the page to the FAQ; a smaller gap above the FAQ", () => {
    open();
    const calc = screen.getByRole("tablist").parentElement!;
    expect(calc.className).toBe("eps-calc");
    expect(calc.querySelectorAll(".eps-panel")).toHaveLength(5);
    expect(screen.getByText(/Information only, not investment advice\. Results are scenarios/).closest(".eps-calc")).toBeNull();
    expect(css).toMatch(/\.eps \.eps-tabs \{ position: sticky;/);
    expect(css).toMatch(/\.eps \.eps-calc \{ display: grid;/);
    // 26 Dec 2026: every page works this way now (styles/nav43.css), so this page has no rule of its own
    expect(css).not.toMatch(/main:has\(> \.shell\.is-side/);
    const nav = readFileSync(join(__dirname, "../styles/nav43.css"), "utf8");
    expect(nav).toMatch(/main:has\(> \.shell\.is-side\) > \.shell \.nv-panel:not\(\.is-float\) \{ grid-column: 1; grid-row: 1 \/ span 12; \}/);
    expect(nav).toMatch(/main:has\(> \.shell\.is-side\) > \* \{ grid-column: 2;/);
    expect(css).toMatch(/\.wrap\.dcf\.eps \{ padding-bottom: 8px; \}/);   // was the .dcf 40px
  });
});

describe("task #630, LOW", () => {
  it("12. an invalid field is red with aria-invalid; the field and the card say the same; the error line is reserved", () => {
    open("?np=100&pd=0&sh=10&px=&g=12");
    const px = document.getElementById("eps-px") as HTMLInputElement;
    expect(px.getAttribute("aria-invalid")).toBe("true");
    expect(field("px").classList.contains("has-err")).toBe(true);
    const msg = field("px").querySelector(".dcf-err")!.textContent;
    expect(msg).toBe("Enter the current share price.");
    expect(work(/P\/E ratio/)).toBe(msg);   // it said "The share price must be above zero." in the card
    expect(px.getAttribute("aria-describedby")).toBe("eps-px-err");
    for (const id of ["np", "pd", "sh", "px", "g5"]) expect(field(id).querySelector(":scope > .eps-msg"), id).toBeTruthy();   // a line for every field, error or not
    expect(css).toMatch(/\.eps \.eps-msg \{ min-height:/);
    expect(css).toMatch(/:root \.eps \.eps-f\.has-err \.dcf-in input, :root \.eps \.eps-f input\[aria-invalid="true"\] \{ border-color: var\(--loss\);/);
  });

  it("13. one empty state on all four cards (— and a short reason), and one min-height", () => {
    open("?np=&pd=0&sh=10&px=300&g=12");
    for (const t of [/^EPS/, /P\/E ratio/, /PEG ratio/, /Implied 5Y EPS/]) {
      expect(tile(t).querySelector("b")!.className).toBe("na");
      expect(fig(t)).toBe("—");
      expect(tile(t).querySelector("small.eps-why")!.textContent).toBe("Enter net profit as a number (negative for a loss).");
    }
    expect(document.body.textContent).not.toMatch(/Not meaningfulEPS could not/);   // the old big two-line "Not meaningful"
    cleanup(); open("?np=-20&pd=0&sh=10&px=300&g=12");
    expect(fig(/P\/E ratio/)).toBe("—");
    expect(work(/P\/E ratio/)).toBe("Not meaningful: EPS is negative (a loss per share).");
    expect(css).toMatch(/\.eps \.eps-tile \{ min-height: 132px; \}/);
  });

  it("14. Implied 5Y EPS: a calendar icon (not the spinner-like spark), its own (i), the other cards' background", () => {
    open();
    const t = tile(/Implied 5Y EPS/);
    const { container } = render(<Icon name="calendar" />), { container: spark } = render(<Icon name="spark" />);
    expect(t.querySelector(".eps-ti svg")!.innerHTML).toBe(container.querySelector("svg")!.innerHTML);
    expect(t.querySelector(".eps-ti svg")!.innerHTML).not.toBe(spark.querySelector("svg")!.innerHTML);
    expect(t.querySelector(".info")!.getAttribute("aria-label")).toBe("What is Implied 5Y EPS?");
    expect(t.className).toBe("eps-tile");
    expect(css).not.toMatch(/\.eps-tile\.alt/);
  });

  it("15. superscripts everywhere (no ^), no x after PEG, and the working uses the same decimals", () => {
    open();
    const formulas = [...document.querySelectorAll<HTMLElement>(".info")].map((b) => b.dataset.formula ?? "");
    tab(/Scenarios & valuation/);
    expect(document.body.textContent).not.toMatch(/\^/);
    expect(formulas.join(" ")).not.toMatch(/\^/);
    expect(formulas.join(" ")).toMatch(/\(1 \+ growth\)⁵/);
    expect(document.querySelectorAll("sup").length).toBeGreaterThanOrEqual(2);   // the 5Y EPS working and "(1 + g)ⁿ" in Projected EPS
    const pegCells = [...(screen.getByRole("heading", { name: /EPS growth and PEG/ }).closest("section") as HTMLElement).querySelectorAll("tbody td:last-child")].map((c) => c.textContent);
    expect(pegCells.every((c) => /^\d+\.\d\d$/.test(c ?? ""))).toBe(true);   // "2.50", never "2.50x"
    tab(/Inputs/);
    expect(work(/PEG ratio/)).toBe("P/E ÷ growth (30.00 ÷ 12.00)");   // was "30.00 ÷ 12.0"
    expect(work(/Implied 5Y EPS/)).toBe("10.00 × (1 + 12.00%)5");
  });

  it("18. the quick picks stay on one row; no \"3.\" on Future EPS; Annual EPS growth has an (i)", () => {
    open();
    expect(css).toMatch(/\.eps \.eps-picks \{ flex-wrap: nowrap;/);
    expect(css).toMatch(/\.eps \.eps-picks button \{ flex: 1 1 0; min-width: 0;/);
    expect(screen.getByRole("heading", { name: "Future EPS & valuation", hidden: true }).textContent).toBe("Future EPS & valuation");
    expect(document.body.textContent).not.toMatch(/3\. Future EPS/);
    expect(infoOf("g")!.getAttribute("aria-label")).toBe("What is Annual EPS growth?");
  });

  it("19. table cells in the middle, one row stripe, and one highlight for the Base and the Current rows", () => {
    open();
    tab(/Scenarios & valuation/);
    const base = [...document.querySelectorAll(".eps-st tbody tr")].find((r) => /\(Base\)/.test(r.textContent ?? ""))!;
    const cur = [...document.querySelectorAll(".eps-st tbody tr")].find((r) => /\(Current\)/.test(r.textContent ?? ""))!;
    expect([base.className, cur.className]).toEqual(["cur", "cur"]);
    expect(css).toMatch(/:root \.eps \.eps-st :is\(th, td\) \{ vertical-align: middle;/);
    expect(css).toMatch(/:root \.eps \.eps-st tbody tr:nth-child\(even\) > \* \{ background:/);
    expect(css).toMatch(/:root \.eps \.eps-st tbody tr\.cur > \* \{ background: var\(--gain-soft\);/);
    expect(css).toMatch(/:root \.eps \.eps-st tbody tr\.cur > :first-child \{ box-shadow: inset 3px 0 0 var\(--gain\); \}/);
  });

  it("20. (i) hit area 24×24, never inside a <label>, and aria-required on the required fields", () => {
    open();
    expect(document.querySelectorAll("label .info")).toHaveLength(0);
    for (const id of ["np", "sh", "px", "g5"]) expect(document.getElementById("eps-" + id)!.getAttribute("aria-required"), id).toBe("true");
    expect(document.getElementById("eps-pd")!.hasAttribute("aria-required")).toBe(false);   // preference dividends may stay empty
    tab(/Scenarios & valuation/);
    for (const id of ["g", "pe", "n"]) expect(document.getElementById("eps-" + id)!.getAttribute("aria-required"), id).toBe("true");
    expect(css).toMatch(/\.eps \.info::after \{ inset: -3px; \}/);   // 18 px circle + 3 px each side = 24 x 24
  });
});
