// Task #542 follow-up (seen live at 390 px on Sector Pulse and Sector Rotation): the steps row stayed faded on the right after scrolling to its end,
// because a phone rule in sectors-premium.css masked `.sx-stepnav ol` and `.r49-steps` always, over the `.is-ovf` rule, and rotation-449.css faded
// both edges of `.r49-steps` on phones. The fade belongs to the state "more steps off to the right" only (useMoreToTheRight sets .is-ovf).
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const dir = join(process.cwd(), "src", "styles");
const rules = readdirSync(dir).filter((f) => f.endsWith(".css")).flatMap((f) =>
  [...readFileSync(join(dir, f), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ f, sel: m[1].trim(), body: m[2] })));

describe("the steps rows fade only while more steps are out of view", () => {
  it("no sheet masks .sx-stepnav ol or .r49-steps unless the selector requires .is-ovf", () => {
    const bad = rules.filter((r) => /mask-image/.test(r.body)).flatMap((r) => r.sel.split(",").map((s) => ({ f: r.f, s: s.trim() })))
      .filter(({ s }) => /(\.sx-stepnav ol|\.r49-steps)\b/.test(s) && !/\.is-ovf\b/.test(s));
    expect(bad).toEqual([]);
  });
  it("both rows have the is-ovf fade, on the shared mask token", () => {
    const fades = rules.filter((r) => /var\(--ui-more-right-mask\)/.test(r.body)).map((r) => r.sel).join(",");
    expect(fades).toMatch(/\.sx-stepnav ol\.is-ovf/);
    expect(fades).toMatch(/\.r49-steps\.is-ovf/);
  });
});
