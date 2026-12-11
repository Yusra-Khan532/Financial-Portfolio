// @vitest-environment jsdom
// Task #640 rework (the reviewer's list of 11 Dec 2026), in the browser, one block per point. The server's side of each point is tested in
// backend/tests/test_learn_640_rework.py.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { DocView } from "./LearnDoc";
import { HubView } from "./LearnHub";
import { LiveBlock } from "./LiveBlock";
import type { DocPayload, DocSection, Hub } from "./learnApi";

afterEach(cleanup);
const HERE = __dirname;
const wrap = (ui: React.ReactNode) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);
const sec = (no: number, o: Partial<DocSection> = {}): DocSection => ({ no, key: "s" + no, title: "Section " + no, access: "free", lead: "Answer " + no, locked: false, body_html: "<p>Body " + no + "</p>", ...o });
const doc = (o: Partial<DocPayload> = {}): DocPayload => ({
  doc_id: "A-B-x", title: "Private Sector Bank", eb: "Sub-industry · Quick view", sub: null, meta: null, type: null, plan: "plat", ai_on: true, last_visit: null, view: "quick",
  to: "/learn/sectors/financial-services/banks/private-sector-bank", slug: "/learn/sectors/financial-services/banks/private-sector-bank", level: "sub", family: "A", has_full: true,
  as_of: "2026-12-09", refresh: "Nightly", reading: { minutes: 3, answers_minutes: 1, sections: 3, table_rows: 0 }, questions: [], related: [], breadcrumb: [{ name: "Learn", to: "/learn" }],
  signed_in: true, following: false, disclaimer: "Information only, not investment advice.", sections: [sec(1), sec(2), sec(3)], ...o,
});
const hub = (o: Partial<Hub> = {}): Hub => ({
  plan: "out", signed_in: false, ai_on: false, as_of: "2026-12-09", families: { industries: 290, economy: 35, indices: 7, tools: 45 }, published: { industries: 2, economy: 15, coming: 27 },
  for_you: { signed_in: false, docs: [], economy: [], followed: [] }, changes: [], feed: [],
  calendar: { rows: [], more: false, note: "" }, tiles: null, tiles_lead: "", economy: [],
  macros: [{ doc_id: "M1", name: "Financial Services", to: null, coming: true, companies: 300, sectors: [{ doc_id: "S1", name: "Financial Services", to: null, coming: true, industries: [
    { doc_id: "I1", name: "Banks", to: null, coming: true, companies: 40, state: { code: "fading", word: "Losing steam" }, subs: [
      { doc_id: "U1", name: "Private Sector Bank", to: "/learn/sectors/financial-services/banks/private-sector-bank", coming: false, companies: 20 },
      { doc_id: "U2", name: "Public Sector Bank", to: null, coming: true, companies: 12 }] },
    { doc_id: "I2", name: "Insurance", to: null, coming: false, companies: 12, state: null, subs: [] }] }] }],
  moving_now: { locked: true, opens_on: "Platinum", line: "x" }, pulse_date: "2026-12-09", indices: [], tools: [], also: [], starters: [], disclaimer: "Information only, not investment advice.",
  ...o,
});

describe("1. no preview wording", () => {
  it("the Learn page code carries none of the preview's sentences or the old held and placeholder notes", () => {
    for (const f of ["LearnDoc.tsx", "LearnHub.tsx", "LiveBlock.tsx", "learnApi.ts"]) {
      const src = readFileSync(join(HERE, f), "utf8");
      expect(src, f).not.toMatch(/dashed underline|in this preview|On the live page|on the live site|being checked before it is shown|added when the publishers/);
    }
  });
});

describe("2. held sections", () => {
  it("a member's page has no held section: the bar, the jump list and the sections show only what arrived", () => {
    const { container } = wrap(<DocView doc={doc()} />);
    expect(container.querySelectorAll(".lk-bar button")).toHaveLength(3);
    expect(container.querySelector(".lk-held")).toBeNull();
    expect(container.textContent).not.toMatch(/being checked/);
  });
  it("an administrator sees a held section in full with a Held tag, in the section, the bar and the jump list; a held block too", () => {
    const d = doc({ sections: [sec(1), sec(2, { held: true, body_html: "<p>Held body</p>", blocks: [{ id: "b1", title: "Pulse detail", access: "plat", html: "<p>Block body</p>", held: true }] }), sec(3)] });
    const { container } = wrap(<DocView doc={d} />);
    const s2 = container.querySelector("#s2")!;
    expect(s2.querySelector("header .lk-held")!.textContent).toBe("Held");
    expect(s2.querySelector(".lk-html")!.textContent).toBe("Held body");
    expect(s2.querySelector(".lk-blk .lk-held")).toBeTruthy();
    expect(s2.textContent).toContain("Block body");
    expect(container.querySelectorAll(".lk-bar .lk-held")).toHaveLength(1);
    expect([...container.querySelectorAll(".lk-jump option")].map((o) => o.textContent)).toContain("2. Section 2 (Held)");
    expect(container.querySelector("#s1 .lk-held")).toBeNull();
  });
});

