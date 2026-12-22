import { Link } from "react-router";
import { TRACKED_HEADING, TRACKED_LINE, TRACKED_NAMES } from "./trackedNames";

/** Task #921: who the editors track, by name, for a visitor whose plan does not open the tab (it showed only an outline). Names only: no stock, value or
 *  move, and A to Z, so it is not a ranking. */
export function TrackedNames() {
  return (
    <section className="card si-sec sx-sec" aria-labelledby="sx-names-h">
      <h2 id="sx-names-h">{TRACKED_HEADING}</h2>
      <p className="si-sub">{TRACKED_LINE}</p>
      <ul className="sx-names">{TRACKED_NAMES.map(([key, name]) => <li key={key}><Link to={`/superinvestors/${key}`}>{name}</Link></li>)}</ul>
    </section>
  );
}
