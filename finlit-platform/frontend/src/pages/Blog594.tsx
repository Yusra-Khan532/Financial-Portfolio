// Task #594: the FinLit blog from Chinmay's handoff (content/blog, 7 Dec 2026): the blog home and the article page, inside the site's own header and
// footer. The markup is the handoff's, every class blg-<name> (content/blog594/blog594.css, written by content/blog/port_to_site.py; blog594-site.css fits it
// to the site). Articles are the handoff's own pages (content/blog594/<slug>.html), each loaded only when it is opened.
import "../content/blog594/blog594.css";
import "../styles/blog594-site.css";
import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { useQuery } from "@tanstack/react-query";
import glossary from "../content/blog594/glossary.json";
import { BLOG_ARTICLES, BLOG_CATS, BLOG_LEAD, BLOG_LEAD_ART, articleCard, countText, emailOk, longDate, readFilter, sections, shortDate, writeFilter,
  type BlogArticle, type BlogCard, type BlogFilter } from "../lib/blog594";
import { initArticle } from "../lib/blog594Page";
import { getContent, type ContentItem } from "../lib/siteApi";
import { readMinutes } from "../lib/blog";
import { apiSend, ApiError } from "../lib/api";
import { useDocTitle } from "../lib/title";

const SITE = "https://finlitventures.com";
/** The handoff's card icons (build.py ICONS): line drawings in gold on a dark cover, in green on a light one. */
const ICONS: Record<string, (s: string) => ReactNode> = {
  prism: () => <svg width="96" height="84" viewBox="0 0 96 84" aria-hidden="true"><path d="M48 4 L6 78 L60 58 Z" fill="#8eddb2" /><path d="M48 4 L60 58 L90 78 Z" fill="#2b8a5e" /><path d="M6 78 L60 58 L90 78 Z" fill="#4fae7f" /></svg>,
  line: (s) => <svg width="130" height="76" viewBox="0 0 120 70" fill="none" stroke={s} strokeWidth="3" aria-hidden="true"><path d="M4 60 L30 42 L52 50 L80 20 L116 8" /><path d="M100 6 L116 8 L112 24" stroke="#c9a24e" /></svg>,
  bars: (s) => <svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke={s} strokeWidth="1.4" aria-hidden="true"><path d="M4 19V5M4 19h16" /><path d="M8 15v-4M12 15V8M16 15v-6" /></svg>,
  bolt: (s) => <svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke={s} strokeWidth="1.4" aria-hidden="true"><path d="M13 2 L4 14h7l-1 8 9-12h-7z" /></svg>,
  pie: (s) => <svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke={s} strokeWidth="1.4" aria-hidden="true"><path d="M12 3a9 9 0 1 0 9 9h-9z" /><path d="M15 2.5A9 9 0 0 1 21.5 9H15z" /></svg>,
  rupee: (s) => <svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke={s} strokeWidth="1.4" aria-hidden="true"><path d="M7 4h10M7 8.5h10M9 4c4 0 5.5 2 5.5 4.5S13 13 9 13l7 7" /></svg>,
  book: (s) => <svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke={s} strokeWidth="1.4" aria-hidden="true"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z" /><path d="M4 19V5M9 7h6" /></svg>,
  coin: (s) => <svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke={s} strokeWidth="1.4" aria-hidden="true"><ellipse cx="12" cy="6" rx="7" ry="3" /><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6" /><path d="M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6" /></svg>,
};

/** The newsletter's answer: the server's sign-up (finlit/mailer.py, POST /api/mail/subscribe, the "Blog newsletter" list). */
export async function subscribe(email: string): Promise<string> {
  try {
    await apiSend("POST", "/api/mail/subscribe", { email });
    return "Subscribed. The weekly read comes from contact@finlitventures.com, with a one-click unsubscribe in every mail.";
  } catch (e) {
    throw new Error(e instanceof ApiError && e.body.detail && typeof e.body.detail === "string" ? e.body.detail : "We could not add your address just now. Please try again in a minute.");
  }
}

