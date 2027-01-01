// @vitest-environment jsdom
// Task #958: the team's news review page: who may open it, what Approve and Reject send, and the sentence of a refused decision.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { NewsReviewPage } from "./NewsReview";
import { typed, wrongShare } from "./team";

const auth = vi.hoisted(() => ({ now: { ready: true, isAdmin: true, user: { mfaOk: true } as { mfaOk: boolean } | null } }));
vi.mock("../lib/auth", () => ({ useAuth: () => auth.now }));
const KINDS = [{ id: "order", name: "Order won or lost", when: "If large for the company" }, { id: "fraud", name: "Fraud, loan default or insolvency", when: "Always" }];
const SURE = { id: 7, symbol: "MALABAR", name: "Malabar Shipping", kind: "order", guess: "order", headline: "won a ₹340 Cr order, 9% of last year's sales", size: 340, percent: 9, basis: "last year's sales", filed: "11:02 am",
  sources: [{ id: 1, title: "Receipt of order", link: "https://nsearchives.nseindia.com/a.pdf", source: "NSE" }], why: null, review: "waiting", changed: false, reviewed_by: null, reviewed_at: null, sent_at: null, can_send: true };
const UNSURE = { ...SURE, id: 6, name: "Satpura", kind: null, guess: "order", headline: "", size: null, percent: null, why: "The size is not given, or cannot be read" };
const COUNTS = { days: 28, filings: 1200, kinds: { order: 9, fraud: 2 }, left_out: 1100, not_sure: 60, to_read: 3, waiting: 2, late: 0, approved: 40, rejected: 1, sure: 40, wrong: 2 };
let sent: { path: string; body: unknown }[], refuse: string | null;

beforeEach(() => {
  sent = []; refuse = null; auth.now = { ready: true, isAdmin: true, user: { mfaOk: true } };
  vi.stubGlobal("fetch", vi.fn(async (u: RequestInfo | URL, init?: RequestInit) => {
    const path = String(u), json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status, headers: { "Content-Type": "application/json" } });
    if (init?.method && init.method !== "GET") { sent.push({ path, body: init.body ? JSON.parse(String(init.body)) : null }); return refuse ? json({ detail: { status: "not_taken", detail: refuse } }, 409) : json({}); }
    if (path.includes("/settings")) return json({ on: false, whatsapp: { ready: false, numbers: 0, month: 0, cost: null }, settings: [{ name: "news_review", what: "A team member approves each news item before it is sent", value: true, start: true }, { name: "large_order_pct", what: "An order counts as large", value: 5, start: 5 }], testers: [] });
    return json({ news: path.includes("waiting") ? [SURE, UNSURE] : [], next: null, counts: COUNTS, kinds: KINDS, review: true });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const open = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/admin/alerts-news"]}><NewsReviewPage /></MemoryRouter></QueryClientProvider>);

describe("company news review", () => {
  it("is for administrators with the authenticator code", () => {
    auth.now = { ready: true, isAdmin: true, user: { mfaOk: false } };
    open();
    expect(screen.getByText(/Administrators only/)).toBeTruthy();
    expect(fetch).not.toHaveBeenCalled();
  });
  it("shows headline, kind, size and filing, and approves with the words on the screen", async () => {
    open();
    const card = await screen.findByRole("article", { name: /Malabar Shipping/ });
    expect(card.textContent).toContain("₹340 Cr, 9% of last year's sales");
    expect(card.querySelector("a")!.getAttribute("href")).toBe("https://nsearchives.nseindia.com/a.pdf");
    expect(card.textContent).toContain("It was filed with the exchange at 11:02 am.");
    fireEvent.click(screen.getAllByRole("button", { name: "Approve" })[0]);
    await waitFor(() => expect(sent).toEqual([{ path: expect.stringContaining("/api/admin/alerts2/news/7"), body: { approve: true, kind: "order", headline: SURE.headline } }]));
  });
  it("says why an unsure one is there, and shows the reason of a refusal", async () => {
    refuse = "Write the headline in 8 to 160 characters.";
    open();
    const card = await screen.findByRole("article", { name: /Satpura/ });
    expect(card.textContent).toContain("The size is not given, or cannot be read.");
    fireEvent.click(screen.getAllByRole("button", { name: "Approve" })[1]);
    expect((await screen.findByRole("alert")).textContent).toBe(refuse);
    fireEvent.click(screen.getAllByRole("button", { name: "Reject" })[0]);
    await waitFor(() => expect(sent.at(-1)).toEqual({ path: expect.stringContaining("/news/7"), body: { approve: false } }));
  });
  it("counts the filings and the wrong ones, and keeps a setting's type", async () => {
    open();
    expect(await screen.findByText(/1,200 filings sorted in 28 days, 5.0% of the reviewed ones were wrong/)).toBeTruthy();
    expect(wrongShare({ sure: 0, wrong: 0 })).toBeNull();
    expect([typed("7", 5), typed("19:30", "19:00"), typed('["01-25"]', ["01-25"]), typed("five", 5)]).toEqual([7, "19:30", ["01-25"], "five"]);
    expect(await screen.findByText(/The new Alerts are off/)).toBeTruthy();
    fireEvent.click(screen.getByText("On. Turn off"));
    await waitFor(() => expect(sent.at(-1)).toEqual({ path: expect.stringContaining("/settings/news_review"), body: { value: false } }));
  });
});
