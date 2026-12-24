// @vitest-environment jsdom
// Task #723: the Learn pack v44 in the browser. The hub's Indices and tools block opens the 7 index docs and the 45 tool guides (grouped by their area
// on the landing page), the economy directory lists all 41 economy docs, the index and tool-guide addresses have routes, and a doc of the new kinds
// renders its meta line, its plan table and its per-plan gating. The server's side (counts, paths, search words, access) is in
// backend/tests/test_learn_640*.py.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { DocView } from "./LearnDoc";
import { HubView, toolAreas } from "./LearnHub";
import type { DocPayload, DocSection, Hub } from "./learnApi";

afterEach(cleanup);
const SRC = join(__dirname, "..");
const wrap = (ui: React.ReactNode) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);

const AREAS: [string, string[]][] = [
  ["Discover", ["Stock screener", "Advanced stock screener", "Query builder & baskets", "Discover", "Superinvestor portfolios", "Mutual funds & ETFs", "Mutual Fund Score", "SIP Pulse"]],
  ["Company 360", ["Company report", "FinLit Prism", "Annual reports & presentations", "News sentiments", "Compare companies", "Chart builder", "Correlation charts"]],
  ["Quant Lab", ["DCF valuation calculator", "Reverse valuation", "Profit and revenue forecasting", "P/E, EPS & PEG calculator", "SIP calculator", "Sharpe ratio calculator", "Sortino ratio calculator", "Stress Lab"]],
  ["Track & manage", ["All my investments", "Equity portfolio", "MF portfolio", "ETF portfolio", "Watchlists", "Alerts"]],
  ["Follow the market", ["Dashboard", "Sector Pulse", "Sector Rotation", "Market events & index", "FII & DII flows and India economy", "Results", "Concall monitor", "IPO", "News & filings", "News Journal"]],
  ["Learn & connect", ["Glossary & guides", "Insights & blog", "Discussion forums", "FinLit AI", "Browser extension", "Connect AI assistants"]],
];
const slug = (s: string) => s.toLowerCase().replace(/&/g, " ").replace(/\(.*?\)/g, " ").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const TOOLS = AREAS.flatMap(([g, ns]) => ns.map((n) => ({ name: n, group: g, to: "/learn/tools/" + slug(n) })));
const INDICES = ["Nifty 50", "Sensex", "Nifty Next 50", "Nifty Bank", "Nifty Midcap 150", "Nifty Smallcap 250", "Nifty 500"].map((n) => ({ name: n, to: "/learn/indices/" + slug(n) }));
const ECON = [["RBI and rates", 2], ["Inflation", 2], ["Growth and activity", 6], ["Spending and demand", 5], ["Money flows", 5], ["Trade and the rupee", 4],
  ["Government", 5], ["Banks and jobs", 2], ["World", 5], ["Whole market", 5]] as const;

const hub = (o: Partial<Hub> = {}): Hub => ({
  plan: "out", signed_in: false, ai_on: false, as_of: "2026-12-11", families: { industries: 290, economy: 41, indices: 7, tools: 45 },
  published: { industries: 290, economy: 41, indices: 7, tools: 45, coming: 0 },
  for_you: { signed_in: false, docs: [], economy: [], followed: [] }, changes: [], feed: [], calendar: { rows: [], more: false, note: "" }, tiles: null, tiles_lead: "",
  economy: ECON.map(([g, n], gi) => ({ group: g, docs: Array.from({ length: n }, (_, i) => ({ doc_id: `B${gi}${i}`, name: `${g} doc ${i + 1}`, to: `/learn/economy/${slug(g)}-${i}`, freq: "Monthly", this_week: false, synonyms: [] })) })),
  macros: [], moving_now: { locked: true, opens_on: "Platinum", line: "x" }, pulse_date: "2026-12-11", indices: INDICES, tools: TOOLS,
  also: [{ name: "Glossary", to: "/glossary" }], starters: [], disclaimer: "Information only, not investment advice.", ...o,
});

