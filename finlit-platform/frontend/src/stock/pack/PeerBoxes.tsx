// 13 Comparison with peers, "Its closest peers" (developer file 54; founder, 29 Nov 2026: "remove the bubble and see how we can improve the boxes beside
// it, content wise"). The bubble map is gone. In its place: where the company ranks among the group on six measures (each with the others' range), then one
// box a company with the same six figures and, for each peer, one line on how it differs from the company. The figures are FinLit's screener figures (the
// Screener's and 14's "In numbers" definitions), read when the section comes near the screen; until then the peer list's own market value, P/E and ROE.
// The words come from lib/peerCompare. Describes; never advice.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { prefetchStock, type PeerItem } from "../../lib/api";
import { useUniverse } from "../../lib/screener";
import { dateIN } from "../../lib/format";
import { failureText } from "../../lib/sectors";
import { PEER_MEASURES, againstLine, fmtPeer, othersRange, peerTable, rankWord, sortPeers, type PeerKey } from "../../lib/peerCompare";
import { CoLogo } from "../../components/CoLogo";
import { Tip } from "../../components/sectors/pack/Common";
import { codeText, coTitle } from "../../lib/companyLabel";
import "./peers54.css";

/** True once the element has come within a screen of the viewport (or at once where IntersectionObserver is missing), so the screener's figures are only
 *  read for a reader who gets this far. */
function useNear(): [(el: HTMLElement | null) => void, boolean] {
  const [on, setOn] = useState(typeof IntersectionObserver === "undefined");
  const io = useRef<IntersectionObserver | null>(null);
  const ref = useCallback((el: HTMLElement | null) => {
    io.current?.disconnect(); io.current = null;
    if (!el || on) return;
    io.current = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { setOn(true); io.current?.disconnect(); } }, { rootMargin: "800px 0px" });
    io.current.observe(el);
  }, [on]);
  useEffect(() => () => io.current?.disconnect(), []);
  return [ref, on];
}

type Props = { self: string; selfName: string; short: string; me: { market_cap: number | null; pe: number | null; roe: number | null }; peers: PeerItem[]; score: ((sym: string) => number | null) | null };
export function PeerBoxes({ self, selfName, short, me, peers, score }: Props) {
  const nav = useNavigate(), qc = useQueryClient();
  const [ref, near] = useNear();
  const u = useUniverse(near);
  const [by, setBy] = useState<PeerKey | "list">("market_cap");
  const cos = useMemo(() => peerTable(u.data?.rows, [{ symbol: self, name: selfName, ...me }, ...peers.map((p) => ({ symbol: p.symbol, name: p.name, market_cap: p.market_cap, pe: p.pe, roe: p.roe }))]), [u.data, self, selfName, me, peers]);
  const mine = cos[0], others = sortPeers(cos.slice(1), by), n = cos.length;
  const waiting = near ? u.isLoading : true;
  const blank = (v: number | null) => (v == null && waiting ? "…" : null);
  const go = (sym: string) => (e: React.MouseEvent) => { e.preventDefault(); nav(`/stocks/${sym}`); };
  const cols = (c: (typeof cos)[number]) => PEER_MEASURES.map((m) => (
    <span key={m.key} className="pc54-v"><span className="pc54-l">{m.col}</span><b>{blank(c.v[m.key]) ?? (m.key === "pe" && c.loss ? "Loss" : fmtPeer(m.key, c.v[m.key]))}</b></span>));
  return (
    <div className="pc54" ref={ref}>
      <div className="pc54-ranks">
        <h3 className="pc54-h">Where {short} ranks among these {n}<Tip text={`Each measure ranks the ${n} companies, ${short} included, by FinLit's screener figures; a company without a figure is left out of that measure (a loss-making company has no P/E). "Others" is the range of the other ${n - 1}.`} label="About the ranks" /></h3>
        <ul className="pc54-tiles">
          {PEER_MEASURES.map((m) => {
            const r = othersRange(cos, m.key, self);
            return <li key={m.key} className="pc54-t"><span className="pc54-k">{m.col}<Tip text={`${m.col}: ${m.what}.`} label={`About ${m.col}`} /></span>
              <b className="pc54-me">{blank(mine.v[m.key]) ?? (m.key === "pe" && mine.loss ? "Loss" : fmtPeer(m.key, mine.v[m.key]))}</b>
              <span className="pc54-r">{waiting && mine.v[m.key] == null ? "Loading the figures…" : rankWord(cos, m.key, self)}</span>
              {r && <small className="pc54-o">{r}</small>}</li>;
          })}
        </ul>
      </div>
      <div className="pc54-bar">
        <label className="pc54-sort">Sort the peers by <select value={by} onChange={(e) => setBy(e.target.value as PeerKey | "list")}>{PEER_MEASURES.map((m) => <option key={m.key} value={m.key}>{m.col}</option>)}<option value="list">The data provider's order</option></select></label>
        {u.isError ? <span className="pc54-err" role="status">Some figures could not be loaded: {failureText(u.error)} <button type="button" className="mf-linkbtn" onClick={() => u.refetch()}>Try again</button></span>
          : <span className="pc54-src">{u.data?.asOf ? `FinLit's screener figures of ${dateIN(u.data.asOf)}` : "FinLit's screener figures"}</span>}
      </div>
      <div className="pc54-head" aria-hidden="true"><span /><span>Company</span>{score && <span>Prism</span>}{PEER_MEASURES.map((m) => <span key={m.key}>{m.col}</span>)}</div>
      <ul className={"pc54-list" + (score ? " pc54-pz" : "")} aria-label={`${short} and its ${n - 1} peers`}>
        <li className="pc54-row me"><CoLogo symbol={self} name={selfName} size={32} /><span className="pc54-nm"><b>{selfName}</b><span className="tk">{codeText(self)} · this company</span></span>
          {score && <span className="pc54-v pc54-sc"><span className="pc54-l">Prism</span><b>{score(self) ?? "–"}</b></span>}{cols(mine)}</li>
        {others.map((c) => {
          const line = againstLine(cos, c.symbol, self, short, codeText(c.symbol));
          return (
            <li key={c.symbol}><a className="pc54-row" href={`/stocks/${c.symbol}`} onClick={go(c.symbol)} onMouseEnter={() => prefetchStock(qc, c.symbol, 150)} onFocus={() => prefetchStock(qc, c.symbol, 150)}>
              <CoLogo symbol={c.symbol} name={c.name} size={32} /><span className="pc54-nm"><b title={coTitle({ symbol: c.symbol, name: c.name })}>{c.name}</b><span className="tk">{codeText(c.symbol)} · open its report</span></span>
              {score && <span className="pc54-v pc54-sc"><span className="pc54-l">Prism</span><b>{score(c.symbol) ?? "–"}</b></span>}{cols(c)}
              {line && <span className="pc54-vs"><span className="pc54-vsk">Against {short}</span>{line}</span>}
            </a></li>);
        })}
      </ul>
      <p className="sp-note pc54-foot">The companies the data provider lists as {short}'s peers. Figures are FinLit's screener figures, the same as on the Screener; a loss-making company has no P/E. Describes; not a recommendation.</p>
    </div>
  );
}
