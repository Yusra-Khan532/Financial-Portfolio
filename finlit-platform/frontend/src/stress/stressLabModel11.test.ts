// @vitest-environment jsdom
// Stress model 1.1 (26 Dec 2026): the page's words and tables follow the new cost and price rules.
import { afterEach, describe, expect, it } from "vitest";
import fixture from "../../public/demo/stress-page.json";
import E from "./engine";
import { draw } from "./harness";

const P = () => JSON.parse(JSON.stringify(fixture));
const click = (root: ShadowRoot, id: string) => root.querySelector<HTMLElement>(`.chip[data-scen="${id}"]`)!.click();
const words = (root: ShadowRoot) => root.querySelector(".sl-root")!.textContent!.replace(/\s+/g, " ");
afterEach(() => { document.body.innerHTML = ""; });

describe("stress model 1.1", () => {
  it("the walk from old to new EBITDA adds up for a refiner, a producer and an exporter", () => {
    for (const patch of [{ crude_rm: 0.6, crude_rev: 0.5 }, { crude_rm: 0, crude_rev: 0.8 }, { export_rev: 0.6 }, {}]) {
      const p = P(), co = E.withExposure(p.company, { crude_rm: 0.3, import_rm: 0.1, ...patch });
      const r = E.run(co, { crude: 30, usdinr: 5, cpi: 2, wpi: 3, demand: -4 }), w = r.working;
      const vol = r.drivers.find((d: { key: string }) => d.key === "demand").rs_cr;
      const sum = vol - w.cost_increase_total_rs_cr + w.recovered_through_prices_rs_cr + w.export_gain_rs_cr + w.crude_revenue_rs_cr;
      expect(Math.abs(sum - (r.stressed.ebitda - r.base.ebitda))).toBeLessThan(0.05);
    }
  });
  it("a refiner's rupee spread stays when crude moves; stress-1.0 showed a large profit", () => {
    const co = E.withExposure(P().company, { crude_rm: 0.9, import_rm: 0, metal_rm: 0, agri_rm: 0, crude_beta: 1, crude_rev: 0.9, export_rev: 0, energy_opex: 0 });
    expect(Math.abs(E.run(co, { crude: 50 }).change_pct.ebitda)).toBeLessThan(0.01);
  });
  it("a page stored without the new settings still works out, on the general values", () => {
    const co = P().company; delete co.exposure.var_emp; delete co.exposure.infl_pass; delete co.exposure.travel;
    expect(E.run(co, { crude: 20, cpi: 2 }).change_pct.eps).toBeCloseTo(E.run(P().company, { crude: 20, cpi: 2 }).change_pct.eps, 6);
  });
  it("the lockdown shows an airline its own fall in travel, and nobody else", () => {
    let { root } = draw(P()); click(root, "2020");
    expect(words(root)).not.toMatch(/Travel and gatherings/);
    document.body.innerHTML = "";
    const p = P(); p.company.exposure.travel = 0.6;
    ({ root } = draw(p)); click(root, "2020");
    expect(words(root)).toMatch(/Travel and gatherings [−-]60%/);
    click(root, "oil");
    expect(words(root)).not.toMatch(/Travel and gatherings [−-]/);
  });
  it("the lease-rule year is shown, marked, and never called the biggest miss", () => {
    const p = P(), y = p.backtest.years.find((r: { to: string }) => r.to === "FY20");
    y.basis_change = true; y.error_pts = -30;
    const { root } = draw(p), t = root.getElementById("bt")!.textContent!;
    expect(t).toMatch(/Not counted: lease rule changed/);
    expect(t).not.toMatch(/FY20 is the biggest miss/);
  });
  it("interest far above the borrowings on file is said, and is not called more cash than debt", () => {
    const p = P(); p.company.debt = 1806; p.company.interest = 6253; p.company.cash = 30000;
    const { root } = draw(p), t = words(root);
    expect(t).toMatch(/leases or other debt sit outside that figure/);
    expect(t).not.toMatch(/more cash (and investments )?than debt/i);
  });
});