describe("the hub's Indices and tools (task #723, checklist points 3-5)", () => {
  it("lists the 7 index docs, each a link to /learn/indices/<slug>", () => {
    const { container } = wrap(<HubView h={hub()} />);
    const box = within(container.querySelector("#indices") as HTMLElement);
    expect(box.getByText("Market indices · 7 docs")).toBeTruthy();
    const links = INDICES.map((x) => box.getByRole("link", { name: x.name }).getAttribute("href"));
    expect(links).toEqual(["/learn/indices/nifty-50", "/learn/indices/sensex", "/learn/indices/nifty-next-50", "/learn/indices/nifty-bank",
      "/learn/indices/nifty-midcap-150", "/learn/indices/nifty-smallcap-250", "/learn/indices/nifty-500"]);
    expect(container.textContent).not.toMatch(/being written|later phase/);
  });
  it("groups the 45 tool guides into the landing page's 6 areas; each button opens its guide", () => {
    const { container } = wrap(<HubView h={hub()} />);
    const folds = [...container.querySelectorAll("#indices .kh-tg")];
    expect(folds.map((f) => f.querySelector("summary span")!.textContent)).toEqual(AREAS.map((a) => a[0]));
    expect(folds.map((f) => Number(f.querySelector("summary small")!.textContent))).toEqual([8, 7, 8, 6, 10, 6]);
    const chips = [...container.querySelectorAll("#indices .kh-tchips a")];
    expect(chips).toHaveLength(45);
    expect(chips.map((a) => a.getAttribute("href"))).toEqual(TOOLS.map((t) => t.to));
    expect(chips.find((a) => a.textContent === "P/E, EPS & PEG calculator")!.getAttribute("href")).toBe("/learn/tools/p-e-eps-peg-calculator");
    expect(container.textContent).toContain("Tool guides · 45 docs");
  });
  it("toolAreas keeps the server's order and puts a guide with no area under Tools", () => {
    expect(toolAreas([{ name: "A", group: "X", to: "/a" }, { name: "B", group: "", to: "/b" }, { name: "C", group: "X", to: null }]).map(([g, t]) => [g, t.length])).toEqual([["X", 2], ["Tools", 1]]);
  });
  it("the family counts read 290 / 41 / 7 / 45 and every economy doc is linked (41 in 10 groups)", () => {
    const { container } = wrap(<HubView h={hub()} />);
    expect([...container.querySelectorAll(".kh-fam a b")].map((b) => b.textContent)).toEqual(["290", "41", "7", "45"]);
    expect(container.querySelector("#economy summary")!.textContent).toBe("All 41 economy docs, by the question they answer");
    expect(container.querySelectorAll("#economy .kh-dir a")).toHaveLength(41);
    expect(container.querySelectorAll("#economy .lk-soon")).toHaveLength(0);
    expect(container.querySelector("#industries .lk-lead")!.textContent).toMatch(/^290 of 290 sector and industry docs are out;/);
  });
});

const sec = (no: number, o: Partial<DocSection> = {}): DocSection => ({ no, key: "s" + no, title: "Section " + no, access: "free", lead: "Answer " + no, locked: false, ask: false, body_html: "<p>Body " + no + "</p>", ...o });
const PLAN_TABLE = '<div class="kd-tw"><table class="kd-t kd-wide"><thead><tr><th></th><th>Free</th><th>Gold</th><th>Platinum</th><th>Mutual Fund + ETF</th><th>Equity Portfolio</th><th>Combined</th></tr></thead>' +
  '<tbody><tr><td><b>The tool</b></td><td>5 a month</td><td>20 a week</td><td>40 a week</td><td>5 a month</td><td>20 a week</td><td>20 a week</td></tr></tbody></table></div>' +
  '<p class="kd-xs kd-mut">From the plan table on finlitventures.com, 13 Dec 2026.</p><p class="kd-xs kd-mut">The Alerts FAQ mentions 300 on the Gold plan; FinLit is reconciling it with the plan table.</p>';
