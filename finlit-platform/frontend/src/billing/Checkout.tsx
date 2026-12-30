// The payment page (docs/PAYMENTS.md): FinLit's own page from start to finish. /checkout?plan=gold pays for a plan; /checkout?order=FL-... shows how one went.
// Card details live only in the card form's own state, go from this browser straight to the payment company, and are cleared as they go.
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Link, Navigate, useSearchParams } from "react-router";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ApiError } from "../lib/api";
import { isMobile } from "../lib/account";
import { useAuth } from "../lib/auth";
import { checkoutHref, createOrder, isPaidPlan, paise, readOrder, useBilling, verifyOrder, type NewOrder, type Order, type PaidPlan } from "../lib/billing";
import { fmtDay } from "./day";
import { DEMO } from "../lib/demo";
import { Icon } from "../lib/icons";
import { planName } from "../lib/planNames";
import { useDocTitle } from "../lib/title";
import { COMPANY, REGISTERED } from "../content/site";
import { PLANS, inPlan } from "../landing/goliveData.js";
import { EMPTY, brandOf, cardErrors, cvvLength, digits, formatExpiry, formatNumber, type Card, type CardErrors } from "./card";
import { UPI_APPS, isAndroid, isPhone, loadGateway, payByCard, payByUpiApp, payByUpiCode, type Listener } from "./razorpay";
import { UpiCode } from "./UpiCode";
import "../styles/checkout.css";

const COLUMN: Record<PaidPlan, number> = { mfetf: 1, equity: 2, gold: 3, platinum: 4, combined: 5 };
/** How many of the site's tools a plan opens, counted from the plans table's own rows. */
export const toolsIn = (p: PaidPlan): number => PLANS.G.reduce((s: number, g: { rows: { v: string[] }[] }) => s + g.rows.filter((r) => inPlan(r.v[COLUMN[p]])).length, 0);
const said = (e: unknown) => (e instanceof ApiError ? e.body.detail || "Something went wrong. No money was taken." : "We could not reach FinLit. Check your connection.");

/** Reached by a link inside the app, the document still has the ordinary pages' security header, which refuses the payment script: load the page itself, once. */
export function needsOwnDocument(entry: string | undefined, here: string): boolean {
  if (!entry) return false;
  try { return new URL(entry).pathname.replace(/\/+$/, "") !== here.replace(/\/+$/, ""); } catch { return false; }
}

function Frame({ children, narrow }: { children: ReactNode; narrow?: boolean }) {
  return (
    <div className="paypage">
      <div className="pay-top" role="banner"><div className="pay-in">
        <a href="/" className="pay-logo" aria-label="FinLit Ventures, home"><span className="lg-mark" aria-hidden="true" /></a>
        <span className="pay-safe"><Icon name="lock" />Secure payment</span>
      </div></div>
      <main id="main" className={"pay-in pay-main" + (narrow ? " narrow" : "")}>{children}</main>
      <div className="pay-foot" role="contentinfo"><div className="pay-in">
        <p>FinLit Ventures is run by {REGISTERED.name} (CIN {REGISTERED.cin}). {REGISTERED.office}.</p>
        <p><a href="/legal/terms" target="_blank" rel="noopener">Terms</a><a href="/legal/refunds" target="_blank" rel="noopener">Refunds and cancellation</a><a href="/legal/privacy" target="_blank" rel="noopener">Privacy</a><a href={`mailto:${COMPANY.email}`}>{COMPANY.email}</a></p>
      </div></div>
    </div>
  );
}
function Note({ icon, title, children, tone = "" }: { icon: string; title: string; children: ReactNode; tone?: string }) {
  return <section className={"pay-note " + tone} role="status"><span className="pay-note-i"><Icon name={icon} /></span><h1 className="ui-title">{title}</h1>{children}</section>;
}
const Wait = ({ label }: { label: string }) => <Frame narrow><Note icon="clock" title={label}><div className="pay-bar" aria-hidden="true"><i /></div></Note></Frame>;

