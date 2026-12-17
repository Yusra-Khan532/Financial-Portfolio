// Macro page: "Sector impact" — every sector's macro backdrop (0 to 100, 50 neutral) with its label and the two indicators that move it most. Describes the
// economic backdrop of a sector, never a company and never a recommendation.
import { useMacroSectors, labelTone, reasonText } from "../lib/macroSectors";
import { dateIN } from "../lib/format";
import { capFirst } from "../lib/dots";
import { Info } from "./Info";

/** Task #660 part R (23-1, 23-i1, 23-i2): the site's one i on the columns that need words, with the pack's texts. Describes, never advises. */
const TIP = {
  score: { key: "msi-score", label: "Score (line at 50)", what: "How today's economy suits this sector, 0–100; above 50 helps, below 50 hurts. Not a view on any company." },
  label: { key: "msi-label", label: "Label", what: "Plain word for the score band." },
  reasons: { key: "msi-reasons", label: "Top reasons", what: "The two indicators that move this sector's score most today: + helps, − hurts." },
};

export function MacroSectorImpact() {
  const q = useMacroSectors();
  const d = q.data;
  if (!d) return null;                                          // off, below Gold, or still loading: nothing on the page
  return (
    <section className="mc-panel msi" aria-labelledby="msiH">
      <h2 id="msiH">Sector impact</h2>
      <p className="mc-note">How today's macro readings tend to affect each sector: 50 is neutral; above is a tailwind, below a headwind. The reasons are the two indicators that move it most (+ helps, − hurts).{d.asOf ? ` Readings as of ${dateIN(d.asOf)}.` : ""}{!d.switchedOn && <b> Preview: shown to administrators only until it is switched on in the Console.</b>}</p>
      <div className="tw"><table data-pin-head className="msi-t">
        <thead><tr><th scope="col" className="fp-l">Sector</th><th scope="col"><span className="msi-th">Score (line at 50)<Info g={TIP.score} /></span></th><th scope="col" className="num">Score</th><th scope="col"><span className="msi-th">Label<Info g={TIP.label} /></span></th><th scope="col" className="fp-l"><span className="msi-th">Top reasons<Info g={TIP.reasons} /></span></th></tr></thead>
        <tbody>{d.sectors.map((s) => (
          <tr key={s.key}>
            <th scope="row" className="fp-l">{s.name}</th>
            <td><span className="msi-bar" aria-hidden="true"><i className={labelTone(s.label)} style={{ width: `${s.score}%` }} /><u /></span></td>
            <td className="num">{Math.round(s.score)}</td>
            <td><span className={"msi-l " + labelTone(s.label)}>{s.label}</span></td>
            <td className="fp-l">{s.reasons.map(reasonText).join(", ")}</td>
          </tr>))}</tbody>
      </table></div>
      <details className="msi-sig"><summary>The indicator signals behind it</summary>
        <ul>{d.signals.map((g) => <li key={g.key}><b>{g.label}</b> {g.signal == null ? <span className="faint">not used: {g.reason}</span> : <><span className="num">{g.signal > 0 ? "+" : g.signal < 0 ? "−" : ""}{Math.abs(g.signal).toFixed(2)}</span>{g.reading && <span className="faint"> · {capFirst(g.reading)}</span>}</>}</li>)}</ul>
        <p className="mc-note">{d.method} The sector sensitivities are starting estimates.</p>
      </details>
      <p className="mc-foot">{d.disclaimer}</p>
    </section>
  );
}
