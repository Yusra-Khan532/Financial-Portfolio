import { useEffect, useRef, useState, type CSSProperties } from "react";
import { Link, useNavigate } from "react-router";
import { Icon } from "../lib/icons";
import { useAuth } from "../lib/auth";
import { noticeLabels, timeAgo, useAlerts, useBrowserNotify, useNotices, type Notice } from "../lib/alerts";
import { useUniverse } from "../lib/screener";
import { DEMO } from "../lib/demo";
import { useOverlayOpen } from "../lib/oneOverlay";
import { useAlertsV2 } from "../alerts2/open";
import { PageIcon } from "./nav/pageIcons";
import { analyticsActive, useConsent } from "../lib/analytics";
import "../styles/toast660.css";   // task #660 (37-1): on a phone the new-notice card sits under the header, not mid-page

/** Demo only: puts a few sample alerts and a notification in place so the bell and the alerts page have something to show. */
function DemoSeeder() { const { data } = useUniverse(); useAlerts(data?.rows); return null; }

/** The bell in the header: unread count, the latest alerts, and a way to the full list. */
/** Task #553: "Notifications: 9 or more new" (HEADER-SPEC "Labels"), "Notifications: 3 new", or "Notifications". */
export const bellLabel = (n: number) => (n > 9 ? "Notifications: 9 or more new" : n > 0 ? `Notifications: ${n} new` : "Notifications");

export function NotificationBell() { return useAlertsV2() ? <SentBell /> : <NoticeBell />; }

/** Task #958: while the new Alerts feature is open to the member the bell opens Sent alerts, the one list of everything that was sent. */
function SentBell() {
  const { unread } = useNotices();
  return (
    <Link className="flh-b flh-tile nt-btn" to="/alerts/sent" aria-label={unread > 0 ? `Sent alerts, ${unread} unread` : "Sent alerts"}>
      <Icon name="bell" size={20} />
      {unread > 0 && <span className="flh-badge" aria-hidden="true">{unread > 9 ? "9+" : unread}</span>}
    </Link>
  );
}

function NoticeBell() {
  const { items, unread, markRead, clear } = useNotices();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const nav = useNavigate();
  useEffect(() => {
    if (!open) return;
    const h = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const k = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", h); addEventListener("keydown", k);
    return () => { document.removeEventListener("mousedown", h); removeEventListener("keydown", k); };
  }, [open]);
  const go = (n: Notice) => { markRead([n.id]); setOpen(false); if (n.link) nav(n.link); };
  return (
    <div className="nt" ref={box}>
      {/* task #553 (HEADER-SPEC "Notifications"): the header's 40 x 40 bordered tile; the red count badge reads "9+" above 9; the label names the count */}
      <button type="button" className="flh-b flh-tile nt-btn" onClick={() => setOpen(!open)} aria-haspopup="dialog" aria-expanded={open} aria-label={bellLabel(unread)}>
        <PageIcon to="/alerts" />
        {unread > 0 && <span className="flh-badge" aria-hidden="true">{unread > 9 ? "9+" : unread}</span>}
      </button>
      {open && (
        <div className="nt-p" role="dialog" aria-label="Notifications">
          <div className="nt-h"><b>Notifications</b>{unread > 0 && <button className="alx-link" onClick={() => markRead()}>Mark all read</button>}</div>
          {items.length === 0 ? (
            <div className="nt-e"><span className="dw-ei"><Icon name="bell" /></span><b>Nothing yet</b><p>When one of your alerts fires, it shows up here.</p></div>
          ) : (
            <ul className="nt-l">
              {items.slice(0, 8).map((n) => (
                <li key={n.id}><button className={"nt-i" + (n.read ? "" : " is-new")} onClick={() => go(n)}>
                  <span className="nt-d" aria-hidden="true" /><span className="nt-t"><b>{n.title}</b><small>{timeAgo(n.createdAt)}</small></span>
                </button></li>
              ))}
            </ul>
          )}
          <div className="nt-f"><Link to="/alerts" onClick={() => setOpen(false)}>Manage alerts <Icon name="arrow" /></Link>{items.length > 0 && <button className="alx-link" onClick={() => clear()}>Clear all</button>}</div>
        </div>
      )}
    </div>
  );
}

