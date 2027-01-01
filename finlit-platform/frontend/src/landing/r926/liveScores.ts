// Task #961 (fix 5): the landing page's own example scores, read live. Every place that names Reliance Industries' FinLit Prism score, and the one that
// names the example fund's Mutual Fund Score, is filled from one reading each (/api/prism/showcase, /api/mf/score-showcase: the newest stored score, the
// one its own report shows) with its date. Until a reading is here, or when it cannot be read, the page keeps its dated example. Describes, never advises.
import { apiGet } from "../../lib/api";
import { mfShowcaseView, type MfShowcaseReading, type MfShowcaseView } from "../../lib/mfShowcase";
import { showcaseView, type ShowcaseReading, type ShowcaseView } from "../../lib/prismShowcase";

type Tone = "good" | "avg" | "bad";
const toneOf = (word: string): Tone => (/strong|healthy/i.test(word) ? "good" : /average|fair/i.test(word) ? "avg" : "bad");
const signed = (v: number) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v);
const text = (el: Element | null | undefined, s: string) => { if (el) el.textContent = s; };
const tone = (el: Element | null | undefined, t: Tone) => { if (!el) return; el.classList.remove("v-good", "v-avg", "v-bad"); el.classList.add("v-" + t); };
/** The page's colours hang on marks (data-rg, scripts/port-landing-926.mjs) and not on the class alone, so a part whose word changes takes the marks of a part
 *  that had that word; with none to copy, its marks go and the class's own colour shows. `like` is taken before anything changes. */
const kept = new WeakMap<object, Map<string, Element | undefined>>();   // the page is filled twice: the second time copies from the untouched page too
function like(root: ParentNode, sel: string, kinds: string[]): Map<string, Element | undefined> {
  const all = kept.get(root) ?? new Map<string, Element | undefined>(); kept.set(root, all);
  return new Map(kinds.map((k) => { const q = `${sel}.${k}`; if (!all.has(q)) all.set(q, root.querySelector(q)?.cloneNode(true) as Element | undefined); return [k, all.get(q)] as const; }));
}
const marked = (el: Element) => [el, ...el.querySelectorAll("*")];
function recolour(el: Element | null | undefined, from: Element | undefined) {
  if (!el) return;
  const a = marked(el), b = from ? marked(from) : [];
  if (b.length === a.length) a.forEach((x, i) => { const m = b[i].getAttribute("data-rg"); if (m) x.setAttribute("data-rg", m); else x.removeAttribute("data-rg"); });
  else if (!from) a.forEach((x) => { if (x.matches("em, b, i, .nx-chip, .nx-ring-f")) x.removeAttribute("data-rg"); });
}
const TONES = ["v-good", "v-avg", "v-bad"];
function retone(el: Element | null | undefined, t: Tone, of: Map<string, Element | undefined>) {
  if (!el || el.classList.contains("v-" + t)) return;
  tone(el, t); recolour(el, of.get("v-" + t));
}
const arrow = (v: number) => (v > 0 ? "▲ " : v < 0 ? "▼ " : "");
const align = (s: number, l: number) => (s >= 0 && l >= 0 ? "Both pointing up" : s < 0 && l < 0 ? "Both pointing down" : s >= 0 ? "Short up, long down" : "Short down, long up");

/** What the scores say, in words built from the reading itself: its highest and lowest part (never a sentence written for an older score). */
export function tellLines(parts: { name: string; v: number; word: string }[]): [string, string][] {
  const by = [...parts].sort((a, b) => b.v - a.v), hi = by[0], lo = by[by.length - 1];
  return [[`Highest part: ${hi.name}`, `${hi.v} of 100, ${hi.word}`], [`Lowest part: ${lo.name}`, `${lo.v} of 100, ${lo.word}`]];
}
function tell(list: Element | null | undefined, lines: [string, string][]) {
  if (!list) return;
  const items = [...list.children];
  items.forEach((li, i) => {
    (li as HTMLElement).hidden = !lines[i]; if (!lines[i]) return;
    text(li.querySelector("b"), lines[i][0]); text(li.querySelector(".lp-tl-d"), lines[i][1]);
  });
}

