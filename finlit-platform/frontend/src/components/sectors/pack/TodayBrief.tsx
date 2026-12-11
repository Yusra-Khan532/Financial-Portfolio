// Task #537 (dev pack 47 v4.4: T1, T9, J5, K2, K9, 4.3b): "Today in one minute" on Sector Pulse and Sector Rotation, as two halves under the section header
// with one hairline between them and no frame: For you this week (only with shares or a watchlist) and The market this week. Small charts carry what the
// sentences said: last week against this week, the index against the stocks, the last 8 weeks (Pulse) or this week's ranking (Rotation), the member's
// portfolio by state or box. Every part of a bar answers on hover or focus. With nothing of the member's: the market alone, then one invitation. A line at
// the foot shows the two pages' time spans. Every figure is the server's; nothing new is computed except the weekly counts the history already holds.
// Styles: styles/sectors-premium.css (spx-cols, spx-you, spx-mkt, spx-wk, spx-br, spx-mm2, spx-ladder, spx-notes, spx-glance, spx-scale). Describes, never advises.
import { useCallback, useState, type FocusEvent, type MouseEvent, type ReactNode } from "react";
import { Link } from "react-router";
import type { Card } from "../../../lib/pulsePack";
import { useKindWord } from "./Common";
import { capFirst } from "../../../lib/dots";

const KIND_CLASS: Record<Card["kind"], string> = { good: "spx-n-good", warning: "spx-n-bad", watch: "spx-n-watch", insight: "spx-n-good" };

// ------------------------------------------------------------------------------------------------ hover cards (K9)
type TT = { id: string; x: number; y: number; body: ReactNode } | null;
/** One card at a time for a group of bar parts: the part is outlined (is-hl) and the other parts of its bar dim (spx-hov on the bar). */
export function useBarTips() {
  const [t, setT] = useState<TT>(null);
  const show = useCallback((el: HTMLElement, id: string, body: ReactNode) => {
    const r = el.getBoundingClientRect(), w = Math.min(320, innerWidth - 24);
    const x = Math.max(12, Math.min(r.left + r.width / 2 - w / 2, innerWidth - w - 12));
    const below = r.bottom + 8, y = below + 150 > innerHeight && r.top > 170 ? Math.max(8, r.top - 8 - 150) : below;
    setT({ id, x, y, body });
  }, []);
  const hide = useCallback(() => setT(null), []);
  /** Props for one part: focusable, named, and the card on hover or focus. */
  const part = (id: string, label: string, body: ReactNode, cls = "") => ({
    tabIndex: 0, "aria-label": label, className: (cls ? cls + " " : "") + "spx-ttx" + (t?.id === id ? " is-hl" : ""),
    onMouseEnter: (e: MouseEvent<HTMLElement>) => show(e.currentTarget, id, body), onFocus: (e: FocusEvent<HTMLElement>) => show(e.currentTarget, id, body),
    onMouseLeave: hide, onBlur: hide,
  });
  /** The class a bar takes while one of its parts (ids starting `group:`) is pointed at. */
  const hov = (group: string) => (t?.id.startsWith(group + ":") ? " spx-hov" : "");
  const layer = t ? <div className="spx-tt" role="tooltip" style={{ left: t.x, top: t.y }}>{t.body}</div> : null;
  return { part, hov, layer };
}