/** A post the team published from the admin content screen, as a card in its topic's section (articles only carry a topic). */
function cmsCard(c: ContentItem): BlogCard | null {
  if (c.contentType !== "ARTICLE" || !BLOG_CATS.some((k) => k.name === c.category) || BLOG_ARTICLES.some((a) => a.slug === c.slug)) return null;
  const m = readMinutes(c), when = c.publishedAt ? shortDate(c.publishedAt) : "";
  const meta = [when, m != null ? `${m} min read` : ""].filter(Boolean).join(" · ");
  return { key: `cms-${c.id}`, to: `/blog/${c.slug}`, cat: c.category || "", type: "article", title: c.title, desc: c.excerpt || "", meta, icon: "book", tone: "cream",
    text: `${c.category} ${c.title} ${c.excerpt || ""} ${meta}` };
}

function Card({ c }: { c: BlogCard }) {
  const stroke = "currentColor";   // gold on a dark cover, green on a light one (blog594-site.css)
  return (
    <Link className="blg-card" to={c.to} data-type={c.type}>
      <div className={`blg-cover blg-${c.tone}`}>{(ICONS[c.icon] ?? ICONS.book)(stroke)}{c.type === "report" && <span className="blg-tag">Report &amp; data</span>}</div>
      <div className="blg-body"><span className="blg-cat">{c.cat}</span><h3>{c.title}</h3><p>{c.desc}</p><span className="blg-meta">{c.meta}</span></div>
    </Link>
  );
}

/** The newsletter box (the blog home's; the article's own is in its content and wired by lib/blog594Page). */
function News({ id, home }: { id: string; home?: boolean }) {
  const [msg, setMsg] = useState<{ text: string; bad: boolean } | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const send = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = e.currentTarget, v = input.current?.value || "";
    if (!emailOk(v)) { setMsg({ text: "Enter a full email address, like you@example.com.", bad: true }); input.current?.focus(); return; }
    subscribe(v.trim()).then((t) => { setMsg({ text: t, bad: false }); f.reset(); }, (err: Error) => setMsg({ text: err.message, bad: true }));
  };
  return (
    <section className="blg-news" aria-labelledby={`${id}-h`}><div className="blg-wrap"><div className="blg-box">
      <div className="blg-news-copy"><h2 id={`${id}-h`}>One clear read on the market, every week</h2><p>Plain words, no tips, no spam. Unsubscribe in one click.</p></div>
      <form action="#" method="post" noValidate onSubmit={send}>
        <label className="blg-sr-only" htmlFor={id}>Email address</label>
        <input ref={input} id={id} name="email" type="email" autoComplete="email" placeholder="you@example.com" required />
        <button className={`blg-btn ${home ? "blg-btn-mint" : "blg-btn-green"}`} type="submit">Subscribe</button>
        <p className={"blg-msg" + (msg?.bad ? " blg-bad" : "")} role="status" hidden={!msg}>{msg?.text}</p>
      </form>
    </div></div></section>
  );
}

