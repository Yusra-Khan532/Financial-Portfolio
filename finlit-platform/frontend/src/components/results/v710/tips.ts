// Task #710 (pack 02_i_button_texts.md): every i on the Results page's top and Companies view, word for word. The counts, percentages and dates inside the
// summary texts are worked out from the API (the builders below); the wording around them is the pack's. Describes; never advice.
import { dayName, count, dTitle, inGroup, pct, weekLabel } from "./format";

export type TipRow = [string, string];
export type Tip = { t: string; b: string; rows?: TipRow[]; foot?: string; wide?: boolean };

export const SIZE_ROWS: TipRow[] = [["Large", "above ₹75,000 Cr"], ["Mid", "₹25,000–75,000 Cr"], ["Small", "₹10,000–25,000 Cr"], ["Micro", "below ₹10,000 Cr"]];
export const SIZE_FOOT = "Sizes by market value: Large above ₹75,000 Cr, Mid ₹25,000–75,000 Cr, Small ₹10,000–25,000 Cr, Micro below ₹10,000 Cr.";

export const TIPS = {
  how: { t: "How we judge a result", wide: true,
    b: "Three checks: revenue growth from a year ago, profit growth from a year ago and the change in profit margin. Each is compared with the typical company in the same NSE industry this quarter, so a bank is compared with banks. Size does not count.",
    rows: [["Strong", "better on most checks"], ["Good", "better on balance"], ["In line", "close to typical"], ["Weak / Poor", "worse on balance / on most"], ["Loss", "the company lost money"],
      ["▲ ● ▼ ✕", "better · close · worse · loss"], ["⚑", "sales and profit 15+ pts apart"], ["Not judged", "no year-ago figures"], ["–  ·  n.m.", "no figure · not meaningful"], [">+999%", "a very large change"]],
    foot: "Growth is on the same quarter a year ago (YoY); the small line under it is on the quarter before (QoQ)." },
  flag: { t: "Only flagged", b: "Shows companies whose revenue growth and profit growth are 15 percentage points or more apart, for example sales +5% but profit +40%. Worth a closer look at what drove the gap." },
  size: { t: "Company sizes", b: "The site’s own size bands, by market value.", rows: [...SIZE_ROWS, ["Not classified", "no band yet"]] },
  macro: { t: "Macro sectors", b: "NSE’s own broad sectors. The 7 with the most companies in this list are shown; the rest are added up as Others." },
  glance: { t: "The list at a glance", b: "Counts cover every company that matches your search and filters, not just the 25 on this page. Change a filter and the bars change with it.", foot: "Information only, not a recommendation." },
  growth: { t: "Growth filters",
    b: "Type a figure to keep only companies that pass that check. Leave a box empty to switch it off. Match all keeps companies that pass every check you set; Match any keeps those that pass at least one. Growth, price and status checks always apply together.",
    foot: "Growth shows a dash when the earlier quarter was zero or a loss, so a growth check leaves that company out." },
  signs: { t: "What the signs mean", b: "Figures are in ₹ crore. Growth is on the same quarter a year ago (YoY).",
    rows: [["–", "no figure"], ["n.m.", "not meaningful: revenue too small"], [">+999%", "a very large change"], ["QoQ line", "on the quarter before"], ["▲ ● ▼ ✕", "better · close · worse · loss"], ["⚑", "sales and profit 15+ pts apart"]] },
  c_rev: { t: "Revenue", b: "On a year ago (YoY): this quarter compared with the same quarter last year. It removes seasonal effects, so it is the main yardstick.", foot: "The small line under it is on the quarter before (QoQ)." },
  c_op: { t: "Operating profit", b: "Profit from the business itself, before interest, tax and one-off items. Growth is on a year ago (YoY). Margin is operating profit as a share of revenue." },
  c_np: { t: "Net profit", b: "What is left after all costs and tax. Growth is on a year ago (YoY); Loss means the company lost money this quarter.",
    foot: "Margin: net profit as a share of revenue. The line under it is the change on a year ago in percentage points; up means each ₹100 of sales left more profit." },
  c_size: { t: "Market value", b: "The company’s value on the share market, in ₹ crore. FinLit uses four sizes everywhere, by market value.", rows: SIZE_ROWS },
  c_eps: { t: "Earnings per share", b: "Net profit for the quarter divided by the number of shares, in ₹." },
  c_px: { t: "Price position", b: "Today’s share price and how far it is below its highest price of the last 52 weeks. The bar runs from at the high (green) to far below it (red); the black mark is where the share is now.",
    foot: "Below all-time high needs price history, which is not loaded yet." },
} satisfies Record<string, Tip>;
export type TipKey = keyof typeof TIPS;

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
/** "September" for a quarter that ends on 30 Sep. */
export const quarterMonth = (periodEnd: string) => MONTHS[Number(periodEnd.slice(5, 7)) - 1] ?? "";

export type NextDue = { date: string; name: string } | null;
/** "None is due in the next 7 days; the next is Sat 16 Jan, INDIACEM." / "3 are due in the next 7 days, from Mon 14 Dec." */
export function dueSentence(dueWeek: number | null, firstWeekDay: string | null, next: NextDue): string {
  if (dueWeek == null) return "The meetings due in the next 7 days are not available just now.";   // task #660 (SW-2): not read yet, never "none"
  if (dueWeek > 0) return `${inGroup(dueWeek)} ${dueWeek === 1 ? "is" : "are"} due in the next 7 days${firstWeekDay ? `, from ${dTitle(firstWeekDay)}` : ""}.`;
  return next ? `None is due in the next 7 days; the next is ${dTitle(next.date)}, ${next.name}.` : "None is due in the next 7 days, and no later date is announced yet.";
}

