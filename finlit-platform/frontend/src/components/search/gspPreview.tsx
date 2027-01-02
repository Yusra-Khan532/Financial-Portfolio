// Task #750: the preview card of the highlighted result (the right-hand pane on a wide screen, the details sheet on a phone), as the pack's
// reference draws it (pvStock, pvFund, pvEtf, pvIndex, pvNews, pvLearn). The company's price and day's change are the row's own (one price per
// row, pack 05 L-09); the rest of the company file loads only once a row has been highlighted for a moment (the panel passes `detail`).
import { useQuery } from "@tanstack/react-query";
import { apiGet, useSummary } from "../../lib/api";
import { etfGet, type EtfList } from "../../lib/etf";
import { dateIN } from "../../lib/format";
import { useScores, type ScoreItem } from "../../lib/mfScore";
import { NO_SCORE, alignOf, capBand, ratingKey, RATING_WORD, toneWord, type DocE, type EtfE, type FundE, type IndexE, type LearnE, type NewsE, type PageE, type StockE } from "../../lib/searchPanel";
import { PRISM_PARTS } from "../../lib/prismScores";
import {
  IconTile, Logo, Range52, Ring, Spark, StarSvg, Tip, TrendIcon, TrendRing, cr, crFull, dir, inr, lockWord, num, pct, sgn, trendCls, trendWord, RATING_CLASS, type Locked,
} from "./gspParts";
import { etfE, type UniRow } from "./gspData";
import { scoreBand } from "../../lib/prismTechnical";

export type Act = "report" | "prism" | "compare" | "open" | "guide" | "company";
export type Card = { body: React.ReactNode; actions: { what: Act; label: React.ReactNode; pri?: boolean }[] };
export type PreviewCtx = {
  today: string; pricesAt: number | null; locked: Locked; detail: boolean;
  /** the lock of one company's score: the example company's is open to every signed-in member, as on its own page (task #879) */ lockOf: (sym: string) => Locked;
  uni: (sym: string) => UniRow | undefined; stock: (sym: string) => StockE | undefined;
  starred: (id: string) => boolean | null; onStar: (id: string) => void; onFill: (text: string) => void;
  indices: IndexE[]; news: NewsE[]; pages: PageE[]; docs: DocE[];
};

const when = (date: string | null, today: string, pricesAt: number | null, closeWord = "Close") =>
  !date ? "" : date === today ? (pricesAt ? `Today · ${new Date(pricesAt * 1000).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", hour12: true, timeZone: "Asia/Kolkata" }).toLowerCase()}` : "Today") : `${closeWord} ${dateIN(date, { day: "numeric", month: "short" })}`;

function Star({ id, name, ctx }: { id: string; name: string; ctx: PreviewCtx }) {
  const on = ctx.starred(id);
  if (on == null) return null;
  return <button className="star" type="button" aria-pressed={on} aria-label={`${on ? "Remove" : "Add"} ${name} ${on ? "from" : "to"} watchlist`} onClick={() => ctx.onStar(id)}><StarSvg on={on} size={16} /></button>;
}
const Rel = ({ title, children }: { title: string; children: React.ReactNode[] }) => (children.length ? <div className="rel"><div className="rel-h">{title}</div>{children}</div> : null);
const RelRow = ({ fill, left, sub, right, onFill }: { fill: string; left: string; sub?: string; right?: React.ReactNode; onFill: (t: string) => void }) => (
  <button type="button" className="rel-r" onClick={() => onFill(fill)}><span className="rel-l"><b>{left}</b>{sub && <small>{sub}</small>}</span>{right && <span className="rel-v num">{right}</span>}</button>
);

/* ---------------------------------------------------------------- company */

