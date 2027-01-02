// Task #887 (docs/finlit-ai/UPGRADE-PLAN.md L1a, Banks part 3): "Bank KPIs from its filings", a card in a bank's Ratios section. The ten KPIs of the
// Industry KPI registry (CASA, NIM, gross and net NPA, PCR, credit cost, CRAR, CET1, RoA, RoE), the last five quarters, each figure the bank's own,
// with its document, page and date (and a link to the exchange's copy); each blank a dash that says why (never 0.00, never worked out by FinLit).
// Data: GET /api/kpi-registry/company/<symbol> (public, the same for every plan, so no gate). Styles: styles/bank-kpis.css, scoped to .bkk.
// Describes the bank's filings; not a recommendation.
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../lib/api";
import { Icon } from "../lib/icons";
import { HScroll } from "../components/HScroll";
import { blanks, counts, day, exchangeLink, figure, source, why, type KpiCell, type KpiCompany } from "../lib/bankKpis";
import "../styles/bank-kpis.css";

function Cell({ c }: { c?: KpiCell }) {
  if (!c) return <td className="bkk-na">–</td>;
  if (c.value == null) {
    const w = why(c);
    return <td className="bkk-na"><span title={w} aria-label={`No figure: ${w}`}>–</span></td>;
  }
  const where = source(c), link = exchangeLink(c);
  return (
    <td>{link
      ? <a href={link} target="_blank" rel="noopener noreferrer" title={where} aria-label={`${figure(c)}, ${where}`}>{figure(c)}</a>
      : <span title={where}>{figure(c)}</span>}</td>
  );
}

export function BankKpis({ symbol }: { symbol: string }) {
  const q = useQuery({
    queryKey: ["kpi-registry", symbol], staleTime: 10 * 60_000, retry: 1, enabled: !!symbol,
    queryFn: () => apiGet<KpiCompany>(`/api/kpi-registry/company/${encodeURIComponent(symbol)}`),
  });
  if (q.isPending) return <div className="bkk card acc"><div className="skeleton" style={{ height: 160 }} /></div>;
  if (q.isError) {
    return (
      <div className="bkk card acc" role="status">
        <div className="card-h"><h3><span className="ci"><Icon name="table" /></span>Bank KPIs from its filings</h3></div>
        <p className="faint">The bank's KPIs could not load just now. <button type="button" className="btn sm" onClick={() => { void q.refetch(); }}>Try again</button></p>
      </div>
    );
  }
  const d = q.data;
  if (!d?.industry || !d.company || !d.kpis?.length || !d.quarters?.length) return null;    // a company outside the registry's industries: no card
  // 25 Dec 2026: a quarter or a measure with no figure at all is named in the note, not drawn as a column or row of dashes
  const at = (id: string, quarter: string) => d.company!.kpis[id]?.find((c) => c.quarter === quarter)?.value ?? null;
  const qs0 = d.quarters.filter((x) => d.kpis!.some((k) => at(k.id, x.quarter) != null)), qs = qs0.length ? qs0 : d.quarters;
  const kp0 = d.kpis.filter((k) => qs.some((x) => at(k.id, x.quarter) != null)), kpis = kp0.length ? kp0 : d.kpis;
  const n = counts(d), empty = blanks(d), late = d.quarters.filter((x) => !qs.includes(x)).map((x) => x.quarter), left = d.kpis.filter((k) => !kpis.includes(k)).map((k) => k.name);
  // not one figure read yet: one line that says so, not a table of dashes
  if (!n.filled) return (
    <div className="bkk card acc" id="bank-kpis">
      <div className="card-h"><h3><span className="ci"><Icon name="table" /></span>Lending figures from its filings</h3></div>
      <p className="bkk-sub faint">{d.kpis.slice(0, 3).map((k) => k.name).join(", ")} and {d.kpis.length - 3} other figures have not been read from this company's filings yet. They appear here, each with its document and page, once they are.</p>
    </div>);
  return (
    <div className="bkk card acc" id="bank-kpis">
      <div className="card-h"><h3><span className="ci"><Icon name="table" /></span>Bank KPIs from its filings</h3>
        <span className="chip ghost">{n.filled} of {n.cells} filed</span></div>
      <p className="bkk-sub faint">Each figure is the bank's own, from the filing, page and date on it (point at or tap a figure; it opens the exchange's copy).
        A dash says why it is blank: a figure the bank does not file is never shown as 0.00.</p>
      <HScroll label="bank KPIs" zoom={false}>
        <table className="tbl bkk-t">
          <thead><tr><th scope="col">KPI</th>{qs.map((x) => <th scope="col" key={x.quarter}>{x.quarter}</th>)}</tr></thead>
          <tbody>
            {kpis.map((k) => (
              <tr key={k.id}>
                <th scope="row" title={`${k.definition} ${k.howRead}`}>{k.name}</th>
                {qs.map((x) => <Cell key={x.quarter} c={d.company!.kpis[k.id]?.find((c) => c.quarter === x.quarter)} />)}
              </tr>
            ))}
          </tbody>
        </table>
      </HScroll>
      {(late.length > 0 || left.length > 0) && <p className="bkk-foot faint">{late.length > 0 && `No figure read yet for ${late.join(", ")}. `}{left.length > 0 && `Not given in its filings: ${left.join(", ")}.`}</p>}
      {empty.length > 0 && (
        <details className="bkk-why">
          <summary>Why some cells are blank ({qs[0].quarter})</summary>
          <ul>{empty.map((b) => <li key={b.kpi}><b>{b.kpi}:</b> {b.why}</li>)}</ul>
        </details>
      )}
      <p className="bkk-foot faint">Read with the bank's own past first: each bank states its own base for NIM, PCR and credit cost.
        {d.asOf ? ` As of ${day(d.asOf)}.` : ""} Describes the bank's filings; not a recommendation. Information only, not investment advice.</p>
    </div>
  );
}
