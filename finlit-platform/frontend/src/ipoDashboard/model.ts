// Task #716 (Chinmay Jain, 13 Dec 2026): the IPO dashboard's pure helpers, ported from the team's pack (finlit-ipo-dashboard/src/lib/ipo.js) to
// TypeScript, plus the mapping from the site's own API (GET /api/ipos, lib/ipo.ts) to the pack's data contract (docs/DATA-CONTRACT.md: Issue and
// Listed). Nothing here is invented: a field the API does not send stays null, and the page says why it is blank. No React, so each rule is tested
// on its own (model716.test.ts). Every date is an ISO calendar date ('YYYY-MM-DD'); "today" is the IST calendar date (todayIST), never the
// visitor's own time zone, so the countdowns read the same for everyone.
import { issuePriceOf, listingMove, minInvest, type Ipo } from "../lib/ipo";
import { shortName } from "../lib/ipoCalendar";
import { dateFormat } from "../lib/format";

export type Board = "mainboard" | "sme";
export type Status = "upcoming" | "open" | "closed";
export type TabKey = Status | "listed";
/** The subscription split the API sends (details.subscription); the pack's "If the API adds them" note puts it under the subscription figure. */
export type Split = { qib: number | null; nii: number | null; retail: number | null; employees: number | null; shareholders: number | null };

/** The pack's Issue (open, upcoming, closed), keyed to the API's fields. */
export type Issue = {
  id: string; apiId: number; recordId: number | null; key: string;          // key: the watchlist's key (the symbol, else the id)
  name: string; sector: string | null; board: Board; exchanges: string[]; symbol: string | null; status: Status;
  opensOn: string; closesOn: string; listsOn: string | null;
  priceLow: number | null; priceHigh: number | null; lotSize: number | null;
  minInvestment: number | null;                                               // lotSize × priceHigh, or null
  minProvided: number | null;                                                 // the provider's own minimum, when the lot size is not sent
  issueSizeCr: number | null; subscribedX: number | null; split: Split | null;
  gmp: { premium: number; pct: number; asOf?: string | null } | null;
  facts: Facts; updatedAt: string | null; source: string | null; note: string | null;
};
export type Facts = {
  issueType: string | null; faceValue: number | null; registrar: string | null; allotmentOn: string | null; refundsOn: string | null; creditOn: string | null;
  freshIssueCr: number | null; ofsCr: number | null; promoterBefore: number | null; promoterAfter: number | null; leadManagers: string[]; objectives: string[]; about: string | null;
  documents: { label: string; url: string }[];
};
/** The pack's Listed row (the last 30 days), keyed to the API's fields. */
export type Listed = {
  id: string; apiId: number; recordId: number | null; name: string; board: Board; sector: string | null; exchanges: string[];
  listedOn: string; issuePrice: number | null; listingPrice: number | null;
  listingGainPct: number | null; gmpSaidPct: number | null; subscribedX: number | null; issueSizeCr: number | null;
};

const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

/** Today in India as 'YYYY-MM-DD' (Asia/Kolkata), whatever the visitor's own time zone. */
export const todayIST = (now: Date = new Date()) => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit" }).format(now);

/** One API row as the pack's Issue; null for a row that is not open, upcoming or closed. */
export function toIssue(r: Ipo): Issue | null {
  if (r.status !== "open" && r.status !== "upcoming" && r.status !== "closed") return null;
  return build(r) as Issue;
}
/** Any API row (listed and not listed too) for the details panel: the Issue's fields plus the listing price and the listing-day move. */
export type Detail = Omit<Issue, "status"> & { status: Ipo["status"]; listingPrice: number | null; move: ReturnType<typeof listingMove> };
export const toDetail = (r: Ipo): Detail => ({ ...build(r), listingPrice: num(r.listingPrice), move: r.status === "listed" ? listingMove(r) : null });