const PART_NAME = ["Growth & profit", "Valuation", "Quality", "Safety index"];
const barCls = (v: number | null) => (v == null ? "" : v >= 70 ? "b-h" : v >= 40 ? "b-a" : "b-p");
function StockBody({ s, ctx }: { s: StockE; ctx: PreviewCtx }) {
  const sum = useSummary(s.sym, ctx.detail && s.ready);
  const d = sum.data, u = ctx.uni(s.sym);
  const ch = s.price != null && s.chg != null ? s.price - s.price / (1 + s.chg / 100) : null;
  const sub = d?.profile.subIndustry || s.industry || s.sector;
  const meta = [s.bse ? "BSE" : "NSE: " + s.sym, sub].filter(Boolean).join(" · ");
  const spark = d?.sparkline?.c?.filter((x) => Number.isFinite(x)) ?? [];
  const r1y = u?.return_1y ?? null;
  const rk = ratingKey(s.prism, s.label), locked = ctx.lockOf(s.sym);
  const al = alignOf(s);
  const tw = (lbl: string, per: string, v: number | null) => (
    <div className="twr3"><TrendRing v={v} /><div className="twt"><span>{lbl}</span><b className={v == null ? "flat" : trendCls(scoreBand(v))}><TrendIcon v={v} />{trendWord(v)}</b><em>{per}</em></div></div>
  );
  const strengths = (d?.strengths || []).map((n) => n.title), watch = (d?.watchouts || []).map((n) => n.title);
  return (
    <>
      <div className="pv-h">
        <Logo name={s.name} src={s.logo} size="lg" />
        <div className="pv-id"><h3>{s.name}{s.held && <> <span className="mine">Yours</span></>}</h3><div className="meta">{meta}</div></div>
        <Star id={s.id} name={s.name} ctx={ctx} />
      </div>
      <div className="pv-px num"><b>{inr(s.price)}</b><span className={`chg ${dir(s.chg)}`}>{pct(s.chg)}{ch != null && ` (${sgn(ch)})`}</span><span className="asof">{when(s.date, ctx.today, ctx.pricesAt)}</span></div>
      {spark.length > 1 && (
        <div className="spark"><Spark values={spark} up={(r1y ?? spark[spark.length - 1] - spark[0]) >= 0} />
          <div className="lab"><span>1 year</span><span>1M <b className={dir(u?.return_1m)}>{pct(u?.return_1m, 1)}</b> · 6M <b className={dir(u?.ret_6m)}>{pct(u?.ret_6m, 1)}</b> · 1Y <b className={dir(r1y)}>{pct(r1y, 1)}</b></span></div>
        </div>
      )}
      {d && <Range52 lo={d.range52?.low ?? null} hi={d.range52?.high ?? null} v={s.price} />}
      {locked ? (
        <div className="pv-card"><div className="ctl">Prism Fundamental<Tip t="Prism Fundamental" /></div><p className="pv-note lockn">{locked === "visitor" ? "Prism Fundamental and the technical trends come with the Gold plan. Sign in to see your plan." : "Prism Fundamental and the technical trends come with the Gold plan."}</p></div>
      ) : s.prism != null && rk ? (
        <div className="pv-card">
          <div className="ctl">Prism Fundamental <b className={RATING_CLASS[rk]}>{RATING_WORD[rk]}</b><Tip t="Prism Fundamental" /></div>
          <div className="prism"><div className="big"><Ring v={s.prism} rk={rk} size={48} w={5} /></div>
            <div className="parts">{(s.parts || PRISM_PARTS.map(() => null)).map((v, i) => (
              <div className="part" key={i}><div className="part-l"><span>{PART_NAME[i]}</span><b>{v == null ? "–" : Math.round(v)}</b></div><div className="part-b"><i className={barCls(v)} style={{ width: `${v ?? 0}%` }} /></div></div>
            ))}</div>
          </div>
          {(s.st != null || s.lt != null) && (
            <div className="techr">
              <div className="tt">Technical trend<Tip label="About the technical trend" t="Short-term trend" />{al ? <span className={`algn a-${al.tone}`} title={`Trend alignment: ${al.text}`}><i aria-hidden="true" /><b>{al.label}</b></span> : <span>from past prices</span>}</div>
              {tw("Short term", "5–20 sessions", s.st)}
              {tw("Long term", "6–18 months", s.lt)}
            </div>
          )}
        </div>
      ) : <div className="pv-card"><div className="ctl">Prism Fundamental<Tip t="Prism Fundamental" /></div><p className="pv-note">{NO_SCORE[s.score === "rated" ? "error" : s.score].note}</p></div>}
      {u ? (
        <div className="kv num">
          <div>Market cap<b title={`${crFull(u.market_cap ?? s.mc)} · #${s.rank} by size`}>{cr(u.market_cap ?? s.mc)}</b></div>
          <div>P/E<b>{num(u.pe)}</b></div>
          <div>ROE<b>{u.roe == null ? "—" : num(u.roe) + "%"}</b></div>
          {u.debt_to_equity == null ? <div>P/B<b>{num(u.pb)}</b></div> : <div>Debt/equity<b>{num(u.debt_to_equity, 2)}</b></div>}
        </div>
      ) : (
        <div className="kv k3 num"><div>Market cap<b>{cr(s.mc)}</b></div><div>Size<b>{capBand(s.rank)} cap · #{s.rank}</b></div><div>Sector<b title={s.sector}>{s.sector || "—"}</b></div></div>
      )}
      {(strengths.length > 0 || watch.length > 0) && (
        <div className="pv-sw">
          {strengths.length > 0 && <div className="g"><span className="ic">+</span><span>{strengths.slice(0, 3).join(" · ")}</span></div>}
          {watch.length > 0 && <div className="r"><span className="ic">!</span><span>{watch.slice(0, 3).join(" · ")}</span></div>}
        </div>
      )}
    </>
  );
}
const stockCard = (s: StockE, ctx: PreviewCtx): Card => ({
  body: <StockBody s={s} ctx={ctx} />,
  actions: [
    { what: "report", label: <span>Open <span className="gsp-lw">full </span>report</span>, pri: true },
    { what: "prism", label: <span>Prism<span className="gsp-lw"> report</span></span> },
    { what: "compare", label: "Compare" },
  ],
});

