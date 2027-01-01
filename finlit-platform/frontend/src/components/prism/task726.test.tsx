// @vitest-environment jsdom
// Task #726 (FinLit Prism report pack of 14 Dec 2026): one test per change, numbered as in the pack's 01_changes.md. The report is drawn from the real
// RELIANCE report fixture with a real technical view; what only a browser can measure (gaps, overflow, text size) is checked with Playwright and named
// in the report, and the CSS that does it is locked here.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import rel from "../../lib/__fixtures__/prismReliance.json";
import built from "../../lib/__fixtures__/prismTechnicalBuilt.json";
import type { PrismReport } from "../../lib/prism";

const state = vi.hoisted(() => ({ user: { id: "u", email: "pj@example.com", name: "PJ", role: "admin" } as Record<string, unknown> | null, admin: true, latest: null as unknown }));
vi.mock("../../lib/auth", async (orig) => {
  const m = await orig<typeof import("../../lib/auth")>();
  const a = () => ({ user: state.user, isAdmin: state.admin, seesAll: true, ready: true, showcase: ["RELIANCE"], plan: "gold", planKey: "platinum", prismReportsPerDay: null, features: [] });
  return { ...m, useAuth: a, useAuthMaybe: a };
});
vi.mock("../../lib/prism", async (orig) => {
  const m = await orig<typeof import("../../lib/prism")>();
  return {
    ...m,
    useLatestPrism: () => ({ data: state.latest, isLoading: false, isError: false, error: null, refetch: () => undefined }),
    usePrismCalculation: () => ({ calc: { phase: "idle" }, start: () => Promise.resolve() }),
    usePrismStatus: () => ({ data: { name: "FinLit Prism", available: true, reason: null } }),
  };
});
vi.mock("../../lib/openAccess", () => ({ useOpenList: () => ({ isPending: false, data: { prism: [], sectorTable: false } }), usePrismOpen: () => false }));   // task #961
vi.mock("../../lib/premium", () => ({ useGold: () => true, useSlashFocus: () => undefined, pushRecent: () => undefined, readRecent: () => [] }));
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), useSearchIndex: () => ({ data: undefined }), useQuotesFor: () => ({ data: undefined }) }));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: () => undefined }), TIER: { gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));

import { PrismReportView } from "./ReportView";
import { PrismPage } from "../../pages/Prism";
import { signalDetail, SIGNALS_SHOWN } from "./pzr/Technical";
import { benchmarkSources, SECTOR_SOURCE_ONCE, HOW_TO_READ } from "./pzr/Health";
import { FACTORS_NOTE } from "./pzr/Factors";
import { peerRows } from "../../lib/prismReport";
import { resolveLink } from "../../lib/pageHeader";
import { partWhole, providerWords } from "../../lib/prism";

afterEach(cleanup);
const src = (f: string) => readFileSync(join(__dirname, "../..", f), "utf8");
const css = src("styles/prism726.css");
const ph = src("styles/page-header.css");   // the ph- classes live in the page-header stylesheet (changes 7, 17 and 19)
const R = { ...(rel as unknown as PrismReport), technicalAssessment: (built as Record<string, unknown>).largecap_stage4 } as unknown as PrismReport;
const report = () => render(<MemoryRouter><PrismReportView report={R} actions={{ onRecalculate: () => undefined }} /></MemoryRouter>);
const page = () => { state.latest = R; return render(<MemoryRouter initialEntries={["/prism/RELIANCE"]}><Routes><Route path="/prism/:symbol" element={<PrismPage />} /></Routes></MemoryRouter>); };

