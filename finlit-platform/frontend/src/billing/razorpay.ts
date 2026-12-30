// The payment company's browser script (Razorpay Custom Checkout), behind FinLit's own page. Loaded only on /checkout, whose security header alone allows it.
// Read on 31 Dec 2026: razorpay.com/docs/payments/payment-gateway/web-integration/custom (build-integration, payment-methods, upi-intent-mweb).
import { digits, type Card } from "./card";
import type { NewOrder } from "../lib/billing";

type Handler = (r: never) => void;
type Instance = { on: (event: string, fn: Handler) => void; createPayment: (data: Record<string, unknown>, opts?: Record<string, unknown>) => unknown; emit?: (event: string) => void; getSupportedUpiIntentApps?: () => Promise<unknown> };
declare global { interface Window { Razorpay?: new (o: Record<string, unknown>) => Instance } }
const SRC = "https://checkout.razorpay.com/v1/razorpay.js";
let loading: Promise<void> | null = null;

export function loadGateway(): Promise<void> {
  if (window.Razorpay) return Promise.resolve();
  loading ??= new Promise<void>((ok, no) => {
    const s = document.createElement("script");
    s.src = SRC; s.async = true;
    s.onload = () => (window.Razorpay ? ok() : no(new Error("empty")));
    s.onerror = () => { s.remove(); no(new Error("blocked")); };
    document.head.append(s);
  }).catch((e) => { loading = null; throw e; });
  return loading;
}

export type Paid = { paymentId: string; signature: string };
export type Listener = { paid: (p: Paid) => void; failed: (why: string, cancelled: boolean) => void; qr?: (link: string | null, expiresOn: number | null) => void };
const contactOf = (mobile: string) => "+91" + digits(mobile).slice(-10);

function open(o: NewOrder, options: Record<string, unknown>, l: Listener): Instance {
  const r = new window.Razorpay!({ key: o.keyId, order_id: o.gatewayOrderId, ...options });
  r.on("payment.success", ((x: { razorpay_payment_id: string; razorpay_signature: string }) => l.paid({ paymentId: x.razorpay_payment_id, signature: x.razorpay_signature })) as Handler);
  r.on("payment.error", ((x: { error?: { description?: string; reason?: string } }) =>
    l.failed(x?.error?.description || "The payment did not go through.", x?.error?.reason === "payment_cancelled")) as Handler);
  return r;
}
const base = (o: NewOrder, mobile: string) => ({ amount: o.amountPaise, currency: "INR", order_id: o.gatewayOrderId, email: o.email, contact: contactOf(mobile) });

/** The whole page goes to the bank's own step and comes back to FinLit (backend /api/billing/return): no pop-up window. */
export function payByCard(o: NewOrder, mobile: string, c: Card, l: Listener): void {
  const x = digits(c.expiry);
  open(o, { redirect: true, callback_url: `${location.origin}/api/billing/return?order=${o.ref}` }, l).createPayment({
    ...base(o, mobile), method: "card", "card[number]": digits(c.number), "card[name]": c.name.trim(), "card[expiry_month]": x.slice(0, 2), "card[expiry_year]": x.slice(2), "card[cvv]": digits(c.cvv) });
}
/** On a phone: opens the member's own UPI app. */
export function payByUpiApp(o: NewOrder, mobile: string, app: string, l: Listener): void { open(o, {}, l).createPayment({ ...base(o, mobile), method: "upi" }, { app }); }
/** On a computer: a UPI code for this one payment, drawn on FinLit's page. The payment company switches this on for an account on request. */
export function payByUpiCode(o: NewOrder, mobile: string, l: Listener): () => void {
  const r = open(o, {}, l);
  r.on("payment.upi.qr", ((d: { qr_url?: string; status?: string; expires_on?: number }) => l.qr?.(d.status === "expired" ? null : d.qr_url ?? null, d.expires_on ?? null)) as Handler);
  r.createPayment({ ...base(o, mobile), method: "upi" }, { app: "any", flow: "qr" });
  return () => { try { r.emit?.("payment.cancel"); } catch { /* it had already ended */ } };
}

export const UPI_APPS: readonly { id: string; name: string }[] = [
  { id: "gpay", name: "Google Pay" }, { id: "phonepe", name: "PhonePe" }, { id: "paytm", name: "Paytm" }, { id: "bhim", name: "BHIM" }, { id: "cred", name: "CRED" }];
export const isAndroid = () => /Android/i.test(navigator.userAgent);
export const isPhone = () => /Android|iPhone|iPod/i.test(navigator.userAgent);