/* ---------------------------------------------------------------- fund */

const PILLAR = [["performance", "Performance"], ["risk", "Risk"], ["cost", "Cost"], ["quality", "Quality"]] as const;
const pillCls = (w: string | null | undefined) => (w === "Strong" ? "S" : w === "Fair" ? "F" : w === "Weak" ? "W" : "");
function FundBody({ f, ctx }: { f: FundE; ctx: PreviewCtx }) {
  const sc = useScores([f.code], !ctx.locked);
  const it: ScoreItem | undefined = sc.data?.items.find((x) => x.code === f.code);
  const rk = it ? ratingKey(it.final, it.label) : null;
  return (
    <>
      <div className="pv-h">
        <Logo name={f.amc} src={f.logo} round size="lg" />
        <div className="pv-id"><h3>{f.name}</h3><div className="meta">{f.amc} · {f.cat} · {f.plan} plan{f.alt ? " (regular also)" : ""}</div></div>
        <Star id={f.id} name={f.name} ctx={ctx} />
      </div>
      <div className="pv-px num"><b>{inr(f.nav, f.nav != null && f.nav < 100 ? 4 : 2)}</b><span className={`chg ${dir(f.chg)}`}>{pct(f.chg)}</span><span className="asof">{f.date ? `NAV on ${dateIN(f.date, { day: "numeric", month: "short" })}` : ""}</span></div>
      <div className="ret num"><div>1 year<b className={dir(f.r1y)}>{pct(f.r1y, 1)}</b></div><div>3 years a year<b className={dir(f.r3y)}>{pct(f.r3y, 1)}</b></div><div>5 years a year<b className={dir(f.r5y)}>{pct(f.r5y, 1)}</b></div></div>
      {ctx.locked ? (
        <div className="pv-card"><div className="ctl">Fund score<Tip t="Fund score" /></div><p className="pv-note lockn">The Fund score comes with the Gold plan{ctx.locked === "visitor" ? ". Sign in to see your plan." : "."}</p></div>
      ) : it && it.final != null && rk ? (
        <div className="pv-card">
          <div className="ctl">Fund score <b className={RATING_CLASS[rk]}>{RATING_WORD[rk]}</b><Tip t="Fund score" /></div>
          <div className="prism"><div className="big"><Ring v={it.final} rk={rk} size={48} w={5} /></div>
            <div>
              {it.rank != null && it.rankOf != null && <div className="pv-rk">Rank {it.rank} of {it.rankOf}</div>}
              <div className="pv-note tight">among {f.cat.toLowerCase()}s, {f.plan.toLowerCase()} plans</div>
              <div className="pills">{PILLAR.map(([k, l]) => { const w = it.pillars?.[k] ?? null; return <span key={k} className={`pill ${pillCls(w)}`}>{l} <b>{w ?? "—"}</b></span>; })}</div>
            </div>
          </div>
        </div>
      ) : it ? <div className="pv-card"><div className="pv-note flush">{it.reason || "Not rated yet."}</div></div> : null}
      <div className="kv k3 num"><div>Fund size<b>{cr(f.aum)}</b></div><div>Expense ratio<b>{f.ter == null ? "—" : num(f.ter, 2) + "%"}</b></div><div>Plan<b>{f.plan}</b></div></div>
    </>
  );
}

