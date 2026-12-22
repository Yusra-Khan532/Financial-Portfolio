// Task #715 (01 §6, d01, d03–d05, d17, p01, p03, p04): Themes. The toolbar, the cards (Free 3 / Gold 4 small figures, label above number), the stage
// bar's hover box, the theme panel under its row with the Industry | Sector | Macro sector switch, the 2 broad groups in their own row, and the theme
// map with every name on its tile, a hover box and the text colour chosen by contrast (03 §5). On a phone the panel is a bottom sheet.
import { useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Link } from "react-router";
import { useDsc } from "../../../discovery/ctx";
import { STAGES, themePath, slug, addMonthsLocal, fmtLocal, RECORD_FROM, type Filing } from "../../../discovery/model";
import { prefs, usePrefs } from "../../../lib/prefs";
import { chunk, coName, companiesLink, countBy, crore, dShort, filterThemes, heat, inGroup, pct, plural, sign, sortThemes, spreadHead, squarify, LVL_OF,
  type Lvl, type Stages, type ThemeFig, type TSort } from "./figures";
import { useFigs } from "./data";
import { useCols, usePhone, useUiStore } from "./store";
import { Sheet, Tip } from "./Tip";
import { useMine } from "./Names";

export const STAGE_KEY = ["op", "ex", "pl", "mou", "ns"] as const;
const SORTS: [TSort, string][] = [["n", "Most companies"], ["m3", "Best 3-month median"], ["m1y", "Best 1-year median"], ["fil", "Most filings"], ["up", "Most in a long-term uptrend"]];

/** A figure with its sign colour, "—" titled "No figure" when missing. */
export function Fig({ v, cls = "" }: { v: number | null; cls?: string }) {
  return <b className={`d7-v ${sign(v)} ${cls}`} title={v == null ? "No figure" : undefined}>{pct(v)}</b>;
}
export function Seg<T extends string>({ label, value, opts, onChange, cls = "" }: { label: string; value: T; opts: [T, ReactNode][]; onChange: (v: T) => void; cls?: string }) {
  return <div className={"d7-seg " + cls} role="group" aria-label={label}>{opts.map(([k, l]) =>
    <button key={k} type="button" aria-pressed={value === k} className={value === k ? "on" : ""} onClick={() => onChange(k)}>{l}</button>)}</div>;
}

/** The stage bar (7 px on cards, 9 px in the panel). On a card, pointing at it shows "How far along · N companies" with the hovered stage marked. */
export function StageBar({ s, big, hover }: { s: Stages; big?: boolean; hover?: boolean }) {
  const tot = s.reduce((a, b) => a + b, 0) || 1, [at, setAt] = useState<number | null>(null);
  return <span className={"d7-sbar-w" + (big ? " big" : "") + (hover ? "" : " d7-nh")} onMouseLeave={() => setAt(null)}>
    <span className="d7-sbar" aria-label={STAGES.map((l, i) => `${l} ${s[i]}`).join(", ")} role="img">
      {s.map((v, i) => v > 0 && <i key={i} className={"s-" + STAGE_KEY[i] + (at === i ? " hot" : "")} style={{ flexGrow: v }} onMouseEnter={hover ? () => setAt(i) : undefined} />)}</span>
    {hover && at != null && <span className="d7-sbt" role="tooltip"><b>How far along · {plural(tot, "company", "companies")}</b>
      {STAGES.map((l, i) => s[i] > 0 && <span key={l} className={"d7-sbt-r" + (at === i ? " on" : "")}><i className={"d7-dot s-" + STAGE_KEY[i]} />{l}<em>{inGroup(s[i])}</em><small>{Math.round((s[i] * 100) / tot)}%</small></span>)}</span>}
  </span>;
}
/** The phone's key in one line, with the pack's short words (p01): Operating · Building · Planned · MoU · Not stated, the i at its end. */
const STAGE_SHORT = ["Operating", "Building", "Planned", "MoU", "Not stated"];
export function StageKey({ withTip = true }: { withTip?: boolean }) {
  const phone = usePhone();
  if (phone) return <div className="d7-skey d7-skph">{STAGES.map((l, i) => <span key={l} title={l}><i className={"d7-dot s-" + STAGE_KEY[i]} />{STAGE_SHORT[i]}</span>)}
    {withTip && <Tip k="stage" />}</div>;
  return <div className="d7-skey"><span className="d7-skey-l">Stage{withTip && <Tip k="stage" />}</span>
    {STAGES.map((l, i) => <span key={l}><i className={"d7-dot s-" + STAGE_KEY[i]} />{l}</span>)}</div>;
}

