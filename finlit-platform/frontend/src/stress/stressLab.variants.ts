// The Stress Lab payload variants (task 79), shared by stressLab.payloads.test.ts and the three stressLab.payloadsDraw.part*.test.ts files.
// CI speed (23 Dec 2026): the "draws every payload and every control works" loop took about 200 s in one file, the longest file of the website's
// vitest run by ten times, so it holds the run's tail when it starts late. Its variants are now drawn by three files that vitest runs side by side;
// each variant is still drawn by exactly one of them (drawEveryPayload below, guarded by stressLab.variants.test.ts).
import { expect, it } from "vitest";
import fixture from "../../public/demo/stress-page.json";
import { draw, exercise, peerOf, type Payload } from "./harness";

export const base = (): Payload => JSON.parse(JSON.stringify(fixture));
/** strip_value() and flags.showValue false, as router.page() sends them when STRESS_SHOW_VALUE is off. */
export const noValue = (p: Payload): Payload => {
  const strip = (o: any): any => Array.isArray(o) ? o.map(strip) : o && typeof o === "object" ? Object.fromEntries(Object.entries(o).filter(([k]) => !["value", "value_move", "value_other_persistence"].includes(k)).map(([k, v]) => [k, strip(v)])) : o;
  return strip({ ...p, flags: { showValue: false } });
};
/** plan_payload(..., "silver"). */
export const silver = (p: Payload): Payload => {
  const keep = ["today", "today_eia", "2022", "2020"];
  return { ...p, plan: "silver", scenarios: p.scenarios.filter((s: any) => keep.includes(s.id)), locked_scenarios: p.scenarios.filter((s: any) => !keep.includes(s.id)).map((s: any) => ({ id: s.id, name: s.name })) };
};
export const v = (f: (p: Payload) => void): Payload => { const p = base(); f(p); return p; };
const nifty = (fall: number) => ({ fall_pct: fall, peak: "2020-01-14", trough: "2020-03-23", back: "2020-11-20" });

export const VARIANTS: Record<string, Payload> = {
  base: base(),
  noEia: v((p) => { p.eia_outlook = null; p.scenarios = p.scenarios.filter((s: any) => s.id !== "today_eia"); }),
  noDebt: v((p) => { p.company.debt = 0; p.company.interest = 0; }),
  noOtherIncome: v((p) => { p.company.other_income = 0; }),
  noOtherIncomeNoCash: v((p) => { p.company.other_income = 0; p.company.cash = 0; p.company.debt = 0; p.company.interest = 0; }),
  loss: v((p) => { p.company.rm = p.company.revenue * 0.85; p.company.reported_eps = -20; }),
  thinProfit: v((p) => { const c = p.company; c.rm = c.revenue - c.emp - c.opex - c.other_income * 0 - (c.dep + c.interest - c.other_income) - 5; }),
  noShares: v((p) => { p.company.shares = null; p.company.reported_eps = null; }),
  noProfile: v((p) => { Object.assign(p.company, { sector: null, industry: null, market_cap_cr: null, price: null, price_as_of: "", size: "", inventory_days_fy26: null }); }),
  noHistory: v((p) => { p.history = []; }),
  niftyOnly: v((p) => { p.history = p.history.map((h: any, i: number) => ({ ...h, nifty: nifty(-10 - i), ASIANPAINT: null })); }),
  listedLate: v((p) => { p.history = p.history.map((h: any, i: number) => ({ ...h, nifty: nifty(-10 - i), ASIANPAINT: i < 2 ? null : { fall_pct: i === 3 ? 0 : -8, peak: null, trough: null, back: null } })); }),
  fewYears: v((p) => { p.backtest.years = p.backtest.years.slice(-1); p.backtest.summary = { all_years: { years: 1, direction_right: 1, mean_abs_error_pts: 0.8, mean_abs_change_reported_pts: 1.1 }, shock_years: { years: 0 } }; }),
  noBacktest: v((p) => { p.backtest = { years: [], summary: { all_years: { years: 0 }, shock_years: { years: 0 } }, latest_quarter: null }; p.calibration_years = []; }),
  lqPartial: v((p) => { p.backtest.latest_quarter = { from: "Jul to Sep 2025", to: "Jul to Sep 2026", margin_before: null, predicted: 13.9, reported: null }; }),
  exporter: v((p) => { Object.assign(p.company.exposure, { export_rev: 0.6, import_rm: 0.3 }); }),
  crudeRevenue: v((p) => { Object.assign(p.company.exposure, { crude_rev: 0.7, crude_rev_beta: 0.9, crude_rm: 0.8, import_rm: 0.1, metal_rm: 0, agri_rm: 0, export_rev: 0.1 }); }),
  noCalibration: v((p) => { p.company.calibration = {}; delete p.company.field_source; }),
  standalone: v((p) => { p.company.statement = "standalone"; p.today_inputs.usdinr_source = "FinLit usdinr"; }),
};

export const DRAW_PARTS = 3;

/** The names of the variants part `part` (0 .. DRAW_PARTS - 1) draws: every DRAW_PARTS-th, so each variant is in exactly one part. */
export const partOf = (part: number): string[] => Object.keys(VARIANTS).filter((_, i) => i % DRAW_PARTS === part);

/** Gold alone and side by side, Silver, and the value move off, for each variant of the part (the test as it was, unchanged). */
export function drawEveryPayload(part: number) {
  for (const name of partOf(part)) {
    const p = VARIANTS[name];
    it(`${name}: Gold alone and side by side, Silver, and the value move off`, () => {
      const probs: string[] = [];
      const run = (label: string, d: Payload, view: "single" | "compare", peer: any) => { const { root, h } = draw(d, view, peer); probs.push(...exercise(root, label)); h.destroy(); document.body.innerHTML = ""; };
      run(`${name} gold`, p, "single", null);
      run(`${name} gold compare`, p, "compare", peerOf(base()));
      run(`${name} as the second company`, base(), "compare", peerOf(p));
      run(`${name} silver, value off`, noValue(silver(p)), "single", null);
      expect(probs).toEqual([]);
    }, 120_000);
  }
}