/** The blog home: hero, category chips, type switch, search, "Latest", one section per category, the empty state and the newsletter. */
export function BlogHome() {
  useDocTitle("FinLit Blog: Investing Explained in Plain Language", "Long-form articles on investing, finance and Indian markets: explainers, myth-busters and data reports in plain language. Never a recommendation.");
  const loc = useLocation(), navigate = useNavigate();
  const [f, setF] = useState<BlogFilter>(() => readFilter(loc.search, loc.hash));
  const filtersRef = useRef<HTMLElement>(null);
  const { data: cms } = useQuery({ queryKey: ["content"], queryFn: () => getContent(), staleTime: 60_000, retry: 1 });
  const cards = useMemo(() => [...BLOG_ARTICLES.slice().sort((a, b) => b.date.localeCompare(a.date)).map(articleCard), ...((cms || []).map(cmsCard).filter(Boolean) as BlogCard[])], [cms]);
  const secs = useMemo(() => sections(cards, f), [cards, f]);
  const total = secs.reduce((n, s) => n + (s.shown ? s.cards.length : 0), 0);
  const q = f.q.trim();
  const showLead = f.cat === "all" && f.type !== "report" && !q;
  const updated = cards.length ? longDate(BLOG_ARTICLES.reduce((d, a) => (a.date > d ? a.date : d), "")) : "";
  // The filters are kept in the address (?cat=, ?type=, ?q=), replaced rather than pushed, so Back leaves the blog as the handoff's page did.
  useEffect(() => { const s = writeFilter(f); if (s !== loc.search || loc.hash) navigate({ pathname: loc.pathname, search: s }, { replace: true, preventScrollReset: true }); },
    [f]); // eslint-disable-line react-hooks/exhaustive-deps
  const set = (p: Partial<BlogFilter>) => setF((x) => ({ ...x, ...p }));
  return (
    <div className="blg blg-home">
      <section className="blg-hero"><div className="blg-wrap">
        <div className="blg-hero-copy"><span className="blg-eyebrow">FINLIT BLOG</span><h1 className="ui-title ui-title--marketing">Long-form articles on investing, finance and markets</h1><p>Explainers, myth-busters and thought pieces on investing, in plain language; never a recommendation.</p></div>
        <div className="blg-hero-art" aria-hidden="true">
          <svg width="120" height="120" viewBox="0 0 120 120" fill="none"><path d="M4 30 L30 52 L58 36 L84 52" stroke="#7fd8a6" strokeWidth="2.5" /><rect x="10" y="88" width="16" height="30" rx="2" fill="#4fae7f" opacity=".6" /><rect x="38" y="70" width="16" height="48" rx="2" fill="#4fae7f" opacity=".75" /><rect x="66" y="52" width="16" height="66" rx="2" fill="#7fd8a6" opacity=".8" /><rect x="94" y="30" width="16" height="88" rx="2" fill="#8eddb2" /></svg>
          <div className="blg-stack"><svg width="90" height="90" viewBox="0 0 90 90" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M45 4v10M18 14l7 9M72 14l-7 9M84 40H74" /><path d="M45 26a18 18 0 0 0-10 33v8h20v-8a18 18 0 0 0-10-33z" /><path d="M38 76h14" /></svg>
            <div className="blg-tier blg-t1"><span>MYTHS</span></div><div className="blg-tier blg-t2"><span>EXPLAINERS</span></div><div className="blg-tier blg-t3"><span>HOT TOPICS</span></div><div className="blg-shelf" /></div>
        </div>
      </div></section>
      <section className="blg-filters" aria-label="Filter articles" ref={filtersRef}><div className="blg-wrap">
        <div className="blg-chips" role="tablist" aria-label="Categories">
          {[{ name: "all", label: "All Articles" }, ...BLOG_CATS.map((c) => ({ name: c.name, label: c.name }))].map((c) => (
            <button key={c.name} type="button" className="blg-chip" role="tab" data-cat={c.name} aria-selected={f.cat === c.name} onClick={() => set({ cat: c.name })}>{c.label}</button>
          ))}
        </div>
        <div className="blg-filter-row">
          <div className="blg-seg" role="group" aria-label="Type">
            {([["all", "Everything"], ["article", "Articles"], ["report", "Reports & data"]] as const).map(([t, l]) => <button key={t} type="button" data-type={t} aria-pressed={f.type === t} onClick={() => set({ type: t })}>{l}</button>)}
          </div>
          <label className="blg-sr-only" htmlFor="blg-post-search">Search posts</label>
          <input className="blg-search" id="blg-post-search" type="search" placeholder="Search posts" autoComplete="off" value={f.q} onChange={(e) => set({ q: e.target.value.slice(0, 120) })} />
          <span className="blg-count" role="status">{countText(total)}</span>
        </div>
      </div></section>
      <div className="blg-listing" id="blg-listing">
        {showLead && BLOG_LEAD && (
          <section id="blg-latest" aria-labelledby="blg-latest-h"><div className="blg-wrap">
            <div className="blg-sec-head"><div><h2 id="blg-latest-h">Latest</h2><p>Updated {updated}</p></div></div>
            <Link className="blg-featured" to={`/blog/${BLOG_LEAD.slug}`}>
              <div className="blg-art"><span className="blg-lbl">{BLOG_LEAD_ART.label}</span><span className="blg-big"><span className="blg-from">{BLOG_LEAD_ART.from}</span><svg width="40" height="18" viewBox="0 0 48 20" aria-hidden="true"><path d="M2 10h40M34 3l8 7-8 7" fill="none" stroke="currentColor" strokeWidth="3" /></svg><span className="blg-to">{BLOG_LEAD_ART.to}</span></span><span className="blg-fig-sub">{BLOG_LEAD_ART.sub}</span></div>
              <div className="blg-txt"><span className="blg-cat">{BLOG_LEAD.cat} · New</span><span className="blg-t">{BLOG_LEAD.title}</span><span className="blg-d">{BLOG_LEAD.dek}</span><span className="blg-meta">{BLOG_LEAD.read} min read · Listen free · PDF</span></div>
            </Link>
          </div></section>
        )}
        {secs.map((s) => (
          <section key={s.name} data-section={s.name} aria-labelledby={`blg-h-${s.name.replace(/ /g, "-")}`} hidden={!s.shown}><div className="blg-wrap">
            <div className="blg-sec-head"><div><h2 id={`blg-h-${s.name.replace(/ /g, "-")}`}>{s.name}</h2><p>{s.blurb}</p></div>
              {f.cat === "all" && <button type="button" className="blg-see-all" data-cat={s.name} onClick={() => { set({ cat: s.name }); window.scrollTo({ top: (filtersRef.current?.getBoundingClientRect().top ?? 0) + window.scrollY - 76 }); }}>See all {s.name}</button>}</div>
            <div className="blg-grid">{s.cards.map((c) => <Card key={c.key} c={c} />)}</div>
          </div></section>
        ))}
        <section id="blg-empty" className="blg-empty" hidden={total > 0}><h2>Nothing matches that yet</h2><p>Try another word, or look across every category.</p><button type="button" className="blg-btn blg-btn-mint" id="blg-reset" onClick={() => setF({ cat: "all", type: "all", q: "" })}>Show all articles</button></section>
        <News id="blg-nl-h" home />
      </div>
    </div>
  );
}

