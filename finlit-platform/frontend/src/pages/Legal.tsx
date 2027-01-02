import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useParams } from "react-router";
import { COMPANY, GRIEVANCE_LINE, REGISTERED } from "../content/site";
import { SECOND_COPY, secondCopyText } from "../content/secondBackup";
import { useDocTitle } from "../lib/title";
import { Icon } from "../lib/icons";
import { activeSection } from "../lib/scrollSpy";
import { CookieSettingsLink } from "../components/CookieBanner";
import { tabClass } from "../components/ui/Tabs";
import { Blocks, linked, Part, type FullDoc } from "./LegalParts";
import "../styles/cookie.css";
import "../styles/legal.css";
type LegalDoc = "terms" | "privacy" | "cookies" | "refunds" | "disclaimer";
/** The company's own documents in full (the owner, 31 Dec 2026: Terms of Use V2, Privacy Policy V2, Disclaimer and Cookie Policy V1, and the Refund and
 *  Cancellation Policy), in the company's words: change them only from a new version of the document. About 70 KB of text, fetched only here. */
const loadFull = (doc: LegalDoc) => import("../content/legalDocs.json").then((m) => m.default[doc] as unknown as FullDoc);

/** A section: its heading, its text, and (optional) the id it can be linked to (/legal/privacy#google-analytics). */
type Section = [heading: string, text: string, id?: string];

const COPY = secondCopyText(SECOND_COPY);   // task #667: empty until the place of the second backup copy is filled in (content/secondBackup.ts)
const WHO = `${COMPANY.name} ("FinLit") is run by ${REGISTERED.name}, a company registered in India (CIN ${REGISTERED.cin}). Registered office: ${REGISTERED.office}.`;
const TODAY = "Last updated 31 December 2026.";
/** The page's four main points, shown as cards: icon, title, one line. They say nothing the text below does not say. */
type Fact = [icon: string, title: string, text: string];
/** `facts` and `body`: the main points in plain words, as the site works today. `full`: the company's own document, shown under them. `groups`: the
 *  number of the part each group of parts starts at. */
