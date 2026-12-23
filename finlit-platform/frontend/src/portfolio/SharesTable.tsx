import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactElement, type ReactNode } from "react";
import { ProviderMarks } from "../components/ProviderMark";   // task #923
import { CoLogo } from "../components/CoLogo";
import { Icon } from "../lib/icons";
import { Link } from "react-router";
import { HScroll } from "../components/HScroll";
import { MINUS } from "../lib/format";
import { bandInk, bandVar, scoreBand } from "../lib/scoreBands";
import {
  TABS, blankWhy, changeText, columnsFor, dash, isOverviewLike, isReady, money, monthYear, nextTab, priceText, scoreOf, scoreWhy, BASIS_WORD, PRISM_FOUR,
  type Col, type Line, type Model, type Period, type Ready, type Tab,
} from "../lib/portfolioOverview";
import { SIZE_WORD, plural, short2 } from "./derive";
import { TABLE_FOOT } from "./words";
import { twoLines } from "./twoLines";
import type { Meta, Mode, PageObject } from "./types";
import { PEER_WORD, type Share } from "../lib/equityPack";
import { prismBandWord } from "../lib/scoreBands";
import { bandLegend, fmtScore, ratingWord, type TrendTone } from "../lib/prismTechnical";
import { nseLevels } from "../lib/nseTaxonomy";
import { capBucket, SIZE_SHORTS } from "../lib/capBuckets";
import { coTitle, isBseCode, sortLabel, subLine, titleOf } from "../lib/companyLabel";
import { GroupBand, HOLD_COLS, HoldingHeads, HoldingRowCells, LotRows, LotToggle, TotalRow, holdingFigs, type LotsProps } from "./HoldingCells";
import { FilterChips, FilterRow, applyFilters, filterDefs, trendScoreWord, trendWord, type Getters, type Picks } from "./ShareFilters";
import { aggOf } from "../lib/ledger";
import { CAP_SHARES, CAP_PHONE_LIST, Info, Pct, ShowAll, TREND_READINGS, capRows, corrWord, countOf, togetherWindow, nextSort, rupees, rupeesSigned, sortRows, trendReading, trendSide,
  SIDE_WORD, nameCase, type SortCol, type SortKind, type SortState } from "./shared";
import { PhoneList } from "./pack/PhoneList385";
import { RowMenu } from "./RowMenu";
import { RetryButton, Waiting } from "../components/LoadState";   // task #660 (03-6): a slow wait says so; a failed one offers Retry   // task #660 (03-1): each share's actions in one ⋯ menu
import { AccountsButton, DeskOnly, type AccountQty } from "./pack/Round388";
import { afterDot } from "../lib/dots";

const SHORT_LABEL: Record<string, string> = { fundamental: "G&P", valuation: "Val.", quality: "Qual.", risk: "Risk", growth: "Growth", profitability: "Profit.", balance: "Balance", technical: "Tech." };
/** Task #183 / #283: the words of the band filter: FinLit Prism's, on a plan with Prism; none on a plan without it (no company score is shown). */
export const BAND_FILTERS: Record<Model, string[]> = { prism: ["Strong", "Healthy", "Average", "Weak"], finlit: [] };
export type Level = "macro" | "sector" | "industry";
const LEVEL_WORD: Record<Level, string> = { macro: "Macro sector", sector: "Sector", industry: "Industry" };
const wordKey = (w: string | null | undefined) => (w ? w.charAt(0).toUpperCase() + w.slice(1).toLowerCase() : null);
/** The part columns: the four Prism parts, on a plan with Prism; none otherwise (task #283). */
export const partDefs = (model: Model): { id: string; label: string; short: string; get: (h: Ready) => number | null }[] =>
  model === "prism" ? PRISM_FOUR.map((p) => ({ id: p.key, label: p.label, short: SHORT_LABEL[p.key], get: (h: Ready) => h.prism?.parts?.[p.key] ?? null })) : [];

