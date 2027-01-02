// Task #725 (company report pack of 14 Dec 2026, change 36): Global links' Statistics as one readable table. The server writes each figure as one
// sentence (backend finlit/world/betas_api.py describe(), analogs_api.py analog_line()); this file reads those sentences back into a row a check:
// the sector and the company side by side, each cell the figure in plain words with a label (No clear link, Some link, Clear link, Beat the index,
// Lagged the index, Mixed, Not enough data) and the original sentence kept for the "i" beside it. A one-line summary says what the table adds up to.
// A sentence it cannot read stays as written, under the table. Past co-movement, never a forecast; the labels describe, they never advise.
import type { LinkStatRow, LinkStats } from "./worldLinks";

export type StatTone = "none" | "mid" | "ok" | "neg";
export type StatCell = { big: string; sub: string; verdict: [string, StatTone] | null; line: string; small?: boolean; won?: number; of?: number };
export type StatRowOut = { key: string; label: string; order: number; cells: (StatCell | null)[] };
export type StatTable = { cols: { name: string; sector: boolean }[]; rows: StatRowOut[]; summary: string; readable: number; tooFew: number; other: string[] };

const num = (x: string) => parseFloat(x.replace(/−/g, "-"));
const fmt = (v: number, d = 2) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d) + "%";
const minus = (s: string) => s.replace(/-(?=\d)/g, "−");

const BETA = /^Over (\d+) sessions from (.+?) to (.+?), (.+?) moved on average ([−\-+]?[\d.]+)% with each (.+?)(?: on the same sessions)?(?: \(standard error ([\d.]+), t ([−\-+]?[\d.]+), R squared ([\d.]+)(?:; the sign held in (\d+) of (\d+) blocks)?\))?\.?$/;
const ANALOG = /^In (\d+) episodes .*? when (.+?) within an? (week|month), .+?'s? return over the (?:(\d+) sessions|session) after each episode, less the (.+?)'s, had a median of ([+−\-]?[\d.]+)% \(middle half ([−\-+]?[\d.]+)% to ([+−\-]?[\d.]+)%\); it was above the .+?'s in (\d+) of (\d+)/;
const SHORT_W = /^N too small: (no session with both moves|\d+ sessions.*?); at least (\d+) needed for the (\d+)-session window/;
const SHORT_E = /^N too small: (no episode[^;]*?|\d+ episodes?.*?) when (.+?) within an? (week|month)[^;]*; at least (\d+) needed/;

/** "1% move in Brent crude" → "Brent crude: each 1% daily move", "1-point change in the shortfall" → "The shortfall: each 1-point daily change";
 *  anything else → "Each <unit>, same day". */
const YIELD: Record<string, string> = { us10y: "US 10-year yield", us2y: "US 2-year yield", us5y: "US 5-year yield", us30y: "US 30-year yield", in10y: "India 10-year yield" };
function betaLabel(unit: string, factor?: string): string {
  // 25 Dec 2026: "in the yield" did not say which one, so two rows read the same
  if (factor && YIELD[factor] && / in the yield$/i.test(unit)) return `${YIELD[factor]}: each 1 percentage point daily change`;
  const m = /^(1(?:%|[- ]point|[- ]rupee|[- ]unit)?)\s*(?:move|change|rise) in (.+)$/i.exec(unit);
  return m ? `${m[2].charAt(0).toUpperCase()}${m[2].slice(1)}: each ${m[1]} daily ${/%/.test(m[1]) ? "move" : "change"}` : `Each ${unit}, same day`;
}
const plusWord = (ev: string) => ev.replace(/ or more/g, "+");