describe("task #726: the score card", () => {
  it("1. no lone \"Rated\" label under the parts; the status sits once, in the bar beside the name", () => {
    const { container } = report();
    const card = container.querySelector("#prism")!;
    expect(card.querySelector(".pcx-fs")).toBeNull();
    expect(card.querySelectorAll(".pz-status")).toHaveLength(0);
    expect(within(card.querySelector(".pzr-ct-chips") as HTMLElement).getByText("Rated")).toBeTruthy();
  });
  it("2. part scores are whole numbers everywhere; only the Prism score has a decimal", () => {
    const { container } = report();
    expect(partWhole(54.70938)).toBe("55"); expect(partWhole(39.39)).toBe("39"); expect(partWhole(null)).toBe("—");
    const tabs = Array.from(container.querySelectorAll("#factors [role=tab] .ct-sc")).map((e) => e.textContent);
    expect(tabs).toEqual(["55", "39", "79", "88"]);
    expect(container.querySelector("#factors .pzr-fp-s")!.textContent).toBe("55 / 100");
    expect(Array.from(container.querySelectorAll("#prism .pcx-cr b")).map((e) => e.textContent)).toEqual(["55", "39", "79", "88"]);
    expect(container.querySelector("#prism .pcx-num")!.textContent).toBe("58.4");
  });
  it("12. laid out like the company report's card: the ring without \"/ 100\", the caption and scale beside it, \"Made of four pillars\", one box for both views", () => {
    const { container } = report();
    const card = container.querySelector("#prism")!;
    expect(card.querySelector(".pcx-rc > .pcx-rt > .pzb")).toBeTruthy();
    expect(card.querySelector(".pcx-of")).toBeNull();
    expect(card.querySelector(".pcx-pk")!.textContent).toBe("Made of four pillarseach is one arc of the ring");
    expect(css).toMatch(/@media \(min-width: 1100px\) \{[^@]*\.pcx-card \{ display: grid; grid-template-columns: 36px minmax\(0, 1fr\); grid-template-areas: "ct h" "d d" "st st" "bar bar";/);
    // the separate horizon boxes are 02's only now
    expect(src("styles/prism-trend-boxes.css").replace(/\/\*[\s\S]*?\*\//g, "")).not.toMatch(/pzr-cardtop/);
  });
  it("17. no leftover animation layer: the header and the part sections draw without the opening animation", () => {
    expect(css).toContain(":root:root .pzr-rep section.pzr-fp { animation: none; transform: none; will-change: auto; }");
    expect(ph).toContain(":root:root .ph.ph-prism { animation: none; transform: none; will-change: auto; }");
  });
  it("20. Rated · Average · Recalculate in one bar, a line before the button", () => {
    const { container } = report();
    const bar = container.querySelector(".pzr-ct-chips.pzr-stbar")!;
    expect(Array.from(bar.children).map((c) => c.className.split(" ")[0])).toEqual(["pzr-st", "pzr-lab", "btn"]);
    expect(css).toMatch(/\.pzr-stbar > \.btn \{[^}]*border-left: 1px solid var\(--border\)/);
    expect(css).toMatch(/\.pzr-ct-chips\.pzr-stbar \{ display: inline-flex;[^}]*border: 1px solid var\(--border-strong\); border-radius: var\(--ui-r-pill, 999px\)/);
  });
});

describe("task #726: page-wide", () => {
  it("3. the provider is named one way, \"the data provider\"; only FinEdge's list of similar companies stays named (task #542 item 9a, the data agreement)", () => {
    const { container } = report();
    fireEvent.click(screen.getByRole("tab", { name: /Key financial ratios/ }));
    // everything a member reads; the admins' loader record (as recorded) is left out of the check
    const member = R.warnings.reduce((t, w) => t.replace(w, ""), container.textContent!);
    expect(member.split("FinEdge's list of similar companies").join("")).not.toMatch(/FinEdge|Upstox/);
    expect(container.textContent).toContain("Company EV/EBITDA: 10.02x. Sector benchmark: 6.57x. Source: the data provider.");
    expect(container.textContent).toContain("The data provider's comparisons use its reported sector benchmark.");
    expect(providerWords("Upstox comparisons use its reported sector benchmark.")).toBe("The data provider's comparisons use its reported sector benchmark.");
    expect(providerWords("Own-history median: 24.95x. Source: FinEdge.")).toBe("Own-history median: 24.95x. Source: the data provider.");
    expect(providerWords("FinEdge's list of similar companies; Source: FinEdge.")).toBe("FinEdge's list of similar companies; Source: the data provider.");
    expect(FACTORS_NOTE).toContain("(FinEdge's list of similar companies)");
    expect(HOW_TO_READ.join(" ").split("FinEdge's list of similar companies").join("")).not.toMatch(/FinEdge/);
    expect(container.querySelector(".pzr-kr-note")!.textContent).toBe("Sector benchmarks from the data provider. ₹ Cr is ₹ crore.");
  });
  it("11. 32 px above every section, as on the company report; the data-check notice 16 px under the score card", () => {
    expect(css).toContain(":root:root .pzr-rep > section.pzr-sec.pzs { margin-top: 32px; padding-top: 0; }");
    expect(css).toContain(":root:root .pzr-rep > .pzr-cardtop:has(+ .pzr-caution) { margin-bottom: 16px; }");
    expect(css).toContain(":root:root .pzr-rep > .pzr-caution { margin-top: 0; }");
  });
  it("13. the long grey notes are grey dots after the title or the line that introduces them; no boxed notes left", () => {
    const { container } = report();
    expect(container.querySelectorAll("#factors .pzh-tl .dn-dot.dn-note")).toHaveLength(2);
    expect(container.querySelector("#factors .pzh-t > p")).toBeNull();
    expect(container.querySelectorAll("#valuation .pzh-tl .dn-dot.dn-note")).toHaveLength(2);
    expect(container.querySelector("#pzr-technical .pzt-sub > .dn-dot.dn-note")).toBeTruthy();
    expect(container.querySelector(".pz-prop")).toBeNull();
    expect(container.textContent).not.toMatch(/Own-history comparisons use/);
    // the dot's name is not part of the section's name
    expect(container.querySelector("#pzr-h-peer")!.textContent).toBe("Valuation against the benchmark");
    fireEvent.click(container.querySelectorAll("#valuation .dn-dot")[1]);
    expect(document.querySelector(".dn-pop")!.textContent).toContain("Own-history comparisons use the company's own multiples over up to five years");
  });
});

describe("task #726: sections 02 to 05", () => {
  it("4. prices in the signal notes are in ₹ with Indian grouping; minus signs are true minus signs; other readings stay plain", () => {
    expect(signalDetail("Close 1284.70; EMA 20 1328.15, flat or falling over three sessions; ADX 28.3.")).toBe("Close ₹1,284.70; EMA 20 ₹1,328.15, flat or falling over three sessions; ADX 28.3.");
    expect(signalDetail("EMA 9 / 20 / 50: 1321.14 / 1328.15 / 1304.35; ADX 28.3.")).toBe("EMA 9 / 20 / 50: ₹1,321.14 / ₹1,328.15 / ₹1,304.35; ADX 28.3.");
    expect(signalDetail("EMA 150: 186.27; EMA 200: 186.97.")).toBe("EMA 150: ₹186.27; EMA 200: ₹186.97.");
    expect(signalDetail("Closing high / low over 52 weeks: 1608.80 / 1114.85.")).toBe("Closing high / low over 52 weeks: ₹1,608.80 / ₹1,114.85.");
    expect(signalDetail("Price is -2.6% from EMA 200.")).toBe("Price is −2.6% from EMA 200.");
    expect(signalDetail("Previous-week MACD -3.38; signal -1.47.")).toBe("Previous-week MACD −3.38; signal −1.47.");
    expect(signalDetail("Daily RSI (14): 39.4; bearish price regime.")).toBe("Daily RSI (14): 39.4; bearish price regime.");
    expect(signalDetail("Beta-adjusted relative strength percentile: 7.9; benchmark: Nifty 50.")).toBe("Beta-adjusted relative strength percentile: 7.9; benchmark: Nifty 50.");
    const { container } = report();
    const notes = Array.from(container.querySelectorAll(".pzt-sg-n small")).map((e) => e.textContent).join(" | ");
    expect(notes).toMatch(/Close ₹179\.10; EMA 20 ₹180\.83/);
    expect(notes).not.toMatch(/(^|[\s(:])-\d/);
  });
  it("16. each signal list shows its first five, then \"Show N more signals\"; it opens and closes", () => {
    const { container } = report();
    const cols = container.querySelectorAll("#pzr-technical .pzt-col");
    expect(SIGNALS_SHOWN).toBe(5);
    const st = cols[0];
    expect(st.querySelectorAll(".pzt-sgl > li")).toHaveLength(5);
    const b = within(st as HTMLElement).getByRole("button", { name: "Show 9 more signals" });
    expect(b.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(b);
    expect(st.querySelectorAll(".pzt-sgl > li")).toHaveLength(14);
    expect(b.textContent).toBe("Show fewer");
    expect(within(cols[1] as HTMLElement).getByRole("button", { name: "Show 8 more signals" })).toBeTruthy();
  });
  it("9. the trend map box has the light fill of the other boxes", () => {
    expect(src("styles/prism-trend-boxes.css")).toMatch(/\.pzr-rep \.pzt-mapblk \{[^}]*border: 1px solid var\(--border\); background: var\(--s1\);/);
  });
  it("10. 03: the two bar charts on the top row (wide), the three line charts below; the enlarge button on the title row", () => {
    const { container } = report();
    const figs = Array.from(container.querySelectorAll(".pzr-chs.pzr-chs-2x3 > figure")).map((f) => f.className);
    expect(figs).toEqual(["pzr-ch pzr-ch-bars", "pzr-ch pzr-ch-bars", "pzr-ch pzr-ch-line", "pzr-ch pzr-ch-line", "pzr-ch pzr-ch-line"]);
    expect(css).toMatch(/\.pzr-chs\.pzr-chs-2x3 \{ grid-template-columns: repeat\(6, minmax\(0, 1fr\)\); \}\s*\.pzr-rep \.pzr-chs\.pzr-chs-2x3 > \.pzr-ch-bars \{ grid-column: span 3; \}\s*\.pzr-rep \.pzr-chs\.pzr-chs-2x3 > \.pzr-ch-line \{ grid-column: span 2; \}/);
    expect(css).toContain(":root:root .pzr-rep figure.pzr-ch > .cz > .cz-slot { padding-top: 0; }");
    // quarterly keeps two bars and three lines too
    fireEvent.click(screen.getByRole("button", { name: "Quarterly" }));
    expect(container.querySelectorAll(".pzr-chs-2x3 > .pzr-ch-bars")).toHaveLength(2);
    expect(container.querySelectorAll(".pzr-chs-2x3 > .pzr-ch-line")).toHaveLength(3);
  });
  it("15. every year label is centred under its bar or point", () => {
    const { container } = report();
    const ax = Array.from(container.querySelectorAll("text.pzr-ax"));
    expect(ax.length).toBeGreaterThan(10);
    for (const t of ax) expect(t.getAttribute("text-anchor")).toBe("middle");
  });
  it("5. 04: the source note said once (not on each card); \"Show as table\" at the end of the description line", () => {
    const { container } = report();
    const cards = Array.from(container.querySelectorAll("#valuation .pzr-peer"));
    expect(cards).toHaveLength(3);
    for (const c of cards) expect(c.textContent).not.toMatch(/Source:|does not state/);
    expect(benchmarkSources(peerRows(R), R.benchmark?.note)).toEqual({ common: SECTOR_SOURCE_ONCE, perCard: false });
    const desc = container.querySelector("#valuation .pzh-t > p")!;
    expect(within(desc as HTMLElement).getByRole("button", { name: "Show as table" })).toBeTruthy();
    expect(container.querySelector("#valuation .pzr-cfoot")).toBeNull();
    // different notes stay on their own cards
    const mixed = peerRows(R).map((r, i) => (i === 0 && r.detail ? { ...r, detail: { ...r.detail, asOf: "2026-10-01" } } : r));
    expect(benchmarkSources(mixed, R.benchmark?.note).perCard).toBe(true);
  });
  it("18. 05: the closed boxes side by side in one row (three for an admin), one under the other on a phone", () => {
    const { container } = report();
    const row = container.querySelector("#notes .pzr-cols.pzr-cols-row") as HTMLElement;
    expect(row.children).toHaveLength(3);
    expect(row.style.getPropertyValue("--n")).toBe("3");
    expect(css).toContain(".pzr-rep .pzr-cols.pzr-cols-row { grid-template-columns: repeat(var(--n, 3), minmax(0, 1fr)); align-items: start; }");
    expect(css).toMatch(/@media \(max-width: 700px\) \{ \.pzr-rep \.pzr-cols\.pzr-cols-row \{ grid-template-columns: minmax\(0, 1fr\); \} \}/);
    fireEvent.click(within(row).getByRole("button", { name: /Review notes/ }));
    expect(within(row).getByRole("button", { name: /Review notes/ }).getAttribute("aria-expanded")).toBe("true");
  });
  it("8. the \"Prepared for\" stamp is at the end of the report, without the name or the role", () => {
    const { container } = report();
    const rep = container.querySelector(".pzr-rep")!;
    expect(rep.lastElementChild!.className).toBe("pzr-viewer-f");
    expect(rep.querySelector(".pzr-cardtop .pzr-viewer")).toBeNull();
    expect(rep.lastElementChild!.textContent).toMatch(/^Prepared for you · Report FL-RELI-\d{4}-[A-Z0-9]{4} · For personal use$/);
    expect(container.textContent).not.toMatch(/Administrator|\bPJ\b|pj@example/);
  });
});

describe("task #726: the header and the footer", () => {
  it("6. \"Company report\" opens this company's own report", () => {
    page();
    const a = screen.getByRole("link", { name: /Company report/ });
    expect(a.getAttribute("href")).toBe("/stocks/RELIANCE");
    expect(resolveLink({ to: "/stocks/TCS", label: "Company report" })).toEqual({ to: "/stocks/TCS", label: "Company report", primary: false });
  });
  it("19. the company search sits in the header box with a shorter hint; its list is capped at about nine rows and scrolls inside", () => {
    const { container } = page();
    const head = container.querySelector("section.ph.ph-prism.ph-haspick")!;
    const box = head.querySelector(".ph-main > .ph-aside .pzr-pick.pzr-pick-head input")!;
    expect(box.getAttribute("placeholder")).toBe("Search a company, e.g. TCS");
    expect(container.querySelector(".pzr-pagebar")).toBeNull();
    expect(ph).toMatch(/@media \(min-width: 900px\) \{[^@]*\.ph\.ph-haspick \.ph-aside \{ position: absolute; top: 0; right: 0; width: min\(420px, 40%\); margin: 0; \}/);
    expect(ph).toContain(":root:root .ph-aside .pzr-pick-head .pm-sug { top: calc(100% + 6px); max-height: min(380px, 60vh); overflow-y: auto; overscroll-behavior: contain; }");
    expect(ph).toMatch(/\.pm-sug button > \* \{[^}]*overflow: hidden; text-overflow: ellipsis; white-space: nowrap; \}/);
    expect(ph).toContain(":root:root .ph-aside .pzr-pick-head .sf-panel { max-height: min(420px, 70vh); overflow-y: auto; overscroll-behavior: contain; }");
  });
  it("7. phone: the four buttons under the title wrap onto a second line instead of scrolling sideways", () => {
    page();
    expect(screen.getAllByRole("link").filter((l) => l.className.includes("ph-lk")).map((l) => l.textContent)).toEqual(["Advanced screener→", "Company report→", "Compare→"]);
    expect(ph).toMatch(/@media \(max-width: 720px\) \{\s*:root:root main \.ph\.ph-prism \.ph-row \{ flex-wrap: wrap; overflow: visible; margin-inline: 0; padding: 2px 0; \}/);
  });
  it("14. the site footer: six balanced link columns with gold headings (the shared footer of task #725)", () => {
    const l = src("components/Layout.tsx");
    expect(l).toContain('import "../styles/footer725.css";');
    expect(l).toContain('<div className="fcols fx-fcols fx-f6">');
    expect(src("styles/footer725.css")).toContain(".fx-fcols.fx-f6{display:grid;grid-template-columns:repeat(6,minmax(0,1fr))!important;");
  });
});