const guide = (o: Partial<DocPayload> = {}): DocPayload => ({
  doc_id: "D29", title: "Alerts", eb: "Tool guide · Track & manage", sub: "Your own triggers on price, volume, ratios, results, holdings and filings.",
  meta: '<span><span class="kd-dot"></span>Checked against the live tool on <b>13 Dec 2026</b></span><span>Track &amp; manage</span><span>Source: FinLit (the live tool page)</span>',
  type: "quick", plan: "out", ai_on: false, last_visit: null, view: "quick", to: "/learn/tools/alerts", slug: "/learn/tools/alerts", level: "tool", family: "D", group: "Track & manage",
  has_full: false, as_of: "2026-12-13", refresh: "When the tool changes", reading: { minutes: 2, answers_minutes: 1, sections: 4, table_rows: 3 }, questions: [],
  related: [{ doc_id: "D28", name: "Watchlists", to: "/learn/tools/watchlists", why: "Tool guides · Track & manage" }],
  breadcrumb: [{ name: "Learn", to: "/learn" }, { name: "Tool guides", to: "/learn#indices" }, { name: "Track & manage", to: "/learn#indices" }],
  signed_in: false, following: false, disclaimer: "Information only, not investment advice.",
  sections: [sec(1, { key: "shows", title: "What the tool shows" }), sec(2, { key: "read", title: "How to read it" }),
    sec(3, { key: "plan", title: "Which plan has it", body_html: PLAN_TABLE }), sec(4, { key: "faq", title: "Common questions" })],
  ...o,
});

describe("a tool guide and an index doc (task #723, checklist points 4, 7 and 8)", () => {
  it("a tool guide: the pack's meta line, its crumbs, every section open to a signed-out reader, the plan table in its scroll box and the owner-decision note", () => {
    const { container } = wrap(<DocView doc={guide()} />);
    expect(container.querySelector(".lk-pmeta")!.textContent).toBe("Checked against the live tool on 13 Dec 2026Track & manageSource: FinLit (the live tool page)");
    expect(container.querySelector(".lk-meta")!.textContent).not.toMatch(/Data as of|Updated:/);
    expect([...container.querySelectorAll(".lk-crumb a")].map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["Learn", "/learn"], ["Tool guides", "/learn#indices"], ["Track & manage", "/learn#indices"]]);
    expect(container.querySelectorAll(".lk-lockgrp")).toHaveLength(0);
    expect(container.querySelector(".lk-dtype")).toBeNull();                          // a guide has no Full report
    expect(container.querySelector("#plan .kd-tw table.kd-t")).toBeTruthy();
    expect(container.querySelector("#plan")!.textContent).toContain("FinLit is reconciling it with the plan table.");
    expect(container.querySelector(".lk-related a")!.getAttribute("href")).toBe("/learn/tools/watchlists");
  });
  const index = (plan: DocPayload["plan"]): DocPayload => {
    const gold = plan === "gold" || plan === "plat";
    const paid = (no: number, key: string, title: string) => sec(no, gold ? { key, title, access: "paid" } : { key, title, access: "paid", locked: true, opens_on: "Gold", body_html: undefined });
    return guide({ doc_id: "C01", title: "Nifty 50", eb: "Indices · Large companies", family: "C", level: "index", to: "/learn/indices/nifty-50", slug: "/learn/indices/nifty-50", plan,
      signed_in: plan !== "out", meta: '<span><span class="kd-dot"></span>Level at <b>11 Dec 2026</b> close</span>', breadcrumb: [{ name: "Learn", to: "/learn" }, { name: "Indices", to: "/learn#indices" }],
      sections: [sec(1, { key: "glance", title: "At a glance" }), sec(2, { key: "what", title: "What it is" }), paid(3, "top", "Largest companies"), paid(4, "mix", "Sector mix"),
        paid(5, "val", "Valuation"), paid(6, "ret", "Returns"), sec(7, { key: "faq", title: "Questions" }), sec(8, { key: "src", title: "Sources" })] });
  };
  it("an index doc: signed out and Free get the four Gold sections as one locked card; Gold and Platinum read them in place", () => {
    for (const plan of ["out", "free"] as const) {
      const { container } = wrap(<DocView doc={index(plan)} />);
      const card = container.querySelector(".lk-lockgrp")!;
      expect(card.querySelector("h2")!.textContent).toBe("4 more sections, with the numbers behind each one");
      expect([...card.querySelectorAll("b")].map((b) => b.textContent)).toEqual(["Largest companies", "Sector mix", "Valuation", "Returns"]);
      expect(!!within(card as HTMLElement).queryByText("Sign in")).toBe(plan === "out");
      cleanup();
    }
    for (const plan of ["gold", "plat"] as const) {
      const { container } = wrap(<DocView doc={index(plan)} />);
      expect(container.querySelectorAll(".lk-lockgrp")).toHaveLength(0);
      expect(container.querySelector("#ret .lk-html")!.textContent).toBe("Body 6");
      cleanup();
    }
  });
  it("Answers only still works on the new doc kinds", () => {
    const { container, getByRole } = wrap(<DocView doc={guide()} />);
    fireEvent.click(getByRole("button", { name: /Answers only/ }));
    expect(container.querySelector(".lk-secs.is-skim")).toBeTruthy();
    expect(container.querySelector("#plan .kd-tw")).toBeNull();
  });
});