const articleFiles = import.meta.glob<string>("../content/blog594/*.html", { query: "?raw", import: "default" });
/** The article's content, fetched as its own small file when it is opened (so the blog home and the rest of the site never carry it). */
export const loadArticleHtml = (slug: string) => articleFiles[`../content/blog594/${slug}.html`]?.() ?? Promise.reject(new Error("no such article"));

/** One article: the handoff's page under the site's header, with the reading bar and every button of blog.js (lib/blog594Page). */
export function BlogArticlePage({ a }: { a: BlogArticle }) {
  useDocTitle(a.seoTitle, a.description);
  const navigate = useNavigate();
  const [html, setHtml] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLSpanElement>(null);
  useEffect(() => { let live = true; setHtml(null); setFailed(false); loadArticleHtml(a.slug).then((h) => { if (live) setHtml(h); }, () => { if (live) setFailed(true); }); return () => { live = false; }; }, [a.slug]);
  useEffect(() => {
    if (!html || !root.current) return;
    const undo = initArticle(root.current, { glossary: glossary as unknown as Record<string, [string, string]>, go: (to) => navigate(to), subscribe, canonical: `${SITE}/blog/${a.slug}` });
    if (location.hash) { const t = document.getElementById(decodeURIComponent(location.hash.slice(1))); if (t) t.scrollIntoView(); }
    return undo;
  }, [html, a.slug, navigate]);
  useEffect(() => {   // the reading bar under the header fills as the article scrolls (the handoff's .progress)
    const onScroll = () => { const h = document.documentElement, max = h.scrollHeight - h.clientHeight; if (bar.current) bar.current.style.width = `${max > 0 ? (h.scrollTop / max) * 100 : 0}%`; };
    window.addEventListener("scroll", onScroll, { passive: true }); onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, [html]);
  return (
    <div className="blg blg-article">
      <div className="blg-progress" aria-hidden="true"><span ref={bar} /></div>
      {failed && <div className="blg-wrap blg-a-top"><h1 className="ui-title ui-title--read">This article did not load</h1><p>Please check your connection and <a href={`/blog/${a.slug}`}>open it again</a>.</p></div>}
      {!html && !failed && <div className="blg-wrap blg-a-top blg-wait"><div className="blg-a-head"><h1 className="ui-title ui-title--read">{a.title}</h1><p className="blg-dek">{a.dek}</p></div></div>}
      {html && <div className="blg-holder" ref={root} dangerouslySetInnerHTML={{ __html: html }} />}
    </div>
  );
}

/** True for an address the handoff's articles answer (the rest are posts from the admin's content screen). */
export const isHandoffArticle = (slug: string) => BLOG_ARTICLES.some((a) => a.slug === slug);