// ------------------------------------------------------------------------------------------------ shared parts
/** A note: one line (dot, bold headline, the names), the explanation under a chevron; the kind word kept for screen readers (T9, 4.3b). */
export function Notes({ cards }: { cards: (Card & { names?: string; open?: boolean })[] }) {
  const kw = useKindWord();
  if (!cards.length) return null;
  return (
    <ul className="spx-notes spx-notes-l">{cards.map((c, i) => {
      const line = <><i className="spx-dot" aria-hidden="true" /><span className="spx-nt"><span className="spx-vh">{kw[c.kind]}: </span><b>{c.title}</b>{c.names && <> <span className="spx-nn">{c.names}</span></>}</span></>;
      return <li key={i} className={KIND_CLASS[c.kind]}>{c.text ? <details><summary>{line}</summary><p>{c.text}</p></details> : <p>{line}</p>}</li>;
    })}</ul>
  );
}
/** "Construction and Power: most of their stocks …" → the names, and the rest starting with a capital (4.3b). `{more}` cuts a long list. */
export function splitNote(c: Card): Card & { names?: string } {
  const text = c.text.replace(" {more}", c.more?.length ? ` and ${c.more.length} more` : "").replace("{more}", "");
  const i = text.indexOf(": ");
  // the names cut by "and N more" are listed in full under the chevron, so nothing the card held is lost
  const others = c.more?.length ? ` The other ${c.more.length}: ${c.more.join(", ")}.` : "";
  if (i > 0 && i < 90 && !/[.;]/.test(text.slice(0, i))) { const rest = text.slice(i + 2); return { ...c, names: text.slice(0, i), text: (rest ? rest[0].toUpperCase() + rest.slice(1) : "") + others }; }
  // a short line with no sentence in it ("Down 10 places in 4 weeks to rank 16") sits on the note's line; nothing to open (4.3c)
  const one = text.replace(/\.$/, "");
  if (!others && one.length <= 60 && !/[.;:]\s/.test(one)) return { ...c, names: one, text: "" };
  return { ...c, text: text + others };
}

export type WkPart = { key: string; word: string; colour: string; ink: string; now: number; was: number | null; namesNow: string[]; namesWas: string[]; yours?: string[]; up?: "good" | "bad" };
const names8 = (xs: string[]) => (xs.length > 8 ? `${xs.slice(0, 8).join(", ")} and ${xs.length - 8} more` : xs.join(", "));
/** Last week / This week: two bars, one segment per state or box, sized by its number of groups; a legend with each count and its change (T9, K9). */
export function WkBars({ parts, noun, ns, label, tips }: { parts: WkPart[]; noun: string; ns: string; label: string; tips: ReturnType<typeof useBarTips> }) {
  const count = (n: number) => `${n} ${n === 1 ? noun : ns}`;
  const anyWas = parts.some((p) => p.was != null);
  const bar = (which: "was" | "now") => (
    <div className={"spx-wk-b" + tips.hov("wk-" + which)}>{parts.map((p) => {
      const v = which === "now" ? p.now : p.was ?? 0;
      if (!v) return null;
      const d = p.was == null ? null : p.now - p.was;
      const ch = which === "now" && d != null ? <em className={d === 0 ? undefined : (d > 0) === (p.up === "good") ? "up" : "dn"}>{d === 0 ? "same as last week" : `${d > 0 ? "▲" : "▼"}${Math.abs(d)} on last week`}</em> : null;
      const body = <><b>{which === "now" ? "This week" : "Last week"} · {capFirst(p.word)}</b><span className="spx-tt-n">{count(v)}{ch && <> {ch}</>}</span>
        <span className="spx-tt-l">{names8(which === "now" ? p.namesNow : p.namesWas)}</span>{which === "now" && p.yours?.length ? <span className="spx-tt-me">Yours: {p.yours.join(", ")}</span> : null}</>;
      return <i key={p.key} style={{ flex: `${v} 1 0`, background: p.colour, color: p.ink }} {...tips.part(`wk-${which}:${p.key}`, `${p.word}: ${v}`, body)}>{v / Math.max(1, parts.reduce((a, x) => a + (which === "now" ? x.now : x.was ?? 0), 0)) >= 0.08 ? v : ""}</i>;
    })}</div>
  );
  return (
    <>
      <figure className="spx-wk" aria-label={label}>
        {anyWas && <div className="spx-wk-r"><span className="spx-wk-k">Last week</span>{bar("was")}</div>}
        <div className="spx-wk-r"><span className="spx-wk-k">This week</span>{bar("now")}</div>
      </figure>
      <ul className="spx-legend spx-legend-l" aria-hidden="true">{parts.map((p) => {
        const d = p.was == null ? 0 : p.now - p.was;
        return <li key={p.key} className={p.now ? "" : "is-zero"}><i className="spx-sw" style={{ background: p.colour }} />{p.word} <b>{p.now}</b>
          {d !== 0 && <small className={"spx-d " + (d > 0 ? "spx-d-up" : "spx-d-dn")} aria-label={`${Math.abs(d)} ${d > 0 ? "more" : "fewer"} than last week`}>{d > 0 ? "▲" : "▼"}{Math.abs(d)}</small>}</li>;
      })}</ul>
    </>
  );
}

