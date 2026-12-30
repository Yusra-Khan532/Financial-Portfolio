// Console > Payments (backend finlit/billing; docs/PAYMENTS.md): what is set up, what came in, what needs a look, and refunds for the policy's own reasons.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { METHOD, paise, type Order } from "../../lib/billing";
import { fmtDay } from "../../billing/day";
import "../../styles/checkout.css";

type Row = Order & { email: string; review: string | null; note: string | null; kind: string | null; paymentId: string | null; ended: boolean; refunds: { amountPaise: number; reason: string; status: string; note: string | null; by: string | null; at: string }[] };
type Data = { mode: "" | "test" | "live"; missing: string[]; switch: boolean; reasons: Record<string, string>; totals: Record<string, { paid: number; takenPaise: number; refundedPaise: number; review: number }>;
  lastEvent: { event: string; result: string | null; at: string } | null; orders: Row[] };
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
/** Why a payment waits for the team, in words. */
export const REVIEW: Record<string, string> = {
  duplicate: "Paid twice: refund this one", second_payment: "A second payment on one order: refund it in the gateway's dashboard", amount_mismatch: "The amount is not the plan's price: no plan was started",
  account_deleted: "The account was deleted before the payment came in", refund_failed: "A refund failed: try again, or pay it back another way", refunded_outside: "Refunded in the gateway's dashboard: check the plan by hand",
  refunded_before_start: "Refunded before a plan could start", plan_not_ended: "Refunded, but the plan was changed since: check it by hand", ask_team: "The member's plan has no end date: nothing was changed",
  already_included: "The member already had more than this plan: refund it", choose_combined: "The member has the other one-area plan: nothing was changed" };
const why = (r: string) => REVIEW[r] ?? (r.startsWith("dispute_") ? `The member's bank is questioning this payment (${r.slice(8).replace(/_/g, " ")}): answer it in the gateway's dashboard` : r);

