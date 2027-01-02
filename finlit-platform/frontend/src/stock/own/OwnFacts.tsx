import { holderName } from "../../lib/changeWords";
import { factItems, pc2, type OwnFacts as Facts, type OwnInsights } from "../../lib/ownView";
import { Info } from "../../components/Info";
import { newInfo } from "../../lib/reportInfo";

const GROUP_WORD: Record<string, string> = { dii: "Domestic", fii: "Foreign", public: "Retail & others", government: "Government", promoters: "Promoter" };

/** "Also from the filing" (shareholders, pledge, share count, lock-in) and "Largest institutional holders". Each blank says why. */
export function OwnFacts({ ins }: { ins?: OwnInsights }) {
  const f: Facts | undefined = ins?.facts, prem = ins?.premium;
  const why = prem && prem.state !== "ok" ? (prem.reason ?? "").replace(/\s*\([A-Za-z]*(Error|Timeout)\)\s*$/, "") || null : null;
  const items = factItems(f, why);
  const holders = f?.top_holders ?? [];
  // 25 Dec 2026: when the provider did not answer, that sentence stood here six times beside an empty card; once is enough
  if (why && !holders.length && !items.some((it) => /\d/.test(String(it.value)))) return (
    <section className="ow-card" aria-label="Also from the filing"><h3 className="ow-h3">Also from the filing</h3>
      <p className="ow-note" role="status">Number of shareholders, pledged and locked-in shares and the largest institutional holders are not here right now. {why}</p></section>);
  return (
    <div className="ow-row">
      <section className="ow-card" aria-labelledby="ow-facts">
        <h3 id="ow-facts" className="ow-h3">Also from the filing</h3>
        {why && <p className="ow-note ow-why" role="status">{why}</p>}
        <div className="ow-facts">
          {items.map((it) => <div className="ow-fact" key={it.label}><span className="ow-small ow-muted">{it.label}<Info g={newInfo(it.label)} /></span><b>{it.value}</b><span className="ow-small ow-body">{it.note}</span></div>)}
        </div>
      </section>
      <section className="ow-card" aria-labelledby="ow-named">
        <div className="ow-sec-h"><h3 id="ow-named" className="ow-h3">Largest institutional holders</h3><span className="ow-small ow-muted">1% or more · A year ago → now{holders.some((h) => !h.year_ago) ? " · — not on that list then" : ""}</span></div>
        {holders.length ? holders.map((h) => (
          <div className="ow-holder" key={h.name}><span title={GROUP_WORD[h.group] ? `${GROUP_WORD[h.group]} institution` : undefined}>{holderName(h.name)}</span><span className="ow-muted">{!h.year_ago ? "—" : pc2(h.year_ago)} →</span><b>{pc2(h.now)}</b></div>
        )) : <p className="ow-note">{why ?? (prem?.has.holders === false && prem ? "The data provider lists no holder of 1% or more for this company." : "No named holder of 1% or more is listed for this company.")}</p>}
      </section>
    </div>
  );
}
