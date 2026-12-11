// @vitest-environment jsdom
// Global Desk Part 13a (docs/WORLD.md D61-D64, task #589): Console > Company exposure. The queue shows each figure with its quote, the page, the text
// around the quote on the stored page and the quote check; Accept is offered only when the quote is on the stored page; Correct and Reject need a
// reason and post to the right routes; the changes list; adding a figure from a stored report; the industry defaults, labelled as judgement.
// Part 13b (D81-D84, task #638): a figure read by the extraction shows its provider, run and why its page was chosen; the Extraction block shows the
// last run, the totals, the reports to read and each provider's free calls with its key names (never a value).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ExposureAdmin, type ExtractionView, type Figure, type QueueView } from "./ExposureAdmin";

const URL = "https://nsearchives.nseindia.com/annual_reports/ZED_AR_2026.pdf";
const FOUND: Figure = { id: 11, symbol: "ZED", name: "Zed Paints Ltd", fy: 2026, fyLabel: "FY26", type: "revenue_geo", typeLabel: "Revenue by region", metric: "north_america",
  label: "Revenue from North America", value: 58, valueText: null, unit: "pct", shown: "58%", line: "Revenue from North America: 58% (FY26)",
  source: { url: URL, title: "annual report", page: 212, pages: 300, quote: "North America is 58% of total revenue" }, quoteCheck: "found",
  quoteLabel: "Quote found on the stored page", context: { before: "Revenue from external customers attributed to", quote: "North America is 58% of total revenue", after: "for FY26" },
  figureInQuote: true, note: "", extractedBy: "AI extraction: Gemini free light model", extractedAt: "2026-12-07T01:00:00+00:00", confidence: 0.82, verifiedBy: null, verifiedAt: null,
  status: "pending", statusLabel: "Waiting for review", reason: "", version: 1, changes: 1,
  extraction: { provider: "gemini-light", providerLabel: "Gemini free light model", run: 7, held: false, why: 'Chosen for revenue by region: "geographical information"; a table of figures' } };
const MISSING: Figure = { ...FOUND, id: 12, metric: "outside_india", label: "Revenue from outside India", value: 10.9, shown: "10.9%", quoteCheck: "not_found",
  quoteLabel: "Quote not found on that page", context: null, figureInQuote: false, source: { ...FOUND.source, quote: "outside India Rs 3,456 crore" }, note: "3,456.78 / 31,580.23",
  extraction: null };
const VIEW: QueueView = { status: "pending", symbol: "", rows: [FOUND, MISSING], limit: 50, counts: { pending: 2, verified: 3, rejected: 1, superseded: 0, default: 248 }, companies: 2,
  defaults: [{ level: "all", levelLabel: "all companies", name: "All companies", note: "", values: [{ label: "Revenue from exports", shown: "5%" }] },
    { level: "basic_industry", levelLabel: "basic industry", name: "Paints", note: "titanium dioxide largely imported", values: [{ label: "Imported raw materials, share of raw materials", shown: "25%" }] }],
  catalogue: { types: [{ type: "revenue_geo", label: "Revenue by region", line: "", open: true, openUnits: ["pct", "inr_cr"],
    metrics: [{ metric: "india", label: "Revenue from India", units: ["pct", "inr_cr"] }, { metric: "outside_india", label: "Revenue from outside India", units: ["pct", "inr_cr"] }] },
    { type: "usfda_sites", label: "US FDA sites", line: "", open: false, openUnits: [], metrics: [{ metric: "approved_sites", label: "Sites approved by the US FDA", units: ["count"] }] }],
    units: { pct: "%", inr_cr: "₹ crore", inr_mn: "₹ million", inr_lakh: "₹ lakh", usd_mn: "US$ million", count: "count", text: "words" }, statuses: {},
    quote: { found: "Quote found on the stored page", not_found: "Quote not found on that page", no_document: "Report not stored by FinLit", no_page: "", no_quote: "", not_checked: "" } },
  labels: { fact: "A company figure is shown only after its quoted text was found on that page.", default: "An industry default is the FinLit team's judgement." } };

