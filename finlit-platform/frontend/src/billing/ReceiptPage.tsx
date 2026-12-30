// /receipt/FL-...: one payment's receipt, made to be printed or saved as a PDF from the browser.
import { useEffect } from "react";
import { Navigate, useParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../lib/auth";
import { METHOD, myBilling, paise } from "../lib/billing";
import { Icon } from "../lib/icons";
import { useDocTitle } from "../lib/title";
import { COMPANY } from "../content/site";
import { fmtDay } from "./day";
import "../styles/checkout.css";

export function ReceiptPage() {
  const { ref = "" } = useParams();
  const { user, ready } = useAuth();
  const q = useQuery({ queryKey: ["me-billing"], queryFn: myBilling, enabled: !!user, staleTime: 60_000 });
  const r = q.data?.payments.find((p) => p.ref === ref)?.receipt;
  useDocTitle(r ? `Receipt ${r.receiptNo}` : "Receipt", "A FinLit payment receipt.");
  useEffect(() => { document.documentElement.classList.add("print-page"); return () => document.documentElement.classList.remove("print-page"); }, []);
  if (ready && !user) return <Navigate to={`/login?next=${encodeURIComponent("/receipt/" + ref)}`} replace />;
  if (!r) return <div className="wrap state" role="status"><h1 className="ui-title">{q.isError ? "The receipt could not be read" : q.data ? "There is no such receipt on your account" : "Opening your receipt"}</h1><a className="btn" href="/account/billing">Your payments</a></div>;
  const rows: [string, string][] = [["Receipt number", r.receiptNo], ["Date", fmtDay(r.paidAt)], ["Paid by", [r.name, r.email].filter(Boolean).join(", ")], ...(r.method ? [["Method", METHOD[r.method] ?? r.method] as [string, string]] : []),
    ["Payment reference", r.ref], ["Transaction", r.paymentId]];
  return (
    <main id="main" className="rcpt-page">
      <div className="rcpt-acts"><a className="btn" href="/account/billing"><Icon name="chevronLeft" />Your payments</a><button className="btn primary" onClick={() => window.print()}><Icon name="download" />Print or save as PDF</button></div>
      <article className="rcpt">
        <div className="rcpt-h"><span className="lg-mark" role="img" aria-label="FinLit Ventures" /><div><h1 className="ui-title">Payment receipt</h1><p>{r.receiptNo}</p></div></div>
        {r.test && <p className="rcpt-test">Test payment: no real money was taken. This is not a real receipt.</p>}
        <dl>{rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
        <table><thead><tr><th>For</th><th>Amount</th></tr></thead><tbody>
          <tr><td><b>{r.planName} plan, one year</b>{r.from && r.to ? <small>{fmtDay(r.from)} to {fmtDay(r.to)}</small> : <small>This payment did not start a plan</small>}</td><td>{paise(r.amountPaise)}</td></tr>
          <tr><td>GST</td><td>Not charged</td></tr>
          {r.refundedPaise > 0 && <tr><td>Refunded</td><td>−{paise(r.refundedPaise)}</td></tr>}</tbody>
          <tfoot><tr><td>Total paid</td><td>{paise(r.amountPaise - r.refundedPaise)}</td></tr></tfoot></table>
        <div className="rcpt-f"><p><b>{r.company.name}</b> (FinLit Ventures) · CIN {r.company.cin}</p><p>{r.company.office}</p><p>{COMPANY.email} · finlitventures.com</p><p>FinLit is a research and education platform. Information only, not investment advice.</p></div>
      </article>
    </main>
  );
}
