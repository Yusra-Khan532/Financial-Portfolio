// @vitest-environment jsdom
// The payment page (docs/PAYMENTS.md): its own words and steps, what it hands to the payment company, and what it never sends to FinLit.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PLANS } from "../landing/goliveData.js";
import { planOffers } from "../lib/planOffer";

const auth = vi.hoisted(() => ({ user: { id: "u1", email: "asha@example.com" } as unknown, ready: true, planKey: "free", refresh: () => Promise.resolve() }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<object>()), useAuth: () => auth }));
import { CheckoutPage, needsOwnDocument, toolsIn } from "./Checkout";
import { ReceiptPage } from "./ReceiptPage";

const order = { ref: "FL-ABCDEFGH23", plan: "gold", planName: "Gold", amountPaise: 777700, status: "created", method: null, started: false, from: null, to: null, receiptNo: null, paidAt: null,
  createdAt: "2026-12-31T10:00:00Z", refundedPaise: 0, error: null, checking: false, test: true, cancelled: false, gatewayOrderId: "order_1", keyId: "rzp_test_abc", kind: "new", email: "asha@example.com", mobile: "9812345678", havePlan: null, haveUntil: null };
const paid = { ...order, status: "paid", started: true, receiptNo: "TEST-2026-000001", paidAt: "2026-12-31T10:05:00Z", from: "2026-12-31T10:05:00Z", to: "2027-12-31T10:05:00Z", method: "upi" };
let answers: Record<string, { status?: number; body: unknown }>, sent: { path: string; body: string }[], made: { options: Record<string, unknown>; data: Record<string, unknown>; extra: unknown; fire: (e: string, x: unknown) => void }[];

beforeEach(() => {
  sent = []; made = []; auth.user = { id: "u1", email: "asha@example.com" };
  answers = { "/api/billing/status": { body: { open: true, mode: "test", keyId: "rzp_test_abc", prices: { mfetf: 1, equity: 2, combined: 3, gold: 7777, platinum: 5 } } }, "/api/me/billing/orders": { status: 201, body: order }, [`/api/me/billing/orders/${order.ref}`]: { body: order }, [`/api/me/billing/orders/${order.ref}/verify`]: { body: paid } };
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => { const path = String(url); if (init?.body) sent.push({ path, body: String(init.body) }); const a = answers[path] ?? { status: 404, body: {} }; return new Response(JSON.stringify(a.body), { status: a.status ?? 200 }); }));
  vi.stubGlobal("scrollTo", () => {});
  window.Razorpay = class { h: Record<string, (x: unknown) => void> = {}; constructor(public o: Record<string, unknown>) {} on(e: string, f: (x: never) => void) { this.h[e] = f as (x: unknown) => void; }
    createPayment(data: Record<string, unknown>, extra?: unknown) { made.push({ options: this.o, data, extra, fire: (e, x) => act(() => this.h[e](x)) }); } } as never;
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); delete window.Razorpay; });
const open = (at: string) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, retryDelay: 1 } } })}><MemoryRouter initialEntries={[at]}><Routes>
  <Route path="/checkout" element={<CheckoutPage />} /><Route path="/receipt/:ref" element={<ReceiptPage />} /><Route path="/plans" element={<p>the plans</p>} /><Route path="/login" element={<p>sign in first</p>} /></Routes></MemoryRouter></QueryClientProvider>);
const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });

