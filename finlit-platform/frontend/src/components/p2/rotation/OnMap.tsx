// Phase 2 pack 02 (task #632): the "On the map" row of the Sector Rotation map (step 3, Map view), between the sub-line and the box chips, and the parts the
// map draws for the new sets (the notes under it, the one-line note of an empty My stocks). Only p2 classes inside a .p2-root (COMMON-RULES "Do not disturb
// the rest of the site"); styles in styles/p2-rotation.css. Sectors and Industries here are the header's Show switch: the page holds one state for both.
import { Link } from "react-router";
import { Info } from "../breadth/Info";
import type { MapSet } from "../../../lib/p2rotation";
import "../../../styles/p2-rotation.css";   // only rules tied to a .p2-root, which the page draws only while p2_rotation_sets is on
import { NewTag } from "../../NewTag";

export type ListOption = { key: string; label: string };
const SETS: [MapSet, string, boolean][] = [["sectors", "Sectors", false], ["industries", "Industries", false], ["size", "Company size", true], ["list", "My stocks", true]];
export const ON_MAP_HELP = "Sectors and Industries are NSE's sectors and the groups inside them. Company size groups the stocks by market value. My stocks shows your portfolio, a watchlist or a saved basket.";

export function OnMap({ set, onSet, options, pick, onPick }: { set: MapSet; onSet: (s: MapSet) => void; options: ListOption[]; pick: string; onPick: (k: string) => void }) {
  return (
    <div className="p2-root" data-p2="rotation">
      <div className="p2m-onmap">
        <span className="p2m-oml">On the map<Info text={ON_MAP_HELP} label="About “On the map”" /></span>
        <div className="p2m-track">
          <div className="p2m-seg" role="group" aria-label="On the map">
            {SETS.map(([k, label, isNew]) => (
              <button key={k} type="button" className="p2m-sb" aria-pressed={set === k} onClick={() => onSet(k)}>{label}{isNew && <NewTag of="mapSets" className="p2-new" />}</button>))}
          </div>
        </div>
        {set === "list" && options.length > 0 && <label className="p2m-lbl">Show
          <select className="p2m-sel" value={pick} onChange={(e) => onPick(e.target.value)}>
            {options.map((o) => <option key={o.key} value={o.key}>{o.label}</option>)}
          </select></label>}
      </div>
    </div>
  );
}

/** Notes under the map ("30 of 41 shown", names left off). */
export function MapNotes({ lines }: { lines: string[] }) {
  if (!lines.length) return null;
  return <div className="p2-root" data-p2="rotation">{lines.map((l) => <p key={l} className="p2m-note">{l}</p>)}</div>;
}

/** My stocks with nothing to draw: one line, never an empty map. */
export function NoStocks({ signedIn, why }: { signedIn: boolean; why?: string }) {
  return (
    <div className="p2-root" data-p2="rotation">
      <p className="p2m-empty">
        {!signedIn ? <><Link className="p2m-lk" to="/login?next=/sectors/rotation">Sign in</Link> to see your stocks on the map</>
          : why ? why
          : <><Link className="p2m-lk" to="/portfolio">Add holdings</Link> or <Link className="p2m-lk" to="/watchlist">make a watchlist</Link> to see them here</>}
      </p>
    </div>
  );
}