describe("3. docs whose text is not loaded show as Coming, without a link", () => {
  it("the industry map: Coming tags and no links; a written doc keeps its link", () => {
    const { container } = wrap(<HubView h={hub()} />);
    const ind = container.querySelector("#industries") as HTMLElement;
    expect(within(ind).queryByRole("link", { name: "Banks" })).toBeNull();
    expect(within(ind).queryByRole("link", { name: "Public Sector Bank" })).toBeNull();
    expect(within(ind).queryByRole("link", { name: "Financial Services" })).toBeNull();
    expect(within(ind).getByRole("link", { name: "Private Sector Bank" }).getAttribute("href")).toBe("/learn/sectors/financial-services/banks/private-sector-bank");
    expect(within(ind).getAllByText("Coming").length).toBe(4);                 // macro, sector, Banks and Public Sector Bank; Insurance is not published at all
    expect(ind.textContent).toContain("2 of 290 sector and industry docs are out, 27 more are coming");
  });
  it("For you lists a coming doc by name with the tag", () => {
    const h = hub({ signed_in: true, for_you: { signed_in: true, followed: [], economy: [], docs: [{ doc_id: "U2", name: "Iron & Steel", to: null, coming: true, holdings: 1, watchlist: 0, state: null, rotation: null, new: 0 }] } });
    const { container } = wrap(<HubView h={h} />);
    const card = screen.getByRole("heading", { name: "For you" }).parentElement!;
    expect(within(card).queryByRole("link", { name: "Iron & Steel" })).toBeNull();
    expect(card.textContent).toContain("Iron & Steel Coming");
    expect(container).toBeTruthy();
  });
});

describe("4. a sector doc's At a glance", () => {
  it("shows its own Sector Pulse state and its industries' Sector Rotation positions", () => {
    const data = { companies: 102, level: "sector", rotation: null, rotation_date: "2026-12-09",
      state: { code: "fading", word: "Losing steam", date: "2026-12-09", source: "FinLit Sector Pulse, from NSE closing prices" },
      rotations: [{ name: "Ferrous Metals", corner: "Behind and slipping", rank: 32, ranked: 37, to: "/learn/sectors/metals-mining/ferrous-metals" },
        { name: "Non - Ferrous Metals", corner: "Ahead but slowing", rank: 34, ranked: 37, to: null }] };
    const { container } = wrap(<LiveBlock kind="t1_glance" data={data} level="sector" />);
    expect(container.textContent).not.toContain("Not read");
    expect(container.textContent).toContain("Losing steam");
    expect(screen.getByRole("link", { name: "Ferrous Metals" }).getAttribute("href")).toBe("/learn/sectors/metals-mining/ferrous-metals");
    expect(container.textContent).toContain("Behind and slipping");
    expect(container.textContent).toContain("Rank 34 of 37");
    expect(container.textContent).toContain("FinLit Sector Rotation · 9 Dec 2026");
  });
});

describe("5. one data date", () => {
  it("the hub and a doc print the server's one data date the same way", () => {
    const a = wrap(<HubView h={hub()} />).container.textContent!;
    cleanup();
    const b = wrap(<DocView doc={doc()} />).container.textContent!;
    expect(a).toContain("Data as of 9 Dec 2026");
    expect(b).toContain("Data as of 9 Dec 2026");
  });
});

describe("6. Coming up", () => {
  it("lists the monthly releases with the Budget and the RBI, marks a usual day and links only a published doc", () => {
    const rows = [
      { date: "2026-12-14", title: "CPI inflation for November 2026 (MoSPI)", doc: "/learn/economy/cpi-inflation", kind: "cpi", basis: "usual" as const },
      { date: "2026-12-14", title: "WPI inflation for November 2026 (Office of the Economic Adviser, DPIIT)", doc: null, kind: "wpi", basis: "usual" as const },
      { date: "2026-12-15", title: "India's trade in goods and services for November 2026 (Ministry of Commerce)", doc: "/learn/economy/trade", kind: "trade", basis: "calendar" as const },
      { date: "2026-12-28", title: "Index of Industrial Production (IIP) for October 2026 (MoSPI)", doc: "/learn/economy/iip", kind: "iip", basis: "usual" as const },
      { date: "2027-01-01", title: "GST collections for December 2026 (Ministry of Finance)", doc: "/learn/economy/gst-collections", kind: "gst", basis: "usual" as const },
      { date: "2027-02-01", title: "Union Budget 2027-28", doc: "/learn/economy/union-budget", kind: "budget", basis: "calendar" as const },
      { date: "2027-02-05", title: "RBI policy decision, meeting of 3–5 Feb 2027", doc: "/learn/economy/rbi-monetary-policy", kind: "rbi", basis: "calendar" as const }];
    wrap(<HubView h={hub({ calendar: { rows, more: false, note: "Monthly release dates are the publisher's own where FinLit's economic calendar holds them." } })} />);
    const card = screen.getByRole("heading", { name: "Coming up" }).parentElement!;
    expect(card.querySelectorAll(".lk-cal li")).toHaveLength(7);
    expect(within(card).getByText("7 of 7")).toBeTruthy();
    expect(within(card).getByRole("link", { name: "CPI inflation for November 2026 (MoSPI)" }).getAttribute("href")).toBe("/learn/economy/cpi-inflation");
    expect(within(card).queryByRole("link", { name: /WPI inflation/ })).toBeNull();
    expect(card.textContent).toContain("WPI inflation for November 2026");
    expect(card.querySelectorAll(".lk-usual")).toHaveLength(4);
    fireEvent.click(within(card).getByRole("button", { name: "This week" }));
    expect(card.querySelectorAll(".lk-cal li").length).toBeLessThanOrEqual(7);
  });
});