export function PaymentsAdmin() {
  const qc = useQueryClient();
  const [show, setShow] = useState("all"), [q, setQ] = useState(""), [asked, setAsked] = useState(""), [open, setOpen] = useState<string | null>(null);
  const d = useQuery({ queryKey: ["admin-billing", show, asked], queryFn: () => apiGet<Data>(`/api/admin/billing?show=${show}&q=${encodeURIComponent(asked)}`) });
  const act = useMutation({ mutationFn: ({ ref, what }: { ref: string; what: "check" | "reviewed" }) => apiSend("POST", `/api/admin/billing/${ref}/${what}`), onSettled: () => qc.invalidateQueries({ queryKey: ["admin-billing"] }) });
  const s = d.data;
  return (
    <section className="card acct-c" aria-label="Payments">
      <h2>Payments</h2>
      {d.isError && <p className="formerr" role="alert">{msg(d.error)}</p>}
      {s && <>
        <p>{s.mode === "test" ? <><b>Test mode.</b> Only administrators and the test accounts can open the payment page. No real money moves.</>
          : s.mode === "live" ? <><b>Live mode.</b> {s.switch ? "Members can pay." : "The switch is off: only administrators can pay."}</> : <><b>Off.</b> Still to be set on the server: {s.missing.join(", ")}.</>} Switch: {s.switch ? "on" : "off"} (Data health, Feature switches).</p>
        <p className="muted">{Object.entries(s.totals).map(([m, t]) => `${m === "test" ? "Test" : "Live"}: ${t.paid} paid, ${paise(t.takenPaise)} in, ${paise(t.refundedPaise)} back, ${t.review} to check`).join(" · ") || "No payments yet."}
          {s.lastEvent ? ` · Last message from the gateway: ${s.lastEvent.event}, ${new Date(s.lastEvent.at).toLocaleString("en-IN")}` : " · No message from the gateway yet"}</p>
        <form className="row" onSubmit={(e) => { e.preventDefault(); setAsked(q.trim()); }}>
          <div className="seg" role="tablist" aria-label="Show">{[["all", "All"], ["review", "To check"], ["paid", "Paid"], ["open", "Not finished"]].map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={show === k} onClick={() => setShow(k)}>{l}</button>)}</div>
          <input className="bill-in" aria-label="Find a payment" placeholder="Email, reference or receipt" value={q} onChange={(e) => setQ(e.target.value)} /><button className="btn">Find</button>
        </form>
        {act.isError && <p className="formerr" role="alert">{msg(act.error)}</p>}
        {!s.orders.length ? <p className="muted">Nothing here.</p> : <div className="tw"><table className="qtt bill-t"><thead><tr><th>Date</th><th>Member</th><th>Plan</th><th>Amount</th><th>Status</th><th /></tr></thead>
          <tbody>{s.orders.map((o) => <tr key={o.ref}><td>{fmtDay(o.paidAt ?? o.createdAt)}</td><td>{o.email}<small>{o.ref}{o.receiptNo ? ` · ${o.receiptNo}` : ""}</small></td><td>{o.planName}<small>{o.kind ?? "not started"}{o.test ? " · test" : ""}</small></td>
            <td>{paise(o.amountPaise)}<small>{o.method ? METHOD[o.method] ?? o.method : ""}</small></td>
            <td>{o.status.replace("_", " ")}{o.refundedPaise ? ` (${paise(o.refundedPaise)} back)` : ""}{o.review && <small className="bill-rev">{why(o.review)}</small>}{o.note && <small>{o.note}</small>}
              {o.refunds.map((r, i) => <small key={i}>Refund {paise(r.amountPaise)}: {s.reasons[r.reason] ?? "made in the gateway's dashboard"}, {r.status}{r.by ? `, by ${r.by}` : ""}</small>)}</td>
            <td className="ra">{o.status === "created" ? <button className="btn" disabled={act.isPending} onClick={() => act.mutate({ ref: o.ref, what: "check" })}>Check again</button>
              : o.status !== "refunded" && <button className="btn" onClick={() => setOpen(open === o.ref ? null : o.ref)}>Refund</button>}
              {o.review && <button className="btn" disabled={act.isPending} onClick={() => act.mutate({ ref: o.ref, what: "reviewed" })}>Mark as checked</button>}
              {open === o.ref && <Refund o={o} reasons={s.reasons} done={() => { setOpen(null); void qc.invalidateQueries({ queryKey: ["admin-billing"] }); }} />}</td></tr>)}</tbody></table></div>}
      </>}
    </section>
  );
}

function Refund({ o, reasons, done }: { o: Row; reasons: Record<string, string>; done: () => void }) {
  const left = o.amountPaise - o.refundedPaise;
  const [reason, setReason] = useState(o.review === "duplicate" ? "duplicate" : ""), [rupees, setRupees] = useState(String(left / 100)), [note, setNote] = useState(""), [end, setEnd] = useState(o.started);
  const go = useMutation({ mutationFn: () => apiSend("POST", `/api/admin/billing/${o.ref}/refund`, { reason, amountPaise: Math.round(Number(rupees) * 100), note, endPlan: end }), onSuccess: done });
  return (
    <form className="bill-ref" onSubmit={(e) => { e.preventDefault(); if (window.confirm(`Refund ₹${rupees} to ${o.email}? This cannot be undone.`)) go.mutate(); }}>
      <label>Reason<select className="bill-in" required value={reason} onChange={(e) => setReason(e.target.value)}><option value="">Choose</option>{Object.entries(reasons).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
      <label>Amount in rupees<input className="bill-in" inputMode="decimal" value={rupees} onChange={(e) => setRupees(e.target.value.replace(/[^\d.]/g, ""))} /></label>
      <label>Note<input className="bill-in" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} /></label>
      {o.started && <label className="chk"><input type="checkbox" checked={end} onChange={(e) => setEnd(e.target.checked)} /><span>End the plan now</span></label>}
      <button className="btn danger" disabled={!reason || !(Number(rupees) > 0) || Number(rupees) * 100 > left || go.isPending}>{go.isPending ? "Asking the gateway…" : "Refund"}</button>
      {go.isError && <p className="formerr" role="alert">{msg(go.error)}</p>}
    </form>
  );
}
