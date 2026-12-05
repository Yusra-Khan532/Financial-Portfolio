// @vitest-environment jsdom
// Task #267: Discover's "Earnings calls" and "Results filings" views (discovery/Sources.tsx): the strip of their own under the four ways, a card per
// bucket with its company count (an empty bucket says why), a bucket's page with each company's keywords, its sentences with figures (or why none is
// quoted), the document's date and exchange link, and the bucket's What to verify; the directory's caution and the disclaimer stay on every view.
// Task #303: the two views are now the last two tabs of Discover's one tab bar, and a bucket's page is the compact layout (one row per company that
// opens to its sentences, document, keywords and checks; What to verify as a dropdown). Every check below keeps its intent.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Board } from "../discovery/model";

const BOARD: Board = { updated: "2026-11-19T02:00:00", companies: 0, read: 0, days: 90, rows: [], themes: [], efil: {}, events: [], eventsTracked: [],
  caution: "A keyword mention by itself is not proof of material business exposure: check the figures, orders, capacity and status in the presentation itself.",
  method: "Presentations method." };
const CAUTION = "A keyword mention by itself is not proof of material business exposure: check the figures in the filing itself. Describes what the company said and filed; not a recommendation.";
const CAPEX = "Call: Capex, Capacity & Execution", GUIDE = "Call: Management Guidance & Outlook", RISK = "Call: Risks, Headwinds & Cautionary Language";
const bucket = (name: string, companies: number, extra = {}) => ({ name, label: name.replace(/^(Call|Results): /, ""), keywords: ["Capex plan and outlay", "Capacity addition timeline"],
  companies, withEvidence: companies ? 1 : 0, verify: ["Track announced versus achieved dates for previous projects."],
  reason: companies ? null : "None of the 2 call transcripts read names 2 of this bucket's keywords, or one of them 5 times.", ...extra });
const LIST = [
  { symbol: "ACME", company: "Acme Industries Ltd", score: 7.5, distinct: 3, mentions: 3, keywords: ["Capex plan and outlay", "Ramp-up and utilisation"],
    evidence: ["Capex guidance for FY27 is Rs 1,200 crore, mostly growth capex for the new Dahej line."], verify: ["Split growth and maintenance capex."],
    document: { title: "Transcript", date: "2026-11-18", link: "https://nsearchives.nseindia.com/corporate/ACME_T.pdf", pages: 4 }, tone: { score: 0.5, label: "Positive" } },
  { symbol: "QUIETCO", company: "Quiet Co Ltd", score: 4, distinct: 2, mentions: 2, keywords: ["Capex plan and outlay", "Backward integration"], evidence: [], verify: [],
    document: { title: "Transcript", date: "2026-11-10", link: null, pages: 3 }, tone: { score: null, label: null } },
];
const CALLS = { source: "calls", label: "Earnings calls", document: "call transcript", days: 400, read: 2, statuses: { ok: 1, keyword_only_no_figures: 1 }, companies: 2,
  updated: "2026-11-20T21:00:00", newest: "2026-11-18", caution: CAUTION, method: "Calls method: the newest earnings-call transcript each company filed.",
  buckets: [bucket(GUIDE, 1, { preview: ["Acme Industries Ltd"] }), bucket(CAPEX, 2, { preview: ["Acme Industries Ltd", "Quiet Co Ltd"] }), bucket(RISK, 0, { preview: [] })] };
const RESULTS = { ...CALLS, source: "results", label: "Results filings", document: "results filing", read: 0, statuses: {}, companies: 0, newest: null,
  buckets: [{ ...bucket("Results: Income Statement Line Items", 0), reason: "No results filing has been read yet: the nightly job reads each company's newest results filing filed with NSE in the last 400 days, newest first.", preview: [] }] };
const seen: string[] = [];
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (p: string) => {
    seen.push(p);
    if (p === "/api/discovery/board") return JSON.parse(JSON.stringify(BOARD));
    if (p === "/api/discovery/sources?source=calls") return JSON.parse(JSON.stringify(CALLS));
    if (p === `/api/discovery/sources?source=calls&bucket=${encodeURIComponent(CAPEX)}`)
      return { ...JSON.parse(JSON.stringify(CALLS)), buckets: CALLS.buckets.map((b) => (b.name === CAPEX ? { ...b, preview: undefined, list: LIST } : b)) };
    if (p === "/api/discovery/sources?source=results") return JSON.parse(JSON.stringify(RESULTS));
    if (p === "/api/screener/universe") return { rows: [], as_of: "2026-11-19" };
    throw Object.assign(new Error("not stood in: " + p), { status: 503 });
  }) }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()),
  useUI: () => ({ plan: "basic", has: (t: string) => t === "basic", toast: () => undefined, upgrade: vi.fn() }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: null }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { DiscoveryPage } from "./Discovery";
