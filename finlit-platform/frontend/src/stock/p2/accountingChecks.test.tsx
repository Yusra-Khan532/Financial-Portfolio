// @vitest-environment jsdom
// Phase 2 pack 05 (switch p2_checks): "Three accounting checks", the fourth view of company report section 10. The card's words, tiles that are tabs,
// the three tabs, banks and finance companies (n/a), missing figures (never 0), the guard, the p2 isolation rules, and section 10 with the switch off
// (the endpoint's 404): today's three views, untouched.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TabGroup } from "../../components/TabGroup";
import { AccountingChecks, GUARD, closeDay, mn, type Checks } from "./AccountingChecks";

vi.mock("../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../lib/ui")>()), useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn(), plan: "gold" }) }));
vi.mock("../ProfitReality", () => ({
  useProfitReality: () => ({ years: [{ period: "2026-03-31" }], verdict: "Healthy", findings: [], notes: [] }),
  PrCash: () => <p>cash chart</p>, PrChart: () => <p>clean chart</p>, PrOneOff: () => <p>one-offs</p>, PrWorking: () => <p>working capital</p>,
}));
vi.mock("../RevenueCash", () => ({ useRevenueCashModel: () => ({ m: null, loaded: true }), DISCLAIMER: "Information only, not investment advice.", Tile: () => null, Trend: () => null, gapLine: () => "" }));
vi.mock("../../lib/earningsIntel", () => ({ earningsIntel: () => null }));
import { EarningsCash } from "../EarningsCash";

afterEach(cleanup);
const css = readFileSync(join(__dirname, "../../styles/p2-checks.css"), "utf8");
const src = (f: string) => readFileSync(join(__dirname, f), "utf8");

// TCS, FY26 against FY25, at the 7 Dec close (the preview's figures)
const TCS: Checks = { fy: "FY26", vs: "FY25", basis: "consolidated", not_used: [],
  f: { score: 6, points: [1, 1, 0, 1, 1, 0, 1, 1, 0], standins: ["operating margin for gross margin"] },
  m: { score: -2.36, parts: { dsri: 1.1, gmi: 0.97, aqi: 1.22, sgi: 1.05, depi: 0.96, sgai: 1, lvgi: 1.01, tata: -0.02 }, standins: ["operating margin for gross margin", "overheads held at 1.00"] },
  z: { score: 11.86, parts: { wc_ta: 0.41, re_ta: 0.59, ebit_ta: 0.37, mve_tl: 13.12, s_ta: 1.46 }, price_date: "2026-12-07" } };
const BANK: Checks = { fy: "FY26", vs: "FY25", basis: "standalone", not_used: ["m", "z"], m: null, z: null,
  f: { score: 5, points: [1, 1, 0, 1, 1, 0, 0, 1, 0], standins: ["operating margin for gross margin"], not_reported: [5] } };
const NEW_LISTING: Checks = { fy: "FY26", vs: "FY25", basis: "consolidated", not_used: [],
  f: { score: null, points: null, standins: [], missing: ["Share count FY25", "Current assets FY25"] },
  m: { score: null, parts: null, standins: [], missing: ["Receivables FY25"] }, z: { score: 22.97, parts: { wc_ta: 0.5, re_ta: -0.2, ebit_ta: -0.05, mve_tl: 30, s_ta: 1 }, price_date: "2026-12-09" } };

const card = (c: Checks) => render(<AccountingChecks c={c} />);
const tiles = () => screen.getAllByRole("tab");
const panel = () => screen.getByRole("tabpanel");
const WORDS = /\b(fraud|manipulat\w*|safe|distress zone|red flag|avoid|buy|sell|hold|setup|entry|breakout)\b/i;

