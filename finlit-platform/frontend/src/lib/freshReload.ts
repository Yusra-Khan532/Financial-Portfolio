// Task #673: reload this page from FinLit's own server.
// Once Cloudflare keeps public pages for five minutes, a plain reload just after a release could bring back the old copy, and the "new version" bar
// with it. Only addresses without a query are ever kept (backend finlit/edgecache.py), so the reload asks for the same address with a mark in the
// query; main.tsx takes the mark off again before the app reads the address.
const MARK = "_fresh";

export function freshReload(loc: Location = location): void {
  if (loc.search) { loc.reload(); return; }   // an address with a query always comes from the server
  loc.replace(`${loc.pathname}?${MARK}=${Date.now().toString(36)}${loc.hash}`);
}

/** Called once in main.tsx, before the router starts. */
export function dropFreshMark(loc: Location = location, hist: History = history): void {
  if (!new RegExp(`^\\?${MARK}=[a-z0-9]*$`).test(loc.search)) return;
  hist.replaceState(hist.state, "", loc.pathname + loc.hash);
}