function ThemeCard({ t, open, mineN, onToggle }: { t: ThemeFig; open: boolean; mineN: number; onToggle: () => void }) {
  const f = useFigs(), phone = usePhone();
  return <div className={"d7-tc" + (open ? " on" : "") + (f.gold ? " gold" : "")} data-d7-card={t.name}>
    <button type="button" className="d7-tc-hit" aria-expanded={open} aria-label={(open ? "Close " : "Open ") + t.label} onClick={onToggle} />
    <div className="d7-tc-h"><h3>{t.label}</h3>{mineN > 0 && !phone && <span className="d7-yours">{mineN} of yours</span>}</div>
    <p className="d7-tc-n"><b>{inGroup(t.n)}</b><span>{phone ? (t.also ? <>+{inGroup(t.also)} mention it</> : null) : <>{t.n === 1 ? "company" : "companies"}{t.also ? <> · +{inGroup(t.also)} mention it</> : null}</>}</span></p>
    <StageBar s={t.stages} hover={!phone} />
    <div className={"d7-tc-f" + (f.gold && !phone ? " d7-g4" : "")}>
      <span><small>3M</small><Fig v={t.m3} /></span><span><small>1Y</small><Fig v={t.m1y} /></span>
      {!phone && <span><small>Filings</small><b className="d7-v">{inGroup(t.fil)}</b></span>}
      {!phone && f.gold && <span><small>Uptrend</small><b className="d7-v gd" title={t.up == null ? "No figure" : undefined}>{t.up == null ? "—" : t.up + "%"}</b></span>}
    </div>
    {mineN > 0 && phone && <span className="d7-yours">{mineN} of yours</span>}
  </div>;
}

function Bars({ items, max, onPick }: { items: [string, number][]; max: number; onPick?: (k: string) => void }) {
  return <ul className="d7-bars">{items.map(([k, n]) => <li key={k}>
    {onPick ? <button type="button" className="d7-bl" onClick={() => onPick(k)}>{k}</button> : <span className="d7-bl">{k}</span>}
    <span className="d7-bt"><i style={{ width: `${Math.max(2, Math.round((n * 100) / (max || 1)))}%` }} /></span><b>{inGroup(n)}</b></li>)}</ul>;
}
export const filingEl = (f: Filing) => <li key={f.s + f.d + f.t}><span className="d7-fd">{dShort(f.d)}</span><span className="d7-fb"><em className={"d7-ev e-" + f.e}>{f.el}</em><b title={f.n}>{coName(f.n)}</b><span className="d7-ft">{f.t}</span></span></li>;

