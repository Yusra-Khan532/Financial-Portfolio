// Task #946: a company listed only on BSE says up to which day FinLit holds its BSE filings, so a quiet list is never read as "nothing was filed".
// The day and the words come from the server (GET /api/stocks/{symbol}/trading, bseFilings); a company on NSE shows nothing.
import { useTrading, type Trading } from "../lib/trading";

export type BseFilings = NonNullable<Trading["bseFilings"]>;

export const useBseHeld = (symbol: string | null | undefined) => useTrading(symbol || "").data?.bseFilings ?? null;

export const BseLine = ({ b }: { b?: BseFilings | null }) => (b ? <p className="muted" role="note">{b.text}</p> : null);

export function BseHeld({ symbol }: { symbol?: string | null }) {
  return <BseLine b={useBseHeld(symbol)} />;
}
