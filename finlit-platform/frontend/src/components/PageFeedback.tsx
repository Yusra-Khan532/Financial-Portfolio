// "Raise a Query" and "Share Feedback" (task #214), with the one dialog both open. Since task #310 part D they are menu actions (HelpActions), not a floating dock;
// since task #608 they are also within reach from any part of any page: a slim tab on the right edge on a computer (FeedbackTab), two rows in the Tools button's list on a phone.
// Every message goes to the team tagged with the page it was written on (lib/pageFeedback.ts). Styles: styles/pagefeedback.css (pf-).
import { useEffect, useId, useMemo, useRef, useState, useSyncExternalStore, type FormEvent } from "react";
import { createPortal } from "react-dom";
import { useInRouterContext, useLocation } from "react-router";
import { useMutation } from "@tanstack/react-query";
import { ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useFocusTrap } from "../lib/focusTrap";
import { Icon } from "../lib/icons";
import { FEEDBACK_TYPES, MESSAGE_MAX, QUERY_MIN, QUERY_TYPES, RATING_WORDS, draftProblem, pageTag, panel, sendPageFeedback, type Kind } from "../lib/pageFeedback";
import "../styles/pagefeedback.css";
import { capFirst } from "../lib/dots";

const useOpenKind = () => useSyncExternalStore(panel.sub, panel.get, () => null);

/** An inline "Raise a Query" for a spot inside a page that invites a question (the screener's "A question about a score?"); it opens the same dialog. */
export function RaiseQueryButton() {
  return <button type="button" className="ph-qbtn" onClick={() => panel.set("query")} aria-haspopup="dialog"><Icon name="bubble" />Raise a Query</button>;
}

const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "We could not send that." : "Could not reach the server. Please try again.");

function Chips({ label, options, value, onChange }: { label: string; options: readonly (readonly [string, string])[]; value: string; onChange: (v: string) => void }) {
  return (
    <div className="pf-chips" role="radiogroup" aria-label={label}>
      {options.map(([k, l]) => <button type="button" key={k} role="radio" aria-checked={value === k} className={value === k ? "on" : ""} onClick={() => onChange(k)}>{l}</button>)}
    </div>
  );
}

function Stars({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  return (
    <div className="pf-stars" role="radiogroup" aria-label="Your rating of this page, 1 to 5">
      {[1, 2, 3, 4, 5].map((n) => (
        <button type="button" key={n} role="radio" aria-checked={value === n} aria-label={`${n} of 5, ${RATING_WORDS[n]}`} className={n <= value ? "on" : ""} onClick={() => onChange(value === n ? 0 : n)}><Icon name="star" /></button>
      ))}
      <span className="pf-rw" aria-live="polite">{value ? RATING_WORDS[value] : "Tap a star"}</span>
    </div>
  );
}

export function FeedbackDialog({ kind, pathname, search, plan, onClose }: { kind: Kind; pathname: string; search?: string; plan: string | null; onClose: () => void }) {
  const { user } = useAuth();
  const signedIn = !!user;
  const tag = useMemo(() => pageTag(pathname + (search ?? ""), plan), [pathname, plan]);   // read once when the dialog opens: it describes the page the member was on
  const ref = useRef<HTMLDivElement>(null), tid = useId(), mid = useId();
  const [category, setCategory] = useState<string>(kind === "query" ? "question" : "suggestion");
  const [message, setMessage] = useState(""), [rating, setRating] = useState(0), [email, setEmail] = useState(""), [tried, setTried] = useState(false);
  useFocusTrap(ref, true);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); onClose(); } };
    document.addEventListener("keydown", k, true);
    return () => document.removeEventListener("keydown", k, true);
  }, [onClose]);
  const m = useMutation({ mutationFn: () => sendPageFeedback({ kind, tag, category, message, rating, email }) });
  const problem = draftProblem({ kind, message, rating, email }, signedIn);
  const submit = (e: FormEvent) => { e.preventDefault(); setTried(true); if (!problem && !m.isPending) m.mutate(); };
  const isQ = kind === "query", left = MESSAGE_MAX - message.length;
  return createPortal(
    <>
      <div className="scrim pf-scrim" onClick={onClose} aria-hidden="true" />
      <div className="pf-modal" role="dialog" aria-modal="true" aria-labelledby={tid} ref={ref} tabIndex={-1}>
        <div className="pf-h">
          <h2 id={tid}>{isQ ? "Raise a query" : "Share feedback"}</h2>
          <button type="button" className="pf-x" aria-label="Close" onClick={onClose}>×</button>
        </div>
        <p className="pf-about"><Icon name="info" />About: <b>{tag.pageName}</b><span className="faint"> · {capFirst(tag.page)}</span></p>
        {m.isSuccess ? (
          <div className="pf-done" role="status">
            <span className="pf-ok" aria-hidden="true"><Icon name="check" /></span>
            <h3>{isQ ? "Query sent" : "Thank you"}</h3>
            <p>{isQ ? `The team has it, tagged to ${tag.pageName}. ${signedIn ? "We will reply to your account email" : "We will reply by email"}, usually within one working day.` : `Your feedback is saved against ${tag.pageName}. It goes straight to the team.`}</p>
            <button type="button" className="btn primary" onClick={onClose}>Close</button>
          </div>
        ) : (
          <form onSubmit={submit} noValidate>
            {!isQ && <Stars value={rating} onChange={setRating} />}
            <Chips label={isQ ? "What kind of query" : "What kind of feedback"} options={isQ ? QUERY_TYPES : FEEDBACK_TYPES} value={category} onChange={setCategory} />
            <label htmlFor={mid}>{isQ ? "Your question, the problem you saw, or what you would like explained" : "What would make this page better? (optional if you chose a rating)"}</label>
            <textarea id={mid} rows={5} value={message} maxLength={MESSAGE_MAX} onChange={(e) => setMessage(e.target.value)} autoFocus
              placeholder={isQ ? "For example: how is the Sector filter counted together with Market cap?" : "A suggestion, something confusing, a number that looks wrong, or what you like"} />
            <div className="pf-meta"><span>{isQ && message.trim().length < QUERY_MIN ? `At least ${QUERY_MIN} characters` : ""}</span><span className={left < 100 ? "warn" : ""}>{left} left</span></div>
            {!signedIn && <label className="pf-em">Your email, so we can reply<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" maxLength={254} /></label>}
            {signedIn && <p className="pf-who faint">Sent as your account. Do not include passwords or card details.</p>}
            {(tried && problem) && <div className="pf-err" role="alert">{problem}</div>}
            {m.isError && <div className="pf-err" role="alert">{msg(m.error)}</div>}
            <div className="pf-act">
              <button type="button" className="btn" onClick={onClose}>Cancel</button>
              <button className="btn primary" disabled={m.isPending}>{m.isPending ? "Sending…" : isQ ? "Send query" : "Send feedback"}</button>
            </div>
          </form>
        )}
      </div>
    </>, document.body);
}

