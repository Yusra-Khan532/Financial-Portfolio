// XIRR (task #439): the yearly rate r at which every dated cash flow, discounted back to the first date, adds up to zero:
//   Σ CF_i / (1 + r) ^ ((d_i − d_0) / 365) = 0
// Excel's convention: actual calendar days ÷ 365 (a leap year's 366 days are 366/365 of a year), money paid in is negative, money received is
// positive, Newton's method from a guess of 10%. When Newton breaks down this falls back to a scan for sign changes and bisection, which cannot
// fail once a root is bracketed. Pure and tested (xirr439.test.ts); the page only collects the flows and draws. Information only, not advice.

export type Flow = { date: string; amount: number };   // date as YYYY-MM-DD; amount < 0 = money in (you pay), > 0 = money out (you receive)

export type XirrOk = {
  ok: true;
  /** the yearly rate as a decimal (0.12 = 12%) */
  rate: number;
  method: "newton" | "bisection";
  iterations: number;
  /** how often the date-ordered, same-day-netted flows change sign; more than one can mean more than one rate */
  signChanges: number;
  /** other rates that also solve the equation (only looked for when the flows change sign more than once) */
  otherRates: number[];
  guess: number;
  /** Σ CF_i / (1 + rate)^t_i at the answer (≈ 0: the proof that it is a root, not just where Newton stopped) */
  npvAtRate: number;
  /** calendar days from the first flow to the last */
  days: number;
};
export type XirrCode = "too-few" | "bad-date" | "bad-amount" | "one-sign" | "no-rate";
export type XirrErr = { ok: false; code: XirrCode; message: string };
export type XirrResult = XirrOk | XirrErr;

const DAY = 86_400_000;
const ISO = /^(\d{4})-(\d{2})-(\d{2})$/;

