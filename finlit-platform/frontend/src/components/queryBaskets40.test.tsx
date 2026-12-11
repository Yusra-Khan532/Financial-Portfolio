// @vitest-environment jsdom
// Developer file 40 (founder, 25 Nov 2026): "merge query builder and my baskets page in one"; /baskets opens it there; the menus have one entry, Query builder.
// Task #501 (2 Dec 2026): My saved baskets is a section of its own below the query (no longer a drop-down between the rules and the examples), with
// "Saved baskets: n / max", each basket's conditions and last update, and Run again, Edit, Rename, Duplicate and Delete.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Basket } from "../lib/query";

const st: { user: object | null; data: { baskets: Basket[]; max: number; plan: "basic" | "silver" | "gold" } | undefined } = { user: { id: "u1" }, data: undefined };
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: st.user }) }));
vi.mock("../lib/demo", () => ({ DEMO: false }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn() }), TIER: { basic: { n: "Free", ic: "sprout" }, silver: { n: "Silver", ic: "medal" }, gold: { n: "Gold", ic: "crown" } } }));
vi.mock("../lib/query", async (orig) => ({
  ...(await orig<typeof import("../lib/query")>()),
  useBaskets: () => ({ data: st.data, isLoading: false, isError: false, refetch: vi.fn() }),
  useBasketActions: () => ({ update: { mutate: vi.fn(), isPending: false }, duplicate: { mutate: vi.fn(), isPending: false }, remove: { mutate: vi.fn() } }),
}));
import { BasketsView, basketsLine } from "./BasketsView";
import { MENU, menuMatch } from "../lib/nav";
import { HUBS, toolsForPage } from "../lib/mobileNav";
import { faqForPath } from "../lib/pageFaqs";

const SRC = resolve(__dirname, "..");
const read = (p: string) => readFileSync(resolve(SRC, p), "utf8");
const bk = (id: string, name: string, query: string, count: number): Basket => ({ id, name, query, note: null, columns: [], sort: null, recent: false, createdAt: "2026-11-02T09:00:00Z", updatedAt: "2026-11-20T09:00:00Z", count, countedAt: null, status: "ok", stale: false });
const THREE = [bk("a", "Quality compounders", "ROCE > 20", 64), bk("b", "Cheap and profitable", "P/E < 15 AND P/B < 2", 118), bk("c", "Large and profitable", "Size = large\nROE > 15", 71)];
const view = (onOpen = vi.fn(), onRun = vi.fn(), current: string | null = null, onExamples = vi.fn()) =>
  render(<MemoryRouter><BasketsView onOpen={onOpen} onRun={onRun} onExamples={onExamples} current={current} /></MemoryRouter>);
afterEach(() => { cleanup(); st.user = { id: "u1" }; st.data = undefined; });

describe("My saved baskets on the Query builder page (task #501)", () => {
  it("always shown (no drop-down): the summary 'Saved baskets: n / max' and the first three baskets", () => {
    st.data = { baskets: THREE, max: 100, plan: "gold" };
    view();
    expect(screen.getByRole("heading", { name: /My saved baskets/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^My baskets/ })).toBeNull();
    expect(document.querySelector(".qb-bks-pill")!.textContent).toBe("Saved baskets: 3 / 100");
    expect(document.querySelectorAll(".qb-bk")).toHaveLength(3);
  });

  it("each basket shows its conditions and last update; Run again and Edit hand it to the page; Rename, Duplicate and Delete stay", () => {
    st.data = { baskets: THREE, max: 100, plan: "gold" };
    const onOpen = vi.fn(), onRun = vi.fn();
    view(onOpen, onRun, "b");
    expect(screen.getByText("118")).toBeTruthy();
    expect(screen.getByText("In the query box")).toBeTruthy();
    const card = document.querySelectorAll(".qb-bk")[1];
    expect(card.querySelector(".qb-bkm")!.textContent).toMatch(/^2 conditions · Updated /);
    fireEvent.click(screen.getByRole("button", { name: "Edit Cheap and profitable in the query box" })); expect(onOpen).toHaveBeenCalledWith(THREE[1]);
    fireEvent.click(screen.getByRole("button", { name: "Run Cheap and profitable again" })); expect(onRun).toHaveBeenCalledWith(THREE[1]);
    for (const b of ["Rename", "Duplicate", "Delete"]) expect(screen.getAllByRole("button", { name: new RegExp(b) })).toHaveLength(3);
  });

  it("more than three: View all baskets shows the rest", () => {
    st.data = { baskets: [...THREE, bk("d", "Fourth", "ROE > 10", 900)], max: 100, plan: "gold" };
    view();
    expect(document.querySelectorAll(".qb-bk")).toHaveLength(3);
    fireEvent.click(screen.getByRole("button", { name: "View all baskets (4)" }));
    expect(document.querySelectorAll(".qb-bk")).toHaveLength(4);
  });

  it("no baskets: one empty state (no empty cards) that explains and offers the examples; signed out: what signing in gives", () => {
    st.data = { baskets: [], max: 3, plan: "basic" };
    const ex = vi.fn();
    view(vi.fn(), vi.fn(), null, ex);
    expect(screen.getByText("No baskets yet")).toBeTruthy();
    expect(screen.getByText(/revisit them without rebuilding/)).toBeTruthy();
    expect(document.querySelectorAll(".qb-bk")).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Start from an example" })); expect(ex).toHaveBeenCalledOnce();
    cleanup(); st.user = null;
    view();
    expect(screen.getByText("Sign in to keep baskets")).toBeTruthy();
    expect(basketsLine(false, undefined)).toBe("Sign in to keep your queries");
  });

  it("all used: the limit and the next plan", () => {
    st.data = { baskets: THREE, max: 3, plan: "basic" };
    view();
    expect(document.querySelector(".qb-bkbar")!.textContent).toContain("All 3 baskets used · More with Silver");
  });
});