/** Reads the statistics into one table, or null when there is nothing to read (the section then keeps its sentences). */
export function statsTable(stats: LinkStats | null | undefined, companyName: string): StatTable | null {
  if (!stats) return null;
  const cols: { name: string; sector: boolean; items: { r: LinkStatRow | { line: string; factor?: string; trigger?: string }; line: string }[] }[] = [];
  if (stats.sector && !stats.sector.why) cols.push({ name: stats.sector.name ? `FinLit sector: ${stats.sector.name}` : "FinLit sector", sector: true,
    items: [...stats.sector.rows, ...stats.sector.analogs].map((r) => ({ r, line: r.line })) });
  if (stats.company && (stats.company.rows.length || stats.company.events.length)) cols.push({ name: companyName, sector: false,
    items: [...stats.company.rows.map((r) => ({ r, line: r.line })), ...stats.company.events.map((e) => ({ r: { line: e.line }, line: e.line }))] });
  if (!cols.length) return null;
  const rows = new Map<string, StatRowOut>(); const other: string[] = [];
  const row = (key: string, label: string, order: number) => { let r = rows.get(key); if (!r) { r = { key, label, order, cells: cols.map(() => null) }; rows.set(key, r); } return r; };
  const factorLabel = new Map<string, string>();
  let sectorName = stats.sector?.name || "the sector";
  cols.forEach((c, ci) => {
    const seen = new Map<string, number>();
    c.items.forEach(({ r, line }) => {
      const t = line.trim(); let m: RegExpExecArray | null;
      if ((m = BETA.exec(t))) {
        if (c.sector) sectorName = m[4];
        const f = ("factor" in r && r.factor) || m[6]; const k = (seen.get("b:" + f) ?? 0); seen.set("b:" + f, k + 1);
        const label = betaLabel(m[6], f) + (k ? " (longer window)" : ""); factorLabel.set(f, betaLabel(m[6], f));
        const tv = m[8] ? num(m[8]) : null, held = m[10] ? +m[10] : null, of = m[11] ? +m[11] : null;
        const verdict: [string, StatTone] | null = tv == null ? null : Math.abs(tv) >= 2 && held != null && of != null && held >= Math.ceil(of * 0.8) ? ["Clear link", "ok"] : Math.abs(tv) >= 2 ? ["Some link", "mid"] : ["No clear link", "none"];
        row(`b:${f}:${k}`, label, 1 + k * 0.1).cells[ci] = { big: fmt(num(m[5])), sub: ["on the same day", held != null ? `sign held in ${held} of ${of} periods` : "", `${m[1]} sessions`].filter(Boolean).join(" · "), verdict, line: minus(t) };
      } else if ((m = ANALOG.exec(t))) {
        const ev = plusWord(m[2]); const key = `e:${ev}:${m[3]}`; const won = +m[9], n = +m[10];
        const r2 = row(key, `After ${ev} in a ${m[3]} (next ${m[4] ? m[4] + " sessions" : "session"}, against the ${m[5]})`, 3);
        r2.cells[ci] = { big: fmt(num(m[6])) + " median", sub: `middle half ${minus(m[7])}% to ${minus(m[8])}% · ${n} cases`, line: minus(t), won, of: n,
          verdict: won / n >= 0.6 ? [`Beat the index ${won} of ${n}`, "ok"] : won / n <= 0.4 ? [`Lagged the index ${n - won} of ${n}`, "neg"] : [`Mixed, ${won} of ${n}`, "mid"] };
      } else if ((m = SHORT_W.exec(t))) {
        const f = ("factor" in r && r.factor) || "";
        const got = /^no session/.test(m[1]) ? "no sessions yet" : `only ${m[1].match(/^(\d+)/)![1]} sessions`;
        const key = f ? `w:${f}:${m[3]}` : `w:${m[3]}`;
        row(key, f && factorLabel.get(f) ? `${factorLabel.get(f)} (${m[3]}-session window)` : `Rolling ${m[3]}-session link`, 5).cells[ci] = { big: "Not enough data", sub: `${got}; ${m[2]} needed`, verdict: null, line: minus(t), small: true };
      } else if ((m = SHORT_E.exec(t))) {
        const ev = plusWord(m[2]); const nn = /^no/.test(m[1]) ? null : +m[1].match(/^(\d+)/)![1];
        row(`e:${ev}:${m[3]}`, `After ${ev} in a ${m[3]}`, 4).cells[ci] = { big: "Not enough data", sub: `${nn == null ? "no cases yet" : nn === 1 ? "only 1 case" : `only ${nn} cases`}; ${m[4]} needed`, verdict: null, line: minus(t), small: true };
      } else other.push(minus(t));
    });
  });
  const list = Array.from(rows.values()).sort((a, b) => a.order - b.order);
  if (!list.length) return null;
  const sc = cols.findIndex((c) => c.sector), cc = cols.findIndex((c) => !c.sector);
  const regs = list.filter((r) => r.order < 2);
  const cellsOf = (r: StatRowOut) => r.cells.filter((x): x is StatCell => !!x);
  const judged = regs.flatMap((r) => cellsOf(r)).filter((x) => x.verdict);
  const allNone = judged.length > 0 && judged.every((x) => x.verdict![1] === "none");
  const ep = list.find((r) => r.order === 3 && sc >= 0 && r.cells[sc] && !r.cells[sc]!.small);
  const tooFew = list.reduce((a, r) => a + cellsOf(r).filter((x) => x.small).length, 0);
  const readable = list.reduce((a, r) => a + cellsOf(r).filter((x) => !x.small).length, 0);
  const names = [sc >= 0 ? sectorName : null, cc >= 0 ? companyName : null].filter(Boolean) as string[];
  const drivers = Array.from(new Set(regs.map((r) => r.label.replace(/:.*$/, "").replace(/^The /, "the ")))).join(" or ");
  let summary = "";
  if (judged.length) summary += allNone
    ? (names.length > 1 ? `Day to day, neither ${names.join(" nor ")} moved in step with ${drivers} over the window shown. ` : `Day to day, ${names[0]} did not move in step with ${drivers} over the window shown. `)
    : "Some day-to-day links show up; the labels below say which. ";
  if (ep && sc >= 0) { const c = ep.cells[sc]!; summary += `${ep.label.replace(/ \(next.*$/, "")}, ${sectorName} did better than the Nifty 500 in ${c.won} of ${c.of} cases (median ${c.big.replace(" median", "")} over the next sessions). `; }
  if (tooFew) summary += `${tooFew} ${tooFew === 1 ? "check has" : "checks have"} too few cases to read yet.`;
  return { cols: cols.map((c) => ({ name: c.name, sector: c.sector })), rows: list, summary: summary.trim(), readable, tooFew, other };
}