/** "Raise a Query" and "Share feedback" as two plain actions (task #310 part D, the 22 Nov pack's 04-navigation.md: the floating dock that sat over content on
 *  every page is gone). They sit at the foot of the left menu, in the phone menu and in the right-edge tab (task #608: no longer in the footer); `asMenu` makes them menu items. */
export function HelpActions({ asMenu, className, onPick, icons }: { asMenu?: boolean; className?: string; onPick?: () => void; /** the phone menu's own drawings for the two rows */ icons?: React.ReactNode[] }) {
  const role = asMenu ? "menuitem" : undefined;
  const go = (k: Kind) => { onPick?.(); panel.set(k); };
  const body = (icon: string, label: string, own?: React.ReactNode) => asMenu ? <><span className="ddi"><Icon name={icon} /></span><span><b>{label}</b></span></> : <>{own ?? <Icon name={icon} />}<span>{label}</span></>;
  return <>
    <button type="button" role={role} className={className} onClick={() => go("query")} aria-haspopup="dialog">{body("bubble", "Raise a Query", icons?.[0])}</button>
    <button type="button" role={role} className={className} onClick={() => go("feedback")} aria-haspopup="dialog">{body("pencil", "Share feedback", icons?.[1])}</button>
  </>;
}

/** Task #608 (the founder, 10 Dec 2026): "these 2 buttons shall hover properly across the page and not on the footer, as a person can have a problem at any part
 *  of the page". On a computer a slim tab sits on the right edge of the window, in the margin, at every scroll position; a click opens the two actions beside it.
 *  Not a dock over content (task #310 part D): it is 28 px wide, hides on phones (the Tools button's list has the two there), on /admin, in print and while the
 *  FinLit AI window is open on the same edge. */
export function FeedbackTab() {
  const inRouter = useInRouterContext();
  const pathname = (inRouter ? useLocation() : null)?.pathname ?? "/";   // eslint-disable-line react-hooks/rules-of-hooks
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null), btn = useRef<HTMLButtonElement>(null), mid = useId();
  useEffect(() => { setOpen(false); }, [pathname]);
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") { setOpen(false); btn.current?.focus(); return; }
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        const r = [...(box.current?.querySelectorAll<HTMLElement>("[role=menuitem]") ?? [])], i = r.indexOf(document.activeElement as HTMLElement);
        if (i < 0) return;
        e.preventDefault(); r[(i + (e.key === "ArrowDown" ? 1 : -1) + r.length) % r.length]?.focus();
      }
    };
    const away = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("keydown", k); document.addEventListener("pointerdown", away);
    box.current?.querySelector<HTMLElement>("[role=menuitem]")?.focus();
    return () => { document.removeEventListener("keydown", k); document.removeEventListener("pointerdown", away); };
  }, [open]);
  if (/^\/admin(\/|$)/.test(pathname)) return null;
  return (
    <div className={"pf-tab" + (open ? " open" : "")} ref={box}>
      <div className="pf-tab-m" id={mid} role="menu" aria-label="Raise a Query or Share feedback about this page" hidden={!open}>
        <p className="pf-tab-h">A problem or an idea about this page?</p>
        <HelpActions asMenu className="pf-tab-i" onPick={() => setOpen(false)} />
      </div>
      <button ref={btn} type="button" className="pf-tab-b" aria-haspopup="menu" aria-expanded={open} aria-controls={mid} onClick={() => setOpen((v) => !v)} title="Raise a Query or Share feedback">
        <Icon name="bubble" size={16} /><span>Feedback</span>
      </button>
    </div>
  );
}

/** The one dialog behind Raise a Query and Share feedback, tagged with the page it was opened on (task #214). Nothing is on screen until one of them is chosen. */
export function PageFeedbackHost() {
  const inRouter = useInRouterContext();
  const loc = inRouter ? useLocation() : null;   // eslint-disable-line react-hooks/rules-of-hooks
  const pathname = loc?.pathname ?? "/", search = loc?.search ?? "";
  const { user, plan } = useAuth();
  const open = useOpenKind();
  useEffect(() => { panel.set(null); }, [pathname]);   // moving to another page closes it: it was about the page left behind
  if (/^\/admin(\/|$)/.test(pathname) || !open) return null;
  return <FeedbackDialog key={open + pathname} kind={open} pathname={pathname} search={search} plan={user ? plan : null} onClose={() => panel.set(null)} />;
}
