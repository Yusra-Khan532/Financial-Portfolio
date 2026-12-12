// @vitest-environment jsdom
// Task #551: the AI portfolio summary card, the Fund/Stock page strip and the Dashboard tile. What a member sees is the server's summary laid out as
// the brief says: headline, snapshot, the 2×2 grid (each quadrant with its colour class, icon and name), holding names linked to their pages, "How we
// got this" (metric, yardstick, source, date), thumbs and "Report a mistake" sent with the point's id, Worth reviewing first, data dates, the
// disclaimer; the collapsed state (headline + four counts); the empty and few-holdings states; nothing for a visitor or a plan without the area;
// no advice word in anything the card writes itself.
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AiSummaryCard } from "./AiSummaryCard";
import { SwotStrip, SwotTile, linesFor } from "./SwotBits";
import type { Point, Summary } from "./api";

const st = vi.hoisted(() => ({
  user: { id: "u1" } as { id: string } | null, has: new Set(["mfetf", "equity", "combined"]), gets: [] as string[], sends: [] as { path: string; body: unknown }[],
  reply: null as unknown, fail: 0,
}));
vi.mock("../lib/api", async (orig) => {
  const m = await orig<typeof import("../lib/api")>();
  return { ...m,
    apiGet: async (path: string) => { st.gets.push(path); if (st.fail) throw new m.ApiError(st.fail, { status: "plan_required" }); return typeof st.reply === "function" ? (st.reply as (p: string) => unknown)(path) : st.reply; },
    apiSend: async (_m: string, path: string, body: unknown) => { st.sends.push({ path, body }); return { status: "saved" }; } };
});
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuthMaybe: () => (st.user ? { user: st.user } : { user: null }) }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUIMaybe: () => ({ has: (g: string) => st.has.has(g) }) }));

const how = (metric: string, value: string, yardstick: string, date: string | null = "2026-12-04") => ({ metric, value, yardstick, source: "AMFI NAVs", date, dateWhy: date ? null : "The fund house gives no date for this figure." });
const pt = (id: string, quadrant: Point["quadrant"], text: string, ref: Point["ref"] = null, extra: Partial<Point> = {}): Point => ({
  id, quadrant, focus: id.split(".")[2], severity: 2, holding: null, ref, valueText: "62%", yard: "40%", share: 30, score: 60, text, page: ref?.kind === "fund" ? "fund" : "mfportfolio",
  tax: false, metric: "overlap_pair", source: "AMFI NAVs", asOf: "2026-12-04", how: how("Overlap of two funds", "62%", "over 40%"), ...extra,
});
const SUMMARY: Summary = {
  id: "abc123", kind: "mf", status: "ok", headline: "A well-performing flexi-cap core, but two of your funds hold mostly the same stocks.",
  snapshot: { text: "₹12.4 lakh in 6 funds · XIRR 13.8% a year · 88% equity · Weighted cost 0.82%", value: 1240000, xirr: 13.8, equityShare: 88, cost: 0.82, count: 6 },
  points: {
    S: [pt("mf.S.category.top", "S", "**HDFC Flexi Cap** is in the top quartile of its category over 3 and 5 years.", { kind: "fund", code: 118955 }, { holding: "HDFC Flexi Cap" }),
      pt("mf.S.cost.low", "S", "92% of your money is in Direct plans.")],
    W: [pt("mf.W.overlap", "W", "**Fund A** and **Fund B** share 62% of their stocks.", { kind: "pair", codes: [101, 102] }, { page: "compare" })],
    O: [],
    T: [pt("mf.T.smallcap", "T", "Small caps are 38% of your equity.", null, { how: how("Small-cap share of equity", "38%", "over 30%", null) })],
  },
  review: [{ id: "mf.W.overlap", quadrant: "W", holding: "Fund A", ref: { kind: "pair", codes: [101, 102] }, page: "compare", pageName: "Compare", text: "**Fund A** and **Fund B** share 62% of their stocks.", headline: "" },
    { id: "mf.T.smallcap", quadrant: "T", holding: null, ref: null, page: "overlap", pageName: "Overlap", text: "Small caps are 38% of your equity.", headline: "" }],
  skipped: [{ id: "mf.T.manager", focus: "Manager change", why: "FinLit has no record of fund manager changes yet." }],
  notes: [{ name: "Fund C", checks: ["x"], why: "short", text: "**Fund C**: 2 checks left out because the data is short or missing." }],
  dates: [{ key: "nav", label: "NAV", date: "2026-12-04", text: "NAV 4 Dec 2026", stale: false }, { key: "holdings", label: "Fund holdings", date: "2026-10-31", text: "Fund holdings 31 Oct 2026", stale: true }],
  goalNote: "No goal was given, so this view assumes a long horizon (5+ years).", note: null,
  disclaimer: "Describes your holdings from their NAVs, filings and prices; not a recommendation. General information, not investment advice.",
  nothing: "Nothing notable", wording: "rules", updatedAt: "2026-12-04T08:35:00Z", rulesVersion: "2026-12-06.1",
  goal: { years: null, risk: null, band: { label: "a long horizon (5+ years)", equity_min: 50, equity_max: 90, smallmid_max: 55 } },
  tabs: ["combined", "mf", "eq"], counts: { mf: 6, eq: 4 },
};

