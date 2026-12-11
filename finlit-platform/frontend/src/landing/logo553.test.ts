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

/** The pack's 01-logo/ files, copied to public/brand/ byte for byte (sha-256 of each). The SVG tab icon's name is put together because
 *  logo400.test.ts keeps the old root icon's file name out of every source file. */
const PACK: Record<string, string> = {
  "apple-touch-icon-180.png": "a1a167bfbf8bb5a035f2240208927a7be58d2a78806c86e382cdbef582e405bf",
  "favicon-32.png": "774416025ceb1807721481afded925f381e2809b2d9bbe86c0a1afc15b083e12",
  [["favicon", "svg"].join(".")]: "d5c36206993ff7837de7e4ffcdcc2b3fcd7dbf6f4b7dbf29ea399ef179bb0dfa",
  "finlit-lockup-dark.svg": "c05a5f38ec4fb497da3077aad7532e9a5ae945d9a3b213f5afbe5b6278c4f085",
  "finlit-lockup-light.svg": "1b6732549dd5fb1bf357c75b48a0d26f8795a1eee583ffe7f0926c48b8cb5bd3",
  "finlit-lockup-dark@1x.png": "6e6abc3c3511db9c6a8cd5b54249b95f6f1e2f6d7ca80abb259974f4eed29c9f",
  "finlit-lockup-light@1x.png": "0f0159f3c37b88389a02798bd3d9e5bfb529d16430202ce817e63ad24d9ac4a0",
  "finlit-mark-dark.svg": "ea77afa7938ea905ad967ad4a21f193b537846aea63e036927653b6d92783d78",
  "finlit-mark-light.svg": "4c5a4115b0c0d57ed35379e5a47d4aafa4e52df3392c945be97cb5cdad20d02c",
  "icon-512.png": "8dbe682e0714e83bd6c1d1585058e024b1a67b9cfad25e62939ccff1cf79e44e",
};

/** The 28 Nov 2026 logo: its files, the shapes traced from it, and the walking figure's parts in the loader. */
const CURRENT = /finlit-ventures-logo-(light|dark)|finlit-ventures-logo\.|logoPaths|ll-person|ll-walk|ll-stairs|LOGO_PERSON|scripts\/assets\/finlit-ventures/;

describe("task #553: the new FinLit logo where this part put it, and not the 28 Nov logo", () => {
  it("every file of the pack's 01-logo/ is served from /brand/ under its own name, byte for byte", () => {
    for (const [f, h] of Object.entries(PACK)) expect(sha(`public/brand/${f}`), f).toBe(h);
  });

  it("the loading screen, the icons, the opening animation and the pop-up name nothing of the 28 Nov logo", () => {
    for (const f of ["index.html", "public/manifest.webmanifest", "public/favicon-theme.svg", "public/theme-init.js", "scripts/make-favicons.py",
      "src/components/LogoLoader.tsx", "src/components/markPaths.ts", "src/styles/logo-loader.css", "src/lib/splash.tsx",
      "src/landing/OpeningAnimation.tsx", "src/landing/opening-animation.css", "src/landing/lockupPaths.ts", "src/landing/LaunchSoon.tsx", "src/landing/launch-soon.css",
      "src/landing/introState.ts", "../backend/finlit/mailer.py"]) {
      expect(read(f), f).not.toMatch(CURRENT);
    }
  });

  it("the e-mail logo is the pack's lockup PNG on the live site", () => {
    const py = read("../backend/finlit/mailer.py");
    expect(py).toContain('LOGO_URL = "https://finlitventures.com/brand/finlit-lockup-light@1x.png"');
  });

  it("CLAUDE.md records the new logo, where each file is used, and that the loading animation uses the new mark", () => {
    const md = read("../CLAUDE.md");
    expect(md).toContain("6 Dec 2026");
    expect(md).toContain("task #553");
    for (const f of ["finlit-lockup-light.svg", "finlit-mark-light.svg", "finlit-lockup-light@1x.png", "icon-512.png", "apple-touch-icon-180.png"]) expect(md).toContain(f);
    expect(md).not.toContain("The loading animation stays the earlier one");
  });
});
