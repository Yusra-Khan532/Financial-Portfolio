// Task #448 (Sector Pulse, developer file 42): the member's own sectors.
//  - MySectorsAlert (02 §1.2): one alert for all the member's sectors, the same setting on Today and on Your sectors. Two kinds: when one changes state on Sector
//    Pulse, when one changes box on Sector Rotation; kept in prefs.sectorAlerts as "state:<view>:mine" / "box:<view>:mine" (finlit/sector_alerts.py expands
//    "mine" to the groups of the shares held at each Friday run, so shares added later are covered; it counts as one alert).
//  - PeerPills (04 §2): each share as a pill coloured by its label against its own sector over 6 months, Leaders first, 4 then "+N more ▾" (3 on a phone).
//  - ForYouCard (02 §1.2): "For you this week" on Today.
//  - YourShort (02 §2): the short grouped view of "How your sectors are doing".
// Figures from lib/yourSectors.ts; peer labels from /api/sectors/<slug> (Gold and up; below that the pills carry no label). Describes, never advises.
// Styles: styles/pulse448.css (sx-yr, sx-fy, sx-pl, sx-ma).
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Link } from "react-router";
import { useQueries, useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../../lib/api";
import { useAuth } from "../../../lib/auth";
import { prefs, usePrefs } from "../../../lib/prefs";
import { useUI } from "../../../lib/ui";
import { useIsPhone } from "../../PhoneFold";
import { gl, sq, tw, wordsShow } from "../../../lib/groupWords";
import type { Board, IndustryPage } from "../../../lib/sectors";
import type { SectorHistory, StateKey } from "../../../lib/sectorHistory";
import { BOX, COLOUR, MEANING, ORDER, meansForYou, risingOf, short } from "../../../lib/pulsePack";
import { allValued, bothPages, byPeer, forYou, pct, shares, stayWords, timeInState, typicalWeeks, valueOf, yourGroups, yourLead, type HeldShare, type NextRow, type PeerWord, type YourGroup } from "../../../lib/yourSectors";
import { shortName } from "../../../lib/companyLabel";
import { BoxChip, StateChip, Tip, Wallet } from "./Common";
import { useBarTips } from "./TodayBrief";
import { afterDot, capFirst } from "../../../lib/dots";

// ------------------------------------------------------------------------------------------------ the drawn bell (07 M8: one bell icon everywhere)
export const BellIcon = () => <svg className="sx-bell" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" /></svg>;

// ------------------------------------------------------------------------------------------------ one alert for all your sectors
const MINE_KINDS = [{ k: "state", label: "When one changes state on Sector Pulse" }, { k: "box", label: "When one changes box on Sector Rotation" }] as const;
/** `short` (task #537, B11): in a toolbar the button reads "Alert me" ("Alert on" once set), as in Inside a sector; its accessible name keeps the sentence. */
export function MySectorsAlert({ count, short: inBar = false }: { count: number; short?: boolean }) {
  const { user } = useAuth(), { plan } = useUI(), phone = useIsPhone();
  const view = wordsShow(), ns = view === "sectors" ? "sectors" : "industries";
  const all = usePrefs().sectorAlerts ?? [];
  const set = MINE_KINDS.map((x) => x.k).filter((k) => all.includes(`${k}:${view}:mine`));
  const on = set.length > 0;
  const [open, setOpen] = useState(false), [pick, setPick] = useState<string[]>(["state", "box"]);
  const btn = useRef<HTMLButtonElement>(null), box = useRef<HTMLDivElement>(null), id = "sx-ma-" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  useEffect(() => {
    if (!open) return;
    box.current?.querySelector<HTMLElement>("input, button")?.focus();
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    const away = (e: MouseEvent) => { const t = e.target as Node; if (!btn.current?.contains(t) && !box.current?.contains(t)) setOpen(false); };
    addEventListener("keydown", key); addEventListener("mousedown", away);
    return () => { removeEventListener("keydown", key); removeEventListener("mousedown", away); };
  }, [open]);
  const save = (kinds: string[]) => {
    const rest = all.filter((e) => !e.endsWith(`:${view}:mine`));
    prefs.set({ sectorAlerts: [...rest, ...kinds.map((k) => `${k}:${view}:mine`)] });
    setOpen(false); btn.current?.focus();
  };
  const sentence = on ? `Alert on for your ${ns}` : `Get an alert when your ${ns} change`;
  const label = inBar ? (on ? "Alert on ✓" : "Alert me") : on ? (phone ? "Alert on ✓" : `Alert on for your ${ns} ✓`) : (phone ? "Get alerts" : `Get an alert when your ${ns} change`);
  return (
    <span className="sx-ma">
      <button ref={btn} type="button" className={"sx-ma-b" + (on ? " on" : "")} aria-expanded={open} aria-controls={id} aria-label={inBar ? sentence : undefined} onClick={() => { setPick(on ? set : ["state", "box"]); setOpen((v) => !v); }}><BellIcon />{label}</button>
      {open && <div ref={box} id={id} className="sx-ma-pop" role="dialog" aria-label={`One alert for all ${count} of your ${ns}`}>
        <b>One alert for all {count} of your {ns}</b>
        {!user ? <p><Link to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`}>Sign in</Link> to set this alert.</p>
          : plan === "basic" ? <p>Alerts on your {ns} come with the Platinum plan, as the rest of this page.</p>
          : <>
            {MINE_KINDS.map((x) => <label key={x.k}><input type="checkbox" checked={pick.includes(x.k)} onChange={(e) => setPick(e.target.checked ? [...pick, x.k] : pick.filter((k) => k !== x.k))} />{x.label}</label>)}
            <p>Sent after the Friday update. {tw("Industries")} of shares you add later are covered too.</p>
            <div>{on ? <button type="button" className="sx-go2" onClick={() => save([])}>Turn off</button>
              : <button type="button" className="sx-go" disabled={!pick.length} onClick={() => save(pick)}>Turn on</button>}
              {on && pick.length > 0 && <button type="button" className="sx-go" onClick={() => save(pick)}>Save</button>}
              <button type="button" className="sx-go2" onClick={() => { setOpen(false); btn.current?.focus(); }}>Cancel</button></div>
          </>}
      </div>}
    </span>
  );
}

// ------------------------------------------------------------------------------------------------ peer labels
const PEER_CLASS: Record<string, string> = { Leader: "lead", "In line": "line", Laggard: "lag" };
/** The member's shares' peer labels, from each of their groups' pages (Gold and up). Symbol -> label; a share its page does not count has no label. */
export function usePeerLabels(slugs: string[]): Map<string, PeerWord> {
  const view = wordsShow();
  const qs = useQueries({ queries: slugs.map((slug) => ({ queryKey: ["sectors", "page", slug, view], queryFn: () => apiGet<IndustryPage>(`/api/sectors/${encodeURIComponent(slug)}` + sq()), staleTime: 300_000, retry: false })) });
  return useMemo(() => {
    const m = new Map<string, PeerWord>();
    for (const q of qs) for (const s of q.data?.stocks ?? []) if (s.peer_label === "Leader" || s.peer_label === "In line" || s.peer_label === "Laggard") m.set(s.symbol.toUpperCase(), s.peer_label);
    return m;
  }, [qs.map((q) => q.dataUpdatedAt).join(",")]);   // eslint-disable-line react-hooks/exhaustive-deps
}
/** Task #537 (J4): the short company name of each of the member's shares (the NSE name without "Limited"), from the same stock lists; for the chips' hover. */
export function useShareNames(slugs: string[]): Map<string, string> {
  const view = wordsShow();
  const qs = useQueries({ queries: slugs.map((slug) => ({ queryKey: ["sectors", "page", slug, view], queryFn: () => apiGet<IndustryPage>(`/api/sectors/${encodeURIComponent(slug)}` + sq()), staleTime: 300_000, retry: false })) });
  return useMemo(() => {
    const m = new Map<string, string>();
    for (const q of qs) for (const s of q.data?.stocks ?? []) { const n = shortName(s.name); if (n && n.toUpperCase() !== s.symbol.toUpperCase()) m.set(s.symbol.toUpperCase(), n); }
    return m;
  }, [qs.map((q) => q.dataUpdatedAt).join(",")]);   // eslint-disable-line react-hooks/exhaustive-deps
}
/** Task #537 (B11, J4): your shares as 24 px outline chips with a 6 px dot for the label; the ticker only, the company's name on hover; "+N more" a text link. */
export function PeerPills({ syms, labels, groupName, names }: { syms: { symbol: string; wl?: boolean }[]; labels: Map<string, PeerWord>; groupName: string; names?: Map<string, string> }) {
  const [open, setOpen] = useState(false), phone = useIsPhone(), first = phone ? 3 : 4;
  const list = byPeer(syms.map((s) => ({ ...s, label: labels.get(s.symbol) ?? null })));
  const shown = open ? list : list.slice(0, first);
  const hover = (s: { symbol: string; label: PeerWord; wl?: boolean }) => [names?.get(s.symbol) ?? s.symbol, s.label ? `${s.label} in its ${tw("industry")}` : "no label", s.wl ? "watchlist" : ""].filter(Boolean).map(afterDot).join(" · ");
  return (
    <span className="sx-peerpills">{shown.map((s) => <Link key={s.symbol} to={`/stocks/${s.symbol}`} className={"sx-pl sx-pl-" + (s.label ? PEER_CLASS[s.label] : "none") + (s.wl ? " sx-wl" : "")}
      title={hover(s)} aria-label={`${s.symbol}, ${s.label ?? "no label"}`} data-sym={s.symbol}><i aria-hidden="true" />{s.symbol}</Link>)}
      {list.length > first && <button type="button" className="sx-pmore2" aria-expanded={open} aria-label={open ? `Show fewer of your shares in ${groupName}` : `Show ${list.length - first} more of your shares in ${groupName}`} onClick={() => setOpen(!open)}>{open ? "Show fewer ▴" : `+${list.length - first} more ▾`}</button>}
    </span>
  );
}

// ------------------------------------------------------------------------------------------------ For you this week (Today)
export function ForYouCard({ b, h, held, labelOf }: { b: Board; h: SectorHistory | undefined; held: HeldShare[]; labels?: Map<string, PeerWord>; labelOf: (k: StateKey) => string }) {
  // task #537 (dev pack 47: T1, T9, K9): the left half of Today. The verdict, the portfolio by state as one bar (each part answers on hover), the sectors that
  // changed as rows (name, weight, was → now, your shares), then every sector at a glance by weight; the sentences it replaces move into the i
  const noun = wordsShow() === "sectors" ? "sector" : "industry", ns = noun === "sector" ? "sectors" : "industries";
  const groups = useMemo(() => yourGroups(b.rows, held, h), [b.rows, held, h]);
  const tips = useBarTips();
  if (!groups.length) return null;
  const whole = allValued(held), f = forYou(groups, held, noun, whole);
  const total = f.total, nShares = held.length, of = whole ? "of your portfolio" : "of the value counted";
  const share = (v: number) => (total > 0 ? (v / total) * 100 : 0);
  const states = ORDER.filter((k) => groups.some((g) => g.key === k)).map((k) => ({ k, gs: groups.filter((g) => g.key === k).sort((a, c) => c.value - a.value) }))
    .map((x) => ({ ...x, p: share(x.gs.reduce((a, g) => a + g.value, 0)) })).filter((x) => x.p > 0).sort((a, c) => c.p - a.p);
  const byValue = [...groups].sort((a, c) => c.value - a.value), maxV = byValue[0]?.value || 1;
  const s = f.share, cmp = s ? (s.p === s.w ? "same as a week ago" : `${s.p > s.w ? "up" : "down"} from ${s.w}% a week ago`) : null;
  const help = [f.head.rest.trim(), f.value, f.state ? `${labelOf(f.state)} means ${lcFirst(MEANING_PLAIN[f.state](noun))}` : null].filter(Boolean).join(" ");
  return (
    <article className="spx-you spx-you-l spx-you9" aria-labelledby="spx-you-h" data-testid="for-you">
      <p className="spx-k" id="spx-you-h">For you this week<span className="spx-k-sub">Your {nShares} {nShares === 1 ? "share" : "shares"}, in {groups.length} {groups.length === 1 ? noun : ns}</span>
        {help && <Tip label="About “For you this week”" text={help} />}</p>
      <p className="spx-verdict spx-verdict-l"><b>{f.head.b}</b></p>
      {total > 0 && states.length > 0 && <figure className="spx-pf" aria-label={s ? `${s.p}% ${of} is in ${s.phrase}, ${cmp}.` : undefined}>
        {s && <figcaption><b>{s.p}%</b> in {s.phrase} <small>{cmp}</small></figcaption>}
        <div className={"spx-pfb" + tips.hov("pf")}>{states.map((x) => (
          <i key={x.k} style={{ flex: `${Math.max(1, Math.round(x.p))} 1 0`, background: COLOUR[x.k], color: INK_ON[x.k] }} {...tips.part(`pf:${x.k}`, `${labelOf(x.k)} ${pct(x.p)} ${of}`,
            <><b>{labelOf(x.k)} · {capFirst(pct(x.p))} {of}</b><span className="spx-tt-l">{x.gs.map((g, i) => <span key={g.row.slug}>{i > 0 && <br />}{short(g.row.name)} <em>{pct(share(g.value))}</em></span>)}</span></>)}>{x.p >= 8 ? pct(x.p) : ""}</i>))}</div>
        <ul className="spx-legend spx-legend-l spx-legend-pf" aria-hidden="true">{states.map((x) => <li key={x.k}><i className="spx-sw" style={{ background: COLOUR[x.k] }} />{labelOf(x.k)} <b>{pct(x.p)}</b></li>)}</ul>
      </figure>}
      {f.changed.length > 0 && <ul className="spx-rows" aria-label={`Your ${ns} that changed this week`}>{f.changed.map((g) => {
        const corner = g.row.rotation?.corner && g.row.rotation.corner !== "middle" ? BOX[g.row.rotation.corner].word : null;
        return (
          <li key={g.row.slug} className="spx-row spx-row-l"><Link to={gl(g.row.slug)} title={corner ? `On Sector Rotation: ${corner}` : undefined}>
            <span className="spx-nm">{short(g.row.name)}</span>
            {total > 0 && <span className="spx-w" aria-label={`${pct(share(g.value))} ${of}`}><i style={{ width: `${Math.max(2, Math.round((g.value / maxV) * 56))}px` }} />{pct(share(g.value))}</span>}
            <span className="spx-chg"><span className="spx-was"><span className="spx-vh">was </span>{labelOf(g.was!)}</span><i className="spx-to" aria-label="now">→</i><StateChip k={g.key} /></span>
            <span className="spx-tk" aria-label="Your shares">{g.shares.map((x, i) => <span key={x.symbol}>{i > 0 && <i aria-hidden="true">·</i>}{x.symbol}</span>)}</span>
          </Link></li>);
      })}</ul>}
      <div className="spx-glance"><p className="spx-glance-h">All your {ns} now{total > 0 && <small>by share {of}</small>}</p>
        <ul>{byValue.map((g) => {
          const chg = g.was != null && g.was !== g.key;
          return (
            <li key={g.row.slug} className={chg ? "is-chg" : undefined}><span className="spx-g-nm">{short(g.row.name)}{chg && <em>changed</em>}</span>
              {total > 0 && <span className="spx-g-w" aria-label={`${pct(share(g.value))} ${of}`}><i><s style={{ width: `${Math.round((g.value / maxV) * 100)}%` }} /></i><b>{pct(share(g.value))}</b></span>}
              <StateChip k={g.key} /></li>);
        })}</ul></div>
      <p className="spx-foot spx-acts"><button type="button" className="sx-tlink" onClick={() => document.dispatchEvent(new CustomEvent("finlit:step", { detail: "yours" }))}>See all your {ns} →</button>
        <span className="spx-alert"><MySectorsAlert count={groups.length} /></span></p>
      {tips.layer}
    </article>
  );
}
/** Text on a state's colour in the portfolio bar: white on the two dark ones. */
const INK_ON: Record<StateKey, string> = { crash: "var(--ui-on-seg-light)", rising: "var(--ui-on-seg-light)", bouncing: "var(--ui-on-seg-dark)", losing: "var(--ui-on-seg-dark)", sold_off: "var(--ui-on-seg-dark)", no_signal: "var(--ui-on-seg-dark)" };
const lcFirst = (s: string) => s[0].toLowerCase() + s.slice(1);
/** 02 §1.2 fix 3: the label's meaning where it first appears, from the labels card (04 §4). */
export const MEANING_PLAIN: Record<StateKey, (n: string) => string> = {
  rising: (n) => `Most of the ${n}'s stocks are above their short, medium and longer-term price levels. The rise is broad, not carried by a few names.`,
  bouncing: (n) => `After a fall, most of the ${n}'s stocks turned up together within a few days. It is the first sign of a recovery, and it can still fade.`,
  crash: (n) => `The same broad bounce, but after a deep fall in which almost every stock in the ${n} hit a new low.`,
  losing: (n) => `A bounce or a rise that is losing support: fewer of the ${n}'s stocks are still going up.`,
  sold_off: (n) => `Most of the ${n}'s stocks have fallen below their usual price level, and they have not turned up together yet.`,
  no_signal: (n) => `No fall, bounce or broad rise: the ${n}'s stocks are not moving together.`,
};

// ------------------------------------------------------------------------------------------------ the short "Your sectors" view
export function useTypicalWeeks() {
  const view = wordsShow();
  const q = useQuery<{ rows: NextRow[] }, ApiError>({ queryKey: ["sector-next", view], queryFn: () => apiGet("/api/sector-next" + sq()), staleTime: 3_600_000, retry: false });
  return useMemo(() => typicalWeeks(q.data?.rows), [q.data]);
}
export function YourShort({ b, h, held, by, labels, labelOf, wlSet, names }: { b: Board; h: SectorHistory | undefined; held: HeldShare[]; by: "value" | "count"; labels: Map<string, PeerWord>; labelOf: (k: StateKey) => string; wlSet: Set<string>;
  /** task #537 (J4): short company names, for the chips' hover */ names?: Map<string, string> }) {
  // task #537 (dev pack 47 v4.4: B11, H2, J3): the verdict, the portfolio bar by state, the label line, one column header, then one group per state with the
  // state as a column (a darker hairline where the next state starts); time in a state in words, the Rotation box with "Both pages, read together", stocks rising
  // with a small meter and your shares as outline chips. The sentences that do not fit one line (the rest of the verdict, the label note) are in the i's.
  const noun = wordsShow() === "sectors" ? "sector" : "industry", ns = noun === "sector" ? "sectors" : "industries";
  const groups = useMemo(() => yourGroups(b.rows, held, h), [b.rows, held, h]);
  const usual = useTypicalWeeks();
  const [tab, setTab] = useState<StateKey | "all">("all"), [more, setMore] = useState<Set<StateKey>>(new Set());
  const total = held.reduce((a, x) => a + valueOf(x), 0);
  const whole = allValued(held), ofP = whole ? "of portfolio" : "of the value counted";   // the Gold check of 29 Nov 2026
  const lead = yourLead(groups, held, by, noun, whole);
  const states = ORDER.filter((k) => groups.some((g) => g.key === k));
  const tips = useBarTips();
  const segs = (() => {   // the bar: one segment per state, sized by value or by count; shares with no group grey
    const vals = states.map((k) => groups.filter((g) => g.key === k).reduce((a, g) => a + (by === "value" ? g.value : 1), 0));
    const none = by === "value" ? held.filter((x) => !x.slug).reduce((a, x) => a + valueOf(x), 0) : 0;
    const p = shares([...vals, none]);
    return [...states.map((k, i) => ({ k: k as StateKey | "none", p: p[i] })), { k: "none" as const, p: p[p.length - 1] }].filter((x) => x.p > 0);
  })();
  const peer = (() => {
    const all = groups.flatMap((g) => g.shares.map((s) => ({ s, g })));
    const n = (w: PeerWord) => all.filter((x) => (labels.get(x.s.symbol) ?? null) === w).length;
    const big = [...groups].sort((a, c) => c.value - a.value)[0];
    const inBig = big ? groups.filter((g) => g.key === big.key).flatMap((g) => g.shares) : [];
    const leaders = inBig.filter((s) => labels.get(s.symbol) === "Leader").length;
    return { lead: n("Leader"), line: n("In line"), lag: n("Laggard"), none: n(null), note: big && inBig.length >= 3 ? `In ${groupWord(big.key, ns)}, ${leaders} of your ${inBig.length} shares ${leaders === 1 ? "is a Leader" : "are Leaders"}.` : null };
  })();
  if (!groups.length) return null;
  const shown = tab === "all" ? states : [tab];
  const barOf = by === "value" ? ofP.replace("of portfolio", "of your portfolio") : "of your shares";
  const segName = (k: StateKey | "none") => (k === "none" ? `no NSE ${noun}` : labelOf(k));
  return (
    <div className="sx-yr spx-yrcol">
      {lead && <p className="sx-yr-lead spx-lead-l"><b>{lead.b}</b></p>}
      <div className={"sx-vbar spx-pbar" + tips.hov("yb")} role="group" aria-label={by === "value" ? (whole ? "Your portfolio by state" : "The value counted, by state") : "Your shares by state"}>
        {segs.map((x) => { const gs = x.k === "none" ? [] : groups.filter((g) => g.key === x.k).sort((a, c) => c.value - a.value); return (
          <i key={x.k} style={{ flex: `${x.p} 1 0`, background: x.k === "none" ? undefined : COLOUR[x.k], color: x.k === "none" ? undefined : INK_ON[x.k] }}
            {...tips.part(`yb:${x.k}`, `${segName(x.k)} ${pct(x.p)} ${barOf}`, <><b>{segName(x.k)} · {capFirst(pct(x.p))} {barOf}</b>{gs.length > 0 && <span className="spx-tt-l">{gs.map((g, i) => <span key={g.row.slug}>{i > 0 && <br />}{short(g.row.name)}{by === "value" && total > 0 && <em> {pct((g.value / total) * 100)}</em>}</span>)}</span>}</>, x.k === "none" ? "sx-vbar-none" : "")}>{x.p >= 8 ? pct(x.p) : ""}</i>); })}</div>
      <p className="sx-peerline">Your shares vs their {noun}<Tip label={`About “Your shares against their own ${noun}”`} text={`Each share is compared with the other stocks in its own ${noun} over 6 months. Leader: ahead of most of them. In line: in the middle. Laggard: behind most of them. No label: too few comparable stocks.${peer.note ? " " + peer.note : ""}`} />{" "}
        {peer.lead + peer.line + peer.lag > 0 && <span className="spx-peerbar" aria-hidden="true">{peer.lead > 0 && <i className="spx-pb-lead" style={{ flex: `${peer.lead} 1 0` }} />}{peer.line > 0 && <i className="spx-pb-line" style={{ flex: `${peer.line} 1 0` }} />}{peer.lag > 0 && <i className="spx-pb-lag" style={{ flex: `${peer.lag} 1 0` }} />}</span>}
        <span className="sx-pl sx-pl-lead"><i aria-hidden="true" />{peer.lead} {peer.lead === 1 ? "Leader" : "Leaders"}</span><span className="sx-pl sx-pl-line"><i aria-hidden="true" />{peer.line} In line</span>
        <span className="sx-pl sx-pl-lag"><i aria-hidden="true" />{peer.lag} {peer.lag === 1 ? "Laggard" : "Laggards"}</span>{peer.none > 0 && <span className="sx-pl sx-pl-none"><i aria-hidden="true" />{peer.none} No label</span>}</p>
      <div className="sx-fl sx-stabs" role="group" aria-label={`Your ${ns} by state`}>
        <button type="button" aria-pressed={tab === "all"} onClick={() => setTab("all")}>All <small>{groups.length}</small></button>
        {states.map((k) => <button key={k} type="button" aria-pressed={tab === k} onClick={() => setTab(k)}><i className="sx-dot" style={{ background: COLOUR[k] }} aria-hidden="true" />{labelOf(k)} <small>{groups.filter((g) => g.key === k).length}</small></button>)}
      </div>
      {/* the column header (H2, J3) on a wide screen; on a phone it goes and the three i's sit on one line */}
      <p className="sx-yr-keys">Time in a state<Tip label="About “Time in a state”" text={TIME_HELP_OF(noun, ns)} /> · {by === "value" ? (whole ? "% of your portfolio" : "% of the value counted") : "Your shares"}<Tip label={by === "value" ? "About “% of your portfolio”" : "About “Your shares”"} text={by === "value" ? VALUE_HELP(noun, whole) : COUNT_HELP(noun)} /> · Share colours<Tip label="About “Share colours”" text={SHARES_HELP(noun)} /></p>
      <div className="spx-yr-head">
        <span>{noun === "sector" ? "Sector" : "Industry"}<small>how long in this state<Tip label="About “Time in a state”" text={TIME_HELP_OF(noun, ns)} /></small></span>
        <span className="spx-yr-sth">State<small>Sector Pulse, this week</small></span>
        <span>On Sector Rotation<small>6 months against other {ns}<Tip label="About “On Sector Rotation”" text={BOTH_HELP(noun, ns)} /></small></span>
        <span>Stocks rising now<small>{by === "value" ? (whole ? "share of your portfolio" : "share of the value counted") : "how many of your shares"}<Tip label={by === "value" ? "About “% of your portfolio”" : "About “Your shares”"} text={by === "value" ? VALUE_HELP(noun, whole) : COUNT_HELP(noun)} /></small></span>
        <span>Your shares<small>colour: against their {noun}<Tip label="About “Share colours”" text={SHARES_HELP(noun)} /></small></span></div>
      {shown.map((k) => {
        const gs = groups.filter((g) => g.key === k).sort((a, c) => c.value - a.value), nSh = gs.reduce((a, g) => a + g.shares.length, 0), v = gs.reduce((a, g) => a + g.value, 0);
        const cut = gs.length > 6 && !more.has(k), rows = cut ? gs.slice(0, 5) : gs;
        const means = new Map<string, YourGroup[]>();   // the rows keep the order they had under each meaning's line (which is now the name's hover)
        for (const g of rows) { const m = meansForYou(g.row).text; means.set(m, [...(means.get(m) ?? []), g]); }
        const facts = `${gs.length} ${gs.length === 1 ? noun : ns} · ${capFirst(nSh)} ${nSh === 1 ? "share" : "shares"}${by === "value" && total > 0 ? ` · ${capFirst(pct((v / total) * 100))} ${ofP}` : ""}`;
        return (
          <section key={k} className="sx-yr-card" aria-label={`${labelOf(k)}: ${facts}`} data-state={k}>
            {[...means.entries()].flatMap(([m, list]) => list.map((g) => {
              const st = stayWords(timeInState(h, g.row.slug), usual[g.key], "state"), up = risingOf(g.row), bo = bothPages(g.key, g.row.rotation?.corner, noun);
              const own = g.shares.some((x) => !wlSet.has(x.symbol)), fill = up != null && g.row.stocks_counted ? Math.round((up / g.row.stocks_counted) * 100) : null;
              return (
                <div key={g.row.slug} className="sx-yr-row">
                  <span><span><Link className="sp-ind" to={gl(g.row.slug)} title={m}>{short(g.row.name)}</Link>{own && <>{"\u2060"}<Wallet /></>}</span>
                    {st && <small className={"spx-dur" + (st.tint ? " is-long is-long2" : "")} title={st.label}><span className="spx-dur-w">{st.now}</span>{st.usual && <span className="spx-dur-u">{st.usual}</span>}</small>}</span>
                  <span className="spx-yr-st"><StateChip k={g.key} /></span>
                  <span><BoxChip corner={g.row.rotation?.corner} />{g.row.rotation?.rank != null && <small className="sp-rank">rank {g.row.rotation.rank} of {g.row.rotation.ranked}</small>}
                    {bo && <small className={"spx-both spx-both-" + bo.tone}><i aria-hidden="true" /><b>{bo.b}:</b> {bo.text}</small>}</span>
                  <span><b>{fill != null && <span className="spx-meter spx-meter-s" aria-hidden="true"><i style={{ width: `${fill}%` }} /><em /></span>}{up ?? "–"} of {g.row.stocks_counted}<span className="spx-vh"> rising</span></b>
                    {by === "value" ? total > 0 && <small>{pct((g.value / total) * 100)} {ofP}</small> : <small>{g.shares.length} of your shares</small>}</span>
                  <span><PeerPills syms={g.shares.map((x) => ({ symbol: x.symbol, wl: wlSet.has(x.symbol) }))} labels={labels} names={names} groupName={short(g.row.name)} /></span>
                </div>);
            }))}
            {cut && <button type="button" className="sx-tlink" aria-expanded={false} onClick={() => setMore((x) => new Set(x).add(k))}>Show the other {gs.length - rows.length} {ns} ▾</button>}
          </section>);
      })}
      {tips.layer}
    </div>
  );
}
const groupWord = (k: StateKey, ns: string) => (k === "sold_off" ? `${ns} below trend` : `${ns} ${k === "no_signal" ? "with no clear signal" : MEANING_SHORT[k]}`);
const MEANING_SHORT: Record<StateKey, string> = { rising: "rising together", bouncing: "bouncing back", crash: "bouncing back after a deep fall", losing: "losing steam", sold_off: "below trend", no_signal: "with no clear signal" };
const TIME_HELP_OF = (n: string, ns: string) => `Weeks the ${n} has spent in the state it is in now, against how long ${ns} usually stayed in that state over the last year. A stay twice the usual or more is tinted.`;
const VALUE_HELP = (n: string, whole = true) => whole ? `How much of your portfolio's value sits in this ${n}. Each share counts as quantity × its last close, so a big holding counts more than a small one.`
  : `How much of the value counted sits in this ${n}: only the shares with a quantity and a last close are counted, each as quantity × its last close.`;
const COUNT_HELP = (n: string) => `How many of your shares are in this ${n}, each counted once whatever its size.`;
const SHARES_HELP = (n: string) => `Your shares in this ${n}, coloured by how each does against its own ${n}: green Leader, grey In line, red Laggard. Point at one for the company's name. Press +N more to see the rest.`;
/** H2: why the other page is here. */
const BOTH_HELP = (n: string, ns: string) => `Why Sector Rotation is here. Sector Pulse tells you whether a ${n}'s stocks are turning up now, over the last few weeks. Sector Rotation tells you whether the ${n} has beaten the other ${ns} over 6 months. Read together: a turn in a ${n} that is already ahead is a trend carrying on; a turn in a ${n} that is still behind is early and less proven.`;
void MEANING;
