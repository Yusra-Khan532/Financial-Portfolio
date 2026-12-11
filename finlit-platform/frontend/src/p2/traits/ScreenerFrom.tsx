// Phase 2, pack 03: what the Stock screener shows when it is opened from "Stocks with similar traits" with `not_held_by` in its link: one line saying
// where the filters came from, and a rule chip for the holdings left out. Nothing of this shows on any other visit.
import { useEffect } from "react";
import { useTraits } from "./api";
import { COUNT_WORD } from "./format";
import "./traits.css";

/** The chip's words: "Not held by Rekha Jhunjhunwala (named holdings left out)". `onGone`: the part is not shown to this reader (switched off), so the
 *  server does not leave anything out and the chip goes. */
export function useHeldChip(slug: string | null, onGone: () => void): string {
  const q = useTraits(slug);
  const gone = q.error?.status === 404;
  useEffect(() => { if (gone) onGone(); }, [gone]); // eslint-disable-line react-hooks/exhaustive-deps
  return q.data ? `Not held by ${q.data.investor.name} (named holdings left out)` : "Their named holdings left out";
}

export function TraitsFrom({ slug }: { slug: string }) {
  const q = useTraits(slug);
  const who = q.data?.investor.name;
  const n = q.data ? Object.values(q.data.traits).filter(Boolean).length : 5;
  return (
    <div className="p2-root p2t-from" data-p2="traits" role="note">
      <b>From Stocks with similar traits{who ? `, ${who}` : ""}.</b> The filters below are set from the {COUNT_WORD[n] ?? n} figures of {who ? `${who}'s` : "the investor's"} named holdings, and those holdings are left out. Change or remove any of them; these companies are not their picks.
    </div>
  );
}
