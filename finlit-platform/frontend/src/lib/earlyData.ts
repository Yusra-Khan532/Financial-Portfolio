// S6 (task #666): a page's data asked for as the site's main script starts, beside the page's own script, instead of after that script has arrived and
// run (about 0.5 to 1 s later on a phone). One answer per page: the one it waits for before it can draw. The keys and addresses are the pages' own
// (lib/mf useFundDetail, learn/learnApi useLearnDoc, lib/ipoHistory useIpoRecord, pages/Superinvestors; earlyData.test.tsx checks each against its
// page's hook), so the page picks the answer up; if it fails, the page asks again as before.
import { DEMO } from "./demo";

export type Early = { queryKey: unknown[]; path: string; staleTime: number };

/** The open investor list's rows for one page: the filed name with this key and the names a tracked investor with this key files under. */
export const investorRows = (key: string) => `/api/superinvestors?key=${encodeURIComponent(key)}`;

const decoded = (s: string) => { try { return decodeURIComponent(s); } catch { return s; } };

export function earlyAnswer(path: string, search = ""): Early | null {
  if (DEMO) return null;   // the demo answers from its own saved files
  let m = /^\/funds\/(\d+)\/?$/.exec(path);
  if (m) return { queryKey: ["mf", "detail", Number(m[1])], path: `/api/mf/${Number(m[1])}`, staleTime: 300_000 };
  m = /^\/ipo\/([1-9]\d*)\/?$/.exec(path);
  if (m) return { queryKey: ["ipo-record", Number(m[1])], path: `/api/ipos/record/${Number(m[1])}`, staleTime: 600_000 };
  m = /^\/superinvestors\/(?:name\/)?([^/]+)\/?$/.exec(path);
  if (m) { const key = decoded(m[1]); return { queryKey: ["superinvestors", "one", key], path: investorRows(key), staleTime: 600_000 }; }
  if (/^\/learn\/(sectors|economy|indices|tools)\/./.test(path)) {
    const doc = path.replace(/\/+$/, ""), view = new URLSearchParams(search).get("view") === "full" ? "full" : "quick";
    return { queryKey: ["learn", "doc", doc, view], path: `/api/learn/doc?path=${encodeURIComponent(doc)}&view=${view}`, staleTime: 30_000 };
  }
  return null;
}
