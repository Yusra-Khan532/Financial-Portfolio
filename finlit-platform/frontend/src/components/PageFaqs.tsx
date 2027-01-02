import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { usePlanModel } from "../lib/planGate";
import { Icon } from "../lib/icons";
import { usePlanLocked } from "./Gate";
import { reportFaqFor } from "../content/reportFaqPlan";
import { Link, useLocation } from "react-router";
import type { PageFaq } from "../content/pageFaqs";
import { faqForPath } from "../lib/pageFaqs";
import { useUntilFound } from "../lib/untilFound";
import { faqPoints } from "../lib/faqPoints";
import { useFaqGroup } from "../lib/p2FaqGroups";
import { useCompanyAnswers } from "../lib/companyAnswers";
import { ALERTS2_FAQ } from "../alerts2/faq";
import { useAlertsV2 } from "../alerts2/open";
import { NewTag } from "./NewTag";

/** One answer as points (task #445): its own sentences as a bulleted list across the full width of the box; an answer of one sentence stays one line.
 *  Every Questions box on the site shows its answers through this. */
export function FaqAnswer({ text }: { text: string }) {
  const pts = faqPoints(text);
  // a space between the points keeps the answer's text exactly as written when it is copied or read out as one (the list ignores it in its layout)
  return pts.length > 1 ? <ul className="pfq-pts">{pts.flatMap((p, i) => [i ? " " : null, <li key={i}>{p}</li>])}</ul> : <p className="pfq-p1">{pts[0] ?? text}</p>;
}

/** Stable deep-link id of one question: #faq-<set id>-<number>. */
export const faqAnchor = (setId: string, i: number) => `faq-${setId}-${i + 1}`;

/** The questions of one page as an accordion: real buttons with aria-expanded and aria-controls, several can be open; Tab/Enter/Space toggle, Up/Down/Home/End move between questions.
 *  A #faq-<id>-<n> address opens and scrolls to that question. `only` limits the list to some questions (hub search), `force` opens every shown answer. */
export function FaqAccordion({ faq, openFirst = false, level = 3, only, force = false, bulk = true }: { faq: PageFaq; openFirst?: boolean; level?: 3 | 4; only?: Set<string>; force?: boolean; bulk?: boolean }) {
  const H = ("h" + level) as "h3" | "h4";
  const uid = useId();
  const { hash } = useLocation();
  const root = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState<Set<string>>(() => new Set(openFirst ? [faq.items[0].q] : []));
  const shown = faq.items.map((it, i) => ({ it, i })).filter(({ it }) => !only || only.has(it.q));
  const flip = (q: string) => setOpen((s) => { const n = new Set(s); if (n.has(q)) n.delete(q); else n.add(q); return n; });
  const allOn = shown.length > 0 && shown.every(({ it }) => force || open.has(it.q));
  const setAll = (on: boolean) => setOpen((s) => { const n = new Set(s); for (const { it } of shown) { if (on) n.add(it.q); else n.delete(it.q); } return n; });
  useEffect(() => {
    const m = /^#faq-(.+)-(\d+)$/.exec(hash);
    if (!m || m[1] !== faq.id) return;
    const it = faq.items[Number(m[2]) - 1];
    if (!it) return;
    setOpen((s) => (s.has(it.q) ? s : new Set(s).add(it.q)));
    const t = setTimeout(() => document.getElementById(faqAnchor(faq.id, Number(m[2]) - 1))?.scrollIntoView({ behavior: "smooth", block: "center" }), 150);
    return () => clearTimeout(t);
  }, [hash, faq]);
  const onKey = (e: React.KeyboardEvent) => {
    const keys = ["ArrowDown", "ArrowUp", "Home", "End"];
    if (!keys.includes(e.key)) return;
    const qs = [...(root.current?.querySelectorAll<HTMLButtonElement>("button.pfq-q") ?? [])];
    const at = qs.indexOf(e.target as HTMLButtonElement);
    if (at < 0) return;
    e.preventDefault();
    const to = e.key === "Home" ? 0 : e.key === "End" ? qs.length - 1 : (at + (e.key === "ArrowDown" ? 1 : -1) + qs.length) % qs.length;
    qs[to]?.focus();
  };
  return (
    <div className="pfq-list" ref={root} onKeyDown={onKey}>
      {bulk && shown.length > 1 && !force && <div className="pfq-bulk"><button type="button" className="pfq-all" onClick={() => setAll(!allOn)}>{allOn ? "Collapse all" : "Expand all"}</button></div>}
      {shown.map(({ it, i }) => {
        const on = force || open.has(it.q), bid = `${uid}-q${i}`, pid = `${uid}-a${i}`;
        return (
          <div key={it.q} id={faqAnchor(faq.id, i)} className={"pfq-i" + (on ? " on" : "")}>
            <H><button type="button" id={bid} className="pfq-q" aria-expanded={on} aria-controls={pid} onClick={() => flip(it.q)}>
              <span>{it.q}</span>
              <Icon name="chevronDown" size={16} />
            </button></H>
            <div id={pid} role="region" aria-labelledby={bid} className="pfq-a"><div><FaqAnswer text={it.a} /></div></div>
          </div>
        );
      })}
    </div>
  );
}