/* ---------------------------------------------------------------- ETF */

function EtfBody({ e, ctx }: { e: EtfE; ctx: PreviewCtx }) {
  const peersQ = useQuery<EtfList>({ queryKey: ["gsp", "etf-peers", e.catKey], queryFn: () => etfGet(`/api/etf?category=${encodeURIComponent(e.catKey)}&limit=4&sort=turnover&order=desc`), enabled: ctx.detail && e.catKey !== "none", staleTime: 300_000, retry: 0 });
  const peers = (peersQ.data?.items || []).filter((p) => p.symbol !== e.sym).slice(0, 3);
  return (
    <>
      <div className="pv-h"><Logo name={e.house || e.name} src={e.logo} round size="lg" /><div className="pv-id"><h3>{e.name}</h3><div className="meta">{[e.house, `${e.cat} ETF`, `NSE: ${e.sym}`].filter(Boolean).join(" · ")}</div></div></div>
      <div className="pv-px num"><b>{inr(e.price)}</b><span className={`chg ${dir(e.chg)}`}>{pct(e.chg)}</span><span className="asof">{when(e.date, ctx.today, null)}</span></div>
      <Range52 lo={e.lo} hi={e.hi} v={e.price} />
      <div className="ret num"><div>1 year<b className={dir(e.r1y)}>{pct(e.r1y, 1)}</b></div><div>3 years a year<b className={dir(e.c3y)}>{pct(e.c3y, 1)}</b></div><div>Traded a day<b className="ink">{e.turn == null ? "—" : `₹${num(e.turn, e.turn < 10 ? 1 : 0)} Cr`}</b></div></div>
      {peers.length > 0 && (
        <div className="pv-card"><div className="peer-h">Other {e.cat.toLowerCase()} ETFs</div>
          {peers.map((p) => <div className="pv-peer" key={p.symbol}><span>{p.name}</span><span className={`num ${dir(p.ret1y)}`}>{pct(p.ret1y, 1)}</span></div>)}
        </div>
      )}
    </>
  );
}

/* ---------------------------------------------------------------- index */