type Doc = { title: string; tab: string; lead: string; updated: string; facts: Fact[]; body: Section[]; full?: { doc: LegalDoc; heading: string; groups?: [name: string, from: number][] } };
const DOCS: Record<string, Doc> = {
  terms: { title: "Terms of use", tab: "Terms", updated: TODAY, lead: "The conditions for using FinLit. The short version comes first; the full terms below it are what you agree to.",
    facts: [["book", "Research, not advice", "FinLit is for information and education. Nothing here is an offer or a recommendation to buy, sell or hold."],
      ["user", "Your account", "Keep your sign-in details to yourself, and give us details that are true and up to date."],
      ["rupee", "Plans and payments", "Paid website plans are not on sale yet. Prices and conditions are shown before you pay."],
      ["balance", "Indian law", "The courts at Jabalpur, Madhya Pradesh have jurisdiction, subject to your consumer rights."]],
    full: { doc: "terms", heading: "The full terms of use", groups: [["The basics", 1], ["Research, scores and AI", 8], ["Plans, payments and services", 14], ["Safety and responsibility", 21], ["Law and contact", 28]] }, body: [
    ["Who we are", WHO + " FinLit provides investment research information, portfolio reviews and planning conversations through this website."],
    ["Information, not advice", COMPANY.disclaimer + " Nothing on this site is an offer or recommendation to buy, sell or hold any security."],
    ["Using the site", "You may use the site for your own personal, lawful purposes. Do not scrape it, attempt to break its security, or resell its data."],
    ["Accuracy", "Figures come from company filings and market data providers. Our software runs automated consistency checks before a report is published, but data can still be delayed, incomplete or wrong, and prices may lag the exchange. Verify against the company's own filings before you act."],
    ["Plans and payments", "Paid website plans are not on sale yet. Sessions and reviews listed on the Services page are arranged with our team directly. Prices and features may change; changes are announced before they apply."],
    ["Liability", "To the extent the law allows, FinLit is not liable for losses arising from decisions made using the site."],
    ["Contact", `Questions: ${COMPANY.email}.` + (GRIEVANCE_LINE && " " + GRIEVANCE_LINE)],
  ] },
  privacy: { title: "Privacy policy", tab: "Privacy", updated: TODAY, lead: "What FinLit does with your data today comes first. The full policy below it is written more widely, so it also covers things the site does not do yet.",
    facts: [["lock", "Not sold", "We do not sell personal data."],
      ["bars", "Analytics by choice", "Google Analytics loads only if you accept it on the cookie banner."],
      ["globe", "Stored in Sydney", "Our server and its databases run on Amazon Web Services in Sydney, Australia."],
      ["shield", "Your rights", "Ask to access, correct, export or delete your data, or withdraw consent, at any time."]],
    full: { doc: "privacy", heading: "The full privacy policy", groups: [["What we collect and why", 1], ["Sharing, partners and AI", 5], ["Keeping it safe, and your rights", 8], ["Other terms and contact", 12]] }, body: [
    ["Who we are", WHO + " The company decides why and how your personal data is used."],
    ["What we collect", "Details you give us (name, email, mobile, messages) when you contact us, enquire about a service or create an account, and basic usage data needed to run and secure the site."],
    ["Why", "To reply to you, deliver services, keep the site secure and improve it. We ask for your consent where the law requires it, and you can withdraw it at any time."],
    ["Counting visits", "We count how often each page is opened, on our own server and without cookies or anything that identifies you: the page address, the name of the site you came from (for example Google), and whether your screen is phone- or desktop-sized. Your internet address is used only for about a minute, to stop one script inflating the counts, and is not kept. Pages opened by administrators or by automated tools are not counted."],
    // Task #685 (13 Dec 2026): written for the legal adviser's read with the rest of this draft. What it says is what lib/analytics.ts does.
    ["Google Analytics, only if you accept", "If you choose Accept on the cookie banner, we also use Google Analytics, a service of Google, to see which pages are used and how visitors reach them. It then sets two cookies in your browser (_ga and _ga_5LBVRHGNM0, kept for up to a year) and receives: the address of each page you open (without anything after a question mark, except campaign tags), the page title, the page you came from, your device type, browser, screen size and language, and your approximate location (country and city), which Google works out from your internet address; Google states that Google Analytics does not log or store internet addresses. It sends nothing from the sign-in, account and admin pages or from the pages that show your own data, and we never send it your name, email address or account number. Google's advertising features and Google signals are off, and Google keeps the data for 14 months; Google may process it outside India, including in the United States. If you choose Decline, or make no choice, nothing is loaded from Google. If your browser sends Global Privacy Control, we treat that as Decline. You can change your choice at any time under Cookie settings at the foot of every page; choosing Decline after Accept switches Google Analytics off and removes its cookies from this browser. Your choice is remembered in this browser for a year, and then we ask again.", "google-analytics"],
    ["Sign-in", "You sign in with your email address and a password. We keep only a salted, one-way hash of your password, never the password itself. Administrators also use an authenticator app. We may add other ways to sign in later."],
    ["Payments", "Paid plans are not on sale yet. When they are, card and UPI details will go to the payment provider and we will not see or store them."],
    ["AI assistant", "If you use the FinLit AI chat, its answers are built from FinLit's own data, filings and reports, with sources. Your question, the recent messages in that chat and the FinLit data needed to answer it may be sent to an outside AI service, which writes the answer for us. Your name, email, phone number, watchlist, portfolio, alerts and the facts you asked FinLit AI to remember are not sent with it; questions about them are answered on FinLit's own server. The same applies to questions you ask on the Global Desk. Do not type personal details or account numbers into the chat."],
    // Task #699 (13 Dec 2026): what the connector at /mcp does with a request, as backend/finlit/mcp does it (pinned by backend/tests/test_privacy_connector_699.py).
    // 21 Dec 2026 (the owner): the connector is for administrators only until its plan is decided (backend/finlit/mcp/server.py admin_allowed).
    ["AI assistants that connect to FinLit", "FinLit runs a read-only connector for AI assistants, at finlitventures.com/mcp. For now only FinLit's administrators can use it, and it never asks the assistant for anything about you. When you ask your assistant a question, the assistant decides what to send us: only what its tools need, such as a company or fund name or symbol. We answer with the same market and company data the website shows. We do not keep a record of who asked what. We count how many times each tool is used each day, and how often each fund is opened, with nothing that identifies you. Your internet address is used only to limit how many requests one address can make, in counters that clear themselves after a minute, an hour or a day. What you type into the assistant stays with that assistant's provider, under its own privacy policy.", "ai-assistants"],
    ["Who sees it", "Service providers who help us run the site: hosting (Amazon Web Services, which runs our server and its databases, and Cloudflare, whose network every visit to the site passes through), a content database (MongoDB Atlas, for blog content and the messages you send through our contact and service enquiry forms), email delivery (Resend, and Amazon Web Services for emails we send to many members at once), WhatsApp (Meta) only if you switch on WhatsApp alerts (your WhatsApp number and the alerts sent to it pass through WhatsApp; you can stop them at any time by replying STOP), an outside AI service, for the FinLit AI chat as described above, and Google Analytics if you accept analytics cookies. They process data on our behalf under their standard terms. We do not sell personal data." + COPY.who],
    ["Where it is stored", "Our server and its databases, which keep your account and what you save on the site, run on Amazon Web Services in Sydney, Australia, so your account data is stored outside India. Visits reach the server through Cloudflare's network, which carries each page through a Cloudflare data centre near you. Blog content and the messages you send through our contact and service enquiry forms are kept in MongoDB Atlas. Backup copies of our databases are kept on our server and copied, over an encrypted connection, to a second server of ours on Amazon Web Services in Sydney." + COPY.where],
    ["Your rights", `You can ask to access, correct, export or delete your data, or withdraw consent, by writing to ${COMPANY.email}.` + (GRIEVANCE_LINE && " " + GRIEVANCE_LINE)],
    ["Retention", "We keep data only as long as needed for the purposes above or as the law requires."],
  ] },
  disclosures: { title: "Research disclosures", tab: "Disclosures", updated: "Draft for review by FinLit's legal adviser before launch. " + TODAY, lead: "How the scores on FinLit are made, what they cannot do, and any conflicts.",
    facts: [["gear", "Made by fixed rules", "Scores are worked out by software from company filings and market data."],
      ["clock", "Not a forecast", "The score has not been back-tested against future returns and does not predict them."],
      ["users", "Our own holdings", "Team members may hold, or may trade, securities discussed on this site."],
      ["alert", "Market risk", "Investments are subject to market risks, including the loss of your capital."]], body: [
    ["Not a registered adviser", COMPANY.disclaimer + ` The same is true of ${REGISTERED.name}, the company that runs FinLit.`],
    ["How scores are made", "Research scores, pros and cons, and notes are generated automatically by fixed rules in our software from company filings and market data. They are not individually reviewed by an analyst and can be wrong or out of date. The FinLit AI chat is separate: its answers are built from FinLit's own data, filings and reports, with sources, and can also make mistakes."],
    ["Model", "FinLit Prism, FinLit's only company score, weighs four financial-health parts (Growth & Profitability, Valuation, Quality, Safety index), each read against the company's industry group; its two technical views are shown separately and are not part of the score. The score has not been back-tested against future returns and does not predict them. The method is explained on every company page and on the FinLit Prism page."],
    ["Conflicts", "Team members may hold, or may trade, securities discussed on this site, and may do so before or after anything is published. The Portfolio page shows realised results from one broker statement. It is a record of past trades, not a recommendation, not audited, and not a promise or indication of future returns."],
    ["Company names and logos", "Company names, logos and trademarks belong to their owners. FinLit shows a company's logo only beside its name, unchanged, to identify the company being described (from the company's own website, or from Logo.dev where its site offers none); this does not mean the company endorses, sponsors or is connected with FinLit. A company that wants its logo changed or removed can write to us through the contact page, and we will act on it."],
    ["Risk", "Investments in securities markets are subject to market risks, including the loss of your capital. Read all related documents carefully before investing."],
  ] },
  disclaimer: { title: "Disclaimer", tab: "Disclaimer", updated: TODAY, lead: "What the information on FinLit is for, and what it is not.",
    facts: [["book", "For learning", "Everything here is for information, education and analysis only."],
      ["prism", "Scores are not calls", "FinLit Prism and the Mutual Fund Health Score are not advice or a recommendation to trade."],
      ["alert", "Markets carry risk", "You can lose capital, and past performance does not indicate future results."],
      ["search", "Check for yourself", "Look at all the information, and consult a qualified professional before you decide."]],
    body: [], full: { doc: "disclaimer", heading: "The full disclaimer" } },
  // What it says is what the code does: the one cookie the server sets (backend/finlit/auth/routes.py set_cookie) and lib/analytics.ts.
  cookies: { title: "Cookie policy", tab: "Cookies", updated: TODAY, lead: "The cookies this site uses today come first. The full policy below is written more widely, so it also covers things the site does not do yet.",
    facts: [], full: { doc: "cookies", heading: "The full cookie policy" }, body: [
    ["Advertising cookies", "There are none on the site today, and Google's advertising features are off."],
    ["Your settings", "Choices such as the light or dark theme, and your cookie choice, are kept in your own browser's storage, not in a cookie."],
  ] },
  refunds: { title: "Refund and cancellation policy", tab: "Refunds", updated: TODAY, lead: "When a payment can be refunded, and how to cancel.",
    facts: [["check", "When you get a refund", "For a duplicate payment, a verified billing error, a technical failure on our side, or where the law requires it."],
      ["lock", "Otherwise final", "Other purchases and subscriptions are generally final and non-refundable."],
      ["calendar", "Cancelling", "Ordinarily takes effect from the next billing cycle, with no refund for the unused part."],
      ["wallet", "How it is paid back", "Ordinarily by the way you paid, in the time your bank or payment gateway takes."]], body: [
    ["Where things stand today", `Paid website plans are not on sale yet, so there is no subscription to cancel or renew on the site. Sessions and reviews listed on the Services page are arranged with our team directly. For any payment question, write to ${COMPANY.email}.`],
  ], full: { doc: "refunds", heading: "The full policy" } },
};
/** The cookies the site sets today: name, what it does, when it is set, how long it lasts. */
const COOKIES: [name: string, what: string, when: string, long: string][] = [
  ["__Host-fl_session", "Keeps you signed in. It holds a random code, not your name, email address or password.", "When you sign in. It is always needed.", "Up to 30 days for members; it ends sooner after 7 days without a visit or when you sign out."],
  ["_ga and _ga_5LBVRHGNM0", "Google Analytics: which pages are used and how visitors reach them.", "Only if you choose Accept on the cookie banner.", "Up to a year; choosing Decline later removes them."],
];
/** The order of the tabs. */
const ORDER = ["terms", "privacy", "cookies", "refunds", "disclaimer", "disclosures"];

