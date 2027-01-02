// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Row } from "../lib/screener";

const st = vi.hoisted(() => ({ plan: "gold" as "basic" | "silver" | "gold" | "platinum", rows: [] as unknown[], upgrade: vi.fn(), go: vi.fn() }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: st.plan, upgrade: st.upgrade, has: (t: string) => t === "basic" || (t === "silver" && st.plan !== "basic") || (t === "gold" && (st.plan === "gold" || st.plan === "platinum")) || (t === "platinum" && st.plan === "platinum") }), TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" }, platinum: { n: "Platinum", ic: "crown", tc: "--t-gold" } } }));
vi.mock("../lib/screener", async (orig) => ({ ...(await orig<typeof import("../lib/screener")>()), useUniverse: () => ({ data: { rows: st.rows, sample: true }, isLoading: false, isError: false }) }));
vi.mock("react-router", async (orig) => ({ ...(await orig<typeof import("react-router")>()), useNavigate: () => st.go }));
import { Compare } from "./Compare";
import { InfoProvider } from "../components/Info";
import { cls, withClassifications } from "../lib/taxonomyTesting";

const base = { sector: "Energy", price: 100, change_pct: 1, market_cap: 1000, pe: 10, roe: 12, debt_to_equity: 0.5, overall: 66, band: "healthy", pillar_quality: 60, pillar_growth: 50, pillar_profitability: 55, pillar_balance: 70, pillar_technical: 40 };
const row = (sym: string, prism: number | null): Row => ({ ...base, symbol: sym, name: sym + " Ltd", prism_final: prism, prism_label: prism == null ? null : prism >= 65 ? "HEALTHY" : "AVERAGE", prism_status: prism == null ? null : "RATED", prism_state: prism == null ? "none" : "stored", prism_fundamental: prism, prism_valuation: prism, prism_quality: prism, prism_risk: prism } as unknown as Row);
const view = () => render(withClassifications(<MemoryRouter initialEntries={["/compare?c=AAA,BBB"]}><Compare /></MemoryRouter>,
  { AAA: cls("AAA", "Energy", "Oil, Gas & Consumable Fuels", "Petroleum Products", "Refineries & Marketing"), BBB: null }));

beforeEach(() => { st.rows = [row("AAA", 71), row("BBB", null), row("CCC", 55)]; });
afterEach(cleanup);

describe("Compare: one score per plan (tasks #13, #100)", () => {
  it("Gold sees FinLit Prism only: no model toggle, no FinLit IQ card and no pillar card (task #100)", () => {
    st.plan = "gold"; const { container } = view();
    expect(screen.queryByRole("button", { name: "FinLit IQ" })).toBeNull();
    expect(container.querySelectorAll(".cc-prism")).toHaveLength(2);
    expect(container.querySelectorAll(".cc-s:not(.cc-prism)")).toHaveLength(0);
    expect(container.textContent).toContain("The FinLit Prism parts");
    expect(container.textContent).not.toContain("The five FinLit pillars");
  });
  it("a company with no stored Prism Fundamental rating says so instead of a number", () => {
    st.plan = "gold"; const { container } = view();
    const cards = [...container.querySelectorAll(".cc-prism")].map((c) => c.textContent);
    expect(cards[0]).toContain("71"); expect(cards[1]).toContain("Not rated yet");
  });
  it("Silver (task #283): a locked FinLit Prism row, no other score, no Prism figures", () => {
    st.plan = "silver"; const { container } = view();
    expect(container.querySelectorAll(".cmp-models")).toHaveLength(0);
    const cards = container.querySelector(".cmp-cards")!.textContent!;
    expect(cards).toContain("See FinLit Prism"); expect(cards).not.toMatch(/\bIQ\b|Five-pillar/);
    expect(container.querySelectorAll(".cc-prism")).toHaveLength(2);
    expect(container.textContent).not.toContain("The FinLit Prism parts"); expect(container.textContent).not.toContain("The five FinLit pillars");
  });
});


describe("Compare: the Stress test tab (task 79, SL-7)", () => {
  beforeEach(() => { st.upgrade.mockClear(); st.go.mockClear(); });
  it("is a tab beside the others, after Technical and before Build your own", () => {
    st.plan = "gold"; view();
    const names = screen.getAllByRole("tab").map((x) => x.textContent);
    expect(names).toEqual(["Overview", "Financials", "Spider", "Valuation", "Quality & Risk", "Growth", "Technical", "Stress test", "Build your own"]);
  });
  // the owner (15 Dec 2026): Stress Lab, and so its compare view, is Platinum (the server answers /api/stress/* to Platinum only)
  it("opens the compare view of Stress Lab for the two companies picked, for Platinum", () => {
    st.plan = "platinum"; view();
    fireEvent.click(screen.getByRole("tab", { name: "Stress test" }));
    expect(st.go).toHaveBeenCalledWith("/research/stress-lab/AAA?with=BBB#compare");
  });
  it("Gold, Silver and Basic see a lock on the tab and are told what Platinum adds, and nothing opens", () => {
    for (const plan of ["gold", "silver", "basic"] as const) {
      st.plan = plan; st.upgrade.mockClear(); const { unmount } = view();
      expect(screen.getByRole("tab", { name: "Stress test" }).querySelector("svg")).toBeTruthy();
      fireEvent.click(screen.getByRole("tab", { name: "Stress test" }));
      expect(st.upgrade).toHaveBeenCalledWith("platinum", expect.stringMatching(/Platinum/)); expect(st.go).not.toHaveBeenCalled();
      unmount();
    }
  });
});

