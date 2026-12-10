// @vitest-environment jsdom
// Global Desk Part 13a (docs/WORLD.md D61-D64, task #589): Console > Company exposure. The queue shows each figure with its quote, the page, the text
// around the quote on the stored page and the quote check; Accept is offered only when the quote is on the stored page; Correct and Reject need a
// reason and post to the right routes; the changes list; adding a figure from a stored report; the industry defaults, labelled as judgement.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ExposureAdmin, type Figure, type QueueView } from "./ExposureAdmin";

const URL = "https://nsearchives.nseindia.com/annual_reports/ZED_AR_2026.pdf";
const FOUND: Figure = { id: 11, symbol: "ZED", name: "Zed Paints Ltd", fy: 2026, fyLabel: "FY26", type: "revenue_geo", typeLabel: "Revenue by region", metric: "north_america",
  label: "Revenue from North America", value: 58, valueText: null, unit: "pct", shown: "58%", line: "Revenue from North America: 58% (FY26)",
  source: { url: URL, title: "annual report", page: 212, pages: 300, quote: "North America is 58% of total revenue" }, quoteCheck: "found",
  quoteLabel: "Quote found on the stored page", context: { before: "Revenue from external customers attributed to", quote: "North America is 58% of total revenue", after: "for FY26" },
  figureInQuote: true, note: "", extractedBy: "extract: router", extractedAt: "2026-12-07T01:00:00+00:00", confidence: 0.82, verifiedBy: null, verifiedAt: null,
  status: "pending", statusLabel: "Waiting for review", reason: "", version: 1, changes: 1 };
const MISSING: Figure = { ...FOUND, id: 12, metric: "outside_india", label: "Revenue from outside India", value: 10.9, shown: "10.9%", quoteCheck: "not_found",
  quoteLabel: "Quote not found on that page", context: null, figureInQuote: false, source: { ...FOUND.source, quote: "outside India Rs 3,456 crore" }, note: "3,456.78 / 31,580.23" };
const VIEW: QueueView = { status: "pending", symbol: "", rows: [FOUND, MISSING], limit: 50, counts: { pending: 2, verified: 3, rejected: 1, superseded: 0, default: 248 }, companies: 2,
  defaults: [{ level: "all", levelLabel: "all companies", name: "All companies", note: "", values: [{ label: "Revenue from exports", shown: "5%" }] },
    { level: "basic_industry", levelLabel: "basic industry", name: "Paints", note: "titanium dioxide largely imported", values: [{ label: "Imported raw materials, share of raw materials", shown: "25%" }] }],
  catalogue: { types: [{ type: "revenue_geo", label: "Revenue by region", line: "", open: true, openUnits: ["pct", "inr_cr"],
    metrics: [{ metric: "india", label: "Revenue from India", units: ["pct", "inr_cr"] }, { metric: "outside_india", label: "Revenue from outside India", units: ["pct", "inr_cr"] }] },
    { type: "usfda_sites", label: "US FDA sites", line: "", open: false, openUnits: [], metrics: [{ metric: "approved_sites", label: "Sites approved by the US FDA", units: ["count"] }] }],
    units: { pct: "%", inr_cr: "₹ crore", usd_mn: "US$ million", count: "count", text: "words" }, statuses: {},
    quote: { found: "Quote found on the stored page", not_found: "Quote not found on that page", no_document: "Report not stored by FinLit", no_page: "", no_quote: "", not_checked: "" } },
  labels: { fact: "A company figure is shown only after its quoted text was found on that page.", default: "An industry default is the FinLit team's judgement." } };

const calls = vi.hoisted(() => ({ sent: [] as [string, string, unknown][], got: [] as string[], reject: false }));
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real,
    apiGet: async (url: string) => {
      calls.got.push(url);
      if (url.includes("/changes")) return { changes: [{ id: 1, action: "propose", reason: "", actor: "extract: router", at: "2026-12-07T01:00:00+00:00", old: null, new: { value: 58 } }] };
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
    expect(await a.findByText(/Added by extract: router/)).toBeTruthy();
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
});