/** The index against the stocks (T9): the Nifty 50 against its 200-day average beside a meter of how many in 100 stocks are rising. */
export function IndexMeter({ pct, rising, counted, help }: { pct: number; rising: number; counted: number; help: ReactNode }) {
  const up = pct >= 0, most = rising >= 50;
  const head = up ? (most ? "The index is up, and so are most stocks" : "The index is up, most stocks are not") : (most ? "The index is down, but most stocks are rising" : "The index is down, and so are most stocks");
  return (
    <figure className="spx-br" aria-label={`${head}: the Nifty 50 is ${Math.abs(pct).toFixed(1)}% ${up ? "above" : "below"} its 200-day average; ${rising} of every 100 of the ${counted.toLocaleString("en-IN")} counted stocks are rising.`}>
      <figcaption>{head}{help}</figcaption>
      <div className="spx-br-a"><b className={up ? "spx-up" : "spx-dn"}>{up ? "+" : "−"}{Math.abs(pct).toFixed(1)}%</b><span>Nifty 50 against its<br />200-day average</span></div>
      <div className="spx-br-b"><div className="spx-meter" role="img" aria-label={`${rising} of every 100 stocks rising`}><i style={{ width: `${rising}%` }} /><em aria-hidden="true" /></div>
        <span><b>{rising}</b> of every 100 stocks rising <small>· {capFirst(counted.toLocaleString("en-IN"))} counted</small></span></div>
    </figure>
  );
}

/** Two pages, two time spans: one time line 6 months long (Sector Rotation) with its last few weeks marked (Sector Pulse); both names link (T9, H "one line"). */
export function TwoSpans({ page, noun, other, onLabels }: { page: "pulse" | "rotation"; noun: string; other: string; onLabels?: () => void }) {
  const rot = page === "rotation";
  return (
    <div className="spx-new spx-new-l"><div className="spx-scale">
      <span className="spx-scale-k">Two pages, two time spans</span>
      <div className="spx-tl" role="img" aria-label={`Sector Rotation looks back 6 months; Sector Pulse at the last few weeks, so a ${noun} can read differently on each`}>
        <span className="spx-tl-r">{rot ? <b>Sector Rotation</b> : <Link to={other}>Sector Rotation</Link>} <small>6 months</small></span>
        <span className="spx-tl-p">{rot ? <Link to={other}>Sector Pulse</Link> : <b>Sector Pulse</b>} <small>last few weeks</small></span>
      </div>
      {onLabels && <button type="button" className={"spx-scale-l " + (rot ? "r49-lnk" : "sx-tlink")} onClick={onLabels}>What the labels mean</button>}
      <p className="spx-scale-x">Read both: strong on both pages is the clearest case; a {noun} turning up while still behind is early, and less proven.</p>
    </div></div>
  );
}

/** Nothing of the member's to show: one invitation under the market (T1 states). */
export function Invite({ ns, signedIn, rotation }: { ns: string; signedIn: boolean; rotation?: boolean }) {
  return (
    <div className="spx-invite" data-testid="no-shares">
      <p><b>See your own {ns} here first.</b> Add your shares or a watchlist{rotation ? ", and this page marks them and adds a step for them" : ", and both pages show them first"}.</p>
      <div className="spx-invite-a">{rotation && !signedIn
        ? <Link className="sx-go" to="/login?next=/sectors/rotation">Sign in to add my shares</Link>
        : <><Link className="sx-go" to={signedIn ? "/portfolio" : "/login?next=/portfolio"}>Add my shares</Link><Link className="sx-go2" to="/watchlists">Start a watchlist</Link></>}</div>
    </div>
  );
}

/** The two halves; `you` null: the market alone (is-solo). */
export function TodayCols({ you, market }: { you: ReactNode; market: ReactNode }) {
  return <div className={"spx-cols" + (you ? "" : " is-solo")}>{you}{market}</div>;
}
