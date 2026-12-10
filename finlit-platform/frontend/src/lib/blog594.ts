// Task #594: the FinLit blog from Chinmay's handoff (content/blog, 7 Dec 2026). The pure parts, tested: the articles, the home page's filters and the
// addresses they keep, dates, and the newsletter's address check. The page is pages/Blog594.tsx; the article's buttons are lib/blog594Page.ts.
import data from "../content/blog594/articles.json";

export type BlogType = "article" | "report";
export type BlogArticle = {
  slug: string; cat: string; type: BlogType; title: string; seoTitle: string; description: string; date: string; read: number;
  cardIcon: string; cardTone: "dark" | "cream" | "mint"; cardDesc: string; dek: string; topic: string;
  hero: { label: string; from: string; to: string; sub: string };
};
/** One card on the blog home: a handoff article, or a post the team published from the admin's content screen (`cms`). */
export type BlogCard = { key: string; to: string; cat: string; type: BlogType; title: string; desc: string; meta: string; icon: string; tone: "dark" | "cream" | "mint"; text: string };

export const BLOG_CATS: { name: string; blurb: string }[] = data.cats;
export const BLOG_ARTICLES = data.articles as BlogArticle[];
export const BLOG_LEAD = BLOG_ARTICLES.find((a) => a.slug === data.lead) ?? BLOG_ARTICLES[0];
/** The "Latest" card's figure (written into the handoff's build_home()). */
export const BLOG_LEAD_ART: { label: string; from: string; to: string; sub: string } = data.leadArt;
export const blogArticle = (slug: string): BlogArticle | undefined => BLOG_ARTICLES.find((a) => a.slug === slug);

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
/** "7 December 2026" (the handoff's hdate). */
export function longDate(iso: string): string { const [y, m, d] = iso.slice(0, 10).split("-"); return `${+d} ${MONTHS[+m - 1]} ${y}`; }
/** "7 Dec 2026" (the handoff's sdate). */
export function shortDate(iso: string): string { const [y, m, d] = iso.slice(0, 10).split("-"); return `${+d} ${MONTHS[+m - 1].slice(0, 3)} ${y}`; }

export const articleCard = (a: BlogArticle): BlogCard => ({
  key: a.slug, to: `/blog/${a.slug}`, cat: a.cat, type: a.type, title: a.title, desc: a.cardDesc, meta: `${shortDate(a.date)} · ${a.read} min read`,
  icon: a.cardIcon, tone: a.cardTone, text: `${a.cat} ${a.title} ${a.cardDesc} ${shortDate(a.date)} · ${a.read} min read`,
});

export type BlogFilter = { cat: string; type: "all" | BlogType; q: string };
export const NO_FILTER: BlogFilter = { cat: "all", type: "all", q: "" };

/** The filters a link or a reload carries (?cat=, ?type=, ?q=, and the handoff's #cat-<name>); anything unknown falls back to everything. */
export function readFilter(search: string, hash = ""): BlogFilter {
  const p = new URLSearchParams(search);
  const names = BLOG_CATS.map((c) => c.name);
  let cat = p.get("cat") || "all";
  const hm = /^#cat-(.+)$/.exec(hash);
  if (hm) cat = names.find((n) => n.toLowerCase().replace(/ /g, "-") === hm[1]) ?? cat;
  const type = p.get("type");
  return { cat: names.includes(cat) ? cat : "all", type: type === "article" || type === "report" ? type : "all", q: (p.get("q") || "").slice(0, 120) };
}

/** The address query for the filters ("" when nothing is chosen). */
export function writeFilter(f: BlogFilter): string {
  const p = new URLSearchParams();
  if (f.cat !== "all") p.set("cat", f.cat);
  if (f.type !== "all") p.set("type", f.type);
  if (f.q.trim()) p.set("q", f.q);
  const s = p.toString();
  return s ? `?${s}` : "";
}

/** A card shows when its type matches and the search words are in its text (the handoff's blog.js: the card's whole text, case-insensitive). */
export const cardShows = (c: BlogCard, f: BlogFilter) => (f.type === "all" || c.type === f.type) && (!f.q.trim() || c.text.toLowerCase().includes(f.q.trim().toLowerCase()));

/** The sections of the home page, each with its shown cards; a section shows when it has a card and the chosen category is everything or itself. */
export function sections(cards: BlogCard[], f: BlogFilter): { name: string; blurb: string; cards: BlogCard[]; shown: boolean }[] {
  return BLOG_CATS.map((c) => {
    const all = cards.filter((x) => x.cat === c.name);
    const shownCards = all.filter((x) => cardShows(x, f));
    return { ...c, cards: shownCards, shown: shownCards.length > 0 && (f.cat === "all" || f.cat === c.name) };
  }).filter((s) => s.cards.length > 0 || cards.some((x) => x.cat === s.name));
}

/** "4 articles" / "1 article": the count beside the search box. */
export const countText = (n: number) => `${n} ${n === 1 ? "article" : "articles"}`;

/** The handoff's newsletter check: an address with something@something.something. */
export const emailOk = (s: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(s.trim());
