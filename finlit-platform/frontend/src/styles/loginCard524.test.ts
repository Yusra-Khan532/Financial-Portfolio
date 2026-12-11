import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// Tasks #524 (/login) and #525 (/forgot-password): .login-card had `padding: 22px 26px 0`, so "Forgot your password?" and the last button of
// /forgot-password, /reset-password and /verify-email sat on the card's bottom edge. On phones a `.card { padding: 14px !important }` rule also left
// the pinned submit block 2px wider than the card's padding. These checks would have caught both.
const dir = join(process.cwd(), "src/styles");
const css = readFileSync(join(dir, "account.css"), "utf8");
const rule = (sel: string) => { const i = css.indexOf(sel + " {"); expect(i, sel).toBeGreaterThan(-1); return css.slice(i, css.indexOf("}", i)); };
const px = (v: string) => Number(/(\d+)px/.exec(v)?.[1] ?? NaN);

describe("the sign-in and password cards keep their content inside (tasks #524, #525)", () => {
  it("the card has its own bottom padding, set with !important so the phone and compact .card rules cannot remove it", () => {
    const r = rule(".login .login-card");
    expect(px(/--lc-pb:\s*([^;]+)/.exec(r)![1])).toBeGreaterThanOrEqual(16);
    expect(r).toMatch(/padding:\s*\S+\s+var\(--lc-px\)\s+var\(--lc-pb\)\s*!important/);
    expect(css).not.toMatch(/\.login-card \{ padding: [^;]* 0; \}/);
  });
  it("the pinned submit block bleeds by exactly the card's side padding, on desktop and on phones", () => {
    const r = rule(".auth-submit");
    expect(r).toMatch(/margin:\s*\S+\s+calc\(-1 \* var\(--lc-px, 26px\)\)/);
    expect(r).toMatch(/padding:\s*\S+\s+var\(--lc-px, 26px\)/);
    const phone = /@media \(max-width: 640px\) \{ \.login \.login-card \{([^}]*)\}/.exec(css)?.[1] ?? "";
    expect(phone).toMatch(/--lc-px:\s*16px/);
    expect(phone).toMatch(/--lc-pb:\s*\d+px/);
  });
  it("a submit block that ends the card does not add the card's bottom padding twice", () => {
    expect(rule(".login-card .auth-submit:last-child")).toMatch(/margin-bottom:\s*calc\(-1 \* var\(--lc-pb\)\)/);
  });
  it("the new names (auth-alt, --lc-px, --lc-pb) are used by no other stylesheet", () => {
    const others = readdirSync(dir).filter((f) => f.endsWith(".css") && f !== "account.css").filter((f) => /auth-alt|--lc-p[xb]/.test(readFileSync(join(dir, f), "utf8")));
    expect(others).toEqual([]);
  });
});