/** 1. Declared so far. `caps`: each size's companies and how many have declared; `weeks`: this week, the two before it and everything earlier. */
export function decTip(o: { awaiting: number; dueWeek: number | null; firstWeekDay: string | null; next: NextDue; caps: { name: string; n: number; declared: number }[]; weeks: { label: string; n: number }[] }): Tip {
  return {
    t: "Declared so far",
    b: `A company counts as declared once its board-meeting date has passed or its figures are filed. ${count(o.awaiting)} ${o.awaiting === 1 ? "has" : "have"} declared but ${o.awaiting === 1 ? "its figures are" : "their figures are"} not out yet. ${dueSentence(o.dueWeek, o.firstWeekDay, o.next)}`,
    rows: [...o.caps.map((c) => [c.name, `${count(c.declared)} of ${count(c.n)}`] as TipRow), ...o.weeks.map((w) => [w.label, count(w.n)] as TipRow)],
    foot: SIZE_FOOT,
  };
}
/** 2. Due in the next 7 days (the phone's due line). */
export function dueTip(o: { today: string; dueWeek: number; days: { date: string; n: number; names: string[] }[]; next: NextDue }): Tip {
  const end = addDaysIso(o.today, 7), start = addDaysIso(o.today, 1);
  const b = o.dueWeek > 0 ? `${count(o.dueWeek)} board ${o.dueWeek === 1 ? "meeting" : "meetings"} on results ${o.dueWeek === 1 ? "is" : "are"} announced for ${weekLabel(start, end)}.` : `No board meetings on results are announced for ${weekLabel(start, end).replace("–", " to ")}.`;
  const rows: TipRow[] = o.dueWeek > 0 ? o.days.map((d) => [dTitle(d.date), `${count(d.n)}${d.names.length ? " · " + d.names.map(dayName).join(", ") : ""}`]) : o.next ? [["Next", `${dTitle(o.next.date)} · ${o.next.name}`]] : [];
  return { t: "Due in the next 7 days", b, rows };
}
const addDaysIso = (iso: string, n: number) => new Date(new Date(iso + "T00:00:00Z").getTime() + n * 86_400_000).toISOString().slice(0, 10);

/** 3. Your companies. */
export function mineTip(o: { held: number; followed: number; reported: number; inQuarter: number; dueWeek: number; month: string; signedIn: boolean }): Tip {
  const total = o.held + o.followed;
  let b: string;
  if (!total) b = o.signedIn ? "Add shares to your equity portfolio or a watchlist to follow their result dates here." : "Sign in, or add companies to a watchlist, to follow their result dates here.";
  else if (!o.inQuarter) b = `None of the companies you hold or follow has a ${o.month}-quarter date announced yet.`;
  else if (o.reported >= o.inQuarter) b = `Every company you hold or follow with a ${o.month}-quarter date has declared. Open Companies › My watchlist to see only them.`;
  else b = `${count(o.reported)} of the ${count(o.inQuarter)} companies you hold or follow with a ${o.month}-quarter date have declared. Open Companies › My watchlist to see only them.`;
  return { t: "Your companies", b, rows: total ? [["You hold", count(o.held)], ["You follow", count(o.followed)], ["Due this week", o.dueWeek ? count(o.dueWeek) : "None"]] : [] };
}

export type SizeFigs = { name: string; v: number | null }[];
export type PrevFig = { fiscal: string; v: number | null; loaded: number; now: number } | null;
const prevNote = (p: PrevFig) => (p && p.loaded < p.now * 0.8 ? `${p.fiscal} had only ${count(p.loaded)} companies loaded, so the comparison is a guide, not exact.` : undefined);
const sizeRows = (sizes: SizeFigs | null, fmt: (v: number | null) => string): TipRow[] => (sizes ? sizes.map((s) => [s.name, fmt(s.v)] as TipRow) : [["By size", "Reading…"]]);
const prevRow = (p: PrevFig, fmt: (v: number | null) => string): TipRow[] => (p ? [[p.fiscal, p.v == null ? "Not available" : fmt(p.v)]] : []);

/** 4. Typical revenue growth. */
export const revTip = (n: number | null, sizes: SizeFigs | null, prev: PrevFig): Tip => ({
  t: "Typical revenue growth",
  b: `Revenue (sales) against the same quarter last year, for the middle company of the ${count(n)} that have declared with figures: half grew faster, half slower.`,
  rows: [...sizeRows(sizes, pct), ...prevRow(prev, pct)], foot: prevNote(prev),
});
/** 5. Typical profit growth. */
export const proTip = (n: number | null, sizes: SizeFigs | null, prev: PrevFig): Tip => ({
  t: "Typical profit growth",
  b: `Net profit against the same quarter last year, for the middle company of the ${count(n)} with a profit in both quarters.`,
  rows: [...sizeRows(sizes, pct), ...prevRow(prev, pct)], foot: prevNote(prev),
});
const share0 = (v: number | null) => (v == null ? "–" : `${Math.round(v)}%`);
/** 6. Beat their industry. `verdicts`: the count of each label. */
export const beatTip = (sizes: SizeFigs | null, prev: PrevFig, verdicts: Record<string, number> | null | undefined): Tip => ({
  t: "Beat their industry",
  b: "Share of judged companies whose result was Strong or Good: better than the typical company in their own NSE industry on revenue growth, profit growth and margin change.",
  rows: [...sizeRows(sizes, share0), ...prevRow(prev, share0)],
  foot: [verdicts ? (["Strong", "Good", "In line", "Weak", "Poor", "Loss"] as const).map((k) => `${k} ${count(verdicts[k] ?? 0)}`).join(" · ") + "." : "", prevNote(prev) ?? ""].filter(Boolean).join(" ") || undefined,
});
