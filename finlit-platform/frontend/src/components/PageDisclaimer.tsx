// Tasks #593 / #627: the Disclaimer drop-down under every feature page, the same box as the Mutual fund screener's (task #373, styles/task373.css):
// closed at first, one row with the "Disclaimer" tag, the lead line (always in view) and "Details"; open, the rest below. Text: lib/pageDisclaimer.ts.
// Hidden by CSS on a page that draws its own disclaimer (marked data-own-disc), so the page's own box is the only one.
import { Link, useLocation } from "react-router";
import { disclaimerFor } from "../lib/pageDisclaimer";
import "../styles/task373.css";
import "../styles/pagedisc593.css";

/** `inline` (task #607): drawn by the page itself, straight under its questions (the dashboard, as the Mutual fund and portfolio pages' bottom: questions,
 *  disclaimer, sources line). Marked data-own-disc, so the layout's copy below the page does not show as well. */
export function PageDisclaimer({ inline = false }: { inline?: boolean }) {
  const { pathname } = useLocation();
  const d = disclaimerFor(pathname);
  if (!d) return null;
  return (
    <section className={"pgd593" + (inline ? " is-in" : "")} aria-label="Disclaimer" data-section={d.id} key={pathname} data-own-disc={inline ? "" : undefined}>
      <div className="pgd593-in">
        <details className="mfs-disc">
          <summary><span className="mfs-disc-k">Disclaimer</span><b className="mfs-disc-l">{d.lead}</b>
            <span className="mfs-disc-more" aria-hidden="true">Details<i className="mfs-disc-chev" /></span></summary>
          {d.points.map((p) => <p key={p}>{p}</p>)}
          <p><Link to="/legal/disclosures">Research disclosures</Link> · <Link to="/legal/terms">Terms</Link></p>
        </details>
      </div>
    </section>
  );
}
