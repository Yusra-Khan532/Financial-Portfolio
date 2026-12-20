// Task #523 (signed out, /alerts): "Sign in to set alerts" sat flush on its card's left edge. Cause: `.dw-empty { padding: 8px 0 }` (account.css,
// made for an empty state inside a dashboard widget) won over `.card`'s padding on every `card dw-empty` box: Alerts, Documents, IPO, News.
// The widget padding now applies only to a .dw-empty that is not a card, so a card keeps its own padding (22px 24px; 18px 16px on a phone).
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");
const css = readFileSync(join(SRC, "styles/account.css"), "utf8");
const rules = (sel: RegExp) => [...css.matchAll(/([^{}]+)\{([^}]*)\}/g)].filter((m) => sel.test(m[1])).map((m) => [m[1].trim(), m[2].trim()] as const);

describe("task #523: an empty state that is a card keeps the card's padding", () => {
  it("no rule gives padding to every .dw-empty or .dw-lock (that beat .card's padding)", () => {
    const bare = rules(/(^|,)\s*\.dw-(empty|lock)\s*(,|$)/).filter(([, body]) => /padding/.test(body));
    expect(bare).toEqual([]);
  });
  it("the widget padding (8px 0) is only for one that is not a card", () => {
    expect(rules(/\.dw-empty:not\(\.card\)/)).toEqual([[".dw-empty:not(.card), .dw-lock:not(.card)", "padding: 8px 0;"]]);
  });
  it("the signed-out Alerts box is a card empty state", () => {
    const alerts = readFileSync(join(SRC, "pages/Alerts.tsx"), "utf8");
    expect(alerts).toMatch(/<section className="card dw-empty">.*Sign in to set alerts/);
  });
  it("lists every page with a card empty state (the same fix reaches each)", () => {
    const pages = readdirSync(join(SRC, "pages")).filter((f) => f.endsWith(".tsx") && !f.includes(".test."))
      .filter((f) => /className="card dw-empty/.test(readFileSync(join(SRC, "pages", f), "utf8")));
    // task #716: the IPO page is the team's IPO dashboard pack now (ipoDashboard/), with its own empty states (.ipd-card .ipd-empty), not .dw-empty
    // task #727: News & filings is the team's pack now (newsFilings/), with its own empty states (.fn-card .fn-empty)
    // task #831 (FinLit AI D10): the morning brief's "Sign in" and "No brief yet" boxes are card empty states too
    expect(pages.sort()).toEqual(["Alerts.tsx", "Brief.tsx", "Documents.tsx", "Holdings.tsx"]);
  });
});