function IndexBody({ x, ctx }: { x: IndexE; ctx: PreviewCtx }) {
  const tq = useQuery<EtfList>({ queryKey: ["gsp", "etf-track", x.name], queryFn: () => etfGet(`/api/etf?q=${encodeURIComponent(x.name.replace(/^(nifty|bse)\s+/i, (m) => m))}&limit=6&sort=turnover&order=desc`), enabled: ctx.detail, staleTime: 300_000, retry: 0 });
  const nm = x.name.toLowerCase();
  const tr = (tq.data?.items || []).filter((e) => { const c = (e.categoryLabel || "").toLowerCase(); return c === nm || c === nm.replace(/^nifty /, "") || c === nm.replace(/^bse /, ""); }).slice(0, 3).map((r, i) => etfE(r, i, undefined));
  return (
    <>
      <div className="pv-h"><IconTile kind="index" size="lg" /><div className="pv-id"><h3>{x.name}</h3><div className="meta">Index · {x.desc}</div></div></div>
      <div className="pv-px num"><b>{num(x.val, 2)}</b><span className={`chg ${dir(x.chg)}`}>{pct(x.chg)}</span><span className="asof">{x.date ? dateIN(x.date, { day: "numeric", month: "short" }) : ""}</span></div>
      {tr.length ? <Rel title="ETFs that track it">{tr.map((p) => <RelRow key={p.id} fill={p.name} left={p.name} sub={`${p.house} · 1Y ${pct(p.r1y, 1)}`} right={<>{inr(p.price)}<em className={dir(p.chg)}>{pct(p.chg)}</em></>} onFill={ctx.onFill} />)}</Rel>
        : tq.isSuccess ? <div className="pv-note">No listed ETF tracks this index exactly.</div> : null}
      <Rel title="Other main indices">{ctx.indices.filter((i) => i.main && i.id !== x.id).slice(0, 3).map((i) => <RelRow key={i.id} fill={i.name} left={i.name} sub={i.desc} right={<>{num(i.val, 2)}<em className={dir(i.chg)}>{pct(i.chg)}</em></>} onFill={ctx.onFill} />)}</Rel>
    </>
  );
}

/* ---------------------------------------------------------------- news */

function NewsBody({ n, ctx }: { n: NewsE; ctx: PreviewCtx }) {
  const s = n.sym ? ctx.stock(n.sym) : undefined;
  const rk = s ? ratingKey(s.prism, s.label) : null, locked = s ? ctx.lockOf(s.sym) : null;
  return (
    <>
      <div className="pv-h">{s ? <Logo name={s.name} src={s.logo} size="lg" /> : <IconTile kind="news" size="lg" />}<div className="pv-id"><h3 className="h-sm">{n.company || "Company news"}</h3><div className="meta">{dateIN(n.date, { day: "numeric", month: "short", year: "numeric" })} · {n.cat} · {n.external ? "Exchange filing" : "News"}</div></div></div>
      <p className="news-h">{n.name}</p>
      {n.tone && <div className="pv-tags"><span className={`tone ${n.tone}`}>{toneWord(n.tone)} tone</span></div>}
      {s && (
        <div className="pv-card nco">
          <div className="nco-px num"><span>Price</span><b>{inr(s.price)}</b><em className={dir(s.chg)}>{pct(s.chg)}</em></div>
          {!locked && (
            <div className="nco-r">
              {s.prism != null && rk && <span className={`c-f stk ${RATING_CLASS[rk]}`}><Ring v={s.prism} rk={rk} /><span className="rw">{RATING_WORD[rk]}</span></span>}
              {s.st != null && <span className={`c-t stk dc ${trendCls(scoreBand(s.st))}`}><TrendRing v={s.st} /><span className="gsp-tw">Short</span></span>}
              {s.lt != null && <span className={`c-t stk dc ${trendCls(scoreBand(s.lt))}`}><TrendRing v={s.lt} /><span className="gsp-tw">Long</span></span>}
            </div>
          )}
          {locked && <span className="nco-lock">{lockWord(locked)}</span>}
        </div>
      )}
      <Rel title="More company news">{ctx.news.filter((m) => m.id !== n.id).slice(0, 3).map((m) => <RelRow key={m.id} fill={m.company || m.name} left={m.name} sub={`${m.company} · ${dateIN(m.date, { day: "numeric", month: "short" })}`} onFill={ctx.onFill} />)}</Rel>
    </>
  );
}

