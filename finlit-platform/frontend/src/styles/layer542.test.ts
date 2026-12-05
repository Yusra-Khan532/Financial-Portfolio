// Task #542 (pass 5.4.2): the shared premium layer and the source fixes that replaced most of it.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const src = (p: string) => readFileSync(`${process.cwd()}/src/${p}`, "utf8");

describe("task #542 the premium layer", () => {
  const main = src("main.tsx");
  const layer = src("styles/finlit-premium.css");
  const rules = layer.replace(/\/\*[\s\S]*?\*\//g, "");   // the rules alone, without the notes on what moved to the source

  it("is the last global sheet main.tsx imports", () => {
    const sheets = [...main.matchAll(/^import "\.\/styles\/([^"]+\.css)";/gm)].map((m) => m[1]);
    expect(sheets.at(-1)).toBe("finlit-premium.css");
  });

  it("keeps none of the rules now fixed at source", () => {
    for (const gone of [".rms-t", ".rms-card", ".rms-go", ".rms-tab", ".ma-fab", ".lq-soon", ".sx-alh", "fp-stick", "fp-sortable", "fp-gl", "fp-wl-rm", ".pzs-bw", ".pfx-sc", ".eq-band", ".dcx-dn", ".mc-g-bar", ".lp-new"]) expect(rules, gone).not.toContain(gone);
    expect(rules).not.toMatch(/\.ct-crown\s*\{/);   // the Key view tag is styled in tabgroup.css (item 47)
    expect(rules).not.toMatch(/\.sx-cap\s*\{/);   // scoped in sector-pages.css (item 60)
    expect(rules).not.toMatch(/\.cx-t[^{]*:has\(/);   // the Results table has its own widths (companies-table.css)
  });

  it("emphasises the sorted column from aria-sort, and fp-sort where headers are merged", () => {
    expect(rules).toContain('th:is([aria-sort="ascending"], [aria-sort="descending"])');
    expect(rules).toMatch(/td\.fp-sort/);
  });
});

describe("task #542 item 11 base table rules", () => {
  const base = src("styles/finlit.css");
  it("centres headers and figures in sentence case; fp-l and the first column stay left", () => {
    expect(base).toMatch(/\nth \{ text-align: center; vertical-align: middle;[^}]*text-transform: none; letter-spacing: \.01em;/);
    expect(base).toMatch(/\ntd \{[^}]*text-align: center; \}/);
    expect(base).toContain(":is(th, td).fp-l { text-align: left; }");
    expect(base).toMatch(/th:first-child, td:first-child \{ text-align: left;/);
  });
});

describe("task #542 item 28 one info button", () => {
  it("is 18 px, 6 px from its word, an italic i, in each sheet that draws one", () => {
    expect(src("styles/finlit.css")).toMatch(/\.info \{[^}]*width: 18px; height: 18px; margin-left: 6px;[^}]*font: italic 700/);
    expect(src("components/ChartHelp.tsx")).not.toMatch(/>\?</);
  });
});

describe("task #542 light-mode pairs (R6) fixed at source", () => {
  it("darkens the inks that were under 4.5 : 1", () => {
    const adv = src("styles/advfx.css");
    expect(adv).toContain(".afx-bw-healthy, .pzs-bw-healthy { color: #2f6e4d; }");
    expect(adv).toContain(".afx-bw-weak, .pzs-bw-weak { color: #9a4826; }");
    expect(src("portfolio/holdings-kit.css")).toMatch(/table\.x-grp \{[^}]*--xg1: #8a5206;/);
    for (const f of ["styles/finlit.css", "portfolio/pf.css", "styles/headerscore.css", "styles/prism-report.css", "styles/outlook.css", "styles/mfspread.css", "styles/prism-compare.css", "styles/mf.css", "styles/mfup.css"])
      expect(src(f).toLowerCase(), f).not.toContain("#11794d");
    expect(src("styles/dcf-redesign.css")).toContain(".dcx .dcx-mini .dcx-dn{color:#f2878f!important}");
  });
  it("scales the FII and DII month grid's shades in light", () => {
    expect(src("styles/flows.css")).toContain(':root[data-theme="light"] .fl-mg { --ui-heat-scale: .7; }');
  });
});

describe("task #542 page fixes", () => {
  it("keeps Correlation charts' tabs on one line, faded only when more is to the right", () => {
    const css = src("styles/advcharts.css");
    expect(css).toMatch(/\.adv-tabs \{ display: flex; flex-wrap: nowrap; overflow-x: auto;/);
    expect(css).toMatch(/\.adv-tabs\.is-ovf \{[^}]*mask-image/);
    expect(src("pages/AdvancedCharts.tsx")).toContain("useMoreToTheRight");
  });
  it("gives the India economy table's pinned row names a solid background (item 43)", () => {
    expect(src("styles/macro.css")).toMatch(/\.mc-t tbody th \{[^}]*background: var\(--s1\); box-shadow: inset -1px 0 0 var\(--border\);/);
  });
  it("sets the Key takeaways line at 14 px / 600 in the text colour (item 42)", () => {
    expect(src("styles/company-report-layout.css")).toContain(".kq2 summary .lead{font:600 var(--fs-14)/1.3 var(--sans);color:var(--text);");
  });
  it("marks Superinvestors' Value today as the column the holdings are ranked by", () => {
    expect(src("pages/Superinvestors.tsx")).toContain('<th scope="col" className="n" aria-sort="descending">Value today</th>');
  });
});

describe("task #542 item 47 the Key view tag survives the layer's crown rule", () => {
  it("leaves .ct-crown and .ct-tcrown out of the generic crown hide", () => {
    const rule = src("styles/finlit-premium.css").split("\n").find((l) => l.includes('[class*="crown"]') && l.includes("display: none"))!;
    expect(rule).toContain(":not(.ct-crown):not(.ct-tcrown)");
  });
});