const RUN = { id: 7, startedAt: "2026-12-08T18:00:00+00:00", finishedAt: "2026-12-08T18:04:00+00:00", status: "waiting" as const,
  waiting: "Waiting for the next window: Gemini free light model: All 500 calls of the day used. No offload runner for extraction exists yet.",
  reportsRead: 12, reportsSent: 11, noPages: 1, calls: 11, tokensIn: 98000, tokensOut: 7400, proposed: 23, held: 2, rejected: 5, duplicates: 1,
  providers: { "gemini-light": 11 }, note: "0 failed, 0 skipped" };
const EXTRACTION: ExtractionView = { lastRun: RUN, runs: [RUN],
  totals: { reportsDone: 40, reportsNoPages: 3, reportsFailed: 1, calls: 41, tokensIn: 400000, tokensOut: 30000, proposed: 81, held: 6, rejected: 19, duplicates: 2,
    accepted: 30, waitingReview: 50, rejectedByReviewer: 7 },
  rejectReasons: [{ reason: "Wrong page: page 5 was not among the pages read.", n: 4 }], queue: { waiting: 812, newWaiting: 14, late: 0, newDays: 30, oldestNew: "2026-11-20T10:00:00+00:00" },
  providers: [{ id: "gemini-light", label: "Gemini free light model", priority: 1, state: "ready", detail: "", keys: [{ name: "WORLD_GEMINI_API_KEY", set: true }], used: 380,
    cap: 500, leftNow: 120, nextReset: "2026-12-09T08:00:00+00:00", spareFloor: 125, extractCallsToday: 11, demoted: false },
    { id: "groq", label: "Groq", priority: 3, state: "no-key", detail: "Not set on the server: GROQ_API_KEY", keys: [{ name: "GROQ_API_KEY", set: false }], used: null,
      cap: 0, leftNow: null, nextReset: null, spareFloor: 0, extractCallsToday: 0, demoted: false }],
  window: { text: "Weekday nights, Monday to Friday from 23:00 IST to 03:30 the next morning", nextStart: "2026-12-09T23:00:00+05:30", openNow: false },
  rules: { promptVersion: "1", ruleVersion: "1", maxPages: 12, spareShare: 0.25, storedPages: 120 },
  offload: "No offload runner for extraction exists yet (Part 24 has none for this task), so the rest waits for the next weekday night." };

const calls = vi.hoisted(() => ({ sent: [] as [string, string, unknown][], got: [] as string[], reject: false }));
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real,
    apiGet: async (url: string) => {
      calls.got.push(url);
      if (url.includes("/changes")) return { changes: [{ id: 1, action: "propose", reason: "", actor: "extract: router", at: "2026-12-07T01:00:00+00:00", old: null, new: { value: 58 } }] };
      if (url.includes("/extraction")) return EXTRACTION;
      if (url.includes("/documents")) return { name: "Zed Paints Ltd", documents: [{ link: URL, kind: "Annual report", title: "Annual Report 2025-26", filed: "2026-07-30", pages: 300 }] };
      return VIEW;
    },
    apiSend: async (method: string, url: string, body?: unknown) => {
      calls.sent.push([method, url, body]);
      if (calls.reject) throw new real.ApiError(422, { status: "quote_not_found", detail: "Not accepted: quote not found on that page." });
      if (url.endsWith("/check")) return { quoteCheck: "found", quoteLabel: "Quote found on the stored page", context: { before: "a", quote: "North America is 58%", after: "b" }, pages: 300, symbol: "ZED", figureInQuote: true };
      return { figure: FOUND };
    } };
});
afterEach(() => { cleanup(); calls.sent.length = 0; calls.got.length = 0; calls.reject = false; });
const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><ExposureAdmin /></QueryClientProvider>);