/** The example company's card under the hero search. golive.js draws it again each time the company is picked, from here once the live reading is known. */
export const liveCard: { html: string | null } = { html: null };
const colour: Record<Tone, string> = { good: "green", avg: "gold", bad: "red" };
/** "Strong on safety, healthy on quality, weak on valuation", from the parts as they are now. */
export function onLine(parts: { name: string; v: number; word: string }[]): string {
  const s = [...parts].filter((p) => p.word !== "Average").sort((a, b) => b.v - a.v).map((p) => `${p.word.toLowerCase()} on ${p.name.toLowerCase().replace("safety index", "safety")}`).join(", ");
  return s ? s[0].toUpperCase() + s.slice(1) + "." : "Average on all four parts.";
}
function fillCard(card: Element, v: ShowcaseView, score: string) {
  const risk = v.parts[3], f1 = card.querySelector(".lp-f1");
  if (f1) { const i = f1.querySelector("i"); f1.textContent = ""; if (i) f1.append(i); const b = document.createElement("b"); b.textContent = String(risk.v); f1.append("Safety index ", b, ` · ${risk.word}`); }
  card.querySelector<HTMLElement>(".lp-ring")?.style.setProperty("--p", v.score.toFixed(1));
  text(card.querySelector(".lp-ring b"), score); text(card.querySelector(".lp-v"), v.word); text(card.querySelector(".lp-x"), onLine(v.parts));
  card.querySelectorAll<HTMLElement>(".lp-parts li").forEach((li, i) => {
    const p = v.parts[i]; li.className = colour[toneOf(p.word)]; text(li.querySelector("b"), String(p.v)); text(li.querySelector("em"), p.word);
    li.querySelector<HTMLElement>(":scope > i")?.style.setProperty("--w", `${p.v}%`);
  });
  card.querySelectorAll(".lp-tech b").forEach((b, i) => { const t = v.tech[i]; b.className = t.v >= 0 ? "up" : "dn"; text(b, `${signed(t.v)} · ${t.word}`); });
  text(card.querySelector("figcaption"), `${v.company} on FinLit Prism, ${v.date}. Shown as an example, not a recommendation.`);
  liveCard.html = card.innerHTML;
}