/** Task #283 PR D: an account notice from the server (kind "notice", e.g. the one about saved screens and alerts converted to FinLit Prism) is shown
 *  as a card on whichever page the member opens, in the server's own words, until they close it; closing marks it read on the server, so it is shown
 *  once. It also stays in the notification centre and on the Alerts page. */
export function AccountNotice() {
  const { user } = useAuth();
  const { items, markRead } = useNotices();
  const [closed, setClosed] = useState<number[]>([]);
  const n = user ? items.find((x) => x.kind === "notice" && !x.read && !closed.includes(x.id)) : undefined;
  if (!n) return null;
  const close = () => { setClosed((c) => [...c, n.id]); markRead([n.id]); };
  return (
    <section className="card acct-notice" role="region" aria-label={n.title}>
      <span className="alx-ti" aria-hidden="true"><Icon name="bell" /></span>
      <div><b>{n.title}</b><p>{n.body}</p>
        <div className="acct-notice-f"><button type="button" className="btn primary" onClick={close}>Got it</button><Link className="alx-link" to="/alerts" onClick={close}>Open my alerts <Icon name="arrow" /></Link></div>
      </div>
      <button type="button" className="alx-x" aria-label="Close the notice" onClick={close}>✕</button>
    </section>
  );
}

/** Several alerts at once: one card that counts them, names the first two, and opens the alerts page; closing it only hides it (the alerts stay unread there). */
export function AlertSummary({ items, onOpen, onClose }: { items: Notice[]; onOpen: () => void; onClose: () => void }) {
  const alerts = items.filter((n) => n.kind === "alert").length;
  const head = alerts === items.length ? `${items.length} alerts triggered` : `${items.length} new notices`;
  const names = items.slice(0, 2).map((n) => n.title);
  return (
    <div className="alx-toast alx-sum">
      <span className="alx-ti"><Icon name="bell" /></span>
      <div className="alx-tb">
        <b>{head}</b>
        <p>{names.join("; ")}{items.length > 2 ? ` and ${items.length - 2} more` : ""}</p>
        <div className="alx-tf"><button className="alx-link" onClick={onOpen}>Open my alerts <Icon name="arrow" /></button><small>{timeAgo(items[0].createdAt)}</small></div>
      </div>
      <button className="alx-x" aria-label="Dismiss" onClick={onClose}>✕</button>
    </div>
  );
}

/** Pops a card for each alert that fires while the site is open ("Alert triggered … View stock →" for a stock; other notices say what they are), and raises browser notifications if allowed. */
/** Task #310 part E (05-phone.md, fix 3): a toast closes by itself after 6 seconds. */
export const TOAST_MS = 6000;

/** Task #732 (QA Q02): notices already shown as a card or closed in this browser; a page opened later does not pop them again. */
const DISMISSED = "finlit.alerts.dismissed";
const readDismissed = (): Set<number> => { try { return new Set(JSON.parse(localStorage.getItem(DISMISSED) || "[]") as number[]); } catch { return new Set(); } };
const addDismissed = (ids: number[]) => { try { const s = readDismissed(); ids.forEach((i) => s.add(i)); localStorage.setItem(DISMISSED, JSON.stringify([...s].slice(-200))); } catch { /* storage blocked: this page only */ } };
/** Task #660 (F12): the "N new notices" card shows once a day, and a notice that was shown once never comes back on another page or visit (both kept in this
 *  browser). An alert that fires while the site is open still shows at once. */