function build(r: Ipo): Omit<Issue, "status"> & { status: Ipo["status"] } {
  const d = r.details || {}, s = d.subscription;
  const split: Split | null = s && [s.qib, s.nii, s.retail, s.employees, s.shareholders].some((v) => num(v) != null)
    ? { qib: num(s.qib), nii: num(s.nii), retail: num(s.retail), employees: num(s.employees), shareholders: num(s.shareholders) } : null;
  const docs = ([["Draft red herring prospectus", d.docs?.drhp], ["Red herring prospectus", d.docs?.rhp], ["Prospectus", d.docs?.prospectus], ["Offer document", r.link]] as [string, string | null | undefined][])
    .filter((x): x is [string, string] => !!x[1]).map(([label, url]) => ({ label, url }));
  return {
    id: String(r.id), apiId: r.id, recordId: r.recordId ?? null, key: r.symbol || String(r.id),
    name: shortName(r.name), sector: r.sector || null, board: r.kind, exchanges: d.exchange?.filter(Boolean) ?? [], symbol: r.symbol || null, status: r.status,
    opensOn: r.openDate, closesOn: r.closeDate, listsOn: r.listingDate || null,
    priceLow: num(r.priceLow), priceHigh: num(r.priceHigh), lotSize: num(r.lotSize) || null,
    minInvestment: minInvest(r), minProvided: num(d.minInvestmentProvided),
    issueSizeCr: num(r.issueSizeCr), subscribedX: num(s?.overall), split,
    gmp: d.gmp && num(d.gmp.rupees) != null && num(d.gmp.pct) != null ? { premium: d.gmp.rupees, pct: d.gmp.pct, asOf: d.gmp.asOf ?? null } : null,
    facts: {
      issueType: d.issueType || null, faceValue: num(d.faceValue), registrar: d.registrar || null,
      allotmentOn: d.allotmentDate || null, refundsOn: d.refundDate || null, creditOn: d.creditDate || null,
      freshIssueCr: num(d.freshIssueCr), ofsCr: num(d.ofsCr), promoterBefore: num(d.promoterPrePct), promoterAfter: num(d.promoterPostPct),
      leadManagers: d.leadManagers ?? [], objectives: d.objectives ?? [], about: d.about || null, documents: docs,
    },
    updatedAt: r.updatedAt ?? null, source: r.source ?? null, note: r.note ?? null,
  };
}

/** One listed API row as the pack's Listed row (listing gain and "GMP said" are arithmetic on the API's own figures, or null). */
export function toListed(r: Ipo): Listed {
  const mv = listingMove(r), d = r.details || {};
  return {
    id: String(r.id), apiId: r.id, recordId: r.recordId ?? null, name: shortName(r.name), board: r.kind, sector: r.sector || null, exchanges: d.exchange?.filter(Boolean) ?? [],
    listedOn: r.listingDate || r.closeDate, issuePrice: num(issuePriceOf(r)), listingPrice: num(r.listingPrice),
    listingGainPct: mv ? mv.pct : null, gmpSaidPct: d.gmp ? num(d.gmp.pct) : null, subscribedX: num(d.subscription?.overall), issueSizeCr: num(r.issueSizeCr),
  };
}

// ------------------------------------------------------------------------------------------------ dates, money, labels (the pack's lib/ipo.js)
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WD = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const toUTC = (iso: string) => { const [y, m, d] = iso.split("-").map(Number); return Date.UTC(y, m - 1, d); };
export const MINUS = "−";

/** Whole days from `today` to `iso` (negative = past). */
export const daysBetween = (today: string, iso: string) => Math.round((toUTC(iso) - toUTC(today)) / 864e5);
export const fmtDate = (iso: string | null) => { if (!iso) return "—"; const [, m, d] = iso.split("-").map(Number); return `${d} ${MON[m - 1]}`; };
export const fmtDay = (iso: string | null) => (iso ? `${WD[new Date(toUTC(iso)).getUTCDay()]}, ${fmtDate(iso)}` : "Not announced");

/** '₹1,42,400': Indian digit grouping. */
export function inr(n: number | null | undefined): string {
  if (n == null) return "—";
  const s = String(Math.round(Math.abs(n))), sign = n < 0 ? MINUS : "";
  if (s.length <= 3) return sign + "₹" + s;
  return sign + "₹" + s.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ",") + "," + s.slice(-3);
}
/** A price: whole rupees as given, paise when the price has them (₹685.10). */
export const money = (n: number | null | undefined) => (n == null ? "—" : "₹" + (n % 1 ? n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : n.toLocaleString("en-IN")));
export const crore = (n: number | null | undefined) => (n == null ? "Not stated" : "₹" + (n >= 100 ? Math.round(n).toLocaleString("en-IN") : n.toFixed(n % 1 ? 2 : 0)) + " Cr");
export const pct = (v: number) => (v > 0 ? "+" : v < 0 ? MINUS : "") + Math.abs(v).toFixed(1) + "%";
export const times = (x: number | null | undefined) => (x == null ? "—" : x.toFixed(2) + "x");
export const lots = (n: number) => n.toLocaleString("en-IN");
export const price = (i: Pick<Issue, "priceLow" | "priceHigh">) => (i.priceHigh == null ? "Not announced" : i.priceLow == null || i.priceLow === i.priceHigh ? money(i.priceHigh) : `${money(i.priceLow)} – ${money(i.priceHigh)}`);
export const priceLabel = (i: Pick<Issue, "priceLow" | "priceHigh">) => (i.priceHigh != null && (i.priceLow == null || i.priceLow === i.priceHigh) ? "Issue price" : "Price band");
/** Task #931: a GMP more than two days old is never shown without its own date. */
export const gmpText = (g: Issue["gmp"], now: number = Date.now()) => (g
  ? `${money(g.premium)} · ${pct(g.pct)}${g.asOf && now - Date.parse(g.asOf) > 2 * 86_400_000 ? ` on ${dateFormat({ day: "numeric", month: "short", timeZone: "Asia/Kolkata" }).format(new Date(g.asOf))}` : ""}`
  : "not recorded");