describe("the card (README (a))", () => {
  it("title NEW, the basis line, the line under it, three tiles that are tabs with ⓘ, and the guard", () => {
    const { container } = card(TCS);
    expect(screen.getByRole("heading", { name: /Three accounting checks/ }).textContent).toBe("Three accounting checks");
    expect(container.textContent).toContain("FY26 against FY25 · consolidated");
    expect(container.textContent).toContain("Published formulas from three studies, applied to the reported figures. A score is a prompt to read the accounts, not a verdict on the company.");
    expect(tiles().map((t) => t.textContent)).toEqual(["Piotroski F-score6 of 9checks met", "Beneish M-score−2.36below the study’s line", "Altman Z-score11.86above 2.99"]);
    expect(tiles()[0].getAttribute("aria-selected")).toBe("true");
    expect(container.querySelectorAll(".p2-acctw > .p2-i")).toHaveLength(3);
    // task #725 (change 29): the guard is behind the grey dot at the end of the lead line
    fireEvent.click(container.querySelector(".p2m-lead .dn-dot")!);
    expect(document.querySelector(".dn-pop .dn-b")!.textContent).toBe(GUARD);
    expect(GUARD).toBe("Not part of FinLit Prism, and not a rating. Each formula comes from a published study of companies in other markets and years; read the notes to the accounts before drawing a view.");
  });
  it("Piotroski: what it asks, three groups with ✓ and –, the stand-in named", () => {
    card(TCS);
    const p = panel();
    expect(p.textContent).toContain("What it asks. Nine yes-or-no questions about profit, debt and efficiency, each against the year before. One point for each yes.");
    expect([...p.querySelectorAll("h4")].map((h) => h.textContent)).toEqual(["Profit", "Debt and funding", "Efficiency"]);
    const rows = [...p.querySelectorAll(".p2-chk li")];
    expect(rows.map((r) => r.querySelector(".p2m-mk")!.textContent).join("")).toBe("✓✓–✓✓–✓✓–");
    expect(rows[7].textContent).toContain("Operating margin higher than a year before (stand-in for gross margin)");
    expect(rows[2].textContent).toContain("Return on assets higher than a year before: no");
  });
  it("tiles switch the tabs (click, and the arrow keys); every sentence follows the score", () => {
    card(TCS);
    fireEvent.click(tiles()[1]);
    expect(tiles()[1].getAttribute("aria-selected")).toBe("true");
    expect(panel().textContent).toContain("The study’s authors drew a line at −1.78; this company is below it.");
    expect([...panel().querySelectorAll("thead th")].map((t) => t.textContent)).toEqual(["Part", "What it compares", "FY26 value", "Weight in the formula"]);
    expect([...panel().querySelectorAll("tbody tr")].map((r) => r.lastElementChild!.textContent)).toEqual(["+0.92", "+0.528", "+0.404", "+0.892", "+0.115", "−0.172", "−0.327", "+4.679"]);
    expect(panel().textContent).toContain("Formula: −4.84 plus each part times its weight. FinLit has no gross-profit or overheads line, so margin uses operating margin and overheads is held at 1.00. Not used for banks, lenders and insurers.");
    fireEvent.keyDown(tiles()[1], { key: "ArrowRight" });
    expect(tiles()[2].getAttribute("aria-selected")).toBe("true");
    expect(document.activeElement).toBe(tiles()[2]);
    expect(panel().textContent).toContain("In Altman’s study, companies below 1.81 often failed within two years and those above 2.99 rarely did. This company is above 2.99.");
    expect([...panel().querySelectorAll("thead th")].map((t) => t.textContent)).toEqual(["Part", "FY26", "Weight", "Adds"]);
    expect([...panel().querySelectorAll("tbody tr")].map((r) => r.firstElementChild!.textContent)).toEqual(["Working capital ÷ assets", "Reserves ÷ assets", "Operating profit ÷ assets", "Market value ÷ liabilities", "Sales ÷ assets"]);
    expect(panel().textContent).toContain("Market value is taken at the 7 Dec close, so the score moves with the share price. Not used for banks, lenders and insurers.");
    fireEvent.keyDown(tiles()[2], { key: "ArrowRight" });
    expect(tiles()[0].getAttribute("aria-selected")).toBe("true");
  });
  it("M above the line and the three Z zones", () => {
    const at = (m: number, z: number) => { cleanup(); card({ ...TCS, m: { ...TCS.m!, score: m }, z: { ...TCS.z!, score: z } }); return tiles().map((t) => t.querySelector(".p2m-sub")!.textContent); };
    expect(at(-1.5, 2.5)).toEqual(["checks met", "above the study’s line", "between 1.81 and 2.99"]);
    expect(at(-1.78, 1.2)).toEqual(["checks met", "below the study’s line", "below 1.81"]);
    fireEvent.click(tiles()[1]);
    expect(panel().textContent).toContain("this company is below it.");
  });
  it("a bank or finance company: M and Z n/a, F works", () => {
    const { container } = card(BANK);
    expect(tiles().map((t) => t.textContent)).toEqual(["Piotroski F-score5 of 9checks met", "Beneish M-scoren/aNot used for banks, lenders and insurers", "Altman Z-scoren/aNot used for banks, lenders and insurers"]);
    expect(container.textContent).toContain("FY26 against FY25 · standalone");
    expect(panel().textContent).toContain("Banks and finance companies report no current assets or current liabilities, so that question scores no point.");
    fireEvent.click(tiles()[2]);
    expect(panel().textContent).toMatch(/^Not used for banks, lenders and insurers\./);
    expect(panel().querySelector("table")).toBeNull();
  });
  it("missing figures: Not enough figures, the missing lines named, never 0", () => {
    card(NEW_LISTING);
    expect(tiles()[0].textContent).toBe("Piotroski F-scoreNot enough figuresThe tab names the missing line");
    expect(tiles()[1].textContent).toBe("Beneish M-scoreNot enough figuresThe tab names the missing line");
    expect(panel().textContent).toContain("Not enough figures. The formula needs lines this company’s statements do not have: Share count FY25, Current assets FY25.");
    fireEvent.click(tiles()[1]);
    expect(panel().textContent).toContain("Not enough figures. The formula needs a line this company’s statements do not have: Receivables FY25.");
    expect(tiles().map((t) => t.querySelector(".p2m-big")!.textContent)).not.toContain("0");
    expect(tiles()[2].textContent).toContain("22.97");
  });
  it("the ⓘ of a tile says what the score is, on a tap too", () => {
    const { container } = card(TCS);
    const i = container.querySelectorAll<HTMLButtonElement>(".p2-acctw > .p2-i")[2];
    expect(i.getAttribute("title")).toBe("How stretched the balance sheet is. In the study, below 1.81 often meant trouble within two years; above 2.99 rarely did.");
    fireEvent.click(i);
    expect(screen.getByRole("note").textContent).toBe(i.getAttribute("title"));
  });
  it("describes, never advises: none of the pack's banned words, no provider, no download", () => {
    for (const c of [TCS, BANK, NEW_LISTING]) {
      cleanup(); card(c);
      for (let i = 0; i < 3; i++) { fireEvent.click(tiles()[i]); expect(document.body.textContent).not.toMatch(WORDS); expect(document.body.textContent).not.toMatch(/download|csv|export/i); }
    }
  });
  it("isolation: one .p2-root, every element inside it p2-classed or bare (bar the site's InfoButton); every style rule tied to a p2 class; no theme selector", () => {
    const { container } = card(TCS);
    for (let i = 0; i < 3; i++) {
      fireEvent.click(tiles()[i]);
      const roots = container.querySelectorAll(".p2-root");
      expect(roots).toHaveLength(1);
      expect(roots[0].getAttribute("data-p2")).toBe("checks");
      const mixed = [...roots[0].querySelectorAll("*")].filter((e) => typeof e.className === "string" && e.className.split(/\s+/).some((c) => c && !/^p2/.test(c) && !(c === "info" && e.matches("button.info.p2-i")) && !/^dn-/.test(c)));   // the one shared piece: the site's InfoButton (class info), hooked with p2-i
      expect(mixed.map((e) => e.className)).toEqual([]);
    }
    const rules = css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/@media[^{]+\{/g, "").split("}").map((r) => r.split("{")[0].trim()).filter(Boolean);
    for (const sel of rules.flatMap((r) => r.split(","))) expect(sel.trim(), sel).toMatch(/\.p2-root|[.#]p2[a-zA-Z]*-/);
    expect(css).not.toMatch(/data-theme|prefers-color-scheme|#[0-9a-f]{3,6}\b/i);
  });
  it("helpers: the minus sign and the close's day", () => {
    expect(mn(-2.36)).toBe("−2.36"); expect(mn(11.857)).toBe("11.86"); expect(mn(null)).toBe("–");
    expect(closeDay("2026-12-07")).toBe("7 Dec"); expect(closeDay(null)).toBeNull();
  });
});

describe("TabGroup's badge is an option: without it a tab is as before", () => {
  it("the same markup with and without an empty badge; the badge sits after the name; Next view keeps the plain name", () => {
    const views = [{ key: "a", label: "One", content: <p>1</p> }, { key: "b", label: "Two", content: <p>2</p> }];
    const html = (c: HTMLElement) => c.innerHTML.replace(/ct[a-z0-9]+-([tp])-/g, "ct-$1-");   // the group's own id differs per mount
    const a = html(render(<TabGroup label="X" views={views} />).container); cleanup();
    const b = html(render(<TabGroup label="X" views={views.map((v) => ({ ...v, badge: undefined }))} />).container); cleanup();
    expect(b).toBe(a);
    render(<TabGroup label="X" views={[...views, { key: "c", label: "Three", badge: <span className="p2-new">New</span>, content: <p>3</p> }]} />);
    expect(screen.getAllByRole("tab")[2].textContent).toBe("3ThreeNew");
    expect([...document.querySelectorAll(".ct-next")].map((x) => x.textContent)).toEqual(["Next view · 1 of 3Two→", "Next view · 2 of 3Three→", "Back to the first view · 3 of 3One↺"]);
  });
});

// ---------------------------------------------------------------------------------------------------------- section 10, switch on and off
const wrap = (children: ReactNode) => <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{children}</QueryClientProvider>;
let answer: { status: number; body: unknown } = { status: 404, body: { detail: { status: "off" } } };
beforeEach(() => {
  vi.stubGlobal("IntersectionObserver", undefined);
  vi.stubGlobal("fetch", vi.fn(async (url: string) => (String(url).includes("/checks") ? new Response(JSON.stringify(answer.body), { status: answer.status }) : new Response("{}", { status: 404 }))));
});

describe("section 10 (Earnings quality and cash conversion)", () => {
  it("switch off (404): today's three views, Next view 1 of 3, nothing of Phase 2 on the page", async () => {
    answer = { status: 404, body: { detail: { status: "off", detail: "Not available." } } };
    const { container } = render(wrap(<EarningsCash symbol="TCS" lender={false} />));
    await waitFor(() => expect(fetch).toHaveBeenCalled());
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["1Profit against cash", "2Collections and stock", "3Is the profit clean?"]);
    expect(container.querySelector(".ct-next-k")!.textContent).toBe("Next view · 1 of 3");
    expect(container.querySelector(".p2-root, [class*='p2-']")).toBeNull();
    expect(container.textContent).not.toContain("Accounting checks");
  });
  it("switch on: Accounting checks NEW is the fourth view; Profit against cash stays first; Next view counts 1 of 4; the rest is unchanged", async () => {
    answer = { status: 200, body: TCS };
    const { container } = render(wrap(<EarningsCash symbol="TCS" lender={false} />));
    await waitFor(() => expect(screen.getAllByRole("tab").length).toBeGreaterThanOrEqual(4));
    const tablist = screen.getByRole("tablist", { name: "Earnings and cash quality" });
    expect(within(tablist).getAllByRole("tab").map((t) => t.textContent)).toEqual(["1Profit against cash", "2Collections and stock", "3Is the profit clean?", "4Accounting checks"]);
    expect(within(tablist).getAllByRole("tab")[0].getAttribute("aria-selected")).toBe("true");
    expect([...container.querySelectorAll(".ct-next-k")].map((x) => x.textContent)).toEqual(["Next view · 1 of 4", "Next view · 2 of 4", "Next view · 3 of 4", "Back to the first view · 4 of 4"]);
    expect(container.querySelector(".ctabs-h b")!.textContent).toBe("4 views");
    // the tab's NEW tag is its own .p2-root; the card is inside the fourth panel
    expect(within(tablist).getAllByRole("tab")[3].querySelector(".p2-new")).toBeNull();   // task #660 (C10): its 14 days are over
    const p4 = container.querySelectorAll("[data-ct-panel]")[3];
    expect(p4.getAttribute("data-ct-panel")).toBe("p2-checks");
    expect(p4.querySelector("#p2-acc")).toBeTruthy();
    // the three tiles, the read and the existing parts are where they were
    expect(container.querySelectorAll(".ec-tile")).toHaveLength(3);
    expect(container.querySelector(".ec-tiles")!.compareDocumentPosition(tablist) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(container.querySelector(".ec-foot")!.textContent).toContain("Information only, not investment advice.");
  });
  it("a lender has no view switch: the card follows its one step; M and Z n/a", async () => {
    answer = { status: 200, body: BANK };
    const { container } = render(wrap(<EarningsCash symbol="HDFCBANK" lender />));
    await waitFor(() => expect(container.querySelector("#p2-acc")).toBeTruthy());
    expect(container.querySelector(".ctabs")).toBeNull();
    expect(container.querySelector("#p2-acc")!.className).toBe("p2-acc p2m-alone");
    expect(container.querySelector('section[aria-labelledby="ec-3"]')!.compareDocumentPosition(container.querySelector("#p2-acc")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(container.textContent).toContain("Not used for banks, lenders and insurers");
  });
  it("the source keeps the live order and asks for the checks only when the section is open", () => {
    const s = src("../EarningsCash.tsx");
    expect(s).toContain("const acc = useAccChecks(symbol, !locked);");
    expect(s).toMatch(/\{ key: "clean", label: "Is the profit clean\?"[\s\S]*\.\.\.\(acc \? \[\{ key: "p2-checks", label: "Accounting checks", badge: <NewBadge \/>/);
  });
});