const WIDE = "(min-width: 1000px)";   // the contents stand beside the text (styles/legal.css), and every part starts open
const isWide = () => typeof matchMedia !== "function" || matchMedia(WIDE).matches;
const LAND = 96;                       // where a linked part's top lands: the site header and a gap
/** Brings the part an address points at into view (/legal/privacy#google-analytics, /legal/terms#s16), opening it first. */
function show(hash: string) {
  const el = hash.length > 1 ? document.getElementById(decodeURIComponent(hash.slice(1))) : null;
  if (el instanceof HTMLDetailsElement) el.open = true;
  el?.scrollIntoView();
}

function CookieCards() {
  return <><ul className="lgl-cookies" aria-label="The cookies the site uses today">{COOKIES.map(([name, what, when, lasts]) => <li key={name}><code>{name}</code>
    <dl><div><dt>What it does</dt><dd>{what}</dd></div><div><dt>When it is set</dt><dd>{when}</dd></div><div><dt>How long it lasts</dt><dd>{lasts}</dd></div></dl></li>)}</ul>
    <p><CookieSettingsLink label="Change your cookie choice" /></p></>;
}

type Item = { id: string; label: string };
/** The contents beside the text on a wide screen: the part being read is marked, and kept in view in a long list. */
function Contents({ groups }: { groups: { name: string; items: Item[] }[] }) {
  const box = useRef<HTMLElement>(null);
  const [on, setOn] = useState<string | null>(null);
  const ids = groups.flatMap((g) => g.items.map((i) => i.id));
  const key = ids.join();
  useEffect(() => {
    let raf = 0;
    const spy = () => { raf = 0; setOn(activeSection(ids.flatMap((id) => { const el = document.getElementById(id); return el ? [{ id, top: el.getBoundingClientRect().top }] : []; }), LAND, innerHeight)); };
    const onScroll = () => { if (!raf) raf = requestAnimationFrame(spy); };
    spy(); addEventListener("scroll", onScroll, { passive: true }); addEventListener("resize", onScroll);
    return () => { removeEventListener("scroll", onScroll); removeEventListener("resize", onScroll); if (raf) cancelAnimationFrame(raf); };
  }, [key]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const el = box.current, a = on ? el?.querySelector<HTMLElement>(`a[href="#${on}"]`) : null;
    if (el && a && (a.offsetTop < el.scrollTop + 24 || a.offsetTop + a.offsetHeight > el.scrollTop + el.clientHeight - 24)) el.scrollTop = a.offsetTop - el.clientHeight / 2;
  }, [on]);
  return <nav className="lgl-toc" aria-label="On this page" ref={box}>
    {groups.map((g) => <div key={g.name}><b>{g.name}</b><ul>{g.items.map((i) => <li key={i.id}>
      <a href={`#${i.id}`} aria-current={on === i.id ? "true" : undefined} onClick={(e) => { e.preventDefault(); history.replaceState(history.state, "", `#${i.id}`); show(`#${i.id}`); }}>{i.label}</a></li>)}</ul></div>)}
  </nav>;
}