import { bucketPath, parseRoute, pathOf } from "../discovery/model";

let loc = "";
function Where() { const l = useLocation(); loc = l.pathname; return null; }
const show = async (path: string) => {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Routes><Route path="/discover/*" element={<><DiscoveryPage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>);
  await screen.findByRole("navigation", { name: "Discover views" });
};
const strip = () => screen.getByRole("navigation", { name: "Discover views" });
afterEach(() => { cleanup(); seen.length = 0; });

describe("#267: Earnings calls and Results filings in Discover", () => {
  it("adds Earnings calls after the four in the tab bar, behind a divider and its own label (founder, 25 Nov 2026: Results filings is gone)", async () => {
    await show("/discover");
    const ways = [...strip().querySelectorAll("a")].map((a) => [a.textContent, a.getAttribute("href")]);
    expect(ways.slice(4)).toEqual([["Earnings calls 8", "/discover/calls"]]);
    expect(ways).toHaveLength(5);
    expect([...strip().querySelectorAll(".dw-glab")].map((x) => x.textContent)).toEqual(["From investor presentations", "From earnings calls"]);
    expect(seen.some((p) => p.startsWith("/api/discovery/sources"))).toBe(false);          // the Themes view does not load the new views' data
    fireEvent.click(within(strip()).getByRole("link", { name: /Earnings calls/ }));
    expect(loc).toBe("/discover/calls");
  });

  it("Earnings calls: a card per bucket with its company count; an empty bucket says why; the caution, the disclaimer and the method", async () => {
    await show("/discover/calls");
    expect(strip().querySelector("[aria-current=page]")!.textContent).toMatch(/^Earnings calls/);
    const cards = await screen.findAllByRole("link", { name: /Capex, Capacity & Execution|Management Guidance & Outlook|Risks, Headwinds/ });
    expect(cards.map((c) => c.querySelector("h3")!.textContent)).toEqual(["Management Guidance & Outlook", "Capex, Capacity & Execution", "Risks, Headwinds & Cautionary Language"]);
    const capex = cards[1];
    expect(capex.getAttribute("href")).toBe("/discover/calls/capex-capacity-and-execution");
    expect(capex.querySelector(".n")!.textContent).toBe("2companies");
    expect(capex.textContent).toMatch(/1 put a figure on it/);                                  // task #505 (D10): "877 put a figure on it"
    expect(capex.querySelector(".dsc-ex")!.textContent).toBe("Acme Industries, Quiet Co");
    expect(cards[2].textContent).toMatch(/None of the 2 call transcripts read names 2 of this bucket's keywords, or one of them 5 times\./);
    expect(document.querySelector(".dsc-toolbar")).toBeNull();                                          // task #291: the method paragraph above the buckets is removed
    expect(screen.getByRole("note").textContent).toBe("Free for now What management said on its latest results call, by topic. These views will be part of the paid plans.");   // task #505 (D10)
    expect(document.body.textContent).not.toMatch(/buckets of FinLit’s keyword directory/);
    const caution = document.querySelector(".dsc-caution")!.textContent!;
    // task #505 (D11): the calls view's own caution, two sentences, about calls and filings; the disclaimer's last words stay
    expect(caution.trim()).toBe("A topic on a call is not proof of business: check the figures in the call or filing itself. What the company said, and its financial health from filings and prices: information only, not investment advice.");
    expect(caution).not.toMatch(/presentation itself|not a recommendation/);
    expect(document.querySelector(".dsc-how p")!.textContent).toMatch(/^Calls method/);
  });

  it("a bucket's page: each company with its keywords, the sentence with a figure, the date, the exchange link and what to verify", async () => {
    await show("/discover/calls/capex-capacity-and-execution");
    expect(within(await screen.findByRole("navigation", { name: "Breadcrumb" })).getByRole("link", { name: "Earnings calls" }).getAttribute("href")).toBe("/discover/calls");
    expect(screen.getByRole("heading", { level: 2, name: "Capex, Capacity & Execution" })).toBeTruthy();
    await screen.findAllByRole("row", { name: (_n, el) => el.hasAttribute("data-src-co") });
    const rows = () => [...document.querySelectorAll<HTMLElement>("tr[data-src-co]")];
    expect(rows().map((r) => r.getAttribute("data-src-co"))).toEqual(["ACME", "QUIETCO"]);
    const acme = rows()[0];
    expect(within(acme).getByRole("link", { name: "Acme Industries" }).getAttribute("href")).toBe("/stocks/ACME");
    expect(acme.querySelector(".dbx-quote")!.textContent).toBe("“Capex guidance for FY27 is Rs 1,200 crore, mostly growth capex for the new Dahej line.”");
    expect(acme.querySelector(".dbx-kt")!.textContent).toBe("Capex plan and outlay +1");
    expect(acme.querySelector(".dbx-c4 time")!.getAttribute("title")).toBe("18 Nov 2026");
    fireEvent.click(within(acme).getByRole("button", { name: "Show details for Acme Industries" }));
    const det = acme.nextElementSibling as HTMLElement;
    expect([...det.querySelectorAll(".dbx-kw")].map((e) => e.textContent)).toEqual(["Capex plan and outlay", "Ramp-up and utilisation"]);
    expect(det.querySelector(".dbx-ql")!.textContent).toBe("“Capex guidance for FY27 is Rs 1,200 crore, mostly growth capex for the new Dahej line.”");
    expect(det.querySelector(".dbx-doc span")!.textContent).toBe("Call transcript of 18 Nov 2026 · 4 pages · Tone of its wording: Positive");
    const a = within(det).getByRole("link", { name: "Open the filing ↗" });
    expect([a.getAttribute("href"), a.getAttribute("target"), a.getAttribute("rel")]).toEqual(["https://nsearchives.nseindia.com/corporate/ACME_T.pdf", "_blank", "noopener noreferrer"]);
    expect(det.querySelector(".dbx-vf")!.textContent).toBe("Split growth and maintenance capex.");
    const quiet = rows()[1];                                                                // a keyword alone is not evidence: said, not quoted
    expect(quiet.querySelector(".dbx-quote")!.textContent).toBe("No sentence with a figure");
    fireEvent.click(quiet);                                                                 // the whole row opens too
    const qd = quiet.nextElementSibling as HTMLElement;
    expect(qd.querySelector(".dbx-ql")).toBeNull();
    expect(qd.textContent).toMatch(/No sentence names one of these keywords with a figure, so there is nothing to quote: the mention alone is not evidence\./);
    expect(qd.textContent).toMatch(/the exchange link is not held/);
    const verify = screen.getAllByRole("button", { name: /What to verify/ }).find((x) => x.classList.contains("dbx-ddb"))!;
    fireEvent.click(verify);
    const pop = screen.getByRole("dialog", { name: "What to verify in this bucket" });
    expect(pop.textContent).toMatch(/Track announced versus achieved dates for previous projects\./);   // the bucket's What to verify
    expect(pop.textContent).toMatch(/A keyword mention by itself is not proof of material business exposure\. Check the figures in the filing itself\./);
    fireEvent.change(screen.getByPlaceholderText("Filter this list"), { target: { value: "quiet" } });   // task #296: the Discover filters
    expect(document.querySelectorAll("tr[data-src-co]")).toHaveLength(1);
  });

  it("founder, 25 Nov 2026: Results filings is no longer a view; its addresses (and any bucket under them) open Earnings calls, without loading the results data", async () => {
    await show("/discover/results");
    expect(loc).toBe("/discover/calls");
    expect(seen.some((p) => p === "/api/discovery/sources?source=results")).toBe(false);
    cleanup(); await show("/discover/results/income-statement-line-items");
    expect(loc).toBe("/discover/calls");
    expect(within(strip()).getByRole("link", { name: /Earnings calls/ }).getAttribute("aria-current")).toBe("page");
  });

  it("the addresses: /discover/calls[/<bucket>] and /discover/results[/<bucket>]", () => {
    const n = { themes: [], macros: [], sectors: [], industries: [] };
    expect(parseRoute("/discover/calls", n)).toEqual({ view: "calls" });
    expect(parseRoute("/discover/results/income-statement-line-items", n)).toEqual({ view: "results", bucket: "income-statement-line-items" });
    expect(pathOf({ view: "calls", bucket: "capex-capacity-and-execution" })).toBe("/discover/calls/capex-capacity-and-execution");
    expect(bucketPath("results", "Results: Regulatory Filings & Corporate Actions (SEBI LODR)")).toBe("/discover/results/regulatory-filings-and-corporate-actions-sebi-lodr");
  });
});
