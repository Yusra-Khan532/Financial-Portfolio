// Task #660 (A1c, 01-n2): the Dashboard read /api/stocks/<symbol>/financials once per company held or watched (137 calls on one open). Every card keeps
// its own query (same key, same data) but asks through this batcher: the companies asked for in the same moment go out as one
// GET /api/batch/stocks/financials?symbols=A,B,… (up to BATCH_MAX each). A company the server has nothing stored for comes back null and is asked of
// the single route, which prepares its report as before; if the batch call itself fails, each company falls back to the single route too.
import { apiGet } from "./api";

export const BATCH_MAX = 150;      // the server's FIN_BATCH_MAX
const WAIT_MS = 15;                // long enough for every card on the page to ask, short enough not to be seen
type Waiter = { resolve: (v: unknown) => void; reject: (e: unknown) => void };
let queue = new Map<string, Waiter[]>();
let timer: ReturnType<typeof setTimeout> | null = null;

const single = <T,>(sym: string) => apiGet<T>(`/api/stocks/${encodeURIComponent(sym)}/financials`);

async function send(batch: Map<string, Waiter[]>) {
  const syms = [...batch.keys()];
  let items: Record<string, unknown> | null = null;
  try { items = (await apiGet<{ items: Record<string, unknown> }>(`/api/batch/stocks/financials?symbols=${syms.map(encodeURIComponent).join(",")}`)).items ?? null; }
  catch { items = null; }                                       // the batch failed: every company is asked of the single route, as before
  for (const sym of syms) {
    const got = items?.[sym];
    const p = got != null ? Promise.resolve(got) : single(sym);
    for (const w of batch.get(sym)!) p.then(w.resolve, w.reject);
  }
}

function flush() {
  timer = null;
  const all = queue; queue = new Map();
  const syms = [...all.keys()];
  for (let i = 0; i < syms.length; i += BATCH_MAX) void send(new Map(syms.slice(i, i + BATCH_MAX).map((s) => [s, all.get(s)!])));
}

/** One company's stored financials, asked together with every other company asked for in the same moment. Same answer as the single route. */
export function financialsOf<T>(symbol: string): Promise<T> {
  const sym = symbol.trim().toUpperCase();
  return new Promise<T>((resolve, reject) => {
    const list = queue.get(sym) ?? [];
    list.push({ resolve: resolve as (v: unknown) => void, reject });
    queue.set(sym, list);
    timer ??= setTimeout(flush, WAIT_MS);
  });
}