describe("Console > Company exposure (Part 13a)", () => {
  it("shows the counts, the rules and each figure with its quote, page and check", async () => {
    show();
    expect(await screen.findByText(/2 waiting for review, 3 accepted as company facts \(2 companies\), 1 rejected, 0 replaced; 248 industry defaults/)).toBeTruthy();
    expect(screen.getAllByText(/An industry default is the FinLit team's judgement/).length).toBeGreaterThan(0);
    const items = screen.getAllByRole("listitem").filter((li) => li.classList.contains("wex-item"));
    expect(items).toHaveLength(2);
    const a = within(items[0]);
    expect(a.getByText("Revenue from North America: 58%")).toBeTruthy();
    expect(a.getByText("North America is 58% of total revenue").tagName).toBe("MARK");        // the quote, marked inside the page text around it
    expect(a.getByText(/✓ Quote found on the stored page/)).toBeTruthy();
    expect(a.getByText("The figure is written in the quote")).toBeTruthy();
    expect(a.getByText("Page 212 of 300")).toBeTruthy();
    expect(a.getByRole("link", { name: /The annual report/ }).getAttribute("href")).toBe(URL);
    expect(a.getByText(/Extraction confidence 82%/)).toBeTruthy();
    const b = within(items[1]);
    expect(b.getByText(/✗ Quote not found on that page/)).toBeTruthy();
    expect(b.getByText("“outside India Rs 3,456 crore”")).toBeTruthy();
    expect(b.getByText(/the note gives the working/)).toBeTruthy();
    expect((b.getByRole("button", { name: "Accept" }) as HTMLButtonElement).disabled).toBe(true);    // not on the stored page: cannot be a fact
    expect((a.getByRole("button", { name: "Accept" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("accepts, rejects with a reason, corrects with a reason, and lists the changes", async () => {
    show();
    const items = (await screen.findAllByRole("listitem")).filter((li) => li.classList.contains("wex-item"));
    const a = within(items[0]);
    fireEvent.click(a.getByRole("button", { name: "Accept" }));
    await waitFor(() => expect(calls.sent[0]).toEqual(["POST", "/api/world/admin/exposure/11/accept", { reason: "" }]));
    fireEvent.click(a.getByRole("button", { name: "Reject" }));
    const go = a.getByRole("button", { name: "Reject this figure" }) as HTMLButtonElement;
    expect(go.disabled).toBe(true);                                                              // a reason first
    fireEvent.change(a.getByLabelText(/Reason for rejecting/), { target: { value: "counts Mexico in North America" } });
    fireEvent.click(go);
    await waitFor(() => expect(calls.sent[1]).toEqual(["POST", "/api/world/admin/exposure/11/reject", { reason: "counts Mexico in North America" }]));
    const b = within(items[1]);
    fireEvent.click(b.getByRole("button", { name: "Correct" }));
    fireEvent.change(b.getByLabelText(/Quoted text/), { target: { value: "North America is 58%" } });
    fireEvent.click(b.getByRole("button", { name: "Check the quote" }));
    expect(await b.findByText(/✓ Quote found on the stored page/)).toBeTruthy();
    const save = b.getByRole("button", { name: "Save and accept" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    fireEvent.change(b.getByLabelText(/Reason for the correction/), { target: { value: "the page says 58%" } });
    fireEvent.click(save);
    await waitFor(() => expect(calls.sent.some(([, u]) => u === "/api/world/admin/exposure/12/correct")).toBe(true));
    const sent = calls.sent.find(([, u]) => u === "/api/world/admin/exposure/12/correct")![2] as Record<string, unknown>;
    expect(sent).toMatchObject({ reason: "the page says 58%", cited_text: "North America is 58%", page: 212, metric: "outside_india", value: 10.9, unit: "pct", fy: 2026 });
    fireEvent.click(a.getByRole("button", { name: "Changes (1)" }));
    expect(await a.findByText(/Added by extract: router/)).toBeTruthy();         // the changes list (its own actor)
  });

  it("shows the server's reason when a figure is refused", async () => {
    calls.reject = true;
    show();
    const items = (await screen.findAllByRole("listitem")).filter((li) => li.classList.contains("wex-item"));
    fireEvent.click(within(items[0]).getByRole("button", { name: "Accept" }));
    expect(await within(items[0]).findByRole("alert")).toBeTruthy();
    expect(within(items[0]).getByRole("alert").textContent).toMatch(/quote not found on that page/);
  });

  it("adds a figure from a stored report, and filters the queue by status and company", async () => {
    show();
    await screen.findByRole("heading", { name: "Add a figure from a stored report" });
    fireEvent.change(screen.getByLabelText("NSE symbol"), { target: { value: "zed" } });
    fireEvent.click(screen.getByRole("button", { name: "Find its reports" }));
    expect(await screen.findByText(/Zed Paints Ltd: 1 stored documents/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Stored report"), { target: { value: URL } });
    fireEvent.change(screen.getByLabelText("Metric"), { target: { value: "_other" } });
    fireEvent.change(screen.getByLabelText(/Region/), { target: { value: "North America" } });
    fireEvent.change(screen.getByLabelText("Figure"), { target: { value: "58" } });
    fireEvent.change(screen.getAllByLabelText("Page of the stored report").at(-1)!, { target: { value: "212" } });
    fireEvent.change(screen.getAllByLabelText(/Quoted text/).at(-1)!, { target: { value: "North America is 58%" } });
    fireEvent.click(screen.getByRole("button", { name: "Add to the queue" }));
    await waitFor(() => expect(calls.sent.some(([, u]) => u === "/api/world/admin/exposure")).toBe(true));
    const sent = calls.sent.find(([, u]) => u === "/api/world/admin/exposure")![2] as Record<string, unknown>;
    expect(sent).toMatchObject({ symbol: "ZED", metric: "north_america", value: 58, page: 212, source_doc_url: URL, cited_text: "North America is 58%", unit: "pct" });
    fireEvent.click(screen.getByRole("tab", { name: "Accepted (3)" }));
    await waitFor(() => expect(calls.got.some((u) => u.includes("status=verified"))).toBe(true));
    fireEvent.change(screen.getByLabelText("Company (NSE symbol)"), { target: { value: "zed" } });
    fireEvent.click(screen.getByRole("button", { name: "Show" }));
    await waitFor(() => expect(calls.got.some((u) => u.includes("status=verified&symbol=ZED"))).toBe(true));
  });

  it("lists the industry defaults as the team's judgement", async () => {
    show();
    const sum = await screen.findByText(/Industry defaults \(2 levels/);
    fireEvent.click(sum);
    expect(screen.getByText("Paints")).toBeTruthy();
    expect(screen.getByText(/Imported raw materials, share of raw materials 25%. titanium dioxide largely imported/)).toBeTruthy();
  });

  it("shows the provider, the run and why the page was chosen for an extracted figure (Part 13b)", async () => {
    show();
    const items = (await screen.findAllByRole("listitem")).filter((li) => li.classList.contains("wex-item"));
    const a = within(items[0]);
    expect(a.getByText(/by AI extraction: Gemini free light model$/)).toBeTruthy();                // the provider that read it
    expect(a.getByText("Extraction run 7")).toBeTruthy();
    expect(a.getByText('Page 212: Chosen for revenue by region: "geographical information"; a table of figures')).toBeTruthy();
    expect(a.getByText("North America is 58% of total revenue").tagName).toBe("MARK");
    expect(within(items[1]).queryByText(/Extraction run/)).toBeNull();                             // added by hand: no extraction line
  });

  it("shows the Extraction block: last run, totals, reports to read and each provider's free calls (Part 13b)", async () => {
    show();
    const block = within((await screen.findByRole("heading", { name: "Extraction from annual reports" })).closest("section")!);
    expect(await block.findByText(/12 reports read \(11 sent, 1 with no page to send\), 23 figures proposed, 2 held, 5 rejected by the quote check; 11 calls/)).toBeTruthy();
    expect(block.getByText(/\(waiting for the next window\)/)).toBeTruthy();
    expect(block.getByText(/All 500 calls of the day used/)).toBeTruthy();
    const stat = (t: string) => block.getByText(t).parentElement!.querySelector("dd")!.textContent;
    expect([stat("Reports read"), stat("Figures proposed"), stat("Held"), stat("Rejected by the quote check"), stat("Accepted by a reviewer"), stat("Waiting for review")])
      .toEqual(["40", "81", "6", "19", "30", "50"]);
    expect(block.getByText(/Reports to read: 812, of which 14 stored in the last 30 days/)).toBeTruthy();
    expect(block.getByText(/380 of 500 calls used today, 120 left now; the last 125 are kept for classification and cards; 11 extraction calls today/)).toBeTruthy();
    expect(block.getByText("Keys on the server: WORLD_GEMINI_API_KEY (set)")).toBeTruthy();
    expect(block.getByText("Keys on the server: GROQ_API_KEY (not set)")).toBeTruthy();
    expect(block.queryByText("Not set on the server: GROQ_API_KEY")).toBeNull();                 // said once, in the keys line
    expect(block.getByText(/next window from 9 Dec 2026, 11:00 pm IST/)).toBeTruthy();
    expect(block.getByText(/Why figures were rejected \(19\)/)).toBeTruthy();
    expect(block.getAllByText(/No offload runner for extraction exists yet/)).toHaveLength(2);      // in the wait and in the rules line
    expect(calls.got).toContain("/api/world/admin/exposure/extraction");
  });
});