export function fillPrism(root: ParentNode, v: ShowcaseView) {
  const score = v.score.toFixed(1), [st, lt] = v.tech, parts = v.parts;
  const card = root.querySelector("figure.lp-card");
  if (card && !card.classList.contains("lp-co-on")) fillCard(card, v, score);   // a reader has opened a company in it: theirs stays
  for (const c of root.querySelectorAll(".l9-cc.cc-co")) {                       // the two small company cards
    text(c.querySelector(".cc-hd small"), `Company 360 · ${v.date}`);
    text(c.querySelector(".cc-big b"), score); text(c.querySelector(".cc-big em"), v.word);
    c.querySelectorAll(".l9-cc-grid dd").forEach((dd, i) => text(dd, String(parts[i].v)));
    const of = like(c, ".cc-two > span", ["up", "dn"]);
    c.querySelectorAll(".cc-two > span").forEach((s, i) => { const t = v.tech[i], d = t.v >= 0 ? "up" : "dn"; if (!s.classList.contains(d)) { s.className = d; recolour(s, of.get(d)); } text(s.querySelector("b"), `${signed(t.v)} · ${t.word}`); });
  }
  const pz = root.querySelector("#prism .nx-pz");
  if (pz) {                                                                     // the scores section, the Prism side
    pz.querySelector(".nx-fund")?.setAttribute("aria-label", `Prism Fundamental ${score} of 100, ${v.word}. ${parts.map((p) => `${p.name} ${p.v}, ${p.word}`).join(". ")}.`);
    const total = pz.querySelector(".nx-total"), ofPart = like(pz, ".nx-part", TONES), ofTech = like(pz, ".nx-t:not(.nx-al)", TONES); retone(total, toneOf(v.word), new Map());
    text(total?.querySelector(".nx-total-n b"), score); text(total?.querySelector(".nx-chip"), v.word);
    total?.querySelector(".nx-ring-f")?.setAttribute("stroke-dasharray", `${(v.score * 3.267).toFixed(1)} 326.7`);
    pz.querySelectorAll<HTMLElement>(".nx-part").forEach((li, i) => {
      const p = parts[i]; retone(li, toneOf(p.word), ofPart); text(li.querySelector(".nx-ph b"), String(p.v)); text(li.querySelector(".nx-pf em"), p.word);
      const bar = li.querySelector<HTMLElement>(".nx-bar i"); if (bar) bar.style.width = `${p.v}%`;
    });
    pz.querySelector(".nx-tech")?.setAttribute("aria-label", `Technical short term ${signed(st.v)}, ${st.word}. Technical long term ${signed(lt.v)}, ${lt.word}.`);
    pz.querySelectorAll<HTMLElement>(".nx-t").forEach((box, i) => {
      const t = v.tech[i];
      if (!t) { text(box.querySelector(".nx-al-b"), align(st.v, lt.v)); text(box.querySelector(".nx-al-s"), `Short term ${signed(st.v)}, long term ${signed(lt.v)}.`); return; }
      retone(box, t.v >= 0 ? "good" : "bad", ofTech); text(box.querySelector(".nx-th > b"), signed(t.v)); text(box.querySelector(".nx-tf em"), arrow(t.v) + t.word);
      const bar = box.querySelector<HTMLElement>(".nx-div i"), w = Math.min(100, Math.abs(t.v)) / 2;
      if (bar) { bar.style.left = `${t.v >= 0 ? 50 : 50 - w}%`; bar.style.width = `${w}%`; }
    });
    text(root.querySelector("#prism .lp-sh-cap"), `From the report of ${v.date} · ${v.company} · An example, not a recommendation`);
    tell(root.querySelector("#prism .lp-tl ul"), tellLines(parts));
  }
  for (const box of root.querySelectorAll(".l9-mscs")) {                         // "Three scores, each on its own"
    text(box.parentElement?.querySelector(".ms-k"), `Three scores, each on its own · ${v.date}`);
    const rows = [...box.querySelectorAll(".l9-msr")], [lo, hi] = rows[0]?.querySelectorAll<HTMLElement>(".l9-mbar i") ?? [];
    text(rows[0]?.querySelector("b"), score); text(rows[0]?.querySelector(".l9-msh span"), v.word);
    lo?.style.setProperty("--w", `${v.score}%`); hi?.style.setProperty("--w", `${100 - v.score}%`);
    v.tech.forEach((t, i) => {
      const r = rows[i + 1], cls = t.v >= 0 ? "up" : "dn", b = r?.querySelector(".l9-msh b"), w = r?.querySelector(".l9-msh span"), bar = r?.querySelector<HTMLElement>(".l9-mcb i");
      for (const e of [b, w]) if (e) e.className = cls;
      text(b, signed(t.v)); text(w, t.word);
      if (bar) bar.setAttribute("style", `${t.v >= 0 ? "left" : "right"}:50%;width:${Math.min(100, Math.abs(t.v)) / 2}%`);
    });
  }
  for (const box of root.querySelectorAll(".l9-wq3")) {                          // the small company report in "How it works"
    const shot = box.parentElement; text(shot?.querySelector(".ms-k"), `Company 360 · ${v.date}`);
    const [f, s, l] = box.children;
    text(f?.querySelector("b"), score); text(f?.querySelector("em"), v.word);
    [[s, st], [l, lt]].forEach(([el, t]) => { const e = el as Element, x = t as typeof st; if (!e) return; e.classList.remove("up", "dn"); e.classList.add(x.v >= 0 ? "up" : "dn"); text(e.querySelector("b"), signed(x.v)); text(e.querySelector("em"), x.word); });
    shot?.querySelectorAll<HTMLElement>(".l9-wqp i").forEach((i, k) => { if (parts[k]) i.style.setProperty("--v", `${parts[k].v}%`); });
  }
}

