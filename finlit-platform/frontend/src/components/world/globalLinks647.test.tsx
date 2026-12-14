// @vitest-environment jsdom
// Task #647, Global Desk Part 18 (docs/WORLD.md D113-D116): Global links on the company report, the sector pages and the fund and ETF pages.
// What must hold: nothing at all (and no request) while the desk is closed to the reader; once open, the block with "Exposure, not a forecast",
// each story's link labelled with how it reaches (names the company, through a filing, through a channel rule) and its line, the driver's
// routes, the disclosed figure with its report and page, the honest empty state, the parts a plan does not open named with the plans that
// open them, a fund's covered share of weight, the plan lock card on a 403, "Administrators only" while the desk is closed to members, and the
// fixed disclaimer verbatim. Never an advice word. The fixture is the backend's own assembly (finlit/world/links.py) written as JSON.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import FIX from "./links647.fixture.json";
import { FIXED_DISCLAIMER } from "../../lib/pageDisclaimer";
import { STRICT_ADVICE } from "../../lib/worldWording";
import { linksUrl, pct, sourceLine, type LinkFact } from "../../lib/worldLinks";

const calls: string[] = [];
let status: unknown = { desk: false, adminOnly: false };
let answer: unknown = null;
let fail: { status: number; body: Record<string, string> } | null = null;
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return {
    ...real,
    apiGet: async (url: string) => {
      calls.push(url);
      if (url === "/api/world/status") return status;
      if (url.startsWith("/api/world/links/")) {
        if (fail) throw new real.ApiError(fail.status, fail.body);
        return answer;
      }
      throw new Error("unexpected " + url);
    },
  };
});
import { GlobalLinksSlot } from "./GlobalLinksSlot";

function show(kind: "stock" | "sector" | "fund" | "etf", id: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter><GlobalLinksSlot kind={kind} id={id} /></MemoryRouter></QueryClientProvider>);
}
const block = () => document.querySelector(".wgl") as HTMLElement;
const textOf = (el: HTMLElement) => (el.textContent || "").replace(/\s+/g, " ");

beforeEach(() => { calls.length = 0; status = { desk: true, adminOnly: false }; answer = null; fail = null; });
afterEach(() => cleanup());

