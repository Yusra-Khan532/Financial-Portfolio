// S6 (task #666): a page's data asked for as the site's main script starts, beside the page's own script, instead of after that script has arrived and
// run (about 0.5 to 1 s later on a phone). One answer per page: the one it waits for before it can draw. The addresses are the pages' own (lib/api useSummary, lib/mf
// useFundDetail, learn/learnApi useLearnDoc, lib/ipoHistory useIpoRecord, pages/Superinvestors; pageSpeed666.test.tsx checks each against its page's
// hook), and the page's first request takes the answer over (lib/earlyStore).
import { DEMO } from "./demo";
import { canon } from "./aliases";

/** The open investor list's rows for one page: the filed name with this key and the names a tracked investor with this key files under. */
export const investorRows = (key: string) => `/api/superinvestors?key=${encodeURIComponent(key)}`;

const decoded = (s: string) => { try { return decodeURIComponent(s); } catch { return s; } };

/** The address to ask for on this page, or null. */
export function earlyAnswer(path: string, search = ""): string | null {
  if (DEMO) return null;   // the demo answers from its own saved files
  let m = /^\/stocks\/([^/]+)\/?$/.exec(path);
  if (m) return `/api/stocks/${encodeURIComponent(canon(decoded(m[1]).toUpperCase()))}`;   // the report's summary, on the group's accounts: every page opens on them (lib/basis)
  m = /^\/funds\/(\d+)\/?$/.exec(path);
  if (m) return `/api/mf/${Number(m[1])}`;
  m = /^\/ipo\/([1-9]\d*)\/?$/.exec(path);
  if (m) return `/api/ipos/record/${Number(m[1])}`;
  m = /^\/superinvestors\/(?:name\/)?([^/]+)\/?$/.exec(path);
  if (m) return investorRows(decoded(m[1]));
  if (/^\/learn\/(sectors|economy|indices|tools)\/./.test(path)) {
    const doc = path.replace(/\/+$/, ""), view = new URLSearchParams(search).get("view") === "full" ? "full" : "quick";
    return `/api/learn/doc?path=${encodeURIComponent(doc)}&view=${view}`;
  }
  return null;
}