export function CheckoutPage() {
  useDocTitle("Payment", "Pay for a FinLit plan.");
  const [params] = useSearchParams();
  const { user, ready } = useAuth();
  const billing = useBilling();
  const plan = params.get("plan"), ref = params.get("order");
  const nav = typeof performance === "undefined" ? undefined : performance.getEntriesByType?.("navigation")[0]?.name;
  const moving = needsOwnDocument(nav, location.pathname);
  useEffect(() => { if (moving) location.replace(location.href); }, [moving]);
  if (DEMO) return <Navigate to="/plans" replace />;
  if (moving || !ready || billing.loading) return <Wait label="Opening the payment page" />;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
  if (ref) return <Outcome orderRef={ref} back={params.get("back") === "1"} />;
  if (!isPaidPlan(plan)) return <Navigate to="/plans" replace />;
  if (!billing.open) return <Frame narrow><Note icon="info" title={billing.failed ? "The payment page could not be opened" : "Paid plans are not on sale yet"}>
    <p>{billing.failed ? "Please try again in a few minutes. No money was taken." : "You can ask for a plan from your account, and we will write to you."}</p><p><a className="btn primary" href="/account/plan">Go to your plan</a></p></Note></Frame>;
  return <Pay plan={plan} />;
}

function Summary({ plan, order, amount }: { plan: PaidPlan; order: NewOrder | undefined; amount: number }) {
  const start = order?.kind === "renew" && order.haveUntil ? new Date(order.haveUntil) : new Date();
  const end = new Date(start); end.setFullYear(end.getFullYear() + 1);
  return (
    <aside className="band pay-sum" aria-label="What you are paying for">
      <p className="eyebrow">{order?.kind === "renew" ? "Renew your plan" : "Your plan"}</p>
      <h1 className="ui-title">{planName(plan)}</h1>
      <p className="pay-price"><b>{paise(amount)}</b><span>for one year</span></p>
      <ul>
        <li><Icon name="check" /><span>{toolsIn(plan)} of FinLit's {PLANS.n} tools</span></li>
        <li><Icon name="calendar" /><span>{order ? <>{fmtDay(start)} to {fmtDay(end)}</> : "Starts as soon as you pay"}</span></li>
        <li><Icon name="shield" /><span>One payment. It does not renew by itself.</span></li>
      </ul>
      {order?.kind === "upgrade" && order.havePlan && <p className="pay-warn"><Icon name="info" /><span>Your {planName(order.havePlan)} plan{order.haveUntil ? ` (to ${fmtDay(order.haveUntil)})` : ""} ends when this one starts. The time left on it is not taken off the price.</span></p>}
      <dl><div><dt>{planName(plan)}, one year</dt><dd>{paise(amount)}</dd></div><div><dt>GST</dt><dd>Not charged</dd></div><div className="tot"><dt>You pay</dt><dd>{paise(amount)}</dd></div></dl>
      <a className="pay-more" href="/plans">See everything in each plan</a>
    </aside>
  );
}