describe("the payment page", () => {
  it("shows the server's price, one year, no renewal, and never the payment company's name", async () => {
    const { container } = open("/checkout?plan=gold");
    await screen.findByText(/Show the code for ₹7,777/);
    const text = container.textContent!;
    for (const x of ["Gold", "₹7,777", "It does not renew by itself", "GSTNot charged", "Bodhvest Ventures Private Limited", "Test mode.", `${PLANS.cnt[3]} of FinLit's ${PLANS.n} tools`]) expect(text).toContain(x);
    expect(container.innerHTML).not.toMatch(/razorpay/i);
    expect(sent).toEqual([{ path: "/api/me/billing/orders", body: JSON.stringify({ plan: "gold" }) }]);   // the browser never says a price
  });
  it("counts each plan's tools as the plans table does", () => {
    expect([toolsIn("mfetf"), toolsIn("equity"), toolsIn("gold"), toolsIn("platinum")]).toEqual(PLANS.cnt.slice(1));
    expect(toolsIn("combined")).toBeGreaterThan(toolsIn("equity"));
    expect(planOffers()).toHaveLength(6);
  });
  it("gives a card only to the payment company, and forgets the CVV", async () => {
    open("/checkout?plan=gold");
    await screen.findByText(/Show the code/);
    fireEvent.click(screen.getByRole("tab", { name: /Card/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Pay ₹7,777/ }));
    expect(screen.getByText("Enter your card number.")).toBeTruthy();
    expect(made).toHaveLength(0);
    type("Card number", "4100280000001007"); type("Expiry", "0829"); type("CVV", "123"); type("Name on card", "Asha Rao");
    fireEvent.click(screen.getByRole("button", { name: /Pay ₹7,777/ }));
    expect(made).toHaveLength(1);
    expect(made[0].data).toMatchObject({ method: "card", amount: 777700, currency: "INR", order_id: "order_1", contact: "+919812345678", "card[number]": "4100280000001007", "card[expiry_month]": "08", "card[expiry_year]": "29", "card[cvv]": "123" });
    expect(made[0].options).toMatchObject({ key: "rzp_test_abc", redirect: true, callback_url: `${location.origin}/api/billing/return?order=${order.ref}` });
    expect((screen.getByLabelText("CVV") as HTMLInputElement).value).toBe("");
    expect(JSON.stringify(sent)).not.toMatch(/4100|0829|"123"/);
  });
  it("draws a UPI code on the page, then says so when it is paid", async () => {
    const { container } = open("/checkout?plan=gold");
    fireEvent.click(await screen.findByRole("button", { name: /Show the code/ }));
    expect(made[0].extra).toEqual({ app: "any", flow: "qr" });
    made[0].fire("payment.upi.qr", { status: "created", qr_url: "upi://pay?pa=x@bank&am=7777.00", expires_on: Math.round(Date.now() / 1000) + 600 });
    expect(screen.getByRole("img", { name: /UPI code/ }).tagName.toLowerCase()).toBe("svg");
    made[0].fire("payment.success", { razorpay_payment_id: "pay_1", razorpay_order_id: "order_1", razorpay_signature: "ab" });
    await screen.findByText("Payment successful");
    expect(sent.at(-1)).toEqual({ path: `/api/me/billing/orders/${order.ref}/verify`, body: JSON.stringify({ paymentId: "pay_1", signature: "ab" }) });
    expect(container.textContent).toContain("until 31 Dec 2027");
  });
  it("a failed try says why and can be tried again", async () => {
    open("/checkout?plan=gold");
    fireEvent.click(await screen.findByRole("button", { name: /Show the code/ }));
    made[0].fire("payment.error", { error: { description: "Your bank declined the payment." } });
    expect(screen.getByRole("alert").textContent).toBe("Your bank declined the payment.");
    expect((screen.getByRole("button", { name: /Show the code/ }) as HTMLButtonElement).disabled).toBe(false);
  });
  it("on a phone, opens the member's own UPI app", async () => {
    vi.stubGlobal("navigator", { userAgent: "Mozilla/5.0 (Linux; Android 15) Mobile" });
    open("/checkout?plan=gold");
    fireEvent.click(await screen.findByRole("button", { name: /PhonePe/ }));
    expect(made[0].data).toMatchObject({ method: "upi", order_id: "order_1" }); expect(made[0].extra).toEqual({ app: "phonepe" });
    expect(screen.getByRole("button", { name: /Another UPI app/ })).toBeTruthy();
  });
  it("asks for a mobile number only when the account has none", async () => {
    answers["/api/me/billing/orders"] = { status: 201, body: { ...order, mobile: null } };
    open("/checkout?plan=gold");
    fireEvent.click(await screen.findByRole("button", { name: /Show the code/ }));
    expect(made).toHaveLength(0);
    fireEvent.change(document.getElementById("pay-mobile")!, { target: { value: "98123 45678" } });
    fireEvent.click(screen.getByRole("button", { name: /Show the code/ }));
    expect(made[0].data.contact).toBe("+919812345678");
  });
  it("says what an upgrade ends", async () => {
    answers["/api/me/billing/orders"] = { status: 201, body: { ...order, kind: "upgrade", havePlan: "equity", haveUntil: "2027-03-10T00:00:00Z" } };
    open("/checkout?plan=gold");
    expect((await screen.findByText(/ends when this one starts/)).textContent).toContain("Equity Portfolio plan (to 10 Mar 2027)");
  });
  it("is closed when payments are, sends a visitor to sign in and an unknown plan to the plans", async () => {
    answers["/api/billing/status"] = { body: { open: false } };
    open("/checkout?plan=gold"); await screen.findByText("Paid plans are not on sale yet"); expect(sent).toEqual([]); cleanup();
    open("/checkout?plan=silver"); await screen.findByText("the plans"); cleanup();
    auth.user = null; open("/checkout?plan=gold"); await screen.findByText("sign in first");
  });
  it("shows how a payment went after the bank's page", async () => {
    answers[`/api/me/billing/orders/${order.ref}`] = { body: { ...order, error: "The OTP was not right." } };
    open(`/checkout?order=${order.ref}&back=1`);
    await screen.findByText("The payment did not go through"); expect(screen.getByText("The OTP was not right.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Try again" }).getAttribute("href")).toBe("/checkout?plan=gold"); cleanup();
    answers[`/api/me/billing/orders/${order.ref}`] = { body: { ...paid, started: false, checking: true } };
    open(`/checkout?order=${order.ref}&back=1`);
    await waitFor(() => expect(screen.getByText(/please do not pay again/)).toBeTruthy());
  });
  it("is always a document of its own", () => {
    expect(needsOwnDocument("https://finlitventures.com/login", "/checkout")).toBe(true);
    expect(needsOwnDocument("https://finlitventures.com/checkout?plan=gold", "/checkout")).toBe(false);
    expect(needsOwnDocument(undefined, "/checkout")).toBe(false);
  });
  it("prints a receipt with the company on it", async () => {
    const company = { name: "Bodhvest Ventures Private Limited", cin: "U66190MP2026PTC089185", office: "Jabalpur" };
    answers["/api/me/billing"] = { body: { renewDays: 60, current: null, payments: [{ ...paid, receipt: { receiptNo: paid.receiptNo, ref: paid.ref, paidAt: paid.paidAt, name: "Asha", email: "asha@example.com", planName: "Gold", amountPaise: 777700, method: "upi", paymentId: "pay_1", from: paid.from, to: paid.to, refundedPaise: 0, test: true, company } }] } };
    const { container } = open(`/receipt/${order.ref}`);
    await screen.findByText("Payment receipt");
    for (const x of ["TEST-2026-000001", "₹7,777", company.name, company.cin, "This is not a real receipt"]) expect(container.textContent).toContain(x);
  });
});
