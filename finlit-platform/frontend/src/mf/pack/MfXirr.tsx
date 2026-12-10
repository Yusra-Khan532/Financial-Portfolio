// Task #629 (team, 8 Dec 2026): "we need to have xirr calculator here and whenever user clicks on add and he/she adds the information then xirr shall be
// calculated automatically as this is a self calculated thing and it shall calcualte in background and show the value just like in other platforms".
// The server works the XIRR out on every read of the list (mfportfolio/calc.py: each buy out on its date, each sale in, the value now in at the latest
// NAV), so it follows every add, edit or delete of a buy; this file only draws it: the XIRR cell of the FUNDS card (the account picked) and of each fund's
// row in Your funds, a dash with the server's reason when there is none, and "Working out…" while a change is being saved. Describes; never advice.
import { MINUS } from "../../lib/format";
import { tone } from "../../portfolio/money";
import { Tip } from "../../components/sectors/pack/Common";
import type { Holding, Summary } from "../../lib/mfPortfolio";

export const XIRR_LINE = "a yearly return on your dated buys";
export const XIRR_TIP = "XIRR is the yearly rate at which your buys (money out, on their dates), your sales (money in, on theirs) and the value now (at the latest NAV) balance out: the same sum a spreadsheet's XIRR does.";
export const XIRR_HOW = "FinLit works it out by itself each time you add, change or remove a buy or a sale. With one buy and no sale it equals the yearly growth rate (CAGR). Charges, taxes and payouts are not included. It describes the past, not what comes next.";

/** 12.3% / −4.5% with one decimal, en-IN, the sign only when below zero (a return is not a change). */
export function xirrText(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return MINUS;
  const r = Number(v.toFixed(1));
  return `${r < 0 ? MINUS : ""}${Math.abs(r).toLocaleString("en-IN", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;
}

/** Under a year the rate is annualised from a short time, and says so: "annualised from 3 weeks", "… from 5 months". */
export function shortSpan(days: number | null | undefined): string | null {
  if (days == null || days >= 365) return null;
  if (days < 60) { const w = Math.max(1, Math.floor(days / 7)); return `annualised from ${w} ${w === 1 ? "week" : "weeks"}`; }
  const m = Math.floor(days / 30.44);
  return `annualised from ${m} months`;
}

/** The line under the FUNDS card's XIRR: what it is, which funds it covers, and a short span; or the server's reason. */
export function summaryLine(s: Pick<Summary, "xirr" | "xirrWhy" | "xirrFunds"> & { xirrOf?: number; xirrDays?: number | null }): string {
  if (s.xirr == null) return s.xirrWhy ?? XIRR_LINE;
  const of = s.xirrOf ?? s.xirrFunds;
  const base = of > s.xirrFunds ? `a yearly return on the dated buys of ${s.xirrFunds} of ${of} funds` : XIRR_LINE;
  const span = shortSpan(s.xirrDays);
  return span ? `${base} · ${span}` : base;
}

/** The FUNDS card's fourth figure (beside Invested, Today and Gain or loss). */
export function XirrTile({ s, busy }: { s: Summary; busy?: boolean }) {
  return (
    <div className="mfx-tile" data-testid="mf-xirr">
      <span className="ptk-k">XIRR<Tip text={XIRR_TIP} how={XIRR_HOW} label="About XIRR" /></span>
      <b className={s.xirr != null ? tone(s.xirr) : ""}>{xirrText(s.xirr)}</b>
      <small aria-live="polite">{busy ? "Working out your change…" : summaryLine(s)}</small>
    </div>
  );
}

/** The server's reason, in two or three words for a table cell (the full sentence shows on hover and is read out). */
export const XIRR_SHORT: Record<string, string> = {
  no_units: "add units", no_buy: "no buys", no_nav: "no NAV yet", no_date: "add buy dates", no_price: "add buy NAVs", future: "dated after the NAV",
  nothing_paid: "nothing paid", short: "under a week", no_fit: "no rate fits",
};

/** A fund's XIRR in Your funds: the rate (with "a year", or the short span, under it), or a dash with a short reason. */
export function XirrCell({ h, busy, cls = "" }: { h: Holding; busy?: boolean; cls?: string }) {
  const span = shortSpan(h.xirrDays);
  return (
    <td className={"r mfx-c mff-div " + cls} data-testid="mf-xirr-cell">
      {busy ? <small className="mfx-busy" aria-live="polite">Working out…</small>
        : h.xirr == null ? <span className="mfx-none" title={h.xirrWhy ?? undefined}><b aria-hidden="true">{MINUS}</b>
          <small aria-hidden="true">{XIRR_SHORT[h.xirrCode ?? ""] ?? "no XIRR yet"}</small><span className="sr-only">No XIRR: {h.xirrWhy ?? "not worked out yet."}</span></span>
        : <span className="mfx-v"><b className={tone(h.xirr)}>{xirrText(h.xirr)}</b><small>{span ?? "a year"}</small></span>}
    </td>
  );
}
