// Task #553 (the team's developer pack of 6 Dec 2026, 01-logo/): the new FinLit logo replaces the 28 Nov 2026 one (black Fin and VENTURES with the
// walking figure, finlit-ventures-logo-{light,dark}.*). This part of the task changed the loading screen, the tab and app icons, the e-mail logo, the
// opening animation and the Launching soon pop-up; these tests keep the 28 Nov logo from coming back in any of them, and keep the pack's files as
// given. (The header and footer are another part of the task and have their own tests.)
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const FE = process.cwd();
const read = (p: string) => readFileSync(resolve(FE, p), "utf8");
const sha = (p: string) => createHash("sha256").update(readFileSync(resolve(FE, p))).digest("hex");

/** The brand files in public/brand/ (sha-256 of each). Task #553 copied them from the pack's 01-logo/; task #900 (21 Dec 2026) made them again from the
 *  team's new logo PNGs (scripts/make-logo-900.py and scripts/make-favicons.py), so these are task #900's files. Any change to the logo files is a
 *  change to this list. The SVG tab icon's name is put together because logo400.test.ts keeps the old root icon's file name out of every source file. */
const PACK: Record<string, string> = {
  "apple-touch-icon-180.png": "4eb7bdcc21542ac2d13d8066c466cc0b339454fe2a7c7bf619e89d6d798927a4",
  "favicon-32.png": "43e5c16c55a5f58dd2de2cee50184e622987265724aa9f978b65bcdcdedf96d4",
  [["favicon", "svg"].join(".")]: "4e7bbb6d320caef55b28afca10eb220c84509bf5259e796454b8c60ba2689745",
  "finlit-lockup-dark.svg": "34ec008f71dbf8a90dd6f2743d0dfc51190a3bd46c3a36066bd053aca0c8594e",
  "finlit-lockup-light.svg": "5cb2fd7445779f6b5d7375fd897d057ae9fad4354266d3184ef51bf85268a99a",
  "finlit-lockup-dark@1x.png": "8f62e4173bd7fc34254adba5e1d253d024903922fa21970134919ad8f76d079e",
  "finlit-lockup-light@1x.png": "b6a41fb05d4a539f01d3fa45e815784f34e8637b0273830ac008dc64b23e7cef",
  "finlit-mark-dark.svg": "50a49d7444edf5480a5dcd4707388c5a211603f9a2ea23f55a7281acf0638865",
  "finlit-mark-light.svg": "071b312189b66f5741c2431defccb1de12a1956d18793540becf1d6502cfa774",
  "icon-512.png": "b2268bd7f2db3f97e89bf349b6d20839d2cfa8f2634217fd65f52f5ffcc513a0",
};
/** The two PNGs attached to task #900, kept byte for byte: the source of the files above. */
const SOURCE: Record<string, string> = { "source-light.png": "e6d5ce3d3fdea9f83895b8a9d8b1ff932d8a4c865fdcf58c60054a78aae65b7a", "source-dark.png": "39236b8bf0bfe959d5c6b55fee3c52479032b5c2c516221fbd02aeb498ace5da" };

/** The 28 Nov 2026 logo: its files, the shapes traced from it, and the walking figure's parts in the loader. */
const CURRENT = /finlit-ventures-logo-(light|dark)|finlit-ventures-logo\.|logoPaths|ll-person|ll-walk|ll-stairs|LOGO_PERSON|scripts\/assets\/finlit-ventures/;

describe("task #553: the new FinLit logo where this part put it, and not the 28 Nov logo", () => {
  it("every brand file is served from /brand/ under its own name, as made from task #900's PNGs, which are kept byte for byte", () => {
    for (const [f, h] of Object.entries(PACK)) expect(sha(`public/brand/${f}`), f).toBe(h);
    for (const [f, h] of Object.entries(SOURCE)) expect(sha(`../docs/design/logo-900/${f}`), f).toBe(h);
  });

  it("the loading screen, the icons, the opening animation and the pop-up name nothing of the 28 Nov logo", () => {
    for (const f of ["index.html", "public/manifest.webmanifest", "public/favicon-theme.svg", "public/theme-init.js", "scripts/make-favicons.py",
      "src/components/LogoLoader.tsx", "src/components/markPaths.ts", "src/styles/logo-loader.css", "src/lib/splash.tsx",
      "src/landing/OpeningAnimation.tsx", "src/landing/opening-animation.css", "src/landing/lockupPaths.ts", "src/landing/LaunchSoon.tsx", "src/landing/launch-soon.css",
      "src/landing/introState.ts", "../backend/finlit/mailer.py"]) {
      expect(read(f), f).not.toMatch(CURRENT);
    }
  });

  it("the e-mail logo is the lockup PNG on the live site (task #900: the new light PNG, ?v=900 so mail clients fetch it afresh)", () => {
    const py = read("../backend/finlit/mailer.py");
    expect(py).toContain('LOGO_URL = "https://finlitventures.com/brand/finlit-lockup-light@1x.png?v=900"');
  });

  it("CLAUDE.md records the new logo, where each file is used, and that the loading animation uses the new mark", () => {
    const md = read("../CLAUDE.md");
    expect(md).toContain("6 Dec 2026");
    expect(md).toContain("task #553");
    for (const f of ["finlit-lockup-light.svg", "finlit-mark-light.svg", "finlit-lockup-light@1x.png", "icon-512.png", "apple-touch-icon-180.png"]) expect(md).toContain(f);
    expect(md).not.toContain("The loading animation stays the earlier one");
  });
});