export function Legal() {
  const { doc = "terms" } = useParams();
  const d = Object.hasOwn(DOCS, doc) ? DOCS[doc] : undefined;
  useDocTitle(d?.title || "Legal");
  if (!d) return <div className="wrap state"><h1 className="ui-title">Page not found</h1><p>We cannot find that page.</p></div>;
  return <LegalPage key={doc} doc={doc} d={d} />;
}

function LegalPage({ doc, d }: { doc: string; d: Doc }) {
  const { hash } = useLocation();
  const [full, setFull] = useState<FullDoc | null>(null);
  const [failed, setFailed] = useState(false);
  const [tries, setTries] = useState(0);
  const long = !!d.full?.groups;                        // the terms and the privacy policy: on a phone their parts start closed, as a list of headings
  const [open, setOpen] = useState(() => !long || isWide());
  const part = d.full?.doc;
  useEffect(() => {
    if (!part) return;
    let off = false; setFailed(false);
    loadFull(part).then((x) => { if (!off) setFull(x); }, () => { if (!off) setFailed(true); });
    return () => { off = true; };
  }, [part, tries]);
  useEffect(() => { show(hash); }, [hash, full]);       // again once the full text is here
  useEffect(() => {                                     // printing shows every part
    const all = () => document.querySelectorAll<HTMLDetailsElement>("details.lgl-part").forEach((x) => { x.open = true; });
    addEventListener("beforeprint", all); return () => removeEventListener("beforeprint", all);
  }, []);
  const short = d.body.map(([h, t, id], i) => ({ id: id ?? `p${i + 1}`, h, t }));
  const groups = !full ? [] : (d.full?.groups ?? [["", 1] as [string, number]]).map(([name, from], i, all) => ({ name, parts: full.slice(from - 1, all[i + 1] ? all[i + 1][1] - 1 : undefined) }));
  const partId = (h: string) => "s" + h.split(".")[0];
  const contents = [{ name: long ? "The short version" : "On this page", items: long ? [{ id: "short", label: "The main points" }] : [...short.map((x) => ({ id: x.id, label: x.h })), ...(d.full ? [{ id: "full", label: d.full.heading }] : [])] },
    ...(long ? groups.map((g) => ({ name: g.name, items: g.parts.map(([h]) => ({ id: partId(h), label: h })) })) : [])];
  return (
    <section className="sec"><div className="wrap lgl">
      <nav className="ui-tabs lgl-tabs" aria-label="Legal pages">{ORDER.map((k) => <Link key={k} to={`/legal/${k}`} className={tabClass()} aria-current={k === doc ? "page" : undefined}>{DOCS[k].tab}</Link>)}</nav>
      <div className="lgl-head">
        <div className="eyebrow">Legal</div><h1 className="ui-title ui-title--read">{d.title}</h1>
        <p className="lgl-lead">{d.lead}</p>
        <p className="lgl-meta"><span>{d.updated}</span><button type="button" className="ck-link" onClick={() => print()}>Print or save as PDF</button></p>
      </div>
      {d.facts.length > 0 && <ul className="lgl-facts" aria-label="The main points">{d.facts.map(([icon, t, x]) => <li key={t}><span className="lgl-ic"><Icon name={icon} /></span><div><b>{t}</b><p>{x}</p></div></li>)}</ul>}
      {doc === "cookies" && <CookieCards />}
      <div className="lgl-grid">
        <Contents groups={contents} />
        <div className="lgl-main">
          {short.length > 0 && <section id="short"><div className="lgl-h"><h2>{long ? "The short version" : d.full ? "On FinLit today" : "In detail"}</h2>
            {long && <button type="button" className="ck-link" onClick={() => { const v = !open; setOpen(v); document.querySelectorAll<HTMLDetailsElement>("details.lgl-part").forEach((x) => { x.open = v; }); }}>{open ? "Close all" : "Open all"}</button>}</div>
            {short.map((x) => <Part key={x.id} id={x.id} heading={x.h} open={open}><p>{linked(x.t)}</p>{x.id === "google-analytics" && <p><CookieSettingsLink label="Change your cookie choice" /></p>}</Part>)}</section>}
          {d.full && <section id="full"><div className="lgl-h"><h2>{d.full.heading}</h2></div>
            {failed ? <p role="alert">The full text could not load. <button type="button" className="ck-link" onClick={() => setTries(tries + 1)}>Try again</button></p>
              : !full ? <p role="status">Loading the full text…</p>
                : groups.map((g) => <div key={g.name} className="lgl-group">{g.name && <p className="lgl-gname">{g.name}</p>}
                  {g.parts.map(([h, blocks]) => h ? <Part key={h} id={partId(h)} heading={h} open={open}><Blocks blocks={blocks} /></Part> : <div key="text" className="lgl-text"><Blocks blocks={blocks} /></div>)}</div>)}</section>}
          <aside className="lgl-ask"><span className="lgl-ic"><Icon name="mail" /></span><div><b>Questions or a complaint?</b>
            <p>Write to <a href={`mailto:${COMPANY.email}`}>{COMPANY.email}</a> or use the <Link to="/contact">Contact page</Link>.{REGISTERED.grievance && ` Grievance Officer: ${REGISTERED.grievance}.`}</p></div></aside>
        </div>
      </div>
    </div></section>
  );
}

export function NotFound() {
  useDocTitle("Page not found");
  return <div className="wrap state"><h1 className="ui-title">Page not found</h1><p>We cannot find that page. The link may be old or mistyped. Search for a company, or go back to the home page.</p><Link className="btn primary" to="/">Go home</Link></div>;
}