export function initials(name: string): string {
  const w = name.replace(/\(.*?\)/g, "").replace(/[^A-Za-z ]/g, "").split(" ").filter(Boolean);
  if (!w.length) return "IP";
  return (w.length === 1 ? w[0].slice(0, 2) : w[0][0] + w[1][0]).toUpperCase();
}

/** "Closes tomorrow", "Opens in 2 days", "Lists today"… */
export function relative(today: string, iso: string, verb: string): string {
  const n = daysBetween(today, iso);
  if (n === 0) return `${verb} today`;
  if (n === 1) return `${verb} tomorrow`;
  if (n > 1) return `${verb} in ${n} days`;
  return `${verb === "Lists" ? "Listed" : verb === "Opens" ? "Opened" : "Closed"} ${fmtDate(iso)}`;
}
/** The one date that matters for this issue right now. */
export function nextEvent(today: string, i: Pick<Issue, "status" | "opensOn" | "closesOn" | "listsOn">): string {
  if (i.status === "upcoming") return relative(today, i.opensOn, "Opens");
  if (i.status === "open") return relative(today, i.closesOn, "Closes");
  return i.listsOn ? relative(today, i.listsOn, "Lists") : "Listing TBA";
}
/** Amber "urgent" when bidding closes today or tomorrow. */
export const isUrgent = (today: string, i: Pick<Issue, "status" | "closesOn">) => i.status === "open" && daysBetween(today, i.closesOn) <= 1;

/** 0–100 across Opens → Closes (50) → Lists (100). */
export function journey(today: string, i: Pick<Issue, "opensOn" | "closesOn" | "listsOn">): number {
  const t = toUTC(today), o = toUTC(i.opensOn), c = toUTC(i.closesOn);
  if (t < o) return 0;
  if (t < c) return Math.round(((t - o) / Math.max(864e5, c - o)) * 50);
  if (!i.listsOn) return 50;
  const l = toUTC(i.listsOn);
  return Math.round(50 + Math.min(50, ((t - c) / Math.max(864e5, l - c)) * 50));
}

/** Subscription meter width: log scale, so 1x sits at about 20% and 30x fills the bar. */
export const subsWidth = (x: number | null) => (x == null ? 0 : Math.max(3, Math.min(100, (Math.log(1 + x) / Math.log(31)) * 100)));
export const ONE_X = (Math.log(2) / Math.log(31)) * 100;

export function subsNote(i: Pick<Issue, "subscribedX" | "opensOn" | "status">): string {
  if (i.subscribedX == null) return i.status === "upcoming" ? `Bidding starts ${fmtDate(i.opensOn)}` : "The exchange's bid count has not been recorded yet";
  return i.subscribedX >= 1 ? `Bids cover the shares on offer ${i.subscribedX.toFixed(2)} times` : `Bids cover ${Math.round(i.subscribedX * 100)}% of the shares on offer so far`;
}

/** Lot calculator. The ₹2 lakh retail limit applies to Mainboard; SME minimums come from the offer document. */
export const RETAIL_LIMIT = 200000;
export type LotMaths = { shares: number; amount: number; sme: boolean; fill: number; over: boolean; note: string };
export function lotMaths(i: Pick<Issue, "lotSize" | "priceHigh" | "board">, n: number): LotMaths | null {
  if (!i.lotSize || !i.priceHigh) return null;
  const amount = n * i.lotSize * i.priceHigh, sme = i.board === "sme";
  return {
    shares: n * i.lotSize, amount, sme, fill: Math.min(100, (amount / RETAIL_LIMIT) * 100), over: !sme && amount > RETAIL_LIMIT,
    note: sme ? "SME issues set their own minimum application in the offer document."
      : amount <= RETAIL_LIMIT ? `Within the ₹2 lakh limit for a retail application. Up to ${Math.floor(RETAIL_LIMIT / (i.lotSize * i.priceHigh))} lots fit.`
        : "Above ₹2 lakh, this counts as a non-institutional (HNI) application, not retail.",
  };
}