function Pay({ plan }: { plan: PaidPlan }) {
  const { status } = useBilling();
  const q = useQuery({ queryKey: ["billing-order", plan], queryFn: () => createOrder(plan), staleTime: 15 * 60_000, retry: false, refetchOnWindowFocus: false });
  const script = useQuery({ queryKey: ["billing-script"], queryFn: () => loadGateway().then(() => true), staleTime: Infinity, retry: 1 });
  const [method, setMethod] = useState<"upi" | "card">("upi");
  const [mobile, setMobile] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [done, setDone] = useState<Order | null>(null);
  const [asking, setAsking] = useState(false);          // a payment is under way: watch the order, whatever this tab hears
  const order = q.data, amount = order?.amountPaise ?? (status?.open ? status.prices[plan] * 100 : 0);
  const phone = mobile ?? order?.mobile ?? "", needMobile = !!order && !isMobile(order.mobile ?? "");

  const verify = useMutation({ mutationFn: (p: { paymentId: string; signature: string }) => verifyOrder(order!.ref, p.paymentId, p.signature),
    onSuccess: (o) => { if (o.status !== "created") setDone(o); }, onError: () => setAsking(true) });
  const watch = useQuery({ queryKey: ["billing-watch", order?.ref], queryFn: () => readOrder(order!.ref), enabled: asking && !!order && !done, refetchInterval: 4000, refetchIntervalInBackground: false, retry: true });
  useEffect(() => { if (watch.data && watch.data.status !== "created") setDone(watch.data); }, [watch.data]);
  useEffect(() => { if (done) window.scrollTo(0, 0); }, [done]);

  const { mutate } = verify;
  const listener = useCallback((qr?: Listener["qr"]): Listener => ({ paid: (p) => { setProblem(null); setAsking(true); mutate(p); }, qr,
    failed: (why, cancelled) => { setProblem(cancelled ? "The payment was cancelled. No money was taken." : why); } }), [mutate]);
  const ready = (go: () => void) => {
    setProblem(null);
    if (!isMobile(phone)) { setProblem("Enter your 10-digit mobile number first."); document.getElementById("pay-mobile")?.focus(); return; }
    try { setAsking(true); go(); } catch { setProblem("The payment could not be started. No money was taken. Please try again."); }
  };

  if (done) return <Frame narrow><Result order={done} /></Frame>;
  if (q.isError) {
    const code = q.error instanceof ApiError ? q.error.body.status : "";
    return <Frame narrow><Note icon="info" title={code === "already_included" ? "You already have this" : "This plan cannot be bought just now"}><p>{said(q.error)}</p>
      <p className="pay-acts">{code === "choose_combined" ? <a className="btn primary" href={checkoutHref("combined")}>See Combined</a> : code === "already_included" ? <a className="btn primary" href="/account/billing">Your payments</a>
        : <button className="btn primary" onClick={() => void q.refetch()}>Try again</button>}<a className="btn" href="/plans">All plans</a></p></Note></Frame>;
  }
  return (
    <Frame>
      {status?.open && status.mode === "test" && <p className="pay-test" role="note"><b>Test mode.</b> No real money is taken. Test card: 4100 2800 0000 1007, any future date, any CVV, and any 4 digits as the OTP.</p>}
      <div className="pay-grid">
        <Summary plan={plan} order={order} amount={amount} />
        <section className="card pay-card" aria-label="Pay">
          <h2>How would you like to pay?</h2>
          <div className="pay-tabs" role="tablist" aria-label="Payment method">
            {([["upi", "UPI", "Pay from your UPI app"], ["card", "Card", "Debit or credit card"]] as const).map(([k, l, s]) =>
              <button key={k} type="button" role="tab" id={`pay-t-${k}`} aria-selected={method === k} aria-controls="pay-panel" onClick={() => { setMethod(k); setProblem(null); }}><Icon name={k === "upi" ? "rupee" : "wallet"} /><span><b>{l}</b><small>{s}</small></span></button>)}
          </div>
          {needMobile && <div className="pay-f"><label htmlFor="pay-mobile">Mobile number</label><input id="pay-mobile" type="tel" inputMode="tel" autoComplete="tel" placeholder="98765 43210" maxLength={16} value={phone} onChange={(e) => setMobile(e.target.value)} /><small>The payment needs a mobile number. It is used for this payment only.</small></div>}
          <div id="pay-panel" role="tabpanel" aria-labelledby={`pay-t-${method}`}>
            {script.isError ? <div className="formerr" role="alert">The payment form could not be loaded. A browser extension may be blocking it. <button type="button" className="linkbtn" onClick={() => void script.refetch()}>Try again</button></div>
              : !order || !script.data ? <div className="pay-load" role="status"><span className="skeleton" /><span className="skeleton" /><span className="skeleton" /><span className="sr-only">Preparing your payment</span></div>
              : method === "card" ? <CardForm amount={amount} onPay={(c) => ready(() => payByCard(order, phone, c, listener()))} />
              : isPhone() ? <UpiApps onPick={(a) => ready(() => payByUpiApp(order, phone, a, listener()))} waiting={asking && !problem} />
              : <UpiDesk amount={amount} start={(qr) => { let stop = () => {}; ready(() => { stop = payByUpiCode(order, phone, listener(qr)); }); return () => stop(); }} failed={!!problem} toCard={() => { setMethod("card"); setProblem(null); }} />}
          </div>
          {problem && <div className="formerr" role="alert">{problem}</div>}
          {verify.isPending && <p className="pay-now" role="status">Payment received. Starting your plan…</p>}
          <p className="pay-agree">By paying you agree to the <a href="/legal/terms" target="_blank" rel="noopener">Terms</a> and the <a href="/legal/refunds" target="_blank" rel="noopener">Refund and cancellation policy</a>.</p>
          <p className="pay-trust"><Icon name="lock" /><span>Your card and UPI details go straight to our payment partner over an encrypted link. FinLit never sees or keeps them.</span></p>
        </section>
      </div>
    </Frame>
  );
}

