// @vitest-environment jsdom
// Task #660 part S (the 13 Dec v2 pack, re-measured on live on 17 Dec): the Mutual funds list, the Mutual fund screener, the Mutual Fund Score
// screener, a fund's page and the ETF list. Each block names its row and what was wrong; the browser check (1440 and 375, light and dark) is in the
// part's report. jsdom has no layout, so the phone rules are read from the page's own sheet.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EMPTY_QUERY, type FundRow } from "../lib/mf";
import { UIProvider } from "../lib/ui";
import { FundTable } from "./FundTable";
import { AumChart, type AumWatchFull } from "./AumWatch";

vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));

const src = (...p: string[]) => readFileSync(resolve(process.cwd(), "src", ...p), "utf8");
const css = (f: string) => src("styles", f).replace(/\/\*[\s\S]*?\*\//g, "");
const phone = (sheet: string) => sheet.slice(sheet.indexOf("@media (max-width: 640px)"));
const row = (code: number, active = true) => ({ code, name: `Fund ${code}`, amc: "ICICI Prudential Mutual Fund", category: "Hybrid Scheme - Multi Asset Allocation Fund", plan: "Direct", option: "Growth",
  optionClass: "Growth", nav: 43.01, navDate: "2026-06-18", change: null, active, r1y: null, noReturns: null }) as unknown as FundRow;
const table = (rows: FundRow[], q = EMPTY_QUERY) => render(<MemoryRouter><QueryClientProvider client={new QueryClient()}><UIProvider>
  <FundTable rows={rows} cols={["score", "ter", "checklist", "r1y"]} q={q} onSort={() => {}} picked={[]} onPick={() => {}} wish={{ has: () => false, toggle: () => {} }} />
</UIProvider></QueryClientProvider></MemoryRouter>);

beforeEach(() => { vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ items: [] }), { status: 200, headers: { "content-type": "application/json" } }))); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("/funds (rows 29-*)", () => {
  it("29-i1 / 29-i2: the Mutual Fund Score and Checklist headings carry the shared i (no hover-only title)", () => {
    const { container } = table([row(1)]);
    expect(screen.getByRole("button", { name: "What is Mutual Fund Score?" }).className).toBe("info");
    expect(screen.getByRole("button", { name: "What is Checklist?" }).className).toBe("info");
    for (const th of container.querySelectorAll("thead th")) if (th.querySelector("button.info")) expect(th.getAttribute("title")).toBeNull();
  });
  it("29-1: a phone shows the short heading on one line and keeps the full name for screen readers", () => {
    const { container } = table([row(1)]);
    const heads = [...container.querySelectorAll("thead th")].filter((th) => th.querySelector(".mf-hsh"));
    expect(heads.map((th) => [th.querySelector(".mf-hl")!.textContent, th.querySelector(".mf-hsh")!.textContent])).toEqual([["Mutual Fund Score", "Score"], ["Expense ratio", "Expense"]]);
    const m = phone(css("mf660s.css"));
    expect(m).toMatch(/\.mf-hl \{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset\(50%\)/);
    expect(m).toMatch(/\.mf-hsh \{ display: inline; \}/);
  });
  it("29-4 / 29-ph1: compact phone rows (a 210 px Scheme cell, the number above the tick and star) and 44 px sort taps", () => {
    const m = phone(css("mf660s.css"));
    expect(m).toMatch(/tbody th\.mf-name \{ width: 210px; min-width: 210px; max-width: 210px; \}/);
    expect(m).toMatch(/\.mf-namein > \.mf-rn \{ grid-column: 1; grid-row: 1;/);
    expect(m).toMatch(/thead tr:last-child > th \{ height: 48px; \}/);
    expect(m).toMatch(/thead \.mf-sort::after \{ inset: -22px -6px -15px; \}/);
  });
  it("29-g2: Show all fits its words, centred, clear of the Tools button's lane", () => {
    expect(phone(css("mf660s.css"))).toMatch(/\.mf-showall \{ width: fit-content; max-width: calc\(100% - 144px\); margin-inline: auto;/);
  });
  it("29-d4: in the Stopped view the rows no longer carry the label each (the line above says it once); elsewhere they do", () => {
    const { container, unmount } = table([row(1, false), row(2, false)], { ...EMPTY_QUERY, status: "stopped" });
    expect(container.querySelector("table")!.classList.contains("mf-stopview")).toBe(true);
    expect(container.textContent).not.toContain("Stopped publishing");
    unmount();
    const mixed = table([row(1, false), row(2)]);
    expect(mixed.container.querySelectorAll(".chip.ghost")).toHaveLength(1);
    expect(src("pages", "Funds.tsx")).toContain("every one has stopped publishing NAVs and shows its last NAV");
  });
  it("29-i1 at 1440: the two i's sit over their words (those headings span both header rows), so the Scheme column keeps its width", () => {
    expect(css("mf660s.css")).toMatch(/@media \(min-width: 641px\) \{\s*\.mf-list \.mf-table thead th:has\(> \.mf-hw > \.info\) \.mf-hw \{ flex-direction: column-reverse;/);
  });
});

describe("Mutual fund screener (rows 30-*)", () => {
  const res = src("mf", "screen", "Results.tsx");
  it("30-i1 to 30-i4: Volatility, Biggest fall, Rank and the score carry the shared i", () => {
    expect(res).toMatch(/const HEAD_TIP[^=]*= \{ vol3: MF_TIP\.vol3, fall: MF_TIP\.fall, rank3: MF_TIP\.rank3 \}/);
    expect(res).toContain("<Info g={MF_TIP.score} />");
  });
  it("30-ph1: a phone opens with fewer columns behind \"All columns\", no 1,080 px floor, and the short score heading", () => {
    expect(res).toMatch(/const PHONE_LATER = new Set\(\["aum", "vol3", "fall", "rank3"\]\)/);
    expect(res).toContain("All columns (");
    const m = phone(css("mfs660s.css"));
    expect(m).toMatch(/:root \.mfs-table \{ min-width: 0; \}/);
    expect(m).toMatch(/\.mfs-hsh \{ display: inline; \}/);
  });
  it("30-4: the sort buttons' tap area is 44 px (a 48 px heading, a tap area over all of it, above the site rule)", () => {
    const m = phone(css("mfs660s.css"));
    expect(m).toMatch(/:root \.mfs-table thead th \{ height: 48px; \}/);
    expect(m).toMatch(/:root:root main \.mfs-table thead \.mf-sort::after \{ content: ""; position: absolute; inset: -22px -6px -15px; \}/);
  });
  it("30-ph1: the risk chart's first x label starts at the corner instead of centring over the y axis's label", () => {
    expect(src("mf", "screen", "Graphics.tsx")).toContain('textAnchor={X(v) - L < 10 ? "start" : "middle"}');
  });
});

describe("Mutual Fund Score screener (rows 34-*)", () => {
  const page = src("pages", "FundScoreScreener.tsx"), sheet = css("scorescreen660s.css");
  it("34-i1 / 34-i2: the score, its four parts, Plan, AUM and Age headings carry the shared i", () => {
    for (const g of ["MF_TIP.score", 'partTip("performance")', 'partTip("risk")', 'partTip("cost")', 'partTip("quality")', "MF_TIP.plan", "MF_TIP.aum", "MF_TIP.age"]) expect(page).toContain(g);
    expect(sheet).toMatch(/\.mfu-hw > \.info \{ max-width: none; overflow: visible;/);
    expect(sheet).toMatch(/\.mfu-hw > button\.mf-sort \{ flex: none; min-width: max-content; \}/);
  });
  it("34-g1: rows show no hand, and a disabled Compare says why", () => {
    expect(sheet).toMatch(/\.mfu-table\.scr-t tbody tr \{ cursor: default; \}/);
    expect(page).toContain('aria-describedby={compareCodes.length < 2 ? "scr-cmp-why" : undefined}');
    expect(page).toContain("Tick two or more funds to compare");
  });
  it("34-ph1 / 34-5: a phone opens with fund, score and parts, whole headings and 44 px sort taps", () => {
    const m = phone(sheet);
    expect(m).toMatch(/\.mfu-table\.scr-t \.scr-later \{ display: none; \}/);
    expect(page).toContain('later && !wide ? "scr-later" : ""');
    expect(m).toMatch(/button\.mf-sort \{ max-width: none; overflow: visible; text-overflow: clip; white-space: nowrap;/);
    expect(m).toMatch(/:root \.mfu-table\.scr-t thead th \{ height: 48px; \}/);
    expect(page).toContain("All columns (8 more)");
  });
});

describe("a fund's page (rows 31-*)", () => {
  const FULL = (n: number): AumWatchFull => ({ status: "clear", asOf: "2026-11-01", asOfLabel: "Nov 2026",
    series: Array.from({ length: n }, (_, i) => ({ month: `${2024 + Math.floor((i + 1) / 12)}-${String(((i + 1) % 12) + 1).padStart(2, "0")}-01`, crore: 1000 + i, index: 100 + i, peerIndex: 100 })) });
  it("31-d3: the AUM figures open on the latest 12 months, with a button for all of them", () => {
    const { container } = render(<AumChart w={FULL(35)} />);
    expect(container.querySelectorAll("tbody tr")).toHaveLength(12);
    const b = screen.getByRole("button", { name: "Show all 35 months" });
    expect(b.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(b);
    expect(container.querySelectorAll("tbody tr")).toHaveLength(35);
    expect(screen.getByRole("button", { name: "Show the latest 12 months" }).getAttribute("aria-expanded")).toBe("true");
  });
  it("31-i1 to 31-i6: the shared i beside the score, the risk-o-meter, exit load, expense ratio, fund size and today's label", () => {
    const fr = src("mf", "report", "FundReport.tsx"), a = src("mf", "report", "sectionsA.tsx");
    for (const g of ["<Info g={MF_TIP.scoreParts} />", "<Info g={MF_TIP.riskometer} />", "MF_TIP.ter", "MF_TIP.fundSize"]) expect(fr).toContain(g);
    expect(a).toContain('<Fig label="Label today" g={MF_TIP.label}');
    expect(a).toContain("<Info g={MF_TIP.exitLoad} />");
    // the report's own hover tip leaves an i alone, so a tap on the i opens its explanation, not the figure's tip
    expect(src("mf", "report", "ui.tsx")).toContain(`closest?.(".info") ? null`);
  });
  it("31-cr2: the pressed range button is the site's selected black (inverting in dark), not green", () => {
    expect(css("mfreport546.css")).toMatch(/\.msr-seg button\[aria-pressed="true"\] \{[^}]*background: var\(--msr-t1\); color: var\(--msr-ink\)/);
  });
  it("31-ph1 / 31-4: on a phone the first column stays pinned, the chips run in one row, the long holdings groups fold, the debt rows tighten", () => {
    const m = css("mfreport660s.css");
    expect(m).toMatch(/:root:root \.msr \.msr-tablewrap :is\(th, td\):first-child \{ position: sticky; left: 0;/);
    expect(m).toMatch(/\.msr \.msr-legend, \.msr \.msr-oh-chips \{ flex-wrap: nowrap; overflow-x: auto;/);
    expect(m).toMatch(/:root \.msr \.msr-oh-debt tbody tr \{ gap: 2px 8px; padding: 8px 12px; \}/);
    expect(src("mf", "report", "OtherHoldings.tsx")).toContain('className="msr-btn msr-sm msr-oh-more" aria-expanded={!folded(k)}');
  });
});

describe("ETFs (rows 32-*)", () => {
  const list = src("etf", "List.tsx"), m = css("etf660s.css");
  it("32-2 / 32-ph2: short phone headings on one line and a two-line name", () => {
    expect(list).toMatch(/const PHONE_HEAD[^=]*= \{ ter: "Expense", premium: "vs NAV", turnover: "Traded" \}/);
    expect(phone(m)).toMatch(/\.etf-hl \{ position: absolute;/);
  });
  it("32-if1: a glossary i shows once per term in the header (Price return was twice: 1 year and 5 years)", () => {
    expect(list).toContain("c.term && !shown.slice(0, n).some((x) => x.term === c.term) && <GlossInfo");
  });
  it("SW-6: the phone sort buttons' tap area is 44 px or more and sits whole inside the heading row (live 18 Dec: 41-43 px, cut by the scroll box)", () => {
    const ph = phone(m);
    const rows = [...ph.matchAll(/thead tr:last-child > th \{ height: (\d+)px; \}/g)].map((x) => +x[1]);
    const insets = [...ph.matchAll(/\.etf-sort::after \{[^}]*inset: -(\d+)px -4px;/g)].map((x) => +x[1]);
    const row = rows[rows.length - 1], inset = insets[insets.length - 1], btn = 14;
    expect(btn + 2 * inset).toBeGreaterThanOrEqual(46);   // 44 with a pixel to spare each way for sub-pixel offsets
    expect(row).toBeGreaterThanOrEqual(btn + 2 * inset + 2);
  });
  it("32-g1: the pager is centred and its count takes its own line, clear of the Tools button", () => {
    expect(m).toMatch(/\.etf-pager[^{]*\{[^}]*justify-content: center/);
  });
});