// ------------------------------------------------------------------------------------------------ filters and sorting
export type Filters = { q: string; board: "all" | Board; exchange: "all" | "NSE" | "BSE"; sort: string; dir: 1 | -1 };
export type Ctx = { today: string; watch: string[] };
export type QuickKey = "soon" | "full" | "small" | "watch";
export const QUICK: Record<QuickKey, { label: string; tip: string; test: (i: Issue, c: Ctx) => boolean }> = {
  soon: { label: "Closing within a day", tip: "Open issues whose bidding ends today or tomorrow (India time).", test: (i, c) => isUrgent(c.today, i) },
  full: { label: "Fully bid (1x+)", tip: "Bids already cover every share on offer at least once.", test: (i) => i.subscribedX != null && i.subscribedX >= 1 },
  small: { label: "Under ₹20,000 to apply", tip: "One lot at the upper end of the band costs less than ₹20,000.", test: (i) => i.minInvestment != null && i.minInvestment < 20000 },
  watch: { label: "★ Watchlist", tip: "Only the IPO you starred (kept in this browser).", test: (i, c) => c.watch.includes(i.key) },
};
export const QUICK_KEYS = Object.keys(QUICK) as QuickKey[];

export function matchesIssue(i: Issue, f: Filters): boolean {
  const q = f.q.trim().toLowerCase();
  return (!q || `${i.name} ${i.symbol || ""} ${i.sector || ""}`.toLowerCase().includes(q))
    && (f.board === "all" || i.board === f.board) && (f.exchange === "all" || i.exchanges.includes(f.exchange));
}
/** The API sends the exchange of past listings too, so (unlike the pack's sample) the exchange filter works on the Listed tab. */
export function matchesListed(l: Listed, f: Filters): boolean {
  const q = f.q.trim().toLowerCase();
  return (!q || `${l.name} ${l.sector || ""}`.toLowerCase().includes(q)) && (f.board === "all" || l.board === f.board) && (f.exchange === "all" || l.exchanges.includes(f.exchange));
}

export const SORTS: Record<TabKey, [string, string][]> = {
  open: [["close", "Closing soonest"], ["subs", "Subscription"], ["size", "Issue size"]],
  upcoming: [["open", "Opening soonest"], ["size", "Issue size"]],
  closed: [["list", "Listing soonest"], ["subs", "Subscription"], ["size", "Issue size"]],
  listed: [["new", "Recently listed"], ["gain", "Listing gain"], ["gmp", "GMP said"], ["subs", "Subscription"], ["size", "Issue size"], ["issue", "Issue price"], ["lprice", "Listing price"]],
};
export const sortOk = (tab: TabKey, key: string | null) => !!key && SORTS[tab].some(([k]) => k === key);
const FAR = "9999-12-31";
const ISSUE_KEY: Record<string, (i: Issue) => string | number> = {
  close: (i) => i.closesOn, open: (i) => i.opensOn, list: (i) => i.listsOn || FAR, subs: (i) => -(i.subscribedX ?? -1), size: (i) => -(i.issueSizeCr ?? -1),
};
/** Issue sorts: dates soonest first, figures highest first; blanks last; ties by name. */
export function sortIssues(list: Issue[], key: string): Issue[] {
  const k = ISSUE_KEY[key] || ISSUE_KEY.close;
  return list.slice().sort((a, b) => { const x = k(a), y = k(b); return x < y ? -1 : x > y ? 1 : a.name.localeCompare(b.name); });
}
export const LISTED_COLS: [string, string, (l: Listed) => string | number | null][] = [
  ["new", "Listed", (l) => l.listedOn], ["issue", "Issue price", (l) => l.issuePrice], ["lprice", "Listing price", (l) => l.listingPrice], ["gain", "Listing gain", (l) => l.listingGainPct],
  ["gmp", "GMP said", (l) => l.gmpSaidPct], ["subs", "Subscribed", (l) => l.subscribedX], ["size", "Issue size", (l) => l.issueSizeCr]];
/** dir 1 = highest / newest first, −1 = reversed; a blank sorts last either way. */
export function sortListed(list: Listed[], key: string, dir: 1 | -1 = 1): Listed[] {
  const col = LISTED_COLS.find((c) => c[0] === key) || LISTED_COLS[0];
  return list.slice().sort((a, b) => {
    const x = col[2](a), y = col[2](b);
    if (x == null && y == null) return a.name.localeCompare(b.name);
    if (x == null) return 1;
    if (y == null) return -1;
    return (x < y ? 1 : x > y ? -1 : 0) * dir || a.name.localeCompare(b.name);
  });
}