export function CardForm({ amount, onPay }: { amount: number; onPay: (c: Card) => void }) {
  const [c, setC] = useState<Card>(EMPTY);
  const [seen, setSeen] = useState<Partial<Record<keyof Card, boolean>>>({});
  const [going, setGoing] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const errors = cardErrors(c), brand = brandOf(c.number);
  const show = (k: keyof Card): CardErrors[keyof Card] => (seen[k] ? errors[k] : undefined);
  // the bank's page did not open (the member came back, or it was refused): the button works again
  useEffect(() => { if (!going) return; const t = setTimeout(() => setGoing(false), 15_000); return () => clearTimeout(t); }, [going]);
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    setSeen({ number: true, expiry: true, cvv: true, name: true });
    const first = (["number", "expiry", "cvv", "name"] as const).find((k) => errors[k]);
    if (first) { form.current?.querySelector<HTMLInputElement>(`#pay-${first}`)?.focus(); return; }
    setGoing(true); onPay(c); setC((x) => ({ ...x, cvv: "" })); setSeen({});
  };
  const field = (k: keyof Card, label: string, props: React.InputHTMLAttributes<HTMLInputElement>, change: (v: string) => string, extra?: ReactNode) => (
    <div className="pay-f"><label htmlFor={`pay-${k}`}>{label}</label><span className="pay-i"><input id={`pay-${k}`} value={c[k]} onChange={(e) => { const v = e.target.value; setC((x) => ({ ...x, [k]: change(v) })); }}
      onBlur={() => c[k] && setSeen((s) => ({ ...s, [k]: true }))} aria-invalid={show(k) ? true : undefined} aria-describedby={show(k) ? `pay-${k}-e` : undefined} spellCheck={false} {...props} />{extra}</span>
      {show(k) && <small className="pay-e" id={`pay-${k}-e`} role="alert">{show(k)}</small>}</div>);
  return (
    <form ref={form} onSubmit={submit} noValidate className="pay-form">
      {field("number", "Card number", { inputMode: "numeric", autoComplete: "cc-number", placeholder: "1234 5678 9012 3456" }, formatNumber, brand && <em>{brand}</em>)}
      <div className="pay-two">
        {field("expiry", "Expiry", { inputMode: "numeric", autoComplete: "cc-exp", placeholder: "MM / YY" }, (v) => formatExpiry(v, c.expiry))}
        {field("cvv", "CVV", { type: "password", inputMode: "numeric", autoComplete: "cc-csc", placeholder: "•".repeat(cvvLength(c.number)) }, (v) => digits(v).slice(0, cvvLength(c.number)))}
      </div>
      {field("name", "Name on card", { autoComplete: "cc-name", maxLength: 60 }, (v) => v)}
      <button className="btn primary pay-go" disabled={going}>{going ? "Opening your bank's page…" : <><Icon name="lock" />Pay {paise(amount)}</>}</button>
      <p className="pay-hint">Your bank may ask for an OTP on its own page. You then come back to FinLit.</p>
    </form>
  );
}

function UpiApps({ onPick, waiting }: { onPick: (app: string) => void; waiting: boolean }) {
  return (
    <div className="pay-apps">
      <p className="pay-hint">Choose your app. It opens with the amount filled in; approve it there and come back here.</p>
      <div>{UPI_APPS.map((a) => <button key={a.id} type="button" onClick={() => onPick(a.id)}><span aria-hidden="true">{a.name[0]}</span>{a.name}<Icon name="chevronRight" /></button>)}
        {isAndroid() && <button type="button" onClick={() => onPick("any")}><span aria-hidden="true"><Icon name="more" /></span>Another UPI app<Icon name="chevronRight" /></button>}</div>
      {waiting && <p className="pay-now" role="status">Waiting for your UPI app. This page updates by itself once you have paid.</p>}
    </div>
  );
}