describe("one page, one menu entry", () => {
  it("the page puts My saved baskets after the query, the results and the save panel, and before the rules (task #501); View my baskets opens it", () => {
    const qb = read("pages/QueryBuilder.tsx");
    const e = qb.indexOf('className="card qb-examples"'), q = qb.indexOf('className="card qb-ed"'), s = qb.indexOf('className="card qb-save"'), b = qb.indexOf("<BasketsView "), r = qb.indexOf("<QueryRules ");
    expect(e).toBeGreaterThan(0); expect(q).toBeGreaterThan(e); expect(s).toBeGreaterThan(q); expect(b).toBeGreaterThan(s); expect(r).toBeGreaterThan(b);
    expect(qb).not.toMatch(/to="\/baskets"/);
    expect(qb).toContain("<ScreenerHead ");   // task #542 (item 18): the screener family's pills, in place of the header's two buttons
    expect(qb.match(/onClick=\{showBaskets\}/g)).toHaveLength(1);
  });
  it("/baskets opens the drop-down on the Query builder page (old links and bookmarks keep working)", () => {
    expect(read("App.tsx")).toContain('<Route path="baskets" element={<Navigate to="/query-builder?view=baskets" replace />} />');
    expect(read("App.tsx")).not.toContain("pages/Baskets");
  });
  it("the menus: My baskets is no longer its own entry; Query builder says it holds the baskets, and Find a page finds it by 'baskets'", () => {
    const all = MENU.flatMap((g) => g.items.map((it) => ({ it, g })));
    expect(all.map(({ it }) => it.to)).not.toContain("/baskets");
    const qb = all.find(({ it }) => it.to === "/query-builder")!;
    expect(qb.it.sub).toContain("your baskets on the same page");
    for (const q of ["baskets", "my baskets", "saved queries"]) expect(menuMatch(q, qb.it, qb.g), q).toBe(true);
  });
  it("the phone: no Baskets tab among the portfolio tabs; the screeners' shortcut opens My baskets on the Query builder page", () => {
    expect(HUBS.folio.map((t) => t.to)).not.toContain("/baskets");
    expect(toolsForPage("/screener").map((r) => r.to)).toContain("/query-builder?view=baskets");
  });
  it("the page's questions: the Query builder's and My baskets' as one list; the basket limits are the plans' own", () => {
    const f = faqForPath("/query-builder")!;
    expect(f.items).toHaveLength(12);
    expect(faqForPath("/baskets")).toBeNull();
    const ent = readFileSync(resolve(SRC, "../../backend/finlit/auth/entitlements.py"), "utf8");
    const lim = (plan: string) => Number(new RegExp(`"${plan}": \\{[^}]*"baskets": (\\d+)`).exec(ent)![1]);
    expect(f.items.find((i) => i.q === "How many baskets can I keep?")!.a).toBe(`${lim("basic")} with a free account, ${lim("silver")} on Mutual Fund + ETF, Equity Portfolio and the combined plan, and ${lim("gold")} on Gold and Platinum.`);
    expect(f.items.map((i) => i.q)).not.toContain("How do I create a basket?");
  });
});
