import { useMemo, useState } from "react";
import { Link, useLocation } from "react-router";
import { PhoneFold } from "../components/PhoneFold";
import { HUB_FAQS as PAGE_FAQS, faqHref } from "../lib/pageFaqs";   // task #660: without the sets of pages that are off the site   // task #656: the PDF-built sets plus the fund page's four questions
import { FaqAccordion, FaqPlan } from "../components/PageFaqs";
import { useDocTitle } from "../lib/title";

/** Every page's questions in one place, grouped as the sidebar groups the pages. Each page's own set also sits at the bottom of that page. */
export function FaqsPage() {
  useDocTitle("All FAQs", "Questions and answers for every FinLit page, grouped by section. Information only, not investment advice.");
  const sections = [...new Set(PAGE_FAQS.map((f) => f.section))];
  const total = PAGE_FAQS.reduce((n, f) => n + f.items.length, 0);
  const [qry, setQry] = useState("");
  const words = qry.toLowerCase().split(/\s+/).filter(Boolean);
  // per page: the questions whose text (or page title) contains every word; null query = everything
  const hits = useMemo(() => {
    const m = new Map<string, Set<string>>(); let n = 0;
    if (!words.length) return { m, n: -1 };
    for (const f of PAGE_FAQS) {
      const keep = new Set(f.items.filter((it) => { const t = (f.title + " " + it.q + " " + it.a).toLowerCase(); return words.every((w) => t.includes(w)); }).map((it) => it.q));
      if (keep.size) { m.set(f.id, keep); n += keep.size; }
    }
    return { m, n };
  }, [qry]); // eslint-disable-line react-hooks/exhaustive-deps
  const searching = hits.n >= 0;
  // task #660 (SW-7 / 38-ph1, the 13 Dec v2 pack: "FAQ 22 screens long (collapse sections)"): on a phone each page's set is one closed row (its name
  // and how many questions) that opens on a tap; the set a link points to (/faq#<set>, /faq#faq-<set>-<n>) starts open, and a search shows every match open
  const { hash } = useLocation();
  const target = /^#(?:faq-)?(.+?)(?:-\d+)?$/.exec(hash)?.[1] ?? "";
  return (
    <div className="wrap pfq-hub">
      <header className="pfq-hub-h card">
        <span className="pfq-k">FAQs</span>
        <h1 className="ui-title ui-title--read">Questions about every page</h1>
        <p>{total} questions across {PAGE_FAQS.length} pages; each page also lists its own at the bottom.</p>
        <div className="pfq-search" role="search">
          <label htmlFor="pfq-s" className="sr-only">Search the questions</label>
          <input id="pfq-s" type="search" value={qry} onChange={(e) => setQry(e.target.value)} placeholder="Search all questions" autoComplete="off" />
          <p className="pfq-count" role="status" aria-live="polite">{searching ? (hits.n ? `${hits.n} of ${total} questions match` : "No question matches. Try fewer or different words.") : ""}</p>
        </div>
        <nav aria-label="Sections" className="pfq-jump">{sections.map((s) => <a key={s} href={"#sec-" + s.toLowerCase().replace(/\W+/g, "-")}>{s}</a>)}</nav>
      </header>
      {sections.map((s) => (!searching || PAGE_FAQS.some((f) => f.section === s && hits.m.has(f.id))) && (
        <section key={s} id={"sec-" + s.toLowerCase().replace(/\W+/g, "-")} className="pfq-sec" aria-label={s}>
          <h2 className="pfq-sech">{s}</h2>
          {PAGE_FAQS.filter((f) => f.section === s && (!searching || hits.m.has(f.id))).map((f) => (
            <div key={f.id} id={f.id} className="pfq-pg">
              {searching ? <>
                <div className="pfq-pgh"><h3><Link to={faqHref(f)}>{f.title}</Link> <small>{f.items.length} questions</small></h3><FaqPlan plan={f.plan} /></div>
                <FaqAccordion faq={f} level={4} only={hits.m.get(f.id)} force />
              </> : <PhoneFold page="faq" id={f.id} title={f.title} line={`${f.items.length} questions`} startOpen={target === f.id}>
                <div className="pfq-pgh"><h3><Link to={faqHref(f)}>{f.title}</Link> <small>{f.items.length} questions</small></h3><FaqPlan plan={f.plan} /></div>
                <FaqAccordion faq={f} level={4} />
              </PhoneFold>}
            </div>
          ))}
        </section>
      ))}
    </div>
  );
}