/** Task #542 item 16: "Plan: Gold" on a questions card only for a reader whose plan does not include the page, with a lock; a Free page is open to all. */
export function FaqPlan({ plan }: { plan?: string }) {
  const k = plan ? plan.split(/[ ,]/)[0].toLowerCase() : "";
  const locked = usePlanLocked(k === "gold" || k === "platinum" || k === "silver" ? k : null);
  return plan && locked ? <span className={"pfq-plan " + k}><Icon name="lock" />Plan: {plan}</span> : null;
}

/** The folded line with an "All FAQs" link in it (task #656). Task #671: a link inside a <summary> is a control inside a control, which a screen reader
 *  may not reach, so this line is a button and a link side by side. The button covers the whole line (styles/ai-top.css .pfq-tog), so a click
 *  anywhere but the link still opens it, and it looks as the <details> card of the other pages does. */
function LinkFold({ open, onOpen, to, title, children }: { open: boolean; onOpen: (open: boolean) => void; to: string; title: ReactNode; children: ReactNode }) {
  const id = useId();
  const box = useRef<HTMLDivElement>(null);
  useUntilFound(box, open, onOpen);   // shut, the questions stay findable with the browser's find-in-page
  return (
    <div className="pfq-fold pfq-card" data-open={open || undefined}>
      <div className="pfq-line">
        <button type="button" className="pfq-tog" aria-expanded={open} aria-controls={id} onClick={() => onOpen(!open)}>{title}</button>
        <Link className="pfq-all" to={to}>All FAQs</Link>
        <span className="pfq-show" aria-hidden="true" />
      </div>
      <div id={id} ref={box}>{children}</div>
    </div>
  );
}
/** LinkFold that keeps its own state; an address ending in #faq opens it. */
function HashFold({ hash, ...rest }: { hash: string; to: string; title: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(hash === "#faq");
  useEffect(() => { if (hash === "#faq") setOpen(true); }, [hash]);
  return <LinkFold open={open} onOpen={setOpen} {...rest} />;
}

/** "Questions about this page": shown at the bottom of every page that has a set in content/pageFaqs.ts, chosen by the address. Nothing otherwise. */
/** Pages that place their own "Questions about this page" (the dashboard puts it above its disclaimer, as the final pages pack draws it); the layout's copy skips them. */
/** Task #722: the forecasting page (/outlook and /outlook/<SYMBOL>, the Forecast studio pack) shows its questions in its own "Questions" card. */
/** Task #656 (team review, 12 Dec 2026): "On /funds, keep one collapsed "Questions about this page" line with an "All FAQs" link, the same pattern the
 *  Advanced stock screener uses": these pages fold their questions at every width, the line carries the link. */
const FOLD_ALWAYS = new Set(["/funds"]);
/** Task #716: the IPO dashboard (/ipo only, not an IPO report at /ipo/<id>) draws its questions in the pack's own FAQ card, so the layout does not repeat them. */
const OWN_PLACE_EXACT = new Set(["/ipo"]);
const OWN_PLACE = new Set(["/outlook", "/discover", "/dashboard", "/watchlist", "/glossary", "/etf-portfolio", "/holdings", "/mf-portfolio", "/my-investments", "/sharpe-ratio-calculator", "/sortino-ratio-calculator"]);   // task #487: the ratio calculators place their questions under their disclaimer, as a section of their section bar   // task #391 (file 41 v4, E2): All my investments places its own questions in the shared page bottom   // task #389 (file 40 v4, D3 / E1): the MF portfolio places its questions in the shared page bottom too   // task #388 (file 38, E1): the Equity portfolio places its questions in the shared page bottom (portfolio/shared/PageBottom)   // the ETF portfolio puts its questions above its disclaimer (task #136)
/** `fold` (task #388, developer file 38 E1 / SHARED.md SP11, the shared portfolio page bottom): the folded form at every width, "Questions about this page · N"
 *  with Show ▾ / Hide ▴, its open state kept by the caller (closed on arrival). Only the count: no topic line. Implies `inline`. */
/** `faq` (task #391, developer file 41 v4 E2): the page's own questions in place of the set found by the address (All my investments keeps its eight). */
export function PageFaqs({ inline = false, fold, faq: own, allLink = false }: { inline?: boolean; fold?: { open: boolean; onOpen: (open: boolean) => void }; faq?: PageFaq; allLink?: boolean }) {
  const { pathname, hash } = useLocation();
  // /glossary/<term> is placed by its page too; a Prism report (/prism/<SYMBOL>) places its questions inside its own container (task #220)
  const placed = [...OWN_PLACE].some((r) => pathname === r || pathname.startsWith(r + "/")) || OWN_PLACE_EXACT.has(pathname) || /^\/prism\/[^/]+/.test(pathname);
  const v2 = useAlertsV2() && pathname === "/alerts";   // task #958: the new Alerts page has its own five questions
  const found = own ?? (v2 ? ALERTS2_FAQ : undefined) ?? (placed && !inline && !fold ? undefined : faqForPath(pathname));
  const model = usePlanModel();
  const faq = found && found.id === "company-report" ? { ...found, items: reportFaqFor(found.items, model) } : found;   // task #216: one score per screen
  const group = useFaqGroup(pathname);   // Phase 2: a group a page adds while its switch is on (lib/p2FaqGroups.ts); none, so today's box, otherwise
  // task #663 (search pipeline S3): a company report's own questions, answered with its dated figures, in the words of its crawler page
  const co = useCompanyAnswers(faq?.id === "company-report" ? /^\/stocks\/([^/]+)\/?$/.exec(pathname)?.[1] : null).data;
  const coItems = co?.questions ?? [];
  const onReport = faq?.id === "company-report" && /^\/stocks\/[^/]+/.test(pathname);
  const here = useMemo(() => new Set(faq?.items.map((x) => x.q).filter((q) => q !== "How do I open a company's report?")), [faq]);
  // the company report and a Prism report: questions in two columns on a wide screen, at the width of the page above
  const wideCls = onReport ? " pfq-2 pfq-rep" : /^\/prism\/[^/]+/.test(pathname) ? " pfq-2 pfq-prism" : "";
  const count = (onReport ? here.size : faq?.items.length ?? 0) + (group?.items.length ?? 0) + coItems.length;
  useEffect(() => { if (faq && hash === "#faq") setTimeout(() => document.getElementById("faq")?.scrollIntoView?.({ behavior: "smooth" }), 150); }, [faq, hash]);
  if (!faq) return null;
  // first question open on a wide screen, all closed on a phone
  const wide = typeof matchMedia === "function" && matchMedia("(min-width: 721px)").matches;
  // Task #738 (Chinmay, 14 Dec 2026, /funds: "it shall not show twice"): a folded box's line already says "Questions about this page", the set's
  // name and how many questions; opened, it repeated the same heading ("QUESTIONS ABOUT THIS PAGE · Mutual funds · 12 questions") under the line.
  // Folded forms (/funds always, the dashboard, every page on a phone, the portfolio pages' fold) now open straight onto the questions; only the
  // plan badge stays when there is one. The open box (no fold) keeps its heading.
  const body = (head: boolean) => (
      <div className="pfq-in">
        {head ? <header className="pfq-h">
          <div>
            <span className="pfq-k">{onReport && coItems.length ? "Questions and answers" : "Questions about this page"}</span>
            <h2 id="pfq-h">{faq.title} <small>{count} questions</small></h2>
          </div>
          <FaqPlan plan={faq.plan} />
        </header> : <div className="pfq-h pfq-h-plan"><FaqPlan plan={faq.plan} /></div>}
        {/* 25 Dec 2026: on a company's report its own questions come first; "How do I open a company's report?" is left out there (the reader has it open) */}
        {co && coItems.length > 0 && <>
          <h3 className="pfq-coh">{co.questionsHeading}</h3>
          <FaqAccordion faq={{ id: "company", title: co.questionsHeading, section: faq.section, routes: [], items: coItems }} bulk={false} />
          <h3 className="pfq-coh">Questions about this page</h3>
        </>}
        <FaqAccordion faq={faq} openFirst={wide && pathname !== "/dashboard" && !coItems.length} only={onReport ? here : undefined} />
        {group && <>
          <div className="p2-root" data-p2="faq-group"><h3 className="p2-fqh">{group.title}<NewTag of="compareFigures" className="p2-new" /></h3></div>
          <FaqAccordion faq={{ id: group.id, title: group.title, section: faq.section, routes: [], items: group.items }} bulk={false} />
        </>}
        <footer className="pfq-f"><span>Information only, not investment advice.</span><Link to="/faq">All FAQs</Link></footer>
      </div>
  );
  const inner = body(false);
  // task #656: "All FAQs" in the folded line itself (it opens /faq at this set), so the line is useful without opening it
  const all = `/faq#${faq.id}`;
  // The dashboard keeps its questions folded away: one line with the question count, opened on request (or by a #faq link). On a phone every page
  // does the same (docs/MOBILE-APP.md, checklist 23: the questions added 400-1,100px to most pages there).
  if (fold && allLink) return (
    <section className={"pfq pm-noprint pzr-noprint" + wideCls} id="faq" aria-label="Questions about this page" key={faq.id}>
      <LinkFold open={fold.open} onOpen={fold.onOpen} to={all} title={<b>Questions about this page · {count}</b>}>{inner}</LinkFold>
    </section>
  );
  if (fold) return (
    <section className={"pfq pm-noprint pzr-noprint" + wideCls} id="faq" aria-label="Questions about this page" key={faq.id}>
      <details className="pfq-fold pfq-card" open={fold.open} onToggle={(e) => { const o = (e.currentTarget as HTMLDetailsElement).open; if (o !== fold.open) fold.onOpen(o); }}>
        <summary><span><b>Questions about this page · {count}</b></span><span className="pfq-show" aria-hidden="true" /></summary>{inner}</details>
    </section>
  );
  const always = FOLD_ALWAYS.has(pathname.replace(/\/+$/, ""));
  if (always) return (
    <section className={"pfq pm-noprint pzr-noprint" + wideCls} id="faq" aria-label="Questions about this page" key={faq.id}>
      <HashFold hash={hash} to={all} title={<><b>Questions about this page</b><small>{faq.title} · {count} questions</small></>}>{inner}</HashFold>
    </section>
  );
  const folded = (
    <section className={"pfq pm-noprint pzr-noprint" + wideCls} id="faq" aria-label="Questions about this page" key={faq.id}>
      <details className="pfq-fold pfq-card" open={hash === "#faq"}><summary><span><b>Questions about this page</b><small>{faq.title} · {count} questions</small></span><span className="pfq-show" aria-hidden="true" /></summary>{inner}</details>
    </section>
  );
  const phone = typeof matchMedia === "function" && matchMedia("(max-width: 860px)").matches;
  if (pathname === "/dashboard" || phone) return (folded);
  return (
    <section className={"pfq pm-noprint pzr-noprint" + wideCls} id="faq" aria-labelledby="pfq-h" key={faq.id}>
      {body(true)}
    </section>
  );
}
