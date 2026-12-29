import { useQueries } from "@tanstack/react-query";
import type { Financials } from "../../lib/api";
import { financialsOf } from "../../lib/finBatch";
import { ProviderMarks } from "../ProviderMark";

/** Task #923: one line on the Dashboard naming the followed and held companies whose results are due and not in FinLit's data after the feed
 *  ended (lib/providerMark FEED_LAST_DAY). It reads the same cached batch answers the Dashboard's blocks read (one call for all of them, lib/finBatch), so it adds
 *  no request; before the end no company carries the block and nothing shows. */
export function DashProviderMarks({ followed }: { followed: { symbol: string; name: string | null }[] }) {
  const fins = useQueries({ queries: followed.map((f) => ({ queryKey: ["stock", f.symbol, "/financials"], queryFn: () => financialsOf<Financials>(f.symbol), staleTime: 60_000, retry: false })) });
  return <ProviderMarks className="fd-provider" items={followed.map((f, i) => ({ symbol: f.symbol, name: f.name, mark: fins[i]?.data?.provider }))} />;
}
