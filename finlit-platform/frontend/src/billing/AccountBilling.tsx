// Account > Payments: the plan paid for, each payment with its receipt, and "I will not renew".
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { ApiError } from "../lib/api";
import { METHOD, checkoutHref, myBilling, paise, setCancelled, useBilling, type Order } from "../lib/billing";
import { fmtDay } from "./day";
import "../styles/checkout.css";

const HOW: Record<Order["status"], string> = { created: "Not finished", paid: "Paid", part_refunded: "Partly refunded", refunded: "Refunded" };
export function AccountBilling() {
  const qc = useQueryClient();
  const { open } = useBilling();
  const q = useQuery({ queryKey: ["me-billing"], queryFn: myBilling, staleTime: 60_000 });
  const cancel = useMutation({ mutationFn: setCancelled, onSuccess: (d) => qc.setQueryData(["me-billing"], d) });
  const cur = q.data?.current, soon = !!cur && !!q.data && new Date(cur.until).getTime() - Date.now() < q.data.renewDays * 86_400_000;
  return (
    <section className="card acct-c">
      <h2>Payments</h2>
      {q.isError && <div className="formerr" role="alert">Your payments could not be read. <button className="linkbtn" onClick={() => void q.refetch()}>Try again</button></div>}
      {q.isPending && <div className="skeleton" style={{ height: 60 }} />}
      {cur && <div className="bill-cur"><div><b>{cur.planName}</b><p className="muted">On until {fmtDay(cur.until)}. {cur.cancelled ? "You told us you will not renew. Everything stays open until that day." : "It does not renew by itself, and nothing more is charged."}</p></div>
        <div className="bill-acts">{open && soon && !cur.cancelled && <a className="btn primary" href={checkoutHref(cur.plan)}>Renew for a year</a>}
          <button className="btn" disabled={cancel.isPending} onClick={() => { if (cur.cancelled || window.confirm(`Cancel your ${cur.planName} plan? It stays on until ${fmtDay(cur.until)}. The unused time is not refunded.`)) cancel.mutate(!cur.cancelled); }}>{cur.cancelled ? "Undo the cancellation" : "Cancel plan"}</button></div></div>}
      {cancel.isError && <div className="formerr" role="alert">{cancel.error instanceof ApiError ? cancel.error.body.detail : "That did not work. Please try again."}</div>}
      {q.data && !q.data.payments.length && <p className="muted">You have made no payments. <Link to="/account/plan">See the plans</Link>.</p>}
      {!!q.data?.payments.length && <div className="tw"><table className="qtt bill-t"><thead><tr><th>Date</th><th>For</th><th>Amount</th><th>How</th><th>Status</th><th><span className="sr-only">Receipt</span></th></tr></thead>
        <tbody>{q.data.payments.map((p) => <tr key={p.ref}><td>{p.paidAt ? fmtDay(p.paidAt) : ""}</td><td>{p.planName}, one year{p.test ? " (test)" : ""}</td><td>{paise(p.amountPaise)}</td><td>{p.method ? METHOD[p.method] ?? p.method : ""}</td>
          <td>{p.checking ? "Being checked" : HOW[p.status]}{p.refundedPaise > 0 ? ` (${paise(p.refundedPaise)})` : ""}</td><td><Link to={`/receipt/${p.ref}`}>Receipt</Link></td></tr>)}</tbody></table></div>}
      <p className="muted">Refunds follow the <a href="/legal/refunds">Refund and cancellation policy</a>. For any question about a payment, write to contact@finlitventures.com with its reference.</p>
    </section>
  );
}