/* ---------------------------------------------------------------- pages and guides */

const POPULAR = ["/advanced-score-screener", "/sectors", "/holdings", "/results"];
function LearnBody({ o, ctx }: { o: LearnE; ctx: PreviewCtx }) {
  const page = o.k === "page";
  const same = page ? ctx.pages.filter((p) => p.area === o.area && p.id !== o.id) : [];
  const fam = !page ? o.sub.split(" · ")[0] : "";
  const guides = !page ? [...ctx.docs.filter((d) => d.id !== o.id && d.sub.split(" · ")[0] === fam), ...ctx.docs.filter((d) => d.id !== o.id)].filter((d, i, a) => a.indexOf(d) === i).slice(0, 5) : [];
  return (
    <>
      <div className="pv-h"><IconTile kind={o.k} size="lg" /><div className="pv-id"><h3>{o.name}</h3><div className="meta">{page ? o.area : o.sub}</div></div></div>
      <p className="pv-desc">{page ? o.desc : "A plain-language guide in FinLit Learn."}</p>
      <div className="pv-note">{o.path}</div>
      {page ? (same.length ? <Rel title={`Also in ${o.area}`}>{same.slice(0, 5).map((p) => <RelRow key={p.id} fill={p.name} left={p.name} sub={p.desc} onFill={ctx.onFill} />)}</Rel>
        : <Rel title="Popular pages">{ctx.pages.filter((p) => POPULAR.includes(p.path)).map((p) => <RelRow key={p.id} fill={p.name} left={p.name} sub={p.desc} onFill={ctx.onFill} />)}</Rel>)
        : <Rel title="More guides">{guides.map((d) => <RelRow key={d.id} fill={d.name} left={d.name} sub={d.sub} onFill={ctx.onFill} />)}</Rel>}
    </>
  );
}

export function cardFor(o: StockE | FundE | EtfE | IndexE | NewsE | LearnE, ctx: PreviewCtx): Card {
  switch (o.k) {
    case "stock": return stockCard(o, ctx);
    case "fund": return { body: <FundBody f={o} ctx={ctx} />, actions: [{ what: "open", label: "Open fund page", pri: true }, { what: "compare", label: "Compare" }] };
    case "etf": return { body: <EtfBody e={o} ctx={ctx} />, actions: [{ what: "open", label: "Open ETF page", pri: true }, { what: "compare", label: "Compare" }] };
    case "index": return { body: <IndexBody x={o} ctx={ctx} />, actions: [{ what: "open", label: "Open index", pri: true }, { what: "guide", label: "How it works" }] };
    case "news": return { body: <NewsBody n={o} ctx={ctx} />, actions: [{ what: "open", label: n2(o), pri: true }, ...(o.sym ? [{ what: "company" as Act, label: "Company" }] : [])] };
    default: return { body: <LearnBody o={o} ctx={ctx} />, actions: [{ what: "open", label: o.k === "page" ? "Open page" : "Read guide", pri: true }] };
  }
}
const n2 = (n: NewsE) => (n.external ? "Read the filing" : "Open");

/** The guide of an index, when Learn has one by its name (the "How it works" button). */
export function useIndexGuide(name: string | null) {
  return useQuery<{ results: { kind: string; title: string; to: string | null }[] }>({
    queryKey: ["gsp", "learn", name], queryFn: () => apiGet(`/api/learn/search?q=${encodeURIComponent(name!)}`), enabled: !!name, staleTime: 600_000, retry: 0,
  });
}