const Chip = ({ v, big, why }: { v: number | null | undefined; big?: boolean; why?: string }) => {
  if (v == null) return <span className="pfx-sc na" title={why || "Not scored"}>{MINUS}<span className="sr-only"> {why || "not scored"}</span></span>;
  const b = scoreBand(v);
  return <span className={"pfx-sc" + (big ? " big" : "")} style={{ background: `color-mix(in srgb, ${bandVar(b)} 18%, var(--s1))`, color: bandInk(b) }}>{Math.round(v)}</span>;
};
/** A part score as a word (Strong, Fair, Weak) with its colour: the four exact part scores of every share would let anyone solve the model, so only the total shows a number. */
const WORD = { hi: "Strong", mid: "Fair", lo: "Weak" } as const;
const PartChip = ({ v, why }: { v: number | null | undefined; why?: string }) => {
  if (v == null) return <span className="pfx-sc na" title={why || "Not enough data to score yet."}>{MINUS}<span className="sr-only"> {why || "not enough data to score yet"}</span></span>;
  const b = scoreBand(v) as "hi" | "mid" | "lo";
  return <span className="pfx-sc" style={{ background: `color-mix(in srgb, ${bandVar(b)} 18%, var(--s1))`, color: bandInk(b) }}>{WORD[b]}</span>;
};
/** Gold (task #183): a Prism trend view as its score (−100 to 100) with a bar and its word. */
const TrendCell = ({ t }: { t: { score: number | null; word: string | null } | null | undefined }) => {
  if (!t || t.score == null) return <span className="pfx-dash" title="Not calculated for this rating.">{MINUS}<span className="sr-only"> not calculated for this rating</span></span>;
  const v = Math.max(-100, Math.min(100, t.score));
  const word = trendScoreWord(v);   // task #274 change 13: the table's own words on the ±20 / ±50 lines (the server's word stays in the hover)
  return <span className="eq-trc" title={t.word && t.word !== word ? `${word} · Prism: ${t.word}` : word}><b>{v > 0 ? "+" : v < 0 ? MINUS : ""}{Math.abs(Math.round(v))}</b><span className="eq-trb" aria-hidden="true"><i className={v >= 0 ? "up" : "dn"} style={{ width: `${Math.abs(v) / 2}%`, [v >= 0 ? "left" : "right"]: "50%" } as React.CSSProperties} /></span><small>{word}</small></span>;
};
const Dash = ({ why }: { why: string }) => <span className="pfx-dash" title={why}>{MINUS}<span className="sr-only"> not available: {why}</span></span>;
const mean = (xs: (number | null | undefined)[]) => { const v = xs.filter((x): x is number => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };

type Props = {
  lines: Line[]; meta: Record<string, Meta>; page: PageObject | null; mode: Mode; colors: Record<string, string>; model: Model; tab: Tab; period: Period; limit: number;
  state: "loading" | "ready" | "error"; errorText?: string; /** task #660 (03-6): asks for the scores again (the error line and the slow note carry Retry) */ retry?: () => unknown; onTab: (t: Tab) => void; onPeriod: (p: Period) => void; actions: (symbol: string) => ReactNode;
  /** Quantity the member typed for a share (null when none) and the setter; with the latest price they give the Value column. */
  qtyOf: (symbol: string) => number | null; onQty: (symbol: string, qty: number | null) => void;
  /** The final pages pack (12): each share's peer reading, FinLit size and industry, the day word for the move, and the cards above the table. */
  peerOf?: (symbol: string) => Share | undefined; day?: string; cards?: ReactNode;
  /** Task #235 (pack B7, B9, B11): each holding's buys and sales under it, the holding columns in three groups and the total row. */
  lots?: LotsProps;
  /** Task #274 (pack change 3): Edit | Sell under each share open their windows; the buy rows inside the table and the × at the end of the row go. */
  editSell?: { onEdit: (symbol: string) => void; onSell: (symbol: string) => void; /** task #660 (03-ab3): the row menu's Remove */ onRemove?: (symbol: string) => void };
  /** Task #542 (item 30): the portfolio switcher and views, drawn at the start of the stuck row. With it, the stuck row is the page's one sticky bar: the
   *  section bar steps up out of the way (html.eq-rowup) while the row is stuck, instead of the two bars stacking. */
  stuckLead?: ReactNode;
  /** task #274 (change 19): a chip beside Edit | Sell for a filing since the last visit ("● Fund raising ↗"), from Discover */
  chip?: (symbol: string) => ReactNode;
  /** task #274 (change 20): the share's main Discover theme as a pill beside its size, opening the theme with the company found */
  themePill?: (symbol: string) => ReactNode;
  /** task #274 (change 20): "Show them in the table" from Your themes: keeps the shares with that main theme; shown as the chip "Theme: AI & GenAI ×" */
  theme?: { label: string; has: (symbol: string) => boolean; onClear: () => void } | null;
};
const SIZE_ORDER: Record<string, number> = { Large: 0, Mid: 1, Small: 2, Micro: 3 };

/** Task #542 (item 30): how to read the parts, in the FinLit Prism heading's i (it was a line under the Val. and Risk headings: "Strong = cheaper", "Strong = safer"). */
/** #660 03-if1 / 03-if2: the two tips cut to their meaning (under 300 characters); the band words go in "How to read it". */
export const TECH_VIEW_TIP = "Kept out of the score: the short-term (weeks) and long-term (months) trend, each from −100 to +100 with its word.";
export const restTip = (window: string) => `How closely this share moves with your other shares (0 = not at all, 1 = exactly), from ${window}.`;
export const REST_HOW = "Below 0.2 barely, 0.2 to 0.4 loosely, 0.4 to 0.6 partly, 0.6 and up closely. The same figure as Each share against the rest in Diversification.";
const PRISM_READ = "Higher is better on the score and all four parts: a strong Valuation part means the share is cheaper against similar companies; a strong Risk part means it is safer.";

export function SharesTable(p: Props) {
  const { lines, meta, page, colors, model, tab, period } = p;
  const ov = isOverviewLike(tab);
  const parts = useMemo(() => partDefs(model), [model]);
  // task #660 (team add-on, 1): on the Equity portfolio the 4 Prism parts fold behind the Prism column, as the screener folds its 4 pillars; "from the 4
  // pillars →" in the Prism heading opens them. Industry · Size is a line under the share name, not a column of its own.
  const foldable = ov && !!p.editSell && model === "prism", [pillars, setPillars] = useState(false), nameCols = p.editSell ? 1 : 2;
  const allCols = useMemo(() => columnsFor(tab, model, period).filter((c) => c.id !== "share" && !(ov && c.id === "cap") && !(foldable && !pillars && c.id.startsWith("p_"))), [tab, model, period, ov, foldable, pillars]);
  // task #235 (pack B7): with the holding groups, Latest price and Today sit in WHAT IT IS WORTH NOW, not among the score columns
  const PRICE_COL = allCols.find((c) => c.id === "price")!, CHANGE_COL = allCols.find((c) => c.id === "change")!;
  const cols = useMemo(() => (ov && p.lots ? allCols.filter((c) => c.id !== "price" && c.id !== "change") : allCols), [allCols, ov, p.lots]);
  const rest = page?.avg_with_rest ?? {};
  const letter = useMemo(() => new Map((page?.groups ?? []).flatMap((g) => g.members.map((m) => [m, g.letter] as const))), [page]);
  // task #385 (developer file 33, Sorting; live bug 16): one rule for every column: text A to Z first, figures high to low first, words by rank
  const [srt, setSrt] = useState<SortState>(null), sortId = srt?.id ?? null, dir = srt?.dir ?? -1;
  // task #274 (change 9): Key figures' "Sort the table by valuation" sorts by that column, weakest first
  useEffect(() => { const f = (e: Event) => { const id = (e as CustomEvent<string>).detail; if (typeof id === "string") setSrt({ id, dir: 1 }); }; window.addEventListener("eq-sort", f); return () => window.removeEventListener("eq-sort", f); }, []);
  const [full, setFull] = useState(false), [capOpen, setCapOpen] = useState(false);   // task #385: Enlarge, and "Show all N shares" above 30
  useEffect(() => { if (!full) return; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setFull(false); }; addEventListener("keydown", k); document.documentElement.classList.add("eqs-noscroll");
    return () => { removeEventListener("keydown", k); document.documentElement.classList.remove("eqs-noscroll"); }; }, [full]);
  const [colsMode, setColsMode] = useState<"all" | "h" | "s">("all");   // task #235 (pack B7): Columns: Everything · Your holding · Scores
  const [q, setQ] = useState(""), [band, setBand] = useState<string | null>(null), [level, setLevel] = useState<Level>("sector");
  // task #274 (change 11): once the filter row reaches the view bar, the bar slides up under the site header and this row takes its place; it comes back after the table
  const toolsRef = useRef<HTMLDivElement>(null), findRef = useRef<HTMLInputElement>(null), [stuck, setStuck] = useState(false), [findOpen, setFindOpen] = useState(false);
  const one = useRef(false);
  useEffect(() => { one.current = !!p.stuckLead && !full; });
  useEffect(() => {   // task #542 (item 30): while the row is stuck it is the one bar; the section bar steps up (add-shares.css, html.eq-rowup)
    const up = stuck && !!p.stuckLead && !full; document.documentElement.classList.toggle("eq-rowup", up);
    return () => document.documentElement.classList.remove("eq-rowup");
  }, [stuck, p.stuckLead, full]);
  useEffect(() => {
    if (!p.editSell) return;
    const on = () => { const el = toolsRef.current, sec = el?.closest("section"); if (!el || !sec) return;
      // audit of 26 Nov (file 38): the row only sticks once it is one compact row (.stuck); before that it is not sticky (add-shares.css), so its stick
      // line is the place under the section bar (--eq-bar-b) rather than its own `top`
      const cs = getComputedStyle(el), num = (n: string) => parseFloat(cs.getPropertyValue(n));
      const top = (cs.position === "sticky" ? parseFloat(cs.top) : num("--eq-bar-b") || num("--top-h") || 63) || 0, r = el.getBoundingClientRect(), b = sec.getBoundingClientRect().bottom;
      if (!el.classList.contains("stuck")) natural.current = el.offsetHeight + (parseFloat(cs.marginTop) || 0);
      if (one.current) {
        // task #542 (item 30): one sticky bar. The row sticks once its own place (just under the part above it, whether or not it is stuck) reaches the
        // section bar's line; the bar then steps up (eq-rowup) and the row takes the top. One line for both ways, so it never flickers.
        const line = num("--eq-bar-b") || num("--top-h") || 63, at = (el.previousElementSibling?.getBoundingClientRect().bottom ?? r.top) + 10;
        setStuck(at <= line + 1 && b > line + r.height + 120 && scrollY > 0); return;
      }
      // task #388 (file 36, F1): the row sticks under the section bar (round388.css), so the bar stays where it is (no "eq-rowup")
      const now = r.top <= top + 1 && b > top + r.height + 120 && scrollY > 0; setStuck(now); };
    on(); addEventListener("scroll", on, { passive: true }); addEventListener("resize", on);
    return () => { removeEventListener("scroll", on); removeEventListener("resize", on); };
  }, [p.editSell]);
  // audit of 26 Nov (file 38): the stuck row is one line, shorter than the open row (on a phone, 386 px with the sector chips against about 50); the
  // difference is kept as space under it, so the table does not jump up the moment the row sticks
  const natural = useRef(0), [keep, setKeep] = useState(0);
  useLayoutEffect(() => { const el = toolsRef.current; if (!stuck || !el) { setKeep(0); return; }
    setKeep(Math.max(0, Math.round(natural.current - el.offsetHeight - (parseFloat(getComputedStyle(el).marginTop) || 0)))); }, [stuck, tab]);
  // task #274 (pack change 18): the five filters; they stay set across Overview, By sector, By company size, Ratios and Financials (this component's state)
  const [picks, setPicks] = useState<Picks>({});
  const [openSet, setOpenSet] = useState<Set<string>>(new Set());
  // "Add buys" (the score box, the missing note) opens the first such holding's buys (task #235, pack B5 and B13)
  useEffect(() => { const on = (e: Event) => { const s = (e as CustomEvent).detail as string; if (s) p.lots?.onOpen(s, true); }; addEventListener("bh-open", on); return () => removeEventListener("bh-open", on); }, [p.lots]);
  const secOf = (s: string) => meta[s]?.sector || `${s} (not classified)`;
  const sizeOf = (s: string) => { const l = lines.find((x) => x.symbol === s), cap = isReady(l?.ov) ? l!.ov.marketCapCr : null;   // FinLit's rupee bands on the company's own market value
    const peer = p.peerOf?.(s)?.size; if (peer) return peer;
    const band = cap != null ? capBucket(cap)?.short : undefined; if (band) return band;
    return meta[s] && meta[s].size !== "U" ? SIZE_WORD[meta[s].size].replace(" cap", "") : null; };
  const priceOf = (l: Line) => (isReady(l.ov) ? l.ov.price : null);
  const valueOf = (l: Line): number | null => { const qn = p.qtyOf(l.symbol), pr = isReady(l.ov) ? l.ov.price : null; return qn && pr ? qn * pr : null; };
  const indOf = (l: Line): string | null => (isReady(l.ov) ? l.ov.industry : null) || meta[l.symbol]?.sector || null;
  const levelOf = (l: Line) => { const ind = isReady(l.ov) ? l.ov.industry : null, x = nseLevels(ind); return x ? x[level] : `${LEVEL_WORD[level]} not given`; };

  // every heading sorts both ways: the model's columns, and Share, Size, Qty and Value (task #183)
  const extra: Record<string, (l: Line) => number | string | null> = { share: (l) => sortLabel({ symbol: l.symbol, name: l.name || (isReady(l.ov) ? l.ov.name : null) || meta[l.symbol]?.name }), size: (l) => (sizeOf(l.symbol) ? SIZE_ORDER[sizeOf(l.symbol) as string] : null), qty: (l) => p.qtyOf(l.symbol), value: valueOf,
    ...(p.lots ? { avg: (l: Line) => holdingFigs(p.lots!, l.symbol).a?.avg ?? null, invested: (l: Line) => holdingFigs(p.lots!, l.symbol).a?.invested ?? null,
      now: (l: Line) => holdingFigs(p.lots!, l.symbol).now, gain: (l: Line) => holdingFigs(p.lots!, l.symbol).gain, gainPct: (l: Line) => holdingFigs(p.lots!, l.symbol).gainPct,
      qty: (l: Line) => holdingFigs(p.lots!, l.symbol).a?.qty ?? null, price: (l: Line) => priceOf(l), change: (l: Line) => (isReady(l.ov) ? l.ov.changePct : null) } : {}), rest: (l) => rest[l.symbol] ?? null };
  const techOf = (l: Line) => (isReady(l.ov) ? trendReading(l.ov.prism?.shortTerm?.score, l.ov.prism?.longTerm?.score) : null);
  // task #388 (developer file 38, A3): Short term and Long term sort by their scores like the Prism column, high to low first
  const kindOf = (id: string): SortKind => (id === "share" || id === "yearEnd" || id === "basis" ? "text" : id === "size" ? { rank: ["Large", "Mid", "Small", "Micro"] } : id === "peer" ? { rank: "peer" } : "num");
  const getOf = (id: string): ((l: Line) => string | number | null | undefined) => {
    if (extra[id]) return extra[id];
    if (id === "peer") return (l) => { const pk = p.peerOf?.(l.symbol)?.peer; return pk ? PEER_WORD[pk.label] : p.peerOf?.(l.symbol) ? "Not compared" : null; };
    const c = allCols.find((x) => x.id === id);
    return (l) => (c?.sort && isReady(l.ov) ? (c.sort(l.ov) as string | number | null) : null);
  };
  const sorted = (ls: Line[]): Line[] => { if (!sortId) return ls; const col: SortCol<Line> = { kind: kindOf(sortId), get: getOf(sortId) }; return sortRows(ls, col, dir); };
  const clickSort = (id: string) => setSrt((cur) => nextSort(cur, id, kindOf(id)));
  const wordOf = (l: Line) => wordKey(scoreOf(l.ov, model).word) ?? "Not scored";
  const counts = new Map<string, number>(); lines.forEach((l) => counts.set(wordOf(l), (counts.get(wordOf(l)) ?? 0) + 1));
  const getters: Getters = {
    prism: (sym) => { const l = lines.find((x) => x.symbol === sym); return l ? wordOf(l) : "Not scored"; },
    size: (sym) => sizeOf(sym) ?? "Not known",
    trend: (sym) => { const l = lines.find((x) => x.symbol === sym), st = isReady(l?.ov) ? l!.ov.prism?.shortTerm?.score ?? null : null, lt = isReady(l?.ov) ? l!.ov.prism?.longTerm?.score ?? null : null;
      const r = trendReading(st, lt); if (!r && trendSide(lt) == null && trendSide(st) == null) return trendWord(null);
      return [r ? `Both trends: ${r}` : "", trendSide(lt) != null ? `Long term: ${SIDE_WORD[trendSide(lt)!]}` : "", trendSide(st) != null ? `Short term: ${SIDE_WORD[trendSide(st)!]}` : ""].filter(Boolean); },
    peers: (sym) => { const pk = p.peerOf?.(sym)?.peer; return pk ? PEER_WORD[pk.label] : "Not compared"; },
    buys: (sym) => ((p.lots && aggOf(p.lots.holdings, sym, p.lots.cur)?.nBuys) ? "With buys" : "No buys yet"),
  };
  const held = useMemo(() => { const x = new Set(lines.map(techOf).filter(Boolean)); return TREND_READINGS.filter((r) => x.has(r)); }, [lines]);   // eslint-disable-line react-hooks/exhaustive-deps
  const defs = useMemo(() => filterDefs("Prism", BAND_FILTERS.prism, held), [held]);   // FinLit Prism is the only company score (task #283)
  const shown = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const keep = p.editSell ? new Set(applyFilters(lines.map((l) => l.symbol), picks, getters)) : null;
    return sorted(lines.filter((l) => (keep ? keep.has(l.symbol) : band == null || wordOf(l) === band) && (!p.theme || p.theme.has(l.symbol)) && (!needle || [l.symbol, l.name || "", secOf(l.symbol)].join(" ").toLowerCase().includes(needle))));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lines, q, band, picks, sortId, dir, model, meta, cols, p.lots, p.theme, p.peerOf]);

  const head = (c: { id: string; label: string; hint?: string; sortable?: boolean; num?: boolean; cls?: string; extra?: ReactNode }) => (
    <th key={c.id} scope="col" className={[c.num ? "r" : "", c.cls ?? ""].join(" ").trim() || undefined} aria-sort={sortId === c.id ? (dir === 1 ? "ascending" : "descending") : "none"} title={c.hint}>
      {c.sortable === false ? c.label : <button type="button" className="pfx-sort" onClick={() => clickSort(c.id)}>{twoLines(c.label)}<i aria-hidden="true">{sortId === c.id ? (dir === 1 ? "▲" : "▼") : ""}</i></button>}
      {c.extra}
    </th>);

  const firstPart = cols.find((c) => c.id.startsWith("p_") || c.id.startsWith("f_"))?.id, firstTech = cols.find((c) => c.id.startsWith("t_") || c.id === "f_technical")?.id;
  // task #274 (pack change 12): a divider also runs through the body at Prism (the price group's divider is the holding columns' own)
  const groupCls = (id: string) => (ov && id === firstPart ? "eq-div" : ov && id === firstTech ? "eq-div2" : ov && p.editSell && id === "score" ? "eq-divp" : "");
  const cell = (h: Ready, c: Col): ReactNode => {
    const g = groupCls(c.id);
    // task #388 (developer file 38, T3): in the holding groups, Latest price and Today carry their group's classes like Value now, so the blue line and
    // tint of WHAT IT IS WORTH NOW run from the heading to the last row (and the Columns menu hides them with their headings)
    const inWorth = ov && !!p.lots;
    if (c.id === "price") return <td key={c.id} className={inWorth ? "r x-c2 x-gs cg-h" : "r"} data-p1-keep="">{h.price == null ? <Dash why="No price in the stored report." /> : priceText(h.price)}</td>;
    if (c.id === "change") return <td key={c.id} className={inWorth ? "r x-c2 cg-h" : "r"}>{h.changePct == null ? <Dash why="No change in the stored report." /> : <span className={h.changePct > 0 ? "pfx-up" : h.changePct < 0 ? "pfx-down" : ""}>{changeText(h.changePct)}</span>}</td>;
    if (c.id === "cap") return <td key={c.id} className="r">{h.marketCapCr == null ? <Dash why="No market cap in the stored report." /> : `₹${money(h.marketCapCr)} Cr`}</td>;
    if (c.id === "score") { const v = scoreOf(h, model).value; return <td key={c.id} className={("c " + groupCls(c.id)).trim()}><span className="eq-ps"><Chip v={v} big why={scoreWhy(h, model) || undefined} />{v != null && <small className={"eq-pw " + (v >= 70 ? "hi" : v >= 50 ? "mid" : "lo")}>{prismBandWord(v, h.prism?.label)}</small>}</span></td>; }
    if (c.id.startsWith("p_")) { const k = c.id.slice(2), d = parts.find((x) => x.id === k); return <td key={c.id} className={("c " + g).trim()}><PartChip v={d?.get(h)} why={`${c.label}: not scored for this company`} /></td>; }
    if (ov && c.id.startsWith("t_")) return <td key={c.id} className={("c eq-tvx " + g).trim()}><TechChip t={h.prism?.[c.id.slice(2) as "shortTerm" | "longTerm"]} /></td>;
    if (c.id.startsWith("t_")) return <td key={c.id} className={g || undefined}><TrendCell t={h.prism?.[c.id.slice(2) as "shortTerm" | "longTerm"]} /></td>;
    if (c.id === "yearEnd") { const st = h.financials[period]; return <td key={c.id}>{st.periodEnd ? monthYear(st.periodEnd) : <Dash why={blankWhy(h, "revenue", period) || "No statement is stored yet."} />}</td>; }
    if (c.id === "basis") return <td key={c.id}>{h.basis ? BASIS_WORD[h.basis] : <Dash why="The report does not say which statement it used." />}</td>;
    if (c.id in h.ratios) { const f = h.ratios[c.id as keyof Ready["ratios"]]; return <td key={c.id} className="r">{f.value == null ? <Dash why={f.why || "Not available."} /> : <span title={f.period || undefined}>{dash(f.value, 2)}</span>}</td>; }
    const st = h.financials[period][c.id as "revenue"];
    return <td key={c.id} className="r">{st?.value == null ? <Dash why={blankWhy(h, c.id, period) || "Not available."} /> : c.id === "tax_ratio" ? dash(st.value, 1) : money(st.value, c.id === "eps" ? 2 : 0)}</td>;
  };

  const row = (l: Line, indent = false): ReactNode => (<FragmentRows key={l.symbol}>{shareRow(l, indent)}
    {ov && p.lots && !p.editSell && p.lots.open.has(l.symbol) && <LotRows p={p.lots} symbol={l.symbol} lead={2} rest={nCols - 2 - HOLD_COLS} />}</FragmentRows>);
  const shareRow = (l: Line, indent = false): ReactNode => {
    const h = l.ov, m = meta[l.symbol], pk = p.peerOf?.(l.symbol);
    const name = l.name || (isReady(h) ? h.name : "") || m?.name || "";
    const weak = ov && scoreOf(h, model).band === "lo";
    return (
      <tr key={l.symbol} data-sym={l.symbol} className={[indent ? "ind" : "", weak ? "eq-weakrow" : ""].join(" ").trim() || undefined}>
        {p.editSell ? <td className="pfx-name pfs-name fp-l"><div className="pfs-cell"><CoLogo symbol={l.symbol} name={name} size={26} />
          {/* task #274 (pack change 8): symbol bold (BSE-only: the name), the full name on one line (BSE-only: its code), then Edit | Sell; every row one height */}
          <div className="pfs-t"><span className="pfs-l1"><Link to={`/stocks/${l.symbol}`} className="pfs-sym" title={[coTitle({ symbol: l.symbol, name }), letter.has(l.symbol) ? `group ${letter.get(l.symbol)}` : ""].filter(Boolean).map(afterDot).join(" · ")}>{titleOf({ symbol: l.symbol, name })}</Link>
            <span className="pfs-full" title={isBseCode(l.symbol) ? undefined : nameCase(name)}>{isBseCode(l.symbol) ? `BSE ${l.symbol}` : nameCase(name) || l.symbol}</span></span>
            {/* task #388 (file 36, change 5): "3 accounts ▾" opens By account; a share in one account shows nothing */}
            {ov && <span className="pfs-tags"><span className="pfs-indn" title={indOf(l) ?? undefined}>{indOf(l) ?? (isReady(h) ? <Dash why="No industry in the stored report." /> : <span className="faint">Loading…</span>)}</span>
              {sizeOf(l.symbol) ? <span className={"pfs-size pfs-sz-" + (sizeOf(l.symbol) as string).toLowerCase()}>{sizeOf(l.symbol)}</span> : <small className="pfs-nk">Size not known</small>}{p.themePill?.(l.symbol)}</span>}
            {/* task #660 (03-1, 03-d2): the symbol and the full name share line 1, Industry · Size is line 2; the accounts and a new filing's chip share one
                line when there are any; Edit | Record a sale moved into the ⋯ menu, so a row is ~56 px (was 103-109) */}
            {ov && p.lots && (accountList(p.lots, l.symbol).length > 1 || p.chip?.(l.symbol)) && <span className="pfs-acts">{accountList(p.lots, l.symbol).length > 1 && <AccountsButton list={accountList(p.lots, l.symbol)} />}{p.chip?.(l.symbol)}</span>}</div>
            {p.lots && <RowMenu symbol={l.symbol} acts={{ onEdit: () => p.editSell!.onEdit(l.symbol), onSell: () => p.editSell!.onSell(l.symbol), onRemove: p.editSell.onRemove && (() => p.editSell!.onRemove!(l.symbol)), canSell: canSellOf(p.lots, l.symbol) }} />}</div></td>
          : <td className="pfx-name fp-l"><span className="x-nl"><Link to={`/stocks/${l.symbol}`} className="pfx-co"><CoLogo symbol={l.symbol} size={22} inline /><b title={coTitle({ symbol: l.symbol, name })}>{titleOf({ symbol: l.symbol, name })}</b></Link>{letter.has(l.symbol) && <span className="pfx-letter sm" title={`Group ${letter.get(l.symbol)}`}>{letter.get(l.symbol)}</span>}{ov && p.lots && <LotToggle p={p.lots} symbol={l.symbol} />}</span><small>{subLine({ symbol: l.symbol, name }, pk ? (pk.industry ?? name) : isBseCode(l.symbol) ? ((isReady(h) ? h.industry : null) ?? name) : name)}</small></td>}
        {ov && !p.editSell && <td>{sizeOf(l.symbol) ?? MINUS}</td>}
        {ov && (p.lots ? <HoldingRowCells p={p.lots} symbol={l.symbol} priceCell={isReady(h) ? cell(h, PRICE_COL) : <td className="x-c2 x-gs cg-h" />} changeCell={isReady(h) ? cell(h, CHANGE_COL) : <td className="x-c2 cg-h" />} />
          : <><td className="r x-qty"><input type="number" inputMode="decimal" min="0" step="any" placeholder="Qty" aria-label={`Quantity of ${l.symbol} you own`} defaultValue={p.qtyOf(l.symbol) ?? ""}
          onChange={(e) => { const n = Number(e.target.value); p.onQty(l.symbol, e.target.value.trim() !== "" && Number.isFinite(n) && n > 0 && n <= 1_000_000_000 ? n : null); }} /></td>
          <td className="r x-val">{valueOf(l) == null ? MINUS : "₹" + Math.round(valueOf(l)!).toLocaleString("en-IN")}</td></>)}
        {isReady(h) ? cols.map((c) => cell(h, c)) : <td colSpan={cols.length} className="pfx-wait cg-s">{h ? (h.status === "preparing" && p.state !== "ready" ? "Preparing… " + h.reason : "Not scored yet: " + (h.status === "preparing" ? "its report is not built yet." : h.reason)) : p.state === "error" ? "Not loaded." : p.state === "ready" ? "Not scored yet: report not built." : "Loading…"}</td>}
        {ov && p.peerOf && <td className="eq-vp eq-div2">{pk?.peer ? <>{p.editSell ? <span className={"dsh-pl " + pk.peer.label} title={pk.peer.raw && pk.peer.raw !== pk.peer.label ? `* May become ${PEER_WORD[pk.peer.raw]} next week` : undefined}>{PEER_WORD[pk.peer.label]}{pk.peer.raw && pk.peer.raw !== pk.peer.label ? "*" : ""}</span>
            : <span className={"dsh-pl " + pk.peer.label}>{PEER_WORD[pk.peer.label]}</span>}<small>{pk.peer.rank} of {pk.peer.of} peers</small>{!p.editSell && pk.peer.raw && pk.peer.raw !== pk.peer.label && <small className="eq-next">may become {PEER_WORD[pk.peer.raw]} next week</small>}</>
          : pk ? <><span className="dsh-pl in_line">Not compared</span><small>{pk.notCompared ? pk.notCompared.charAt(0).toUpperCase() + pk.notCompared.slice(1) : ""}</small></> : MINUS}</td>}
        {ov && <td className="r">{rest[l.symbol] != null ? <span className="eq-mwr">{short2(rest[l.symbol])}<small>{corrWord(rest[l.symbol])}</small></span> : <Dash why={page?.short_history.includes(l.symbol) ? "Under a year of weekly prices, so it is left out of the co-movement figures." : "Not available until the figures are ready."} />}</td>}
        {!p.editSell && <td className="r pfx-act">{p.actions(l.symbol)}</td>}
      </tr>);
  };

  // By sector (Macro sector · Sector · Industry, NSE's names) and By company size: group rows that fold (task #183)
  const idx = useMemo(() => new Map((page?.order ?? []).map((s, k) => [s, k])), [page]);
  const together = (ms: Line[]) => { const ks = ms.map((l) => idx.get(l.symbol)).filter((k): k is number => k != null); if (!page || ks.length < 2) return null;
    let t = 0, n = 0; for (let a = 0; a < ks.length; a++) for (let b = a + 1; b < ks.length; b++) { t += page.corr[ks[a]][ks[b]]; n++; } return n ? t / n : null; };
  const groups = useMemo(() => {
    if (tab !== "sector" && tab !== "size") return [];
    const key = (l: Line) => (tab === "size" ? (sizeOf(l.symbol) ?? "Size not known") : levelOf(l));
    const m = new Map<string, Line[]>(); shown.forEach((l) => { const k = key(l); m.set(k, [...(m.get(k) ?? []), l]); });
    const order = tab === "size" ? (k: string) => SIZE_ORDER[k] ?? 9 : () => 0;
    return [...m].map(([g, ms]) => ({ g, ms })).sort((a, b) => order(a.g) - order(b.g) || b.ms.length - a.ms.length || a.g.localeCompare(b.g));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, shown, level, meta]);
  const filtering = q.trim() !== "" || band != null || Object.values(picks).some((v) => v?.length);
  const capped = capRows(shown, CAP_SHARES, capOpen);
  const isOpen = (g: string) => filtering || openSet.has(g);
  const toggle = (g: string) => setOpenSet((c) => { const n = new Set(c); if (n.has(g)) n.delete(g); else n.add(g); return n; });
  const lead = ov ? (p.lots ? nameCols + HOLD_COLS : nameCols + 2) : 1;
  const nCols = lead + cols.length + (ov ? 1 + (p.peerOf ? 1 : 0) : 0) + (p.editSell ? 0 : 1);

  const avgOf = (ls: Line[], c: Col) => (c.id === "score" ? mean(ls.map((l) => scoreOf(l.ov, model).value)) : c.id.startsWith("p_") ? mean(ls.map((l) => (isReady(l.ov) ? parts.find((d) => d.id === c.id.slice(2))?.get(l.ov) : null))) : undefined);
  const restAvg = (ls: Line[]) => mean(ls.map((l) => rest[l.symbol]));
  const foot = (ls: Line[], label: string) => (
    <tr className="pfx-avg"><th scope="row" colSpan={ov ? (p.lots ? (colsMode === "s" ? 2 : 2 + HOLD_COLS) : 3) : 1}>{label}</th>
      {ov && !p.lots && (() => { const t = ls.reduce((a, l) => a + (valueOf(l) ?? 0), 0); return <td className="r x-val x-total">{t > 0 ? "₹" + Math.round(t).toLocaleString("en-IN") : MINUS}</td>; })()}
      {cols.map((c) => { const v = avgOf(ls, c); return <td key={c.id} className={(c.id === "score" || c.id.startsWith("p_") ? "c " : "") + groupCls(c.id)}>{v == null ? "" : <Chip v={v} big={c.id === "score"} />}</td>; })}
      {ov && p.peerOf && <td className="eq-div2" />}{ov && <td className="r">{restAvg(ls) == null ? "" : short2(restAvg(ls)!)}</td>}{!p.editSell && <td />}</tr>);
  const nParts = cols.filter((c) => c.id.startsWith("p_") || (c.id.startsWith("f_") && c.id !== "f_technical")).length, nTech = cols.filter((c) => c.id.startsWith("t_") || c.id === "f_technical").length;
  const band1 = ov && (<tr className="eq-band" aria-hidden="true">{p.lots ? <><th colSpan={nameCols} /><GroupBand /></> : <th colSpan={lead + cols.filter((c) => c.id === "price" || c.id === "change").length} />}
    {/* task #388 (developer file 38, T4/F4): the Prism group heading carries the same 3px line as its columns (eq-divp), so the line no longer breaks */}
    {model === "prism" && <><th colSpan={1 + nParts} scope="colgroup" className={"c cg-s eq-gpr" + (p.editSell ? " eq-divp" : "")}>{foldable && !nParts ? "FinLit Prism" : "FinLit Prism · Fundamental score"}<Info about="FinLit Prism" text="FinLit Prism is the fundamental score, 0 to 100, from four parts read from the company's own figures: G&P (growth and profitability), valuation, quality and risk. The trends are not part of it." how={PRISM_READ} /></th>
      <th colSpan={nTech} scope="colgroup" className="eq-div2 cg-s eq-gtv">Technical view<Info about="Technical view" text={TECH_VIEW_TIP} how={bandLegend()} /></th></>}
    {/* #660 03-2: the Actions column is only drawn without editSell, so it only counts then */}
    <th colSpan={(p.peerOf ? 1 : 0) + 1 + (p.editSell ? 0 : 1)} className="eq-div2 cg-s">Against peers</th></tr>);
  const th = (<tr>{head({ id: "share", label: "Share", cls: "fp-l", extra: ov && p.editSell ? <button type="button" className="pfx-sort pfs-indh" onClick={() => clickSort("size")}>Industry · Size<i aria-hidden="true">{sortId === "size" ? (dir === 1 ? "▲" : "▼") : ""}</i></button> : undefined })}
    {ov && !p.editSell && head({ id: "size", label: "Size" })}
    {ov && !p.lots && head({ id: "qty", label: "Qty", num: true })}
    {ov && p.lots && <HoldingHeads sortHead={(id, label, cls) => head({ id, label, num: true, cls })} today="Today" />}
    {ov && !p.lots && head({ id: "value", label: "Value", num: true })}
    {cols.map((c) => head({ id: c.id, cls: ((ov && c.id.startsWith("t_") ? "c " : "") + groupCls(c.id)).trim(), label: ov && (c.id.startsWith("p_") || c.id.startsWith("f_")) ? (model === "finlit" ? c.label : parts.find((d) => d.id === c.id.slice(2))?.short ?? c.label) : c.id === "score" ? "Prism" : c.id === "t_shortTerm" ? "Short term" : c.id === "t_longTerm" ? "Long term" : c.id === "change" ? "Today" : c.label.replace(/ \(.*\)$/, ""), hint: c.hint ? `${c.label}. ${c.hint}` : c.label, num: c.num && !c.id.startsWith("t_"),
      extra: foldable && c.id === "score" ? <button type="button" className="fl-from fl-fold" aria-expanded={pillars} onClick={() => setPillars(!pillars)}>{pillars ? <>hide the 4 pillars <span aria-hidden="true">←</span></> : <>from the 4 pillars <span aria-hidden="true">→</span></>}</button> : undefined }))}
    {ov && p.peerOf && head({ id: "peer", label: "Vs its peers", cls: "eq-div2", extra: <Info about="Vs its peers" text="The share price over the last 12 months against similar companies and the sector index, with its place among them." how="Leader: among the strongest and ahead of the index. In line: in between. Laggard: among the weakest and behind it. It describes the past, not the future." /> })}
    {ov && head({ id: "rest", label: "Moves with rest", hint: "A share's average correlation with the other shares in the list", num: true, extra: <Info about="Moves with rest" text={restTip(togetherWindow(page?.weeks))} how={REST_HOW} /> })}{!p.editSell && <th scope="col"><span className="sr-only">Actions</span></th>}</tr>);
  const sizeCards = tab === "size" && (<div className="eq-sizecards">{SIZE_SHORTS.map((k) => { const ms = lines.filter((l) => sizeOf(l.symbol) === k), a = mean(ms.map((l) => scoreOf(l.ov, model).value)); return (
    <div key={k} className="eq-sizecard"><p className="eq-k">{k} cap</p><p className="eq-v">{plural(ms.length, "share")}</p><p className="eq-x">{lines.length ? `${Math.round((ms.length / lines.length) * 100)}% of the list` : ""}{a != null ? ` · Average Prism ${Math.round(a)}` : ""}</p></div>); })}</div>);

  const levelChips = <div className="pfx-chipsrow" role="group" aria-label="Group by">{(["macro", "sector", "industry"] as const).map((k) => <button key={k} type="button" className={"pfx-pillbtn" + (level === k ? " on" : "")} aria-pressed={level === k} onClick={() => setLevel(k)}>{LEVEL_WORD[k]} · {new Set(lines.map((l) => { const x = nseLevels(isReady(l.ov) ? l.ov.industry : null); return x ? x[k] : null; }).filter(Boolean)).size}</button>)}</div>;
  const periodChips = <div className="pfx-chipsrow" role="group" aria-label="Period shown">{([["year", "Latest year"], ["quarter", "Latest quarter"]] as const).map(([k, l]) => <button key={k} type="button" className={"pfx-pillbtn" + (period === k ? " on" : "")} aria-pressed={period === k} onClick={() => p.onPeriod(k)}>{l}</button>)}</div>;
  // task #660 (03-ph2): on a phone every view is a list of cards, as Overview already is (the tables were 1,114-1,386 px wide in a 313 px box). By sector
  // and By company size: the cards under their group's name; Ratios and Financials: each share with its figures (the same text as the table's cells).
  const phoneOn = !!(p.lots && p.editSell);
  const figOf = (l: Line, c: Col): ReactNode => (isReady(l.ov) ? ((cell(l.ov, c) as ReactElement<{ children?: ReactNode }>).props.children ?? MINUS) : MINUS);
  const scoreColP = cols.find((c) => c.id === "score");
  const figCols = cols.filter((c) => c.id !== "score" && c.id !== "price" && c.id !== "change" && c.id !== "cap" && c.id !== "yearEnd" && c.id !== "basis").slice(0, 5);
  const pcard = (l: Line) => { const name = l.name || (isReady(l.ov) ? l.ov.name : "") || meta[l.symbol]?.name || "", f = holdingFigs(p.lots!, l.symbol);
    const figs: [string, ReactNode][] = ov ? [["Value now", f.now == null ? MINUS : rupees(f.now)], ["Gain or loss", f.gain == null ? MINUS : <>{rupeesSigned(f.gain)} · <Pct v={f.gainPct} /></>]]
      : figCols.map((c) => [c.label.replace(/ \(.*\)$/, ""), figOf(l, c)]);
    if (scoreColP) figs.unshift([model === "prism" ? "Prism" : scoreColP.label, figOf(l, scoreColP)]);
    return <li key={l.symbol} className="eqp-c"><div className="eqp-ch"><Link to={`/stocks/${encodeURIComponent(l.symbol)}`} className="eqp-sym">{titleOf({ symbol: l.symbol, name })}</Link>
      <small className="eqp-nm">{isBseCode(l.symbol) ? `BSE ${l.symbol}` : nameCase(name) || l.symbol}</small>
      {tab === "financials" && isReady(l.ov) && <small className="eqp-q">{figOf(l, { id: "yearEnd" } as Col)}</small>}</div>
      <dl className="eqp-cf">{figs.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></li>; };
  const phoneViews = phoneOn && tab !== "overview" && <div className="eqp eqp-views" id="eqp-views">
    {tab === "sector" && levelChips}{tab === "financials" && periodChips}
    {!shown.length ? <p className="pfx-empty">{lines.length ? "No share matches these filters." : "No shares yet."}</p>
    : tab === "sector" || tab === "size" ? groups.map(({ g, ms }) => <section key={g} className="eqp-grp" aria-label={g}><h3 className="eqp-gh"><b>{g}</b><span>{plural(ms.length, "share")}</span></h3>
        <ul className="eqp-list">{ms.map(pcard)}</ul></section>)
    : <><ul className="eqp-list" aria-label={`${TABS.find((t) => t.id === tab)?.label} of your shares`}>{capRows(shown, CAP_PHONE_LIST, capOpen).shown.map(pcard)}</ul>
      {capRows(shown, CAP_PHONE_LIST, capOpen).capped && <ShowAll n={shown.length} open={capOpen} onToggle={() => setCapOpen(!capOpen)} controls="eqp-views" />}</>}
  </div>;

  return (
    <section className={"pfx-card pfx-wide" + (full ? " eqs-full" : "")} id="pf-shares" aria-labelledby="pfx-sh" {...(full ? { role: "dialog", "aria-modal": true } : {})} onScroll={full ? () => window.dispatchEvent(new Event("scroll")) : undefined}>
      {full && <button type="button" className="eqs-fullx" onClick={() => setFull(false)}>Close <span aria-hidden="true">×</span></button>}
      <div className="pfx-h pfx-h-shares"><div><h2 id="pfx-sh">Your shares{p.editSell && <Info about="Your shares" text="Every share in the portfolio you picked: what you paid, what it is worth now, its FinLit Prism and both trends." how="Click a column heading to sort; the filters and Columns menu sit in the row above the table." />}</h2>{p.peerOf && <p className="sp-sub">{p.editSell ? <>{countOf(lines.length, "share")} · Up to {p.limit.toLocaleString("en-IN")} on your plan<DeskOnly> · Click a column heading to sort</DeskOnly></> : <>{plural(lines.length, "share")} · Limit {p.limit}. Click a heading to sort.</>}</p>}</div>
        <div className="pfx-tabs" role="tablist" aria-label="Portfolio views">{TABS.map((t, i) => (
          <button key={t.id} type="button" role="tab" id={`pf-tab-${t.id}`} aria-selected={tab === t.id} aria-controls="pf-panel" tabIndex={tab === t.id ? 0 : -1} className={"pfx-pillbtn" + (tab === t.id ? " on" : "")} onClick={() => p.onTab(t.id)}
            onKeyDown={(e) => { const to = nextTab(TABS[i].id, e.key); if (to) { e.preventDefault(); p.onTab(to); document.getElementById(`pf-tab-${to}`)?.focus(); } }}>{t.label}</button>))}</div></div>
      {p.cards}
      {sizeCards}
      <div ref={toolsRef} className={"pfx-tools" + (p.editSell ? " pfh" + (stuck ? " stuck sw-host x-sw-on" : "") : "")}>
        {/* task #542 (item 30): one sticky bar. While this row is stuck the section bar steps up, and the row starts with the portfolio switcher and views */}
        {p.editSell && stuck && !full && p.stuckLead}
        {p.editSell && stuck && <label className="pfh-tab"><span className="sr-only">Table</span><select value={tab} onChange={(e) => p.onTab(e.target.value as Tab)}>{TABS.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}</select></label>}
        {p.editSell && stuck && !q && !findOpen ? <button type="button" className="pfh-mag" aria-label="Find a share in your list" onClick={() => { setFindOpen(true); setTimeout(() => findRef.current?.focus(), 0); }}><Icon name="search" /></button>
        : p.editSell ? <label className="pfh-find"><Icon name="search" />
          <input ref={findRef} type="search" value={q} onChange={(e) => setQ(e.target.value)} onBlur={() => setFindOpen(false)} placeholder="Find a share in your list" aria-label="Find a share in your list" /></label>
          : <input className="pfx-search" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a share in your list" aria-label="Find a share in your list" />}
        {p.editSell && !stuck && <span className="pfh-div" aria-hidden="true" />}
        {p.editSell ? <FilterRow defs={defs} symbols={lines.map((l) => l.symbol)} picks={picks} get={getters} onChange={setPicks} />
          : model === "prism" && <div className="pfx-chipsrow" role="group" aria-label="Filter by Prism band">
          <button type="button" className={"pfx-pillbtn" + (band == null ? " on" : "")} aria-pressed={band == null} onClick={() => setBand(null)}>All {lines.length}</button>
          {[...BAND_FILTERS[model], "Not scored"].filter((w) => counts.get(w)).map((w) => <button key={w} type="button" className={"pfx-pillbtn" + (band === w ? " on" : "")} aria-pressed={band === w} onClick={() => setBand(band === w ? null : w)}>{w} {counts.get(w)}</button>)}</div>}
        {tab === "sector" && levelChips}
        {tab === "financials" && periodChips}
        {(tab === "sector" || tab === "size") && <div className="pfx-chipsrow"><button type="button" className="pfx-link" onClick={() => setOpenSet(new Set(groups.map((g) => g.g)))}>Open all</button><button type="button" className="pfx-link" onClick={() => setOpenSet(new Set())}>Close all</button></div>}
        {ov && p.lots && p.editSell && <label className={"pfh-cols" + (colsMode !== "all" ? " on" : "")}><span className="sr-only">Columns</span>
          <select value={colsMode} onChange={(e) => setColsMode(e.target.value as typeof colsMode)}><option value="all">All columns</option><option value="h">Your holding</option><option value="s">Scores</option></select></label>}
        {ov && p.lots && !p.editSell && <div className="x-cols" role="group" aria-label="Columns"><span>Columns:</span>{([["all", "Everything"], ["h", "Your holding"], ["s", "Scores"]] as const).map(([k, l]) =>
          <button key={k} type="button" aria-pressed={colsMode === k} onClick={() => setColsMode(k)}>{l}</button>)}</div>}
        <span className="pfx-note pfx-count">{shown.length !== lines.length ? `${shown.length} of ${countOf(lines.length, "share")}` : countOf(lines.length, "share")}{p.editSell ? ` · Up to ${p.limit.toLocaleString("en-IN")}` : ` · Limit ${p.limit}`}</span>
        {p.editSell && <button type="button" className="pfh-enl" aria-pressed={full} onClick={() => setFull(!full)}>{full ? "Close" : "Enlarge"}</button>}
      </div>
      {p.editSell && stuck && keep > 0 && <div className="pfh-keep" aria-hidden="true" style={{ height: keep }} />}
      {p.editSell && <FilterChips defs={defs} picks={picks} q={q} shown={shown.length} total={lines.length} onChange={setPicks} onClearQ={() => setQ("")} extra={p.theme ? { label: `Theme: ${p.theme.label}`, onClear: p.theme.onClear } : null} />}
      <ProviderMarks items={lines.map((l) => ({ symbol: l.symbol, name: isReady(l.ov) ? l.ov.name : null, mark: isReady(l.ov) ? l.ov.provider : undefined }))} />{/* task #923 */}
      {p.state === "error" && <p className="pfx-warn" role="alert">{p.errorText || "The scores could not be loaded."} <RetryButton retry={p.retry} /></p>}
      {tab === "overview" && p.lots && p.editSell && <PhoneList lines={shown} total={lines.length} lots={p.lots} peerOf={p.peerOf} model={model} rule={CAP_PHONE_LIST} onEdit={p.editSell.onEdit} onSell={p.editSell.onSell}
        accounts={(sym) => accountSplit(p.lots!, sym)} onRemove={p.editSell.onRemove} />}
      {phoneViews}
      <div id="pf-panel" role="tabpanel" aria-labelledby={`pf-tab-${tab}`} className={p.lots && p.editSell ? "eqs-wide" : undefined}>
        <HScroll label="table" pinBelow={p.editSell ? (full ? "#pf-shares .pfx-tools.pfh" : "#pf-shares .pfx-tools.pfh, .eqt-bar") : undefined} pinCells={!!p.editSell} barBottom={!!p.editSell} zoom={!p.editSell}><table className={"pfx-table t-" + tab + (ov && p.lots ? " x-grp" + (colsMode === "h" ? " only-h" : colsMode === "s" ? " only-s" : "") : "")}>
          <caption className="sr-only">{TABS.find((t) => t.id === tab)?.label} of your shares</caption>
          <thead>{band1}{th}</thead>
          <tbody>
            {tab !== "sector" && tab !== "size" && capped.shown.map((l) => row(l))}
            {tab !== "sector" && tab !== "size" && capped.capped && <tr className="eqs-capr"><td colSpan={nCols}><ShowAll n={shown.length} open={capOpen} onToggle={() => setCapOpen(!capOpen)} /></td></tr>}
            {groups.map(({ g, ms }) => { const open = isOpen(g), t = together(ms), a = mean(ms.map((l) => scoreOf(l.ov, model).value)), sub = p.lots && ov ? subtotal(p.lots, ms) : null;
              // task #388 (file 36, change 6): two lines, the name, then "4 shares · ▬ 27.6% of money"; moving together goes into the row's tooltip
              const two = !!(sub && p.editSell), tip = t != null ? `Moves together ${corrWord(t)} (${t < 0 ? MINUS : ""}${Math.abs(t).toFixed(2)})` : undefined;
              const btn = <button type="button" aria-expanded={open} onClick={() => toggle(g)} title={two ? [g, tip].filter(Boolean).map(afterDot).join(" · ") : undefined}>
                  <span className="car" aria-hidden="true">{open ? "▾" : "▸"}</span>{tab === "sector" && <i className="pfx-dot" style={{ background: colors[g] }} aria-hidden="true" />}<b>{g}</b> <span className="n">{plural(ms.length, "share")}</span>
                  {two ? <span className="m">{sub!.share != null ? <span className="eq8-gm"><i className="eq8-gbar" aria-hidden="true"><b style={{ width: `${Math.max(0, Math.min(100, sub!.share))}%` }} /></i>{sub!.share.toFixed(1)}% of money</span> : `${Math.round((ms.length / Math.max(1, lines.length)) * 100)}% of the list`}</span>
                  : <span className="m">{sub && sub.share != null ? `${sub.share.toFixed(1)}% of the money, ${ms.length} of ${countOf(lines.length, "share")}` : `${Math.round((ms.length / Math.max(1, lines.length)) * 100)}% of the list`}{t != null ? ` · Move together ${short2(t)} (${corrWord(t)})` : ""}</span>}
                  {!sub && <span className="a">{a != null && <Chip v={a} big />}</span>}</button>;
              return (
              <FragmentRows key={g}>
                {sub ? <tr className={"pfx-secrow eqs-sub" + (open ? " open" : "")}><td colSpan={nameCols} className="pfx-name">{btn}{!p.editSell && sub.share != null && <span className="eqs-subbar" aria-hidden="true"><i style={{ width: `${Math.min(100, sub.share)}%` }} /></span>}</td>
                  <td className="x-c1 x-gs cg-h" /><td className="x-c1 cg-h" /><td className="r x-c1 cg-h">{sub.invested == null ? "" : rupees(sub.invested)}</td>
                  <td className="x-c2 x-gs cg-h" /><td className="x-c2 cg-h" /><td className="r x-c2 cg-h">{sub.now == null ? "" : rupees(sub.now)}</td>
                  <td className={"r x-c3 x-gs cg-h"}>{sub.gain == null ? "" : <b className={sub.gain > 0.5 ? "x-up" : sub.gain < -0.5 ? "x-dn" : ""}>{rupeesSigned(sub.gain)}</b>}</td>
                  <td className="r x-c3 cg-h">{sub.gainPct == null ? "" : <Pct v={sub.gainPct} />}</td>
                  {cols.map((c) => <td key={c.id} className={(c.id === "score" ? "c " : "") + groupCls(c.id)}>{c.id === "score" && a != null ? <Chip v={a} big /> : null}</td>)}
                  {ov && p.peerOf && <td className="eq-div2" />}{ov && <td />}{!p.editSell && <td />}</tr>
                : <tr className="pfx-secrow"><td colSpan={nCols}>{btn}</td></tr>}
                {open && ms.map((l) => row(l, true))}
              </FragmentRows>); })}
            {!shown.length && <tr><td colSpan={nCols} className="pfx-empty">{lines.length ? <>No share matches {p.editSell ? "these filters" : "this filter"}.{p.editSell && <> <button type="button" className="pff-clear" onClick={() => { setPicks({}); setQ(""); }}>Clear filters</button></>}</> : "No shares yet."}</td></tr>}
          </tbody>
          {ov && shown.length > 0 && <tfoot>{p.lots && <TotalRow p={p.lots} symbols={shown.map((l) => l.symbol)} lead={nameCols} rest={nCols - nameCols - HOLD_COLS} />}{!p.editSell && foot(shown, "List average")}</tfoot>}
        </table></HScroll>
      </div>
      <p className="pfx-fine">{ov ? TABLE_FOOT : tab === "ratios" ? "These are the figures on each company's own page (the data provider's, with the period on hover). A dash says why on hover. Information only, not investment advice." : `The latest ${period === "year" ? "full year" : "quarter"} in each company's stored statements, in ₹ crore except EPS. Information only, not investment advice.`}</p>
      {p.state === "loading" && <Waiting className="pfx-fine" role="status" retry={p.retry}>Loading the scores…</Waiting>}
    </section>
  );
}
const FragmentRows = ({ children }: { children: ReactNode }) => <>{children}</>;

/** Task #388 (developer file 38, A3): a technical horizon read like the Prism cell: a score chip ("+57", "−22", "0") and its word, both from the
 *  company report header's own functions (fmtScore, ratingWord: bands 50 / 20 / −20 / −50), so the table and the report never disagree. The colour is
 *  the report's: green for an uptrend, orange sideways, red a downtrend. No score: a dash that says why. */
export const TECH_TONE_BAND: Record<TrendTone, "hi" | "mid" | "lo" | null> = { strongpos: "hi", pos: "hi", neutral: "mid", neg: "lo", strongneg: "lo", na: null };
export function techView(t: { score: number | null; word: string | null } | null | undefined): { score: string; word: string; band: "hi" | "mid" | "lo" } | null {
  if (!t || t.score == null || !Number.isFinite(t.score)) return null;
  const w = ratingWord(t.word, t.score), band = TECH_TONE_BAND[w.tone];
  return band ? { score: fmtScore(t.score), word: w.word, band } : null;
}
function TechChip({ t }: { t: { score: number | null; word: string | null } | null | undefined }) {
  const v = techView(t);
  if (!v) return <span className="pfx-sc na" title="Not calculated for this rating.">{MINUS}<span className="sr-only"> not calculated for this rating</span></span>;
  return <span className="eq-ps"><span className="pfx-sc big" style={{ background: `color-mix(in srgb, ${bandVar(v.band)} 18%, var(--s1))`, color: bandInk(v.band) }}>{v.score}</span><small className={"eq-pw " + v.band}>{v.word}</small></span>;
}

/** "30 in My portfolio · 20 in Upstox": how many of a share sit in each account, when it sits in two or more (All accounts only). */
/** Task #388 (change 5): each account that holds the share and its quantity, in All accounts with two or more accounts; empty otherwise. */
/** Task #660 (03-1): a sale can be recorded once the share has a quantity (the menu greys it out with "Add a buy first" otherwise). */
export const canSellOf = (p: LotsProps, symbol: string) => (aggOf(p.holdings, symbol, p.cur)?.qty ?? 0) > 0;
export function accountList(p: LotsProps, symbol: string): AccountQty[] {
  if (p.cur !== "all" || p.nPortfolios < 2) return [];
  const a = aggOf(p.holdings, symbol, "all");
  return (a?.ledgers ?? []).filter((l) => (l.qty ?? 0) > 0).map((l) => ({ name: p.pfName(l.pf), qty: l.qty as number }));
}
export function accountSplit(p: LotsProps, symbol: string): string | null {
  if (p.cur !== "all" || p.nPortfolios < 2) return null;
  const a = aggOf(p.holdings, symbol, "all");
  const xs = (a?.ledgers ?? []).filter((l) => (l.qty ?? 0) > 0);
  return xs.length > 1 ? xs.map((l) => `${(l.qty as number).toLocaleString("en-IN", { maximumFractionDigits: 4 })} in ${p.pfName(l.pf)}`).map(afterDot).join(" · ") : null;
}

/** A group's subtotal: what was paid, what it is worth now, the gain or loss and its share of the money (By sector, By company size). */
export function subtotal(p: LotsProps, ms: Line[]) {
  const fig = ms.map((l) => holdingFigs(p, l.symbol));
  const allNow = p.holdings.length ? [...new Set(p.holdings.map((h) => h.symbol))].map((s) => holdingFigs(p, s).now ?? 0).reduce((a, b) => a + b, 0) : 0;
  const nowOk = fig.every((f) => f.now != null), payOk = fig.every((f) => f.a?.invested != null && f.now != null);
  const now = nowOk ? fig.reduce((a, f) => a + (f.now ?? 0), 0) : null, invested = payOk ? fig.reduce((a, f) => a + (f.a!.invested ?? 0), 0) : null;
  const gain = now != null && invested != null ? now - invested : null;
  return { now, invested, gain, gainPct: gain != null && invested ? (gain / invested) * 100 : null, share: now != null && allNow > 0 ? (now / allNow) * 100 : null };
}

