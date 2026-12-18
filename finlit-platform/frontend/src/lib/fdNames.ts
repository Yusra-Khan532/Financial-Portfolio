// Task #748 (team, 18 Dec 2026, point 3): on the Dashboard a company is named, never coded. Alerts, Week ahead and News & IPO led with the NSE code and kept
// "Ltd" on the line under it (HEROMOTOCO / Hero MotoCorp Ltd), and Results this week showed only the code (ANSALAPI, NAGAFERT: the results calendar names
// a company by its symbol). The rule, for every section: the company's name first without "Ltd" / "Limited", the code on the small line, the full name on
// hover. The name comes from the price universe the Dashboard already reads (one cached answer, GET /api/screener/universe, no new request); a name
// given by the row is used when the universe has none; a company with neither keeps its code ("BSE 539984" for a BSE-only code).
import { useCallback, useMemo } from "react";
import { useUniverse } from "./screener";
import { displayName } from "./displayName";

export type Co = { /** the short name (no Ltd), or the code when no name is known */ name: string; /** the code for the small line, null when the name line already is the code */ code: string | null; /** the full name, for the hover */ full: string };

/** "Hero MotoCorp Ltd" → "Hero MotoCorp"; "Ansal Properties & Infrastructure Limited" → "Ansal Properties & Infrastructure". Only a trailing Ltd / Limited goes. */
export const noLtd = (n: string): string => n.replace(/[\s,]+(limited|ltd\.?)\s*$/i, "").trim() || n;
/** The code as the small line writes it: the NSE symbol, or "BSE 539984" for a company listed only on BSE. */
export const codeWord = (sym: string): string => (/^\d+$/.test(sym) ? `BSE ${sym}` : sym);

/** How a row names a company: `known` (symbol → name, the universe) first, then the row's own name; a "name" equal to the code is no name. */
export function coOf(sym: string | null | undefined, name: string | null | undefined, known?: ReadonlyMap<string, string>): Co {
  const s = (sym ?? "").trim(), up = s.toUpperCase();
  const real = (n: string | null | undefined) => { const t = (n ?? "").trim(); return t && t.toUpperCase() !== up ? t : ""; };
  const full = displayName(real(s ? known?.get(up) : null) || real(name));   // a name filed in capitals reads in title case (the site's rule, task #542)
  if (!full) return { name: s ? codeWord(s) : "Company", code: null, full: s ? codeWord(s) : "Company" };
  const nm = noLtd(full);
  return { name: nm, code: s && nm.toUpperCase() !== up ? codeWord(s) : null, full };   // a name that only repeats the code ("S01 Ltd") gets no second line
}

const maps = new WeakMap<object, Map<string, string>>();
/** symbol → name from the universe rows, built once per answer however many sections ask. */
function nameMap(rows: readonly { symbol: string; name?: string | null }[] | undefined): Map<string, string> | undefined {
  if (!rows) return undefined;
  let m = maps.get(rows);
  if (!m) { m = new Map(rows.filter((r) => r.name).map((r) => [r.symbol.toUpperCase(), r.name as string])); maps.set(rows, m); }
  return m;
}

/** The Dashboard's company namer: `co(sym, name)` → { name, code, full }. Reads the cached universe answer (the page asks for it anyway). */
export function useCo(): (sym: string | null | undefined, name?: string | null) => Co {
  const u = useUniverse();
  const m = useMemo(() => nameMap(u.data?.rows), [u.data?.rows]);
  return useCallback((sym, name) => coOf(sym, name, m), [m]);
}

/** A results-calendar cell names a company by its NSE symbol, or by its name when it has only a BSE code (backend day_label): which one this is. */
export const calCo = (x: string): { sym: string | null; name: string | null } => (/^[A-Z0-9&.\-]+$/.test(x) ? { sym: x, name: null } : { sym: null, name: x });