const wrap = (ui: React.ReactNode) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);
};
const card = () => document.querySelector("#ai-summary") as HTMLElement;
// the site's standing list and the brief's guardrail words; the card's own words must never contain them
const ADVICE = /\b(buy|buying|sell|selling|hold|holding on|reduce|avoid|accumulate|target|best|multibagger|top pick|exit|switch|add more|book profit|recommend\w*)\b/i;

beforeEach(() => { st.user = { id: "u1" }; st.has = new Set(["mfetf", "equity", "combined"]); st.gets = []; st.sends = []; st.reply = SUMMARY; st.fail = 0; localStorage.clear(); });
afterEach(cleanup);

describe("AI summary card (task #551)", () => {
  it("lays out the summary: headline, snapshot, the four quadrants with icon and name, links, review, dates, disclaimer, Updated", async () => {
    wrap(<AiSummaryCard start="mf" />);
    await screen.findByText(SUMMARY.headline!);
    expect(st.gets[0]).toBe("/api/me/portfolio-summary?kind=mf");
    expect(card().textContent).toContain("₹12.4 lakh in 6 funds · XIRR 13.8% a year · 88% equity · Weighted cost 0.82%");
    for (const [q, name] of [["S", "Strengths"], ["W", "Weaknesses"], ["O", "Opportunities"], ["T", "Threats"]]) {
      const box = card().querySelector(`.aisw-q-${q}`) as HTMLElement;
      expect(box.querySelector("h3")!.textContent).toContain(name);
      expect(box.querySelector(".aisw-dot svg")).not.toBeNull();   // an icon as well as the colour
    }
    expect(card().querySelector(".aisw-q-O")!.textContent).toContain("Nothing notable");
    expect(screen.getByRole("link", { name: "HDFC Flexi Cap" }).getAttribute("href")).toBe("/funds/118955");
    expect(screen.getAllByRole("link", { name: "Fund A" })[0].getAttribute("href")).toBe("/funds/compare?ids=101,102");
    const rev = card().querySelector(".aisw-rev") as HTMLElement;
    expect(rev.textContent).toContain("Worth reviewing first");
    expect(rev.querySelectorAll("li")).toHaveLength(2);
    expect([...rev.querySelectorAll("a.aisw-go")].map((a) => a.getAttribute("href"))).toEqual(["/funds/compare?ids=101,102", "/mf-portfolio"]);
    expect(card().querySelector(".aisw-dates")!.textContent).toContain("NAV 4 Dec 2026");
    expect(card().querySelector(".aisw-stale")!.textContent).toBe("Fund holdings 31 Oct 2026 (older than usual)");
    expect(card().querySelector(".aisw-disc")!.textContent).toBe(SUMMARY.disclaimer);
    expect(card().querySelector(".aisw-upd")!.textContent).toMatch(/^Updated 4 Dec 2026, \d\d:\d\d/);
    expect([...card().querySelectorAll("[role=tab]")].map((t) => t.textContent)).toEqual(["Overall", "Mutual funds", "Stocks"]);
    expect(card().textContent).toContain("Checks not run (1)");
  });

  it("shows only the tabs the server offers, and a tab reads that view", async () => {
    st.reply = (p: string) => ({ ...SUMMARY, kind: p.includes("kind=eq") ? "eq" : "mf", tabs: ["mf", "eq"] });
    wrap(<AiSummaryCard start="mf" />);
    await screen.findByText(SUMMARY.headline!);
    expect([...card().querySelectorAll("[role=tab]")].map((t) => t.textContent)).toEqual(["Mutual funds", "Stocks"]);
    await act(async () => { fireEvent.click(screen.getByRole("tab", { name: "Stocks" })); });
    await waitFor(() => expect(st.gets).toContain("/api/me/portfolio-summary?kind=eq"));
    expect(screen.getByRole("tab", { name: "Stocks" }).getAttribute("aria-selected")).toBe("true");
  });

  it("moves to a view the member has when Overall is not theirs (funds only)", async () => {
    st.reply = (p: string) => (p.includes("kind=combined") ? { ...SUMMARY, kind: "combined", status: "empty", message: "The overall view needs both funds and stocks.", tabs: ["mf", "eq"] } : { ...SUMMARY, tabs: ["mf", "eq"] });
    wrap(<AiSummaryCard start="combined" />);
    await waitFor(() => expect(st.gets).toContain("/api/me/portfolio-summary?kind=mf"));
    await screen.findByText(SUMMARY.headline!);
  });

  it("collapses to the headline and the four counts, and keeps the choice", async () => {
    wrap(<AiSummaryCard start="mf" />);
    await screen.findByText(SUMMARY.headline!);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: /Show less/ })); });
    expect(card().querySelector(".aisw-grid")).toBeNull();
    expect(card().querySelector(".aisw-hl")!.textContent).toBe(SUMMARY.headline);
    expect(card().querySelector(".aisw-counts")!.textContent).toBe("2 strengths, 1 weakness, 0 opportunities, 1 threat");
    expect(card().querySelectorAll(".aisw-counts svg")).toHaveLength(4);
    expect(localStorage.getItem("finlit-swot-open")).toBe("0");
    cleanup();
    wrap(<AiSummaryCard start="mf" />);
    await screen.findByText(SUMMARY.headline!);
    expect(screen.getByRole("button", { name: /Show the summary/ }).getAttribute("aria-expanded")).toBe("false");
  });

  it("'How we got this' shows the metric, value, yardstick, source and date (or why there is no date)", async () => {
    wrap(<AiSummaryCard start="mf" />);
    await screen.findByText(SUMMARY.headline!);
    const buttons = screen.getAllByRole("button", { name: "How we got this" });
    expect(buttons).toHaveLength(4);
    await act(async () => { fireEvent.click(buttons[0]); });
    const dl = card().querySelector(".aisw-how") as HTMLElement;
    expect(dl.textContent).toContain("MetricOverlap of two funds");
    expect(dl.textContent).toContain("Yardstickover 40%");
    expect(dl.textContent).toContain("SourceAMFI NAVs");
    expect(dl.textContent).toContain("Date4 Dec 2026");
    await act(async () => { fireEvent.click(buttons[0]); fireEvent.click(buttons[3]); });
    expect(card().querySelector(".aisw-how")!.textContent).toContain("DateThe fund house gives no date for this figure.");
  });

  it("thumbs and 'Report a mistake' are sent with the summary id and the point id", async () => {
    wrap(<AiSummaryCard start="mf" />);
    await screen.findByText(SUMMARY.headline!);
    await act(async () => { fireEvent.click(screen.getAllByRole("button", { name: "Useful point" })[0]); });
    expect(st.sends[0]).toEqual({ path: "/api/me/portfolio-summary/feedback", body: { kind: "mf", id: "abc123", pointId: "mf.S.category.top", vote: "up" } });
    expect(screen.getAllByRole("button", { name: "Useful point" })[0].getAttribute("aria-pressed")).toBe("true");
    await act(async () => { fireEvent.click(screen.getAllByRole("button", { name: "Report a mistake" })[2]); });
    fireEvent.change(screen.getByLabelText(/What looks wrong/), { target: { value: "Fund B was sold" } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Send to the team" })); });
    expect(st.sends[1].body).toEqual({ kind: "mf", id: "abc123", pointId: "mf.W.overlap", vote: "report", note: "Fund B was sold" });
    expect(card().textContent).toContain("Thanks: the team will check this point.");
  });

  it("the goal is sent with the request and kept for the next visit", async () => {
    wrap(<AiSummaryCard start="mf" />);
    await screen.findByText(SUMMARY.headline!);
    await act(async () => { fireEvent.change(screen.getByLabelText("Your goal is"), { target: { value: "2" } }); });
    await waitFor(() => expect(st.gets).toContain("/api/me/portfolio-summary?kind=mf&horizon=2"));
    expect(JSON.parse(localStorage.getItem("finlit-swot-goal")!)).toEqual({ years: 2, risk: null });
  });

  it("is read again after the holdings change", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const view = (sig: string) => <QueryClientProvider client={client}><MemoryRouter><AiSummaryCard start="mf" sig={sig} /></MemoryRouter></QueryClientProvider>;
    const r = render(view("a"));
    await screen.findByText(SUMMARY.headline!);
    expect(st.gets).toHaveLength(1);
    r.rerender(view("b"));
    await waitFor(() => expect(st.gets).toHaveLength(2), { timeout: 4000 });
  }, 8000);

  it("empty: says why, with the page's add or import button", async () => {
    st.reply = { ...SUMMARY, status: "empty", headline: null, message: "Add your mutual fund holdings to get a summary.", points: { S: [], W: [], O: [], T: [] }, review: [] };
    wrap(<AiSummaryCard start="mf" addAction={<button type="button">Import a statement</button>} />);
    await screen.findByText("Add your mutual fund holdings to get a summary.");
    expect(screen.getByRole("button", { name: "Import a statement" })).toBeTruthy();
    expect(card().querySelector(".aisw-grid")).toBeNull();
    expect(card().querySelector(".aisw-disc")).not.toBeNull();
  });

  it("few holdings: only Strengths and Weaknesses, with the note", async () => {
    st.reply = { ...SUMMARY, status: "few", note: "With fewer than 2 funds, the summary shows Strengths and Weaknesses only; add more holdings for the full view." };
    wrap(<AiSummaryCard start="mf" />);
    await screen.findByText(SUMMARY.headline!);
    expect(card().querySelectorAll(".aisw-q")).toHaveLength(2);
    expect(card().querySelector(".aisw-q-O")).toBeNull();
    expect(card().querySelector(".aisw-few")!.textContent).toContain("Strengths and Weaknesses only");
  });

  it("nothing for a visitor, and nothing when the plan does not include it (403)", async () => {
    st.user = null;
    wrap(<AiSummaryCard start="mf" />);
    expect(card()).toBeNull();
    expect(st.gets).toHaveLength(0);
    cleanup();
    st.user = { id: "u1" }; st.fail = 403;
    wrap(<AiSummaryCard start="mf" />);
    await waitFor(() => expect(st.gets).toHaveLength(1));
    await waitFor(() => expect(card()).toBeNull());
  });

  it("the card's own words carry no advice word (the server's sentences are guarded by the backend tests)", async () => {
    wrap(<AiSummaryCard start="mf" />);
    await screen.findByText(SUMMARY.headline!);
    await act(async () => { for (const b of screen.getAllByRole("button", { name: "How we got this" })) fireEvent.click(b); fireEvent.click(screen.getAllByRole("button", { name: "Report a mistake" })[0]); });
    const own = card().cloneNode(true) as HTMLElement;
    own.querySelectorAll(".aisw-txt, .aisw-rev li > span:last-child, .aisw-snap, .aisw-hl, .aisw-disc, .aisw-more li, .aisw-how dd, .aisw-note").forEach((n) => n.remove());
    expect(own.textContent).not.toMatch(ADVICE);
    // and the goal row's guide line, which the card writes itself
    expect(card().querySelector(".aisw-band")!.textContent).not.toMatch(ADVICE);
  });
});