/** The theme panel (01 §6.4): figures, where these companies sit, latest filings, what to check, largest companies. */
export function ThemePanel({ t, onClose }: { t: ThemeFig; onClose: () => void }) {
  const c = useDsc(), f = useFigs(), phone = usePhone(), [ui, set] = useUiStore();
  const p = usePrefs(), id = slug(t.name), following = p.followThemes.includes(id);
  const follow = () => prefs.set({ followThemes: following ? p.followThemes.filter((x) => x !== id) : [...p.followThemes, id] });
  const lev: Lvl = ui.tlev, dist = useMemo(() => countBy(t.rows, lev), [t.rows, lev]);
  const tot = t.n || 1, fils = (c.d.board?.thfil?.[t.name] ?? []).slice(0, 3);
  const big = useMemo(() => t.rows.filter((r) => r.mc != null).sort((a, b) => (b.mc ?? 0) - (a.mc ?? 0)).slice(0, 5), [t.rows]);
  const sub = `${plural(t.n, "company has", "companies have")} it as the main theme · ${inGroup(t.also)} more mention it`;
  const all = <Link className="d7-btn go" to={companiesLink({ theme: t.name })}>See all {plural(t.n, "company", "companies")} →</Link>;
  const followBtn = <button type="button" className="d7-btn d7-sec" aria-pressed={following} onClick={follow}>{following ? "★ Following" : "☆ Follow this theme"}</button>;
  const body = <>
    <div className="d7-p3">
      <div className="d7-pc">
        <div className="d7-kv">
          <span><small>Companies</small><b>{inGroup(t.n)}</b></span>
          <span><small>Filings, 90 days</small><b>{inGroup(t.fil)}</b><em>{t.pos} positive, {t.neg} negative tone</em></span>
          <span><small>3-month median <Tip k="median" small /></small><Fig v={t.m3} cls="lg" /></span>
          <span><small>1-year median</small><Fig v={t.m1y} cls="lg" /></span>
        </div>
        <div className="d7-upl"><span>In a long-term uptrend <Tip k="uptrend" small /></span>{f.gold ? <b>{t.up == null ? "—" : `${t.up}%`}</b> : <span className="d7-goldl">Gold</span>}</div>
        <h4>How far along</h4>
        <StageBar s={t.stages} big />
        <ul className="d7-strows">{STAGES.map((l, i) => <li key={l}><i className={"d7-dot s-" + STAGE_KEY[i]} /><span>{l}</span><b>{inGroup(t.stages[i])}</b><small>{Math.round((t.stages[i] * 100) / tot)}%</small></li>)}</ul>
      </div>
      <div className="d7-pc">
        <h4>Where these companies sit</h4>
        <Seg label="Where these companies sit" value={lev} onChange={(v) => set({ tlev: v })} opts={[["ind", "Industry"], ["sct", "Sector"], ["mac", phone ? "Macro" : "Macro sector"]]} />
        <p className="d7-muted">{spreadHead(dist.n, lev)}</p>
        <Bars items={dist.l.slice(0, 6)} max={dist.l[0]?.[1] ?? 1} />
        {dist.n > 6 && <Link className="d7-more" to={themePath(t.name)}>All {dist.n} {LVL_OF[lev].many} →</Link>}
      </div>
      <div className="d7-pc">
        <h4>Latest filings</h4>
        {fils.length ? <ul className="d7-fl">{fils.map(filingEl)}</ul> : <p className="d7-muted">No event filing in the last 90 days.</p>}
      </div>
    </div>
    {t.verify.length > 0 && <div className="d7-chk"><h4>What to check</h4><ul>{t.verify.slice(0, 3).map((v) => <li key={v}>{v}</li>)}</ul></div>}
    {!phone && <div className="d7-pfoot">
      {big.length > 0 && <div className="d7-big"><b>Largest companies</b>{big.map((r) => <Link key={r.s} className="d7-chip" title={r.n} to={companiesLink({ open: r.s })}><i className={"d7-dot s-" + STAGE_KEY[Math.max(0, (STAGES as readonly string[]).indexOf(r.st))]} />{coName(r.n)}<small>{crore(r.mc)}</small></Link>)}</div>}
      {all}</div>}
    {phone && big.length > 0 && <div className="d7-big"><b>Largest companies</b>{big.map((r) => <Link key={r.s} className="d7-chip" title={r.n} to={companiesLink({ open: r.s })}>{coName(r.n)}<small>{crore(r.mc)}</small></Link>)}</div>}
    {phone && <Link className="d7-more" to={themePath(t.name)}>Open the theme page →</Link>}
  </>;
  if (phone) return <Sheet title={t.label} sub={sub} onClose={onClose} foot={<>{followBtn}{all}</>}>{body}</Sheet>;
  return <section className="d7-panel" data-d7-panel="theme" aria-label={t.label}>
    <div className="d7-ph"><div><h3>{t.label}</h3><p>{sub}</p></div>
      <div className="d7-pha">{followBtn}<Link className="d7-btn d7-sec" to={themePath(t.name)}>Open the theme page →</Link><button type="button" className="d7-x" aria-label="Close" onClick={onClose}>×</button></div></div>
    {body}
  </section>;
}

/** Cards in rows; the open card's panel right under its row (desktop). */
function CardRows({ list, cols }: { list: ThemeFig[]; cols: number }) {
  const [ui, set] = useUiStore(), mine = useMine(), phone = usePhone(), f = useFigs();
  const toggle = (t: ThemeFig) => set({ topen: ui.topen === t.name ? "" : t.name });
  const mineN = (t: ThemeFig) => (mine.set ? t.rows.filter((r) => mine.set!.has(r.s)).length : 0);
  return <>{chunk(list, cols).map((row, i) => {
    const op = row.find((t) => t.name === ui.topen);
    return <div key={i}>
      <div className="d7-grid" style={{ "--d7-cols": cols } as CSSProperties}>{row.map((t) => <ThemeCard key={t.name} t={t} open={ui.topen === t.name} mineN={mineN(t)} onToggle={() => toggle(t)} />)}</div>
      {op && !phone && <ThemePanel t={op} onClose={() => set({ topen: "" })} />}
    </div>;
  })}{phone && ui.topen && f.byName.get(ui.topen) && list.some((t) => t.name === ui.topen) && <ThemePanel t={f.byName.get(ui.topen)!} onClose={() => set({ topen: "" })} />}</>;
}

