// Task #961, fix 4: the one Sector Pulse view that is open to everyone, the all-sectors table, with its date. Each sector's own page, the history and
// the stock lists stay in the plan; the server sends only these columns (finlit/open_access.py). Describes past prices; never advice.
import { dateIN, nf } from "../../lib/format";
import { useOpenList, useOpenSectors } from "../../lib/openAccess";
import { keyOf } from "../../lib/pulsePack";
import { stateWord } from "./pack/FullParts";
import "./opensectors.css";

const pct = (v: number | null) => (v == null ? "–" : `${nf(v, 0)}%`);
/** -4.2 is "4.2%" below; at a high it is 0.0%. */
const below = (v: number | null) => (v == null ? "–" : `${nf(Math.abs(Math.min(0, v)), 1)}%`);

export function OpenSectors() {
  const on = !!useOpenList().data?.sectorTable, q = useOpenSectors(on);
  if (!on || q.isError || (q.data && !q.data.rows?.length)) return null;   // not open, or not loaded: the lock card below says what the page holds
  if (!q.data) return <section className="card osx" aria-busy="true"><div className="skeleton" style={{ height: 320 }} /></section>;
  const rows = [...q.data.rows].sort((a, b) => (b.rising ?? -1) - (a.rising ?? -1) || a.name.localeCompare(b.name));
  return (
    <section className="card osx" aria-labelledby="osx-h">
      <h2 id="osx-h">All sectors today</h2>
      <p className="osx-d">Prices as of {dateIN(q.data.date)}. Open to everyone. A sector with more of its stocks rising comes first.</p>
      <div className="tw"><table>
        <thead><tr><th scope="col" className="fp-l">Sector</th><th scope="col" className="fp-l">State</th><th scope="col">Stocks rising</th><th scope="col">Below 1-year high</th><th scope="col">Stocks counted</th></tr></thead>
        <tbody>{rows.map((r) => { const k = keyOf({ state_code: r.stateCode } as Parameters<typeof keyOf>[0]); return (
          <tr key={r.name}><th scope="row" className="fp-l">{r.name}</th><td className="fp-l">{stateWord(k)}</td>
            <td className="num">{pct(r.rising)}</td><td className="num">{below(r.belowHigh)}</td><td className="num">{r.stocks == null ? "–" : nf(r.stocks, 0)}</td></tr>); })}</tbody>
      </table></div>
      <p className="osx-n">Stocks rising: the share of a sector's stocks trading above their 20-day average price. It describes past prices. It is not advice.</p>
    </section>
  );
}
