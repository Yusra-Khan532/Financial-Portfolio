// Task #927: the one "Read DRHP" button, used wherever an IPO is shown. It opens the document on our own reader page in the same tab. A document is
// named as what it is (Read RHP, Read prospectus); an IPO without one shows plain grey words, never a dead button.
import { Link, useLocation } from "react-router";
import { docButton, readerPath, useIpoDocIndex } from "../../lib/ipoDocs";
import { leaveForReader } from "../../lib/backState";
import "../../styles/read-drhp.css";

/** `id`: the number of the IPO record (/ipo/<id>); null when the issue has none. `cell`: in a table, every row the same width. `className`: the
 *  button classes of the page it stands on (the site's small button otherwise). */
export function ReadDrhp({ id, name, cell = false, className = "btn sm" }: { id: number | null | undefined; name: string; cell?: boolean; className?: string }) {
  const q = useIpoDocIndex(), { pathname, key } = useLocation();
  const box = "rdoc" + (cell ? " rdoc--cell" : "");
  if (!q.data) return <span className={box}>{q.isError ? <span className="rdoc__no" title="The list of offer documents could not be loaded just now">DRHP link not loaded</span>
    : <span className="rdoc__no rdoc__wait" aria-hidden="true">Read DRHP</span>}</span>;
  const b = docButton(q.data, id);
  return (
    <span className={box}>{b.kind === "read" && id
      ? <Link className={`${className} rdoc__b`} to={readerPath(id)} aria-label={`${b.label}: ${name}`} onClick={(e) => {
        e.stopPropagation();            // a row that opens the IPO's own page does not open too
        if (!e.ctrlKey && !e.metaKey && !e.shiftKey && e.button === 0) leaveForReader(pathname, key); }}>{b.label}</Link>
      : <span className="rdoc__no" title={b.kind === "none" ? b.why : undefined}>{b.label}</span>}</span>
  );
}