function UpiDesk({ amount, start, failed, toCard }: { amount: number; start: (qr: NonNullable<Listener["qr"]>) => () => void; failed: boolean; toCard: () => void }) {
  const [code, setCode] = useState<{ link: string; until: number } | null>(null);
  const [state, setState] = useState<"idle" | "asking" | "shown" | "over">("idle");
  const [left, setLeft] = useState(0);
  const stop = useRef(() => {});
  useEffect(() => () => stop.current(), []);
  useEffect(() => { if (failed) { setState("idle"); setCode(null); } }, [failed]);
  useEffect(() => {
    if (!code) return;
    const tick = () => { const s = Math.max(0, Math.round((code.until - Date.now()) / 1000)); setLeft(s); if (!s) { setCode(null); setState("over"); } };
    tick(); const t = setInterval(tick, 1000); return () => clearInterval(t);
  }, [code]);
  const ask = () => {
    setState("asking");
    stop.current = start((link, at) => {
      if (!link) { setCode(null); setState("over"); return; }
      const ms = at ? (at < 1e12 ? at * 1000 : at) : 0;       // seconds or milliseconds; ten minutes when it is not said
      setCode({ link, until: ms > Date.now() ? ms : Date.now() + 600_000 }); setState("shown");
    });
  };
  return (
    <div className="pay-qr">
      {code && state === "shown" ? <>
        <UpiCode link={code.link} />
        <div><h3>Scan to pay {paise(amount)}</h3><ol><li>Open any UPI app on your phone.</li><li>Scan this code and check the amount.</li><li>Approve it. This page updates by itself.</li></ol>
          <p className="pay-now" role="status">Waiting for your payment · {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")} left</p></div>
      </> : <div className="pay-qr0">
        <h3>{state === "over" ? "This code has run out" : "Scan and pay with any UPI app"}</h3>
        <p className="pay-hint">{state === "over" ? "If you have already paid, wait a moment: this page updates by itself. Otherwise make a new code." : "We show a code for this one payment. Scan it with your phone."}</p>
        <button type="button" className="btn primary pay-go" disabled={state === "asking"} onClick={ask}>{state === "asking" ? "Making your code…" : state === "over" ? "Make a new code" : `Show the code for ${paise(amount)}`}</button>
        <p className="pay-hint">No phone near you? <button type="button" className="linkbtn" onClick={toCard}>Pay by card</button></p>
      </div>}
    </div>
  );
}

function Outcome({ orderRef, back }: { orderRef: string; back: boolean }) {
  const began = useRef(Date.now());
  const q = useQuery({ queryKey: ["billing-watch", orderRef], queryFn: () => readOrder(orderRef), retry: 2,
    refetchInterval: (x) => (x.state.data?.status === "created" && !x.state.data.error && Date.now() - began.current < 10 * 60_000 ? 4000 : false) });
  if (q.isError) return <Frame narrow><Note icon="info" title="We could not find this payment"><p>{said(q.error)}</p><p><a className="btn primary" href="/account/billing">Your payments</a></p></Note></Frame>;
  if (!q.data) return <Wait label="Checking your payment" />;
  if (q.data.status !== "created") return <Frame narrow><Result order={q.data} /></Frame>;
  const retry = <a className="btn primary" href={checkoutHref(q.data.plan)}>Try again</a>;
  if (q.data.error) return <Frame narrow><Note icon="info" tone="bad" title="The payment did not go through"><p>{q.data.error}</p><p className="muted">If your bank shows the money as taken, it normally comes back by itself. Payment reference: {q.data.ref}</p><p className="pay-acts">{retry}<a className="btn" href="/plans">All plans</a></p></Note></Frame>;
  return <Frame narrow><Note icon="clock" title={back ? "Checking your payment" : "This payment is not finished"}><div className="pay-bar" aria-hidden="true"><i /></div>
    <p>We are asking the bank. This page updates by itself. If you have paid, please do not pay again.</p><p className="muted">Payment reference: {q.data.ref}</p><p className="pay-acts">{!back && retry}<a className="btn" href="/account/billing">Your payments</a></p></Note></Frame>;
}

export function Result({ order: o }: { order: Order }) {
  const { refresh } = useAuth();
  useEffect(() => { void refresh().catch(() => {}); }, [refresh]);
  if (!o.started) return <Note icon="clock" title={o.refundedPaise ? "This payment was refunded" : "We have your payment"}>
    <p>{o.refundedPaise ? `${paise(o.refundedPaise)} was sent back to the way you paid.` : "It needs a check by our team before a plan can start. You do not need to do anything, and please do not pay again. We will write to you."}</p>
    <p className="muted">Payment reference: {o.ref}</p><p><a className="btn primary" href="/account/billing">Your payments</a></p></Note>;
  return (
    <Note icon="check" tone="good" title="Payment successful">
      <p>Your <b>{o.planName}</b> plan is on{o.to ? <> until <b>{fmtDay(o.to)}</b></> : null}. Thank you.</p>
      <dl className="pay-rec"><div><dt>Paid</dt><dd>{paise(o.amountPaise)}</dd></div><div><dt>Receipt</dt><dd>{o.receiptNo}</dd></div><div><dt>Payment reference</dt><dd>{o.ref}</dd></div></dl>
      <p className="muted">We have emailed your receipt.{o.test ? " This was a test: no real money was taken." : ""}</p>
      <p className="pay-acts"><a className="btn primary" href="/dashboard">Go to your dashboard</a><Link className="btn" to={`/receipt/${o.ref}`}>View receipt</Link></p>
    </Note>
  );
}
