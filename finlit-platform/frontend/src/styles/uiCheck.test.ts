// Task #310, step 4: the UI build check runs in CI with `npm test`. A file may never have MORE findings (raw colours, hand-typed
// corners and font sizes, off-rule weights, chart colours on controls) than its starting point in ui-baseline.json.
// After a page family moves to the shared pieces, lower the starting point: `npm run ui-check:baseline` (see scripts/check-ui.mjs).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { checkText, checkType, countsOf, readBaseline, scan, scanType, TYPE_BASELINE, worseThan } from "../../scripts/check-ui.mjs";

describe("UI build check (task #310)", () => {
  it("no file has more findings than its starting point in ui-baseline.json", () => {
    const base = readBaseline();
    expect(base, "ui-baseline.json is committed next to package.json").not.toBeNull();
    const results = scan();
    expect(Object.keys(results).length).toBeGreaterThan(50);   // it really read the source
    const worse = worseThan(countsOf(results), base!).map(([f, n]) =>
      `${f}: ${n} findings, starting point ${base![f] || 0}\n` + results[f].slice(0, 8).map((x) => `    line ${x.line}  ${x.rule}  ${x.value}`).join("\n"));
    expect(worse, "use the variables in src/styles/ui-tokens.css; see scripts/check-ui.mjs").toEqual([]);
  });

  it("the shared pieces and the token layer themselves are clean", () => {
    const results = scan();
    for (const f of ["src/styles/ui.css", "src/styles/ui-tokens.css", "src/components/ui/Button.tsx", "src/components/ui/Tabs.tsx", "src/components/ui/Card.tsx",
      "src/components/ui/PageTitle.tsx", "src/components/ui/Input.tsx", "src/components/ui/Chip.tsx"]) expect(results[f], f).toBeUndefined();
  });

  it("a font file's own weight range is not a text weight (S6, task #666)", () => {
    expect(checkText('@font-face {\n  font-weight: 100 900;\n}\n.a { font-weight: 800; }', { css: true }).map((x) => `${x.line} ${x.rule}`)).toEqual(["4 font-weight"]);
  });

  it("the checker flags each kind, allows the tokens, and skips comments", () => {
    const css = [
      ".a { border-radius: 6px; }",
      ".b { border-radius: var(--r-ctl); font-size: var(--fs-14); font-weight: 600; }",
      ".c { font-size: 15px; }",
      ".d { font-weight: 800; }",
      ".e { color: #0E6471; }",
      ".f { border-radius: var(--r-card, 18px); font-size: var(--fs-13, 13px); }",
      ".g { color: var(--text); }   /* task #310: was #0E6471 */",
      "/* a note",
      "   with #FFFFFF inside */",
      ".tab-on {",
      "  background: var(--k1);",
      "}",
    ].join("\n");
    expect(checkText(css, { css: true }).map((x) => `${x.line} ${x.rule}`)).toEqual(["1 radius", "3 font-size", "4 font-weight", "5 raw colour", "11 chart colour on a control"]);
    expect(checkText(".e { color: #0E6471; }", { css: true, isToken: true })).toEqual([]);
    expect(checkText("const s = { borderRadius: 8, fontSize: 13 };   // see task #227").map((x) => x.rule)).toEqual(["radius", "font-size"]);
  });

  // Task #660 (SW-10): sizes off the type scale that the check above never saw: a number size inside the `font:` shorthand, and the
  // in-between size tokens (--ui-fs-11, --ui-fs-12-5 ...). Each file is held at its own starting point in ui-baseline-type.json.
  it("no file has more off-scale sizes than its starting point in ui-baseline-type.json", () => {
    const base = readBaseline(TYPE_BASELINE);
    expect(base, "ui-baseline-type.json is committed next to package.json").not.toBeNull();
    const results = scanType();
    expect(Object.keys(results).length).toBeGreaterThan(5);
    expect(worseThan(countsOf(results), base!).map(([f, n]) => `${f}: ${n}, starting point ${base![f] || 0}`)).toEqual([]);
    // The menu sheet that every page loads is on the scale now (it had 11 shorthand sizes of 11.5 to 18 px).
    expect(results["src/styles/nav43.css"]).toBeUndefined();
  });

  it("the type-scale checker reads the font shorthand and the off-scale tokens, and skips comments and token definitions", () => {
    const css = [
      ".a { font: 600 11px/1.3 var(--sans); }",
      ".b { font: 600 var(--fs-12)/1.3 var(--sans); }",
      ".c { font-size: var(--ui-fs-11); }",
      ".d { font-size: var(--ui-fs-64); }",
      "/* font: 500 13px/1 x */",
      ":root { --ui-fs-11: 11px; }",
      ".e { font: 500 12.5px var(--sans); }",
    ].join("\n");
    expect(checkType(css, { css: true }).map((x) => `${x.line} ${x.rule}`)).toEqual(["1 size in font shorthand", "3 off-scale size token", "7 size in font shorthand"]);
    expect(checkType('const s = { fontSize: "var(--ui-fs-15)" };').map((x) => x.rule)).toEqual(["off-scale size token"]);
  });

  it("is wired into CI: the frontend workflow runs `npm test`, and package.json has the check and baseline scripts", () => {
    const pkg = JSON.parse(readFileSync(resolve(__dirname, "../../package.json"), "utf8"));
    expect(pkg.scripts.test).toBe("vitest run");
    expect(pkg.scripts["ui-check"]).toBe("node scripts/check-ui.mjs");
    expect(pkg.scripts["ui-check:baseline"]).toBe("node scripts/check-ui.mjs --write-baseline");
  });
});