/** Days since 1970-01-01 for a YYYY-MM-DD date, in UTC so a time of day or a clock change never shifts it; null for a date that does not exist. */
export function dayNumber(iso: string): number | null {
  const m = ISO.exec((iso || "").trim());
  if (!m) return null;
  const y = +m[1], mo = +m[2], d = +m[3];
  if (y < 1900 || y > 2200 || mo < 1 || mo > 12 || d < 1) return null;
  const t = Date.UTC(y, mo - 1, d);
  const back = new Date(t);
  if (back.getUTCFullYear() !== y || back.getUTCMonth() !== mo - 1 || back.getUTCDate() !== d) return null;   // 31 June, 29 Feb 2023 ...
  return Math.round(t / DAY);
}
export const isoOfDay = (n: number) => new Date(n * DAY).toISOString().slice(0, 10);
/** Today in the visitor's own calendar, as YYYY-MM-DD. */
export const todayIso = (now: Date = new Date()) => `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;

/** Sorted by date, zero amounts dropped, flows on the same day netted (they are one flow for the equation and for counting sign changes). */
export function prepare(flows: Flow[]): { day: number; amount: number }[] {
  const by = new Map<number, number>();
  for (const f of flows) {
    const d = dayNumber(f.date);
    if (d == null || !Number.isFinite(f.amount) || f.amount === 0) continue;
    by.set(d, (by.get(d) ?? 0) + f.amount);
  }
  return [...by.entries()].filter(([, a]) => Math.abs(a) > 1e-9).sort((a, b) => a[0] - b[0]).map(([day, amount]) => ({ day, amount }));
}

export const signChanges = (amounts: number[]) => amounts.reduce((n, a, i) => (i && Math.sign(a) !== Math.sign(amounts[i - 1]) ? n + 1 : n), 0);

/** Σ a_i (1 + r)^-t_i. Above −100% only. */
export function npv(rate: number, years: number[], amounts: number[]): number {
  const l = Math.log1p(rate);
  let f = 0;
  for (let k = 0; k < amounts.length; k++) f += amounts[k] * Math.exp(-years[k] * l);
  return f;
}

/** The same function times (1 + r)^T for a negative rate (T = the last flow's years): every term is then a_i × a factor of at most 1, so it never
 *  overflows, and multiplying by a positive number keeps its sign, which is all bisection needs. */
function npvSafe(rate: number, years: number[], amounts: number[]): number {
  const l = Math.log1p(rate), s = rate < 0 ? years[years.length - 1] : 0;
  let f = 0;
  for (let k = 0; k < amounts.length; k++) f += amounts[k] * Math.exp(-(years[k] - s) * l);
  return f;
}

function bisect(lo: number, hi: number, years: number[], amounts: number[]): number {
  let flo = npvSafe(lo, years, amounts);
  for (let i = 0; i < 300; i++) {
    const mid = (lo + hi) / 2, fm = npvSafe(mid, years, amounts);
    if (fm === 0 || (hi - lo) / 2 < 1e-13) return mid;
    if (Math.sign(fm) === Math.sign(flo)) { lo = mid; flo = fm; } else hi = mid;
  }
  return (lo + hi) / 2;
}

/** Every rate from −99.99% to 1,000,000% at which the flows' value changes sign, each narrowed by bisection. The grid is even in log(1 + r), so it
 *  is as fine near −100% and near 0 as it is at very high rates. */
export function allRates(years: number[], amounts: number[]): number[] {
  const out: number[] = [];
  const L0 = Math.log1p(-0.9999), L1 = Math.log1p(1e4), N = 6000;
  let pr = -0.9999, pf = npvSafe(pr, years, amounts);
  if (pf === 0) out.push(pr);
  for (let i = 1; i <= N; i++) {
    const r = Math.expm1(L0 + ((L1 - L0) * i) / N), f = npvSafe(r, years, amounts);
    if (f === 0) out.push(r);
    else if (pf !== 0 && Math.sign(f) !== Math.sign(pf)) out.push(bisect(pr, r, years, amounts));
    pr = r; pf = f;
  }
  return out;
}

const MESSAGES: Record<XirrCode, string> = {
  "too-few": "Enter at least two cash flows on real dates: money put in and what it is worth now (or what came back).",
  "bad-date": "One of the dates is not a real date. Use a date like 05-01-2024.",
  "bad-amount": "One of the amounts is not a number.",
  "one-sign": "Every cash flow goes the same way, so no rate can balance them. Add what the investment is worth now, or what you took out, beside what you put in.",
  "no-rate": "No yearly rate between −99.99% and 1,000,000% balances these cash flows, so there is no XIRR to show.",
};
const fail = (code: XirrCode): XirrErr => ({ ok: false, code, message: MESSAGES[code] });

/** XIRR of dated cash flows, as Excel and Google Sheets work it out. */
export function xirr(flows: Flow[], guess = 0.1): XirrResult {
  for (const f of flows) {
    if (dayNumber(f.date) == null) return fail("bad-date");
    if (typeof f.amount !== "number" || !Number.isFinite(f.amount)) return fail("bad-amount");
  }
  const p = prepare(flows);
  if (p.length < 2) {
    const nz = flows.filter((f) => f.amount !== 0);
    return nz.length >= 2 && (nz.every((f) => f.amount > 0) || nz.every((f) => f.amount < 0)) ? fail("one-sign") : fail("too-few");
  }
  const amounts = p.map((x) => x.amount);
  if (amounts.every((a) => a > 0) || amounts.every((a) => a < 0)) return fail("one-sign");
  const d0 = p[0].day;
  const years = p.map((x) => (x.day - d0) / 365);
  const scale = amounts.reduce((s, a) => s + Math.abs(a), 0);
  const changes = signChanges(amounts);
  const done = (rate: number, method: XirrOk["method"], iterations: number): XirrOk => {
    const others = changes > 1 ? allRates(years, amounts).filter((r) => Math.abs(r - rate) > 1e-6 * Math.max(1, Math.abs(rate))) : [];
    return { ok: true, rate, method, iterations, signChanges: changes, otherRates: others, guess, npvAtRate: npv(rate, years, amounts), days: p[p.length - 1].day - d0 };
  };

  // 1) Newton–Raphson from the guess (Excel's way): r ← r − f(r) / f'(r), f'(r) = Σ −t_i a_i (1 + r)^(−t_i − 1)
  let r = guess > -1 && Number.isFinite(guess) ? guess : 0.1;
  for (let it = 1; it <= 100; it++) {
    const l = Math.log1p(r);
    let f = 0, df = 0;
    for (let k = 0; k < amounts.length; k++) { const v = amounts[k] * Math.exp(-years[k] * l); f += v; df += (-years[k] * v) / (1 + r); }
    if (!Number.isFinite(f) || !Number.isFinite(df) || df === 0) break;
    let next = r - f / df;
    if (!(next > -1)) next = (r - 1) / 2;                 // never step to −100% or below: go halfway there instead
    if (Math.abs(next - r) < 1e-10) {
      if (Math.abs(npv(next, years, amounts)) <= 1e-7 * scale) return done(next, "newton", it);
      break;                                              // stopped moving without reaching a root: let bisection decide
    }
    r = next;
  }

  // 2) Fallback: bracket a sign change and bisect. The rate nearest the guess when there is more than one.
  const roots = allRates(years, amounts);
  if (!roots.length) {
    let lo = 1e4, hi = 2e4;                                // beyond the scan: a very short holding period can annualise to a huge rate
    const flo = npvSafe(lo, years, amounts);
    while (hi <= 1e10 && Math.sign(npvSafe(hi, years, amounts)) === Math.sign(flo)) { lo = hi; hi *= 2; }
    if (hi > 1e10) return fail("no-rate");
    const rate = bisect(lo, hi, years, amounts);
    return done(rate, "bisection", 0);
  }
  const best = roots.reduce((a, b) => (Math.abs(b - guess) < Math.abs(a - guess) ? b : a));
  return done(best, "bisection", 0);
}

/** Two flows only: XIRR equals the closed form (end ÷ start)^(365 ÷ days) − 1, an independent check. */
export const twoFlowRate = (paid: number, got: number, days: number) => Math.pow(got / paid, 365 / days) - 1;

// ------------------------------------------------------------------------------------------------------------- the page's building blocks

/** Monthly instalments on the same day of the month as the first (the month's last day when it is shorter: 31 Jan, 28/29 Feb, 31 Mar ...),
 *  from `first` up to and including `last`. At most 1,200 (100 years). */
export function monthlyDates(first: string, last: string): string[] {
  const a = dayNumber(first), b = dayNumber(last);
  if (a == null || b == null || b < a) return a != null && b != null && b === a ? [first] : [];
  const [y0, m0, d0] = first.split("-").map(Number);
  const out: string[] = [];
  for (let k = 0; k < 1200; k++) {
    const y = y0 + Math.floor((m0 - 1 + k) / 12), m = ((m0 - 1 + k) % 12) + 1;
    const dim = new Date(Date.UTC(y, m, 0)).getUTCDate();
    const iso = `${y}-${String(m).padStart(2, "0")}-${String(Math.min(d0, dim)).padStart(2, "0")}`;
    if ((dayNumber(iso) as number) > b) break;
    out.push(iso);
  }
  return out;
}

export type Summary = {
  invested: number;          // money put in (a positive number)
  withdrawn: number;         // money taken out before the valuation date (redemptions, dividends paid out)
  value: number;             // what it is worth on the valuation date
  gain: number;              // withdrawn + value − invested
  absolutePct: number | null;   // gain ÷ invested, as a percentage
  /** money-weighted average number of days the money put in has been invested, up to the valuation date (or the last flow) */
  avgDays: number | null;
  first: string | null;
  last: string | null;
};

/** The figures around the rate. `flows` uses the same signs as xirr(): money in negative, money out positive. `value` is the final positive flow. */
export function summarise(flows: Flow[], value: number, valueDate: string): Summary {
  const ok = flows.filter((f) => dayNumber(f.date) != null && Number.isFinite(f.amount) && f.amount !== 0);
  const invested = ok.filter((f) => f.amount < 0).reduce((s, f) => s - f.amount, 0);
  const withdrawn = ok.filter((f) => f.amount > 0).reduce((s, f) => s + f.amount, 0);
  const v = Number.isFinite(value) && value > 0 ? value : 0;
  const dates = [...ok.map((f) => f.date), ...(v && dayNumber(valueDate) != null ? [valueDate] : [])].sort();
  const endDay = dayNumber(valueDate) ?? (dates.length ? dayNumber(dates[dates.length - 1]) : null);
  const ins = ok.filter((f) => f.amount < 0);
  const avgDays = invested > 0 && endDay != null ? Math.round(ins.reduce((s, f) => s + -f.amount * Math.max(0, endDay - (dayNumber(f.date) as number)), 0) / invested) : null;
  const gain = withdrawn + v - invested;
  return { invested, withdrawn, value: v, gain, absolutePct: invested > 0 ? (gain / invested) * 100 : null, avgDays, first: dates[0] ?? null, last: dates[dates.length - 1] ?? null };
}

/** One row of the check table: each flow, its years from the first date and its value at the first date at the rate found. */
export type CheckRow = { date: string; amount: number; days: number; years: number; pv: number };
export function checkRows(flows: Flow[], rate: number): CheckRow[] {
  const p = prepare(flows);
  if (!p.length) return [];
  const d0 = p[0].day;
  return p.map((x) => { const days = x.day - d0, years = days / 365; return { date: isoOfDay(x.day), amount: x.amount, days, years, pv: x.amount * Math.exp(-years * Math.log1p(rate)) }; });
}

/** Rows pasted from a spreadsheet or typed, one "date amount" per line (a tab, comma, semicolon or space between them). Dates as 2024-01-05, or day
 *  first as in India: 05-01-2024, 05/01/2024, 05.01.2024. Amounts may carry ₹ and Indian commas (1,00,000); a minus or brackets mean money put in.
 *  Lines with no digits (a header row) are skipped; other lines that cannot be read are returned by number so the page can say which. */
export function parsePasted(text: string): { flows: Flow[]; bad: number[] } {
  const flows: Flow[] = [], bad: number[] = [];
  text.split(/\r?\n/).forEach((raw, i) => {
    const line = raw.trim();
    if (!line || !/\d/.test(line)) return;
    const m = /^(\S+?)[\s,;]+(.+)$/.exec(line);
    const date = m ? toIso(m[1]) : null;
    let t = m ? m[2].replace(/Rs\.?|INR|[₹\s,]/gi, "") : "";
    let neg = false;
    if (/^\(.*\)$/.test(t)) { neg = true; t = t.slice(1, -1); }
    const v = Number(t);
    if (!date || !t || !Number.isFinite(v) || v === 0) { bad.push(i + 1); return; }
    flows.push({ date, amount: neg ? -Math.abs(v) : v });
  });
  return { flows, bad };
}

/** A typed date as YYYY-MM-DD: ISO as it is, otherwise day-month-year (India's order) with -, / or . between; null when it is not a real date. */
export function toIso(s: string): string | null {
  const t = s.trim();
  if (dayNumber(t) != null) return t;
  const m = /^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$/.exec(t);
  if (!m) return null;
  const iso = `${m[3]}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}`;
  return dayNumber(iso) != null ? iso : null;
}
