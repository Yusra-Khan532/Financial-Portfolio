// Payments (docs/PAYMENTS.md): what the server says about paying, and a member's own payments. Off unless the server says open.
import { useQuery } from "@tanstack/react-query";
import { apiGet, apiSend } from "./api";
import { useAuth, type PlanKey } from "./auth";
import { DEMO } from "./demo";

export type PaidPlan = Exclude<PlanKey, "free">;
export const PAID_PLANS: readonly PaidPlan[] = ["mfetf", "equity", "combined", "gold", "platinum"];
export const isPaidPlan = (p: string | null): p is PaidPlan => (PAID_PLANS as readonly string[]).includes(p ?? "");
export type BillingStatus = { open: false } | { open: true; mode: "test" | "live"; keyId: string; prices: Record<PaidPlan, number> };
export type Order = {
  ref: string; plan: PaidPlan; planName: string; amountPaise: number; status: "created" | "paid" | "part_refunded" | "refunded"; method: string | null; started: boolean;
  from: string | null; to: string | null; receiptNo: string | null; paidAt: string | null; createdAt: string; refundedPaise: number; error: string | null; checking: boolean; test: boolean; cancelled: boolean;
};
export type NewOrder = Order & { gatewayOrderId: string; keyId: string; kind: "new" | "renew" | "upgrade"; email: string; mobile: string | null; havePlan: PlanKey | null; haveUntil: string | null };
export type Receipt = {
  receiptNo: string; ref: string; paidAt: string; name: string | null; email: string; planName: string; amountPaise: number; method: string | null; paymentId: string;
  from: string | null; to: string | null; refundedPaise: number; test: boolean; company: { name: string; cin: string; office: string };
};
export type MyBilling = { payments: (Order & { receipt: Receipt })[]; renewDays: number; current: { ref: string; plan: PaidPlan; planName: string; until: string; cancelled: boolean } | null };

export const billingStatus = () => apiGet<BillingStatus>("/api/billing/status");
export const createOrder = (plan: PaidPlan) => apiSend<NewOrder>("POST", "/api/me/billing/orders", { plan }, { timeoutMs: 30_000 });
export const readOrder = (ref: string) => apiGet<Order>(`/api/me/billing/orders/${encodeURIComponent(ref)}`);
export const verifyOrder = (ref: string, paymentId: string, signature: string) => apiSend<Order>("POST", `/api/me/billing/orders/${encodeURIComponent(ref)}/verify`, { paymentId, signature });
export const myBilling = () => apiGet<MyBilling>("/api/me/billing");
export const setCancelled = (on: boolean) => apiSend<MyBilling>("POST", `/api/me/billing/${on ? "cancel" : "resume"}`);

/** May this account pay now? Never asked for a visitor; a failed answer reads as "not open", so the site stays as it is without payments. */
export function useBilling() {
  const { user } = useAuth();
  const q = useQuery({ queryKey: ["billing-status", user?.id], queryFn: billingStatus, enabled: !!user && !DEMO, staleTime: 5 * 60_000, retry: 1 });
  return { status: q.data ?? null, open: q.data?.open === true, loading: !!user && !DEMO && q.isPending, failed: q.isError };
}

/** ₹5,500 or ₹1,234.50, from paise. */
export const paise = (n: number): string => "₹" + (n / 100).toLocaleString("en-IN", n % 100 ? { minimumFractionDigits: 2 } : undefined);
/** The payment page is always opened as a page of its own, never inside the app: only then does the server send its stricter security header, which lets
 *  the card go to the payment company and nowhere else. */
export const checkoutHref = (plan: PaidPlan) => `/checkout?plan=${plan}`;
export const METHOD: Record<string, string> = { card: "Card", upi: "UPI" };