describe("In your portfolio strip and Dashboard tile (task #551)", () => {
  it("linesFor picks a fund's own lines (alone or in a pair) and a stock's", () => {
    expect(linesFor(SUMMARY.points, { code: 118955 }).map((p) => p.id)).toEqual(["mf.S.category.top"]);
    expect(linesFor(SUMMARY.points, { code: 102 }).map((p) => p.id)).toEqual(["mf.W.overlap"]);
    expect(linesFor(SUMMARY.points, { code: 999 })).toEqual([]);
    expect(linesFor({ S: [pt("eq.S.x", "S", "x", { kind: "stock", symbol: "TCS" })] }, { symbol: "TCS" })).toHaveLength(1);
  });

  it("the Fund page strip shows the member's lines about that fund, with source and date, and links to the card", async () => {
    wrap(<SwotStrip code={118955} />);
    await screen.findByText("In your portfolio");
    const s = document.querySelector(".aisw-strip") as HTMLElement;
    expect(s.querySelectorAll("li")).toHaveLength(1);
    expect(s.textContent).toContain("HDFC Flexi Cap is in the top quartile");
    expect(s.textContent).toContain("AMFI NAVs, 4 Dec 2026");
    expect(s.textContent).toContain("Strength");
    expect(screen.getByRole("link", { name: "Your full AI summary →" }).getAttribute("href")).toBe("/mf-portfolio#ai-summary");
  });

  it("no strip for a fund without a line, for a visitor, or without the fund area", async () => {
    wrap(<SwotStrip code={999} />);
    await waitFor(() => expect(st.gets).toHaveLength(1));
    expect(document.querySelector(".aisw-strip")).toBeNull();
    cleanup(); st.gets = []; st.user = null;
    wrap(<SwotStrip code={118955} />);
    expect(document.querySelector(".aisw-strip")).toBeNull();
    cleanup(); st.user = { id: "u1" }; st.has = new Set(["equity"]);
    wrap(<SwotStrip code={118955} />);
    expect(document.querySelector(".aisw-strip")).toBeNull();
    expect(st.gets).toHaveLength(0);
  });

  it("the Dashboard tile shows the headline and the top item worth reviewing, linking to the card", async () => {
    st.reply = { ...SUMMARY, kind: "combined" };
    wrap(<SwotTile />);
    await screen.findByText(SUMMARY.headline!);
    expect(st.gets[0]).toBe("/api/me/portfolio-summary?kind=combined");
    const t = document.querySelector(".aisw-tile") as HTMLElement;
    expect(t.textContent).toContain("Worth reviewing first: Fund A and Fund B share 62% of their stocks.");
    expect(screen.getByRole("link", { name: "Open the summary →" }).getAttribute("href")).toBe("/my-investments#ai-summary");
  });

  it("the tile starts from the side the plan allows", async () => {
    st.has = new Set(["mfetf"]);
    st.reply = { ...SUMMARY, tabs: ["mf"] };
    wrap(<SwotTile />);
    await screen.findByText(SUMMARY.headline!);
    expect(st.gets[0]).toBe("/api/me/portfolio-summary?kind=mf");
    expect(screen.getByRole("link", { name: "Open the summary →" }).getAttribute("href")).toBe("/mf-portfolio#ai-summary");
  });
});

describe("AI summary card keeps its tabs after a failure (task #616 rework 2)", () => {
  it("a tab whose answer fails leaves the other tabs in place, so the member can switch back", async () => {
    st.reply = (p: string) => { if (p.includes("kind=eq")) throw new Error("503 busy"); return { ...SUMMARY, kind: "mf", tabs: ["combined", "mf", "eq"] }; };
    wrap(<AiSummaryCard start="mf" />);
    await screen.findByText(SUMMARY.headline!);
    await act(async () => { fireEvent.click(screen.getByRole("tab", { name: "Stocks" })); });
    await waitFor(() => expect(st.gets).toContain("/api/me/portfolio-summary?kind=eq"));
    await waitFor(() => expect(screen.queryByText(SUMMARY.headline!)).toBeNull());
    expect([...card().querySelectorAll("[role=tab]")].map((t) => t.textContent)).toEqual(["Overall", "Mutual funds", "Stocks"]);
    await act(async () => { fireEvent.click(screen.getByRole("tab", { name: "Mutual funds" })); });
    await screen.findByText(SUMMARY.headline!);
  });
});
