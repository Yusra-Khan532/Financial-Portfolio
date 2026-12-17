// Task #660 (13 Dec v2 pack, row 13-ph3: on a phone the report's year-by-year tables ran 2 to 3 screens wide): at 480 px and narrower a table of
// periods shows its label column, the latest KEEP periods and the columns after them (change, trend, a reading), with "Show all periods" to bring the
// earlier years back. Only CSS hides the earlier columns (styles/report660u.css, by how many columns follow the periods), so a wider screen, the
// enlarged view and the printed page always show every period. The button is shown only on a phone, and only when there are more periods than KEEP.
import { useState, type ReactNode } from "react";

export const KEEP = 4;

export function PeriodCut({ periods, tail = 0, children }: { /** how many period columns the table has */ periods: number; /** columns after the periods */ tail?: 0 | 1 | 2 | 3; children: ReactNode }) {
  const [all, setAll] = useState(false);
  if (periods <= KEEP) return <>{children}</>;
  return (
    <div className={`pcut pcut-t${tail}` + (all ? " pcut-all" : "")}>
      <button type="button" className="pcut-b" aria-pressed={all} onClick={() => setAll((a) => !a)}>{all ? `Show the latest ${KEEP} only` : `Show all ${periods} periods`}</button>
      {children}
    </div>
  );
}