describe("Global links (task #647)", () => {
  it("shows nothing and asks nothing while the desk is closed to the reader", async () => {
    status = { desk: false, adminOnly: false };
    answer = FIX.admin;
    const r = show("stock", "ASIANPAINT");
    await waitFor(() => expect(calls).toContain("/api/world/status"));
    await new Promise((res) => setTimeout(res, 30));
    expect(r.container.innerHTML).toBe("");
    expect(calls.some((u) => u.startsWith("/api/world/links/"))).toBe(false);
  });

  it("labels each story with how it reaches the company, and prints routes, figures, statistics and the fixed disclaimer", async () => {
    answer = FIX.admin;
    status = { desk: true, adminOnly: true };
    show("stock", "asianpaint");
    await screen.findByText("Stories in the last 7 days");
    expect(calls).toContain("/api/world/links/stock/ASIANPAINT");
    const el = block(), t = textOf(el);
    expect(screen.getByText("Exposure, not a forecast")).toBeTruthy();
    expect(screen.getByText("Administrators only")).toBeTruthy();
    expect(screen.getByText("Names the company")).toBeTruthy();
    expect(screen.getByText("Linked through a filing")).toBeTruthy();
    // task #725 (changes 35, 58): on the company report the "The story's reports name …" line adds nothing to the label, so it is the row's title
    expect(el.querySelector("a[href='/world/story/9']")!.closest(".wgl-story-h")!.getAttribute("title")).toBe("The story's reports name Asian Paints.");
    expect(t).toContain("Crude oil: linked through raw materials priced off crude oil, share of raw materials: 38% (Annual Report 2025-26, FY26, p. 112)");
    expect(t).toContain("Crude oil reaches Paints (basic industry) through the input cost channel (direct link)");
    expect(t).toContain("Sector heat for Consumer Durables, last 7 days");
    expect(t).toContain("Asian Paints reports 38% crude-linked materials.");   // the v2 card's company line (Equity plans up)
    const src = screen.getAllByRole("link", { name: "Annual Report 2025-26, FY26, p. 112", hidden: true })[0] as HTMLAnchorElement;   // task #725 (change 33): in a tab not open yet
    expect(src.href).toBe("https://example.org/ar.pdf");
    expect(t).toContain("Past co-movement, not a forecast. Computed by FinLit.");
    // task #725 (change 17): the true minus sign. Change 36: on the company report the figure sits in the statistics table, its sentence behind the i
    expect(el.querySelector(".fx-st-t .fx-sc-t b")!.textContent).toBe("−0.31%");
    fireEvent.click(el.querySelector(".fx-st-t .fx-sc-i button")!);
    expect(document.body.textContent).toContain("Paints moved on average −0.31%");
    expect(el.querySelector(".wgl-disc")!.textContent!.endsWith(FIXED_DISCLAIMER)).toBe(true);
    expect(el.querySelector("a[href='/world/story/9']")).toBeTruthy();
  });

  it("gives the Free plan the sector part and names the plans that open the rest", async () => {
    answer = FIX.free;
    show("stock", "ASIANPAINT");
    await screen.findByText("Stories in the last 7 days");
    const t = textOf(block());
    expect(screen.queryByText("Names the company")).toBeNull();
    expect(screen.queryByText("Linked through a filing")).toBeNull();
    expect(t).toContain("1 more story names the company or links through its own reports.");
    expect(t).toContain(FIX.free.locked.company!.detail);
    expect(t).toContain(FIX.free.locked.gold!.detail);
    expect(t).toContain(FIX.free.locked.platinum!.detail);
    expect(screen.getAllByRole("link", { name: "See the plans" }).length).toBe(3);
    expect(t).not.toContain("Asian Paints reports 38%");
    expect(t).not.toContain("Sector heat for");
  });

  it("says why Platinum's company figures wait, and shows the honest empty state", async () => {
    answer = FIX.platinumHeld;
    show("stock", "ASIANPAINT");
    await screen.findByText("Stories in the last 7 days");   // task #725 (change 36): on the company report the reason reads "This company: …" under the table
    expect(textOf(block())).toContain("This company: " + FIX.platinumHeld.stats!.company!.why!);
    cleanup();
    answer = FIX.empty;
    show("stock", "ASIANPAINT");
    expect(await screen.findByText("No world story linked in the last 7 days")).toBeTruthy();
  });

  it("rolls a fund up through its holdings with the share of its weight covered", async () => {
    answer = FIX.fund;
    show("fund", "119551");
    await screen.findByText("Stories in the last 7 days");
    expect(calls).toContain("/api/world/links/fund/119551");
    const t = textOf(block());
    expect(t).toContain(FIX.fund.coverage!.line);
    expect(t).toContain("of the fund's weight is in 1 holding that Crude oil reaches through FinLit's channel rules.");
    expect(t).toContain("Paints (basic industry), input cost");
    expect(screen.getByRole("img", { name: FIX.fund.coverage!.line })).toBeTruthy();
  });

  it("shows a sector group's figures with the company that disclosed them", async () => {
    answer = FIX.sector;
    show("sector", "consumer-durables");
    await screen.findByText("Figures its companies disclose");
    expect(calls).toContain("/api/world/links/sector/consumer-durables");
    expect(screen.getAllByRole("link", { name: "Asian Paints" })[0].getAttribute("href")).toBe("/stocks/ASIANPAINT");
  });

  it("shows the plan lock card on a 403 and a reason on a 404", async () => {
    fail = { status: 403, body: { status: "plan_required", detail: "Fund exposure to world drivers is part of the Mutual Fund + ETF, Combined, Gold and Platinum plans.", plan: "mfetf" } };
    show("etf", "GOLDBEES");
    expect(await screen.findByText(/part of the Mutual Fund \+ ETF, Combined, Gold and Platinum plans/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "See the plans" }).getAttribute("href")).toBe("/plans");
    cleanup();
    fail = { status: 404, body: { status: "unknown_fund", detail: "FinLit does not list an ETF with this symbol." } };
    show("etf", "NOSUCH");
    expect(await screen.findByText("FinLit does not list an ETF with this symbol.")).toBeTruthy();
  });

  it("opens every route with its why and caveat on request", async () => {
    answer = FIX.admin;
    show("stock", "ASIANPAINT");
    fireEvent.click(await screen.findByRole("tab", { name: "Drivers" }));   // task #725 (change 33): the report's parts are tabs
    const btn = await screen.findByRole("button", { name: "Show every route, why and caveat" });
    fireEvent.click(btn);
    expect(textOf(block())).toContain("Crude-linked solvents and monomers are a large part of raw materials.");
    expect(screen.getByRole("button", { name: "Show less" }).getAttribute("aria-expanded")).toBe("true");
  });

  it("never prints an advice word (the fixed disclaimer aside)", async () => {
    for (const v of [FIX.admin, FIX.free, FIX.fund, FIX.sector, FIX.empty]) {
      answer = v;
      show(v.kind as "stock", v.key);
      await screen.findByText("Stories in the last 7 days");
      const el = block().cloneNode(true) as HTMLElement;
      el.querySelector(".wgl-disc")?.remove();
      for (const d of Array.from(el.querySelectorAll("details"))) d.setAttribute("open", "");
      expect(textOf(el).match(STRICT_ADVICE)?.[0] ?? null).toBe(null);
      expect(/beneficiar|winners?|losers?|most affected/i.test(textOf(el))).toBe(false);
      cleanup();
    }
  });

  it("builds its addresses and source lines", () => {
    expect(linksUrl("stock", "infy")).toBe("/api/world/links/stock/INFY");
    expect(linksUrl("sector", "banks", "sectors")).toBe("/api/world/links/sector/banks?show=sectors");
    expect(linksUrl("sector", "banks", "industries")).toBe("/api/world/links/sector/banks");
    expect(linksUrl("fund", "119551")).toBe("/api/world/links/fund/119551");
    expect([0, 0.03, 0.05, 8.594].map(pct)).toEqual(["0.0%", "under 0.1%", "0.1%", "8.6%"]);   // a tiny holding never reads 0.0%
    expect(sourceLine({ source: { url: null, title: null, page: null, quote: null }, fyLabel: "FY26" } as unknown as LinkFact)).toBe("The company's report, FY26");
  });
});