describe("Compare: Prism's two technical readings (task #123)", () => {
  it("Gold sees Short term and Long term trend as bars and as two more axes of the spider chart, with the sign; a missing reading shows a dash and its reason", () => {
    st.plan = "gold";
    st.rows = [{ ...row("AAA", 71), prism_st_score: 34, prism_lt_score: -12 } as unknown as Row, { ...row("BBB", 60), prism_st_score: null, prism_lt_score: 8 } as unknown as Row];
    const { container } = view();
    const card = container.querySelector(".cmp-pil") as HTMLElement;
    expect(card.textContent).toContain("Price trend");
    expect(card.textContent).toContain("Not part of the Prism Fundamental score");
    const rows = [...card.querySelectorAll(".cmp-trend")].map((r) => r.textContent);
    expect(rows).toHaveLength(2);
    expect(rows[0]).toContain("Short term trend"); expect(rows[0]).toContain("+34"); expect(rows[0]).toContain("—");
    expect(rows[1]).toContain("Long term trend"); expect(rows[1]).toContain("−12");   // task #660 K: the minus sign expect(rows[1]).toContain("+8");
    const axes = [...card.querySelectorAll("svg text")].map((t) => t.textContent);
    expect(axes).toEqual(expect.arrayContaining(["Short term", "Long term", "Valuation", "Quality", "Safety index"]));
  });
  it("task #165: each company card shows all three scores: Prism (fundamental) and the two technical readings, with a dash and its reason when one is missing", () => {
    st.plan = "gold";
    st.rows = [{ ...row("AAA", 71), prism_st_score: 34, prism_lt_score: -12 } as unknown as Row, { ...row("BBB", 60), prism_st_score: null, prism_lt_score: 8 } as unknown as Row];
    const { container } = view();
    const cards = [...container.querySelectorAll(".cc")];
    expect(cards).toHaveLength(2);
    const tech = cards.map((c) => [...c.querySelectorAll(".cc-tech li")].map((li) => li.textContent));
    expect(tech[0][0]).toContain("Short-term technical"); expect(tech[0][0]).toContain("+34");
    expect(tech[0][1]).toContain("Long-term technical"); expect(tech[0][1]).toContain("−12");   // task #660 K: the minus sign
    expect(tech[1][0]).toContain("—"); expect(cards[1].querySelector(".cc-tech li")!.getAttribute("title")).toMatch(/not calculated/);
    expect(cards[0].querySelector(".cc-scores .cc-prism")).toBeTruthy();
  });
  it("Silver sees no Prism trend (it is Gold, like the rest of Prism)", () => {
    st.plan = "silver"; const { container } = view();
    expect(container.querySelector(".cmp-trend")).toBeNull();
    expect(container.querySelector(".cc-tech")).toBeNull();
  });
});

describe("task #192: each company card names its NSE industry", () => {
  beforeEach(() => { st.plan = "gold"; st.rows = [row("AAA", 70), row("BBB", 60)]; });
  afterEach(cleanup);
  it("shows Industry · <name> for a classified company, and nothing for one not classified, never the screener's mixed sector", () => {
    view();
    expect(screen.getAllByText("Industry · Petroleum Products").length).toBeGreaterThan(0);
    expect(screen.queryByText("Energy", { selector: "small" })).toBeNull();     // before: the row's `sector` value, unlabelled
  });
});

describe("task #660 T (17-i1, 17-i2, 17-i3): the shared (i) on Compare", () => {
  it("one (i) on the tab bar listing each tab; one on each Prism part and trend; one on each measure, with the company report's or the measure's own text", () => {
    st.plan = "gold"; const { container } = view();
    const names = [...container.querySelectorAll("button.info")].map((b) => b.getAttribute("aria-label"));
    expect(names[0]).toBe("What is a comparison area?");                     // the tab bar: one (i) listing each tab (17-i2)
    for (const m of ["Market cap", "P/E", "ROE", "Debt/Equity"]) expect(names.filter((n) => n === `What is ${m}?`), m).toHaveLength(2);   // each company card (17-i1)
    for (const p of ["Growth & Profitability", "Valuation", "Quality", "Safety index", "Short term trend", "Long term trend"]) expect(names, p).toContain(`What is ${p}?`);   // 17-i3
    expect(container.querySelectorAll(".pil-l button.info").length).toBeGreaterThanOrEqual(6);
  });
  it("the (i) opens the popover with the text, here the tab list (the provider shows it)", async () => {
    st.plan = "gold";
    render(withClassifications(<InfoProvider><MemoryRouter initialEntries={["/compare?c=AAA,BBB"]}><Compare /></MemoryRouter></InfoProvider>, { AAA: null, BBB: null }));
    fireEvent.click(screen.getByRole("button", { name: "What is a comparison area?" }));
    const pop = document.querySelector(".pop") as HTMLElement;
    expect(pop.textContent).toContain("What each tab compares:");
    expect(pop.textContent).toContain("Overview");
  });
});