const SUMMARY_DAY = "finlit.alerts.summaryDay";
const today = () => new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
const summaryShownToday = () => { try { return localStorage.getItem(SUMMARY_DAY) === today(); } catch { return false; } };
const markSummary = () => { try { localStorage.setItem(SUMMARY_DAY, today()); } catch { /* storage blocked */ } };
/** The y just under the page's title when the title is on the screen, so the card never covers it (toast660.css reads it on a phone). */
const belowTitle = () => { const r = document.querySelector("main h1")?.getBoundingClientRect(); return r && r.bottom > 0 && r.bottom < innerHeight * 0.5 ? Math.round(r.bottom + 8) : 0; };

export function AlertToasts() {
  const { user } = useAuth();
  const { items, markRead, ready } = useNotices();
  useBrowserNotify(items);
  const seen = useRef<Set<number> | null>(null);
  const [shown, setShown] = useState<Notice[]>([]);
  const [below, setBelow] = useState(0);
  const nav = useNavigate();
  const busy = useOverlayOpen(), cookie = useConsent().open && analyticsActive();   // task #961, fix 15: one thing over the page at a time; the bell has the alert
  useEffect(() => {
    if (!user) { seen.current = null; setShown((s) => (s.length ? [] : s)); return; }
    // task #732 (QA Q02): wait for the server's list before taking what is "already there". Seeded from the empty stand-in shown while it loads, every
    // unread notice popped up as "new" on every page opened (the "3 new notices" card over a calculator's results), even after it was closed.
    if (!ready) return;
    if (seen.current === null) { seen.current = new Set(items.map((n) => n.id)); return; } // what was already there when the page opened is not "new"
    const gone = readDismissed();
    const fresh = items.filter((n) => !n.read && !seen.current!.has(n.id) && !gone.has(n.id));
    if (!fresh.length) return;
    fresh.forEach((n) => seen.current!.add(n.id));
    addDismissed(fresh.map((n) => n.id));
    if (fresh.length > 1 && !fresh.some((n) => n.kind === "alert")) { if (summaryShownToday()) return; markSummary(); }
    setBelow(belowTitle());
    setShown((s) => [...fresh.slice(0, 3), ...s].slice(0, 3));
    fresh.forEach((n) => setTimeout(() => setShown((s) => s.filter((x) => x.id !== n.id)), TOAST_MS));
  }, [items, user, ready]);
  if (!shown.length || busy || cookie) return DEMO && user ? <DemoSeeder /> : null;
  return (
    <>
    {DEMO && <DemoSeeder />}
    <div className="alx-toasts" style={below ? { "--alx-below": `${below}px` } as CSSProperties : undefined} role="region" aria-label="New alerts" aria-live="polite">
      {/* QA 23 Nov (item 15): two or more at once are one card ("3 alerts triggered", the first names, Open my alerts), not a stack over the page */}
      {shown.length > 1 ? <AlertSummary items={shown} onOpen={() => { setShown([]); nav("/alerts"); }} onClose={() => { addDismissed(shown.map((n) => n.id)); setShown([]); }} /> : shown.map((n) => { const lb = noticeLabels(n); return (
        <div className="alx-toast" key={n.id}>
          <span className="alx-ti"><Icon name="bell" /></span>
          <div className="alx-tb">
            <b>{lb.head}</b>
            <p>{lb.text ?? n.title}</p>
            <div className="alx-tf">{lb.action && <button className="alx-link" onClick={() => { markRead([n.id]); setShown((s) => s.filter((x) => x.id !== n.id)); if (n.link) nav(n.link); }}>{lb.action} <Icon name="arrow" /></button>}<small>{timeAgo(n.createdAt)}</small></div>
          </div>
          <button className="alx-x" aria-label="Dismiss" onClick={() => { markRead([n.id]); setShown((s) => s.filter((x) => x.id !== n.id)); }}>✕</button>
        </div>
      ); })}
    </div>
    </>
  );
}