describe("routes and styles (task #723)", () => {
  const app = readFileSync(join(SRC, "App.tsx"), "utf8");
  it("the index and tool-guide addresses open the doc page; the bare family addresses open the hub", () => {
    expect(app).toContain('<Route path="learn/indices/*" element={<LearnDocPage />} />');
    expect(app).toContain('<Route path="learn/tools/*" element={<LearnDocPage />} />');
    expect(app).toContain('<Route path="learn/indices" element={<Navigate to="/learn" replace />} />');
    expect(app).toContain('<Route path="learn/tools" element={<Navigate to="/learn" replace />} />');
  });
  it("the new classes are scoped to Learn (kh-, lk-) and the chips wrap at phone width", () => {
    const css = readFileSync(join(SRC, "styles", "learn640.css"), "utf8");
    expect(css).toMatch(/\.kh-tchips \{ display: flex; flex-wrap: wrap;/);
    expect(css).toMatch(/\.kh-tchips \.lk-chip \{[^}]*white-space: normal/);
    expect(css).toMatch(/\.lk-pmeta \{ display: contents; \}/);
  });
});

describe("the hub's Knowledge Centre (KNOWLEDGE-CENTRE.md)", () => {
  const K = [
    { doc_id: "K039", name: "Mutual Funds: Complete Introduction", group: "Mutual Funds, ETFs & Fund Investing", to: "/learn/knowledge/mutual-funds/mutual-funds-introduction" },
    { doc_id: "K062", name: "SIP, Lumpsum and Step-up SIP", group: "Mutual Funds, ETFs & Fund Investing", to: "/learn/knowledge/mutual-funds/sip-lumpsum-and-step-up-sip" },
    { doc_id: "K084", name: "Initial Public Offerings: Complete Introduction", group: "IPO, Primary Markets & Capital Raising", to: "/learn/knowledge/ipo-and-capital-raising/ipo-introduction" },
  ];
  it("is absent until a K document is written, and leaves Indices and tools as they were", () => {
    const { container } = wrap(<HubView h={hub()} />);
    expect(container.querySelector("#knowledge")).toBeNull();
    const { container: c2 } = wrap(<HubView h={hub({ knowledge: K })} />);
    expect(c2.querySelectorAll("#indices .kh-tg")).toHaveLength(6);
  });
  it("lists each written document once, by category in the server's order, each a link to its address", () => {
    const { container } = wrap(<HubView h={hub({ knowledge: K })} />);
    const box = container.querySelector("#knowledge") as HTMLElement;
    expect(within(box).getByText("Knowledge Centre · 3 docs")).toBeTruthy();
    expect([...box.querySelectorAll("summary span")].map((x) => x.textContent)).toEqual(["Mutual Funds, ETFs & Fund Investing", "IPO, Primary Markets & Capital Raising"]);
    expect([...box.querySelectorAll("a")].map((a) => a.getAttribute("href"))).toEqual(K.map((k) => k.to));
  });
});