/** The theme map (01 §6.3): tile size √companies + 3, colour by the period's median, every name on its tile. */
function ThemeMap({ list }: { list: ThemeFig[] }) {
  const [ui, set] = useUiStore(), phone = usePhone(), f = useFigs();
  const box = useRef<HTMLDivElement>(null), [w, setW] = useState(1100), [hov, setHov] = useState<string | null>(null);
  const ref = (el: HTMLDivElement | null) => { box.current = el; if (el && el.clientWidth && Math.abs(el.clientWidth - w) > 2) setW(el.clientWidth); };
  const H = w < 1100 ? 640 : 600, perL = ui.per === "m3" ? "3M" : "1Y";
  const items = list.map((t) => ({ it: t, v: Math.sqrt(t.n) + 3 })).sort((a, b) => b.v - a.v);
  const open = ui.topen && f.byName.get(ui.topen);
  if (phone) return <>
    <p className="d7-muted">Themes by number of companies · colour = {ui.per === "m3" ? "3-month" : "1-year"} median move · tap one to open it</p>
    <div className="d7-pmap">{list.slice().sort((a, b) => b.n - a.n).map((t) => { const h = heat(t[ui.per]);
      return <button key={t.name} type="button" className={"d7-ptile" + (h?.white ? " ink-l" : h ? " ink-d" : " nofig")} style={h ? { background: h.bg } : undefined} onClick={() => set({ topen: t.name })}>
        <b>{t.label}</b><small>{inGroup(t.n)} · {perL} {pct(t[ui.per])}</small></button>; })}</div>
    {open && <ThemePanel t={open} onClose={() => set({ topen: "" })} />}
  </>;
  const tiles = squarify(items, 0, 0, w, H);
  return <>
    <div className="d7-tmap" ref={ref} style={{ height: H }} onMouseLeave={() => setHov(null)}>
      {tiles.map((b) => {
        const t = b.it, v = t[ui.per], h = heat(v), small = b.w < 150 || b.h < 96;
        const upTip = b.y + b.h / 2 > H * 0.55, rightTip = b.x + b.w / 2 > w * 0.72;
        return <button key={t.name} type="button" className={"d7-tile" + (small ? " d7-sm" : "") + (ui.topen === t.name ? " on" : "") + (h?.white ? " ink-l" : h ? " ink-d" : " nofig")}
          style={{ left: b.x, top: b.y, width: b.w, height: b.h, ...(h ? { background: h.bg } : {}) }} aria-label={`${t.label}: ${plural(t.n, "company", "companies")}, ${ui.per === "m3" ? "3-month" : "1-year"} median ${pct(v)}`}
          onMouseEnter={() => setHov(t.name)} onFocus={() => setHov(t.name)} onBlur={() => setHov(null)} onClick={() => set({ topen: ui.topen === t.name ? "" : t.name })}>
          <b>{t.label}</b><small>{small ? inGroup(t.n) : plural(t.n, "company", "companies")} · {perL} {pct(v)}</small>
          {hov === t.name && <span className={"d7-ttip" + (upTip ? " d7-tup" : "") + (rightTip ? " d7-tr" : "")} role="tooltip">
            <b>{t.label}</b><span>Companies<em>{inGroup(t.n)}</em></span><span>3M<Fig v={t.m3} /></span><span>1Y<Fig v={t.m1y} /></span><span>Filings<em>{inGroup(t.fil)}</em></span>
            <small>Click to open the theme</small></span>}
        </button>;
      })}
    </div>
    <div className="d7-scale" aria-label="Colour scale"><span>Falling</span><i className="h-n3" /><i className="h-n1" /><i className="h-0" /><i className="h-p1" /><i className="h-p3" /><span>Rising</span><small>{MINUS30} … +30%</small></div>
    {open && <ThemePanel t={open} onClose={() => set({ topen: "" })} />}
  </>;
}
const MINUS30 = "−30%";

export function SlimRows() {
  const first = fmtLocal(addMonthsLocal(RECORD_FROM, 1));
  return <div className="d7-slims">
    <div className="d7-slim"><b>From company briefs</b><span className="d7-muted">2 groups · no brief published yet</span></div>
    <div className="d7-slim"><b>How each group has done since companies joined it <Tip k="record" /></b><span className="d7-pill">Starts on launch · first figures from {first}</span></div>
  </div>;
}

