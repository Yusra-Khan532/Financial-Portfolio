// @vitest-environment jsdom
// Task #532 rework (dev pack 44c, updated 4 Dec 16:45). T1: the ratio tiles' rows fill edge to edge whatever the count (7 tiles: 4 + 3 in Full view,
// 2 + 2 + 2 + 1 in side by side), never an empty slot. P6: 01 Company description: no Employees box; the Discover card beside the business card,
// and the short "Not in a theme yet" card for a company Discover has not placed; the Company history line follows both.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUIMaybe: () => ({ has: () => true }) }));
import type { Summary } from "../lib/api";
import { BusinessSection } from "./Sections2";
import { classificationKey } from "../lib/taxonomy";

afterEach(cleanup);
const css = readFileSync(join(__dirname, "../styles/task532b.css"), "utf8");
const all = ["stock2.css", "task502dsec.css", "task502d.css", "premium.css", "theme.css", "task502a.css"].map((f) => readFileSync(join(__dirname, "../styles", f), "utf8")).join("\n");

const S = { profile: { symbol: "TCS", name: "Tata Consultancy Services Ltd", nse: "TCS", bse: "532540", sector: "IT", industry: null, marketCapCr: 1, employees: 607979, website: null,
  description: "Tata Consultancy Services provides IT services. It currently employs 607,979 people." }, dataQuality: {} } as unknown as Summary;
function mount(company: object | null | undefined) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity, enabled: false } } });
  qc.setQueryData(classificationKey("TCS"), null);
  if (company !== undefined) qc.setQueryData(["discovery", "company", "TCS"], company);
  qc.setQueryData(["discovery", "board"], { updated: "2026-12-04", companies: 0, read: 0, days: 90, events: [], eventsTracked: [], caution: "", method: "", efil: {}, themes: [], rows: [] });
  qc.setQueryData(["universe"], { rows: [], asOf: "2026-12-04" });
  return render(<QueryClientProvider client={qc}><MemoryRouter><BusinessSection s={S} /></MemoryRouter></QueryClientProvider>);
}

describe("P6: 01 Company description", () => {
  it("the Employees box goes (the description already gives the number); nothing of it is left in the CSS", () => {
    const { container } = mount(null);
    expect(container.querySelector(".bstats, .bs")).toBeNull();
    expect(container.querySelector(".biz2")!.textContent).not.toContain("Employees");   // the label of the old box (the description's own words are not in the test company)
    expect(all).not.toMatch(/\.bstats|\.bs[\s,{)]|\.bs-[iv]/);
  });
  it("a company Discover has not placed: the short card is the second child of .biz2, beside the business card; Company history follows .biz2", () => {
    const { container } = mount(null);
    const biz = container.querySelector(".biz2")!;
    expect([...biz.children].map((c) => c.className)).toEqual(["card acc acc-key biz-main", "card dth-card dtc dtc-none biz-dsc"]);
    expect(biz.children[1].textContent).toContain("Tata Consultancy Services is not in one yet.");
    expect(biz.nextElementSibling?.className ?? "").not.toContain("dth-card");     // the old place, after Company history, is empty
    expect(container.querySelectorAll(".dth-card")).toHaveLength(1);
  });
  it("while Discover loads, the business card has the row to itself (no empty column, no half card)", () => {
    const { container } = mount(undefined);
    expect(container.querySelector(".biz2")!.children).toHaveLength(1);
  });
  it("side by side from 1,366 px screens (a container query on the section), stacked at 1,280 and narrower; the card's buttons at its foot; the lede 16 px", () => {
    expect(css).toContain(".co-report section.block:has(> .biz2) { container: biz / inline-size; }");
    expect(css).toContain(".co-report .biz2 { grid-template-columns: minmax(0, 1fr); }");
    expect(css).toMatch(/@container biz \(min-width: 1180px\) \{\s*\.co-report \.biz2:has\(> \.dth-card\) \{ grid-template-columns: minmax\(0, 1\.5fr\) minmax\(0, 1fr\); \}/);   // 1,366 px screens side by side, 1,280 stacked
    expect(css).toContain(".co-report .biz2:has(> .dth-card) > .biz-main > .biz-actions { margin-top: auto; }");      // both cards' buttons level, at the foot
    expect(css).toContain(".co-report .biz2 > .dth-card { margin-top: 0; display: flex; flex-direction: column; }");
    expect(css).toContain(".co-report .biz2 > .dth-card .dtc-acts { margin-top: auto; }");
    expect(css).toContain(".co-report .biz2 > .dth-card .dtc-lede { font-size: var(--fs-16); }");   // task #542 item 40: on the type scale (was 15 px)
  });
});

describe("T1: ratio tiles, rows that fill edge to edge", () => {
  it("a wrapping row of tiles, four to a row (4 + 3 with seven), two on a phone and in the side-by-side column, never a fixed grid with an empty slot", () => {
    expect(css).toContain(".co-report .kpis { display: flex; flex-wrap: wrap; }");
    expect(css).toContain(".co-report .kpis > .kpi { flex: 1 1 calc((100% - 3 * 12px) / 4); min-width: 0; }");
    expect(css).toContain("@media (max-width: 520px) { .co-report .kpis > .kpi { flex-basis: calc((100% - 10px) / 2); } }");
    expect(css).toContain('.co-report[data-layout="side"] section.band.hero > .wrap > .kpis > .kpi { flex-basis: calc((100% - 10px) / 2); }');
    expect(css).not.toMatch(/\.kpis \{[^}]*grid-template-columns/);
  });
});