export function fillFund(root: ParentNode, v: MfShowcaseView) {
  for (const c of root.querySelectorAll(".l9-cc.cc-mf")) {
    text(c.querySelector(".cc-big b"), v.score.toFixed(1)); text(c.querySelector(".cc-hd small"), `Mutual Fund Score · ${v.date}`);
    const on = c.querySelector<HTMLElement>(".cc-bars .on"); on?.style.setProperty("--h", `${Math.round(v.score)}%`);
  }
  const mf = root.querySelector("#mf-score .nx-mf");
  if (!mf) return;
  mf.setAttribute("aria-label", `Mutual Fund Score for ${v.fund}: ${v.score.toFixed(1)} of 100, ${v.label}. ${v.parts.map((p) => `${p.name} ${p.v}, ${p.word}`).join(". ")}.`);
  const total = mf.querySelector(".nx-total"), ofPart = like(mf, ".nx-mbar", TONES); retone(total, toneOf(v.label), new Map());
  text(total?.querySelector(".nx-total-n b"), v.score.toFixed(1)); text(total?.querySelector(".nx-chip"), v.label);
  total?.querySelector(".nx-ring-f")?.setAttribute("stroke-dasharray", `${(v.score * 3.267).toFixed(1)} 326.7`);
  mf.querySelectorAll<HTMLElement>(".nx-mbar").forEach((li, i) => {
    const p = v.parts[i]; if (!p) return; retone(li, toneOf(p.word), ofPart); text(li.querySelector(":scope > b"), p.v.toFixed(1)); text(li.querySelector("em"), p.word);
    const bar = li.querySelector<HTMLElement>(".nx-bar i"); if (bar) bar.style.width = `${p.v}%`;
  });
  // the place in the category and the group's figures are of the older day and are not in this reading: they go, never stand beside a newer score
  total?.querySelector(".nx-rank")?.remove(); mf.querySelector(".nx-facts")?.remove(); mf.querySelector(".nx-more")?.remove(); mf.classList.remove("nx-folded");
  text(root.querySelector("#mf-score .lp-sh-cap"), `From the fund page of ${v.date} · ${v.fund} · An example, not a recommendation`);
  tell(root.querySelector("#mf-score .lp-tl ul"), tellLines(v.parts));
}

/** Both readings as the site gave them for 31 Dec 2026, each with its date: what shows while the newest is on its way, or when it cannot be read. */
export const SEED: { prism: ShowcaseReading; fund: MfShowcaseReading } = {
  prism: { symbol: "RELIANCE", name: "Reliance Industries Ltd", final: 59.76, label: "AVERAGE", status: "RATED", at: "2026-12-31", techAt: "2026-12-31",
    parts: { fundamental: 58.1, valuation: 42.2, quality: 76.6, risk: 85.2 }, st: { score: -31.8, word: "Downtrend" }, lt: { score: -50.5, word: "Strong downtrend" } },
  fund: { code: 122639, name: "Parag Parikh Flexi Cap Fund", plan: "Direct", category: "Equity Scheme - Flexi Cap Fund", categoryLabel: "Flexi Cap", final: 54.7, label: "Average", status: "RATED", runDate: "2026-12-31",
    parts: [{ key: "performance", name: "Performance", points: 43, reading: "Weak" }, { key: "risk", name: "Risk", points: 87.2, reading: "Strong" }, { key: "cost", name: "Cost", points: 35.1, reading: "Weak" }, { key: "quality", name: "Quality", points: 41, reading: "Weak" }] },
};
/** Fix 4: the companies whose full Prism report is open to everyone, and the Sector Pulse table, as the founders' list has them now (finlit/open_access.py). */
export function fillOpen(root: ParentNode, list: { prism?: { symbol: string; name: string }[]; sectorTable?: boolean }) {
  const box = root.querySelector("[data-open-prism]");
  if (!box || !list?.prism?.length) return;
  box.textContent = "";
  list.prism.forEach((c, i) => { const a = document.createElement("a"); a.href = `/prism/${encodeURIComponent(c.symbol)}`; a.textContent = c.name; if (i) box.append(", "); box.append(a); });
  const s = root.querySelector<HTMLElement>("[data-open-sectors]"); if (s) s.hidden = !list.sectorTable;
}
/** Fills the page with the dated readings above at once, then with the newest of each. Returns a stop. */
export function startLiveScores(root: ParentNode): () => void {
  let gone = false;
  const prism = (r: ShowcaseReading) => { const v = showcaseView(r); if (v && !gone) fillPrism(root, v); }, fund = (r: MfShowcaseReading) => { const v = mfShowcaseView(r); if (v && !gone) fillFund(root, v); };
  prism(SEED.prism); fund(SEED.fund);
  void apiGet<ShowcaseReading>("/api/prism/showcase").then(prism).catch(() => {});
  void apiGet<MfShowcaseReading>("/api/mf/score-showcase").then(fund).catch(() => {});
  void apiGet<Parameters<typeof fillOpen>[1]>("/api/open-access").then((l) => { if (!gone) fillOpen(root, l); }).catch(() => {});
  return () => { gone = true; };
}
