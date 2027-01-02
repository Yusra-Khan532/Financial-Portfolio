// 5 Dec 2026 (owner: "the sector feature should only be accessed through Gold and Platinum users"): Sector Pulse, Sector Rotation and every industry page
// open only on the Gold tier (the Gold and Platinum plans) and for administrators. Below that the page is its header and a lock card over an example
// layout with no real group or figure, and the page itself is never mounted, so none of its readings is asked for (the server answers 403 plan_required too).
import type { ReactNode } from "react";
import { Gate } from "../Gate";
import { PageHeader } from "../PageHeader";
import { useSectorsOpen } from "../../lib/sectorAccess";
import { useDocTitle } from "../../lib/title";

export const SECTOR_GOLD_POINTS = [
  "Sector Pulse: every industry and sector, below trend, bouncing back or rising together",
  "Sector Rotation: which groups lead the market, which lag and which are changing places",
  "Each industry's page: a year of readings, its stocks ranked and its sub-industries",
  "Where each of your shares sits in its industry",
];

/** The lock card with its four points is about 450 px tall on a desktop; the example behind it is given that room so the card never runs up over the page
 *  header (on a phone the example is hidden and the card sits in the flow, styles/mobile-app.css). */
export const LOCK_ROOM = 480;

/** Task #642 (Global Desk Part 17): the sector heat page uses the same lock with its own points and example; the sector pages keep the defaults. */
type LockProps = { title: string; description: string; points?: string[]; example?: ReactNode; links?: string[]; /** What is open to everyone on this page, above the lock (task #961). */ open?: ReactNode };

export function SectorGoldOnly({ children, ...lock }: LockProps & { children: ReactNode }) {
  return useSectorsOpen() ? <>{children}</> : <SectorLocked {...lock} />;
}

export function SectorLocked({ title, description, points = SECTOR_GOLD_POINTS, example, links = ["/plans"], open }: LockProps) {
  useDocTitle(title, `${description} Gold and Platinum plans.`);
  return (
    <div className="wrap sx-locked" data-testid="sector-locked">
      <PageHeader plan="gold" title={title} art="chart" links={links} description={<>{description}</>} />
      {open}
      <Gate tier="gold" title={title} points={points}>
        <section className="card" aria-label={`Example of ${title}`} style={{ minHeight: LOCK_ROOM }}>
          {example ?? (<>
            <p className="faint">Layout only. Example rows with no real industry or figure.</p>
            <div className="tw"><table><thead><tr><th scope="col" className="fp-l">Industry</th><th scope="col">Reading</th><th scope="col">Stocks rising</th><th scope="col">Stocks</th></tr></thead>
              <tbody>{["A", "B", "C", "D"].map((n) => <tr key={n}><th scope="row" className="fp-l">Example industry {n}</th><td>—</td><td>—</td><td>—</td></tr>)}</tbody></table></div>
          </>)}
        </section>
      </Gate>
    </div>
  );
}
