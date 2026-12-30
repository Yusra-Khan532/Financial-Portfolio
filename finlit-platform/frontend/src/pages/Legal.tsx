import { lazy, Suspense, useEffect } from "react";
import { Link, useLocation, useParams } from "react-router";
import { COMPANY, GRIEVANCE_LINE, REGISTERED } from "../content/site";
import { SECOND_COPY, secondCopyText } from "../content/secondBackup";
import { useDocTitle } from "../lib/title";
import { CookieSettingsLink } from "../components/CookieBanner";
import "../styles/cookie.css";
import "../styles/legal.css";
import type { LegalDoc } from "./LegalFull";

const LegalFull = lazy(() => import("./LegalFull"));   // the documents in full: about 70 KB of text, fetched only here

/** A section: its heading, its text, and (optional) the id it can be linked to (/legal/privacy#google-analytics). */
type Section = [heading: string, text: string, id?: string];

const COPY = secondCopyText(SECOND_COPY);   // task #667: empty until the place of the second backup copy is filled in (content/secondBackup.ts)
const WHO = `${COMPANY.name} ("FinLit") is run by ${REGISTERED.name}, a company registered in India (CIN ${REGISTERED.cin}). Registered office: ${REGISTERED.office}.`;
const TODAY = "Last updated 31 December 2026.";
/** `intro` and `body`: the main points in plain words, as the site works today. `full`: the company's own document (content/legalDocs.json), shown under them. */
type Doc = { title: string; updated: string; intro?: string; body: Section[]; full?: { doc: LegalDoc; heading: string } };
const DOCS: Record<string, Doc> = {
  terms: { title: "Terms of use", updated: TODAY, intro: "The main points in plain words, as the site works today. The full terms are below them, and they are what you agree to.",
    full: { doc: "terms", heading: "The full terms of use" }, body: [
    ["Who we are", WHO + " FinLit provides investment research information, portfolio reviews and planning conversations through this website."],
    ["Information, not advice", COMPANY.disclaimer + " Nothing on this site is an offer or recommendation to buy, sell or hold any security."],
    ["Using the site", "You may use the site for your own personal, lawful purposes. Do not scrape it, attempt to break its security, or resell its data."],
    ["Accuracy", "Figures come from company filings and market data providers. Our software runs automated consistency checks before a report is published, but data can still be delayed, incomplete or wrong, and prices may lag the exchange. Verify against the company's own filings before you act."],
    ["Plans and payments", "Paid website plans are not on sale yet. Sessions and reviews listed on the Services page are arranged with our team directly. Prices and features may change; changes are announced before they apply."],
    ["Liability", "To the extent the law allows, FinLit is not liable for losses arising from decisions made using the site."],
    ["Contact", `Questions: ${COMPANY.email}.` + (GRIEVANCE_LINE && " " + GRIEVANCE_LINE)],
  ] },
  privacy: { title: "Privacy policy", updated: TODAY, intro: "First, what FinLit does with your data today, in plain words. The full privacy policy is below; it is written more widely, so it also covers things the site does not do yet.",
    full: { doc: "privacy", heading: "The full privacy policy" }, body: [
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
  disclosures: { title: "Research disclosures", updated: "Draft for review by FinLit's legal adviser before launch. " + TODAY, body: [
    ["Not a registered adviser", COMPANY.disclaimer + ` The same is true of ${REGISTERED.name}, the company that runs FinLit.`],
    ["How scores are made", "Research scores, pros and cons, and notes are generated automatically by fixed rules in our software from company filings and market data. They are not individually reviewed by an analyst and can be wrong or out of date. The FinLit AI chat is separate: its answers are built from FinLit's own data, filings and reports, with sources, and can also make mistakes."],
    ["Model", "FinLit Prism, FinLit's only company score, weighs four financial-health parts (Growth & Profitability, Valuation, Quality, Risk), each read against the company's industry group; its two technical views are shown separately and are not part of the score. The score has not been back-tested against future returns and does not predict them. The method is explained on every company page and on the FinLit Prism page."],
    ["Conflicts", "Team members may hold, or may trade, securities discussed on this site, and may do so before or after anything is published. The Portfolio page shows realised results from one broker statement. It is a record of past trades, not a recommendation, not audited, and not a promise or indication of future returns."],
    ["Company names and logos", "Company names, logos and trademarks belong to their owners. FinLit shows a company's logo only beside its name, unchanged, to identify the company being described (from the company's own website, or from Logo.dev where its site offers none); this does not mean the company endorses, sponsors or is connected with FinLit. A company that wants its logo changed or removed can write to us through the contact page, and we will act on it."],
    ["Risk", "Investments in securities markets are subject to market risks, including the loss of your capital. Read all related documents carefully before investing."],
  ] },
  disclaimer: { title: "Disclaimer", updated: TODAY, body: [], full: { doc: "disclaimer", heading: "" } },
  // What it says is what the code does: the one cookie the server sets (backend/finlit/auth/routes.py set_cookie) and lib/analytics.ts.
  cookies: { title: "Cookie policy", updated: TODAY, intro: "First, the cookies this site uses today. The full cookie policy is below; it is written more widely, so it also covers things the site does not do yet.",
    full: { doc: "cookies", heading: "The full cookie policy" }, body: [
    ["The sign-in cookie, always needed", "When you sign in, we set one cookie (__Host-fl_session) that keeps you signed in. It holds a random code, not your name, email address or password. For members it lasts up to 30 days, and ends sooner after 7 days without a visit or when you sign out."],
    ["Google Analytics, only if you accept", "If you choose Accept on the cookie banner, Google Analytics sets two cookies (_ga and _ga_5LBVRHGNM0), kept for up to a year. If you choose Decline, or make no choice, neither is set.", "google-analytics"],
    ["Advertising cookies", "There are none on the site today, and Google's advertising features are off."],
    ["Your settings", "Choices such as the light or dark theme, and your cookie choice, are kept in your own browser's storage, not in a cookie."],
  ] },
  refunds: { title: "Refund and cancellation policy", updated: TODAY, body: [
    ["Where things stand today", `Paid website plans are not on sale yet, so there is no subscription to cancel or renew on the site. Sessions and reviews listed on the Services page are arranged with our team directly. For any payment question, write to ${COMPANY.email}.`],
  ], full: { doc: "refunds", heading: "The policy" } },
};
/** The order of the links between the legal pages. */
const ORDER = ["terms", "privacy", "cookies", "refunds", "disclaimer", "disclosures"];

export function Legal() {
  const { doc = "terms" } = useParams();
  const { hash } = useLocation();
  const d = DOCS[doc];
  useDocTitle(d?.title || "Legal");
  useEffect(() => { if (hash.length > 1) document.getElementById(decodeURIComponent(hash.slice(1)))?.scrollIntoView(); }, [doc, hash]);   // the cookie banner links to #google-analytics
  if (!d) return <div className="wrap state"><h1 className="ui-title">Page not found</h1><p>We cannot find that page.</p></div>;
  return (
    <section className="sec"><div className="wrap legal">
      <div className="eyebrow">Legal</div><h1 className="ui-title ui-title--read" style={{ margin: "8px 0 8px" }}>{d.title}</h1>
      <p className="faint">{d.updated}</p>
      {d.intro && <p>{d.intro}</p>}
      {d.body.map(([h, t, id]) => <div key={h} id={id}><h2>{h}</h2><p>{t}</p>{id === "google-analytics" && <p><CookieSettingsLink label="Change your cookie choice" /></p>}</div>)}
      {d.full && <section className="legal-full">{d.full.heading && <h2>{d.full.heading}</h2>}<Suspense fallback={<p role="status">Loading the full text…</p>}><LegalFull doc={d.full.doc} /></Suspense></section>}
      <nav className="legal-more" aria-label="Legal pages">{ORDER.filter((k) => k !== doc).map((k) => <Link key={k} to={`/legal/${k}`}>{DOCS[k].title}</Link>)}</nav>
    </div></section>
  );
}

export function NotFound() {
  useDocTitle("Page not found");
  return <div className="wrap state"><h1 className="ui-title">Page not found</h1><p>We cannot find that page. The link may be old or mistyped. Search for a company, or go back to the home page.</p><Link className="btn primary" to="/">Go home</Link></div>;
}