/** The narrowest theme card on desktop (px): Free has 3 figures (216 px), Gold 4 (278 px; each figure column at least 60 px, the widest, "+140.4%", included). */
export const CARD_MIN = 216, CARD_MIN_GOLD = 278;
export function ThemesView() {
  const f = useFigs(), [ui, set] = useUiStore(), mine = useMine(), phone = usePhone();
  // task #715 send-back of 17 Dec 2026: a Gold card has 4 figures, so it needs 278 px to show each in full on one row: 3 cards a row at 1024 and 1280 px, 4 at 1440 px (the 1 px overflow of "+140.4%" at 1280 px, found in the live check)
  const [ref, cols] = useCols(phone ? 150 : f.gold ? CARD_MIN_GOLD : CARD_MIN, 2, 5);
  const only = ui.only && mine.set ? mine.set : null;
  const gold = f.gold, sortKey: TSort = !gold && ui.tsort === "up" ? "n" : ui.tsort;
  const spec = sortThemes(filterThemes(f.themes.filter((t) => !t.broad), { q: ui.tq, move: ui.tmove, per: ui.per, only }), sortKey);
  const broad = filterThemes(f.themes.filter((t) => t.broad), { per: ui.per, only }).sort((a, b) => b.n - a.n);
  const c = useDsc();
  // the 2 broad groups, in the board's order; one with no company shows "Not yet a main theme"
  const allBroad = (c.d.board?.themes ?? []).filter((t) => t.broad).map((t) => f.byName.get(t.name) ?? { name: t.name, label: t.label || t.name, n: 0 } as ThemeFig);
  const clear = () => set({ tq: "", tmove: "", only: false });
  return <div className="d7-themes" ref={ref}>
    <div className="d7-tbar">
      {ui.tview === "cards" ? !phone && <StageKey /> : !phone && <p className="d7-mapline">Theme map: bigger tile = more companies, colour = {ui.per === "m3" ? "3-month" : "1-year"} median move. Point at a tile for its figures; click it to open the theme. <Tip k="tmap" /></p>}
      <div className="d7-tbar-r">
        <Seg label="Cards or map" value={ui.tview} onChange={(v) => set({ tview: v })} opts={[["cards", "Cards"], ["map", "Map"]]} />
        <label className="d7-sel"><span>Sort</span><select value={sortKey} onChange={(e) => set({ tsort: e.target.value as TSort })} aria-label="Sort themes">
          {SORTS.filter(([k]) => gold || k !== "up").map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
        <Seg label="Period" value={ui.per} onChange={(v) => set({ per: v })} opts={[["m3", "3M"], ["m1y", "1Y"]]} />
        {!phone && <Seg label="Rising or falling" value={ui.tmove} onChange={(v) => set({ tmove: v })} opts={[["", "All"], ["up", "Rising"], ["dn", "Falling"]]} />}
        {!phone && <label className="d7-find"><span aria-hidden="true">⌕</span><input type="search" value={ui.tq} placeholder="Filter themes" aria-label="Filter themes" onChange={(e) => set({ tq: e.target.value })} /></label>}
      </div>
    </div>
    {phone && ui.tview === "cards" && <StageKey />}
    {ui.tview === "map" ? <ThemeMap list={spec} /> : <>
      {spec.length ? <CardRows list={spec} cols={cols} /> : <p className="d7-empty">No theme matches these settings. <button type="button" className="d7-link" onClick={clear}>Clear them</button></p>}
      <div className="d7-broadh"><b>Broad groups</b><Tip k="broad" /><span className="d7-muted">Placed by general words, so they mix many industries</span></div>
      <div className="d7-grid" style={{ "--d7-cols": cols } as CSSProperties}>
        {allBroad.filter((t) => !t.n || broad.includes(t)).map((t) => t.n
          ? <ThemeCard key={t.name} t={t} open={ui.topen === t.name} mineN={mine.set ? t.rows.filter((r) => mine.set!.has(r.s)).length : 0} onToggle={() => set({ topen: ui.topen === t.name ? "" : t.name })} />
          : <div key={t.name} className="d7-tc none"><h3>{t.label}</h3><p className="d7-muted">Not yet a main theme</p></div>)}
      </div>
      {!phone && ui.topen && allBroad.some((t) => t.n && t.name === ui.topen) && <ThemePanel t={f.byName.get(ui.topen)!} onClose={() => set({ topen: "" })} />}
      {phone && ui.topen && allBroad.some((t) => t.n && t.name === ui.topen) && <ThemePanel t={f.byName.get(ui.topen)!} onClose={() => set({ topen: "" })} />}
      <SlimRows />
    </>}
  </div>;
}
