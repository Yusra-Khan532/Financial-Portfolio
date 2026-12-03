// Task #502 (the team's dev pack 44, 2 Dec 2026): C1, C2, C6 and C7 on the company report. Every rule sits under .co-report (so no other
// page changes), uses tokens only, and the tokens hold the exact colours the team chose and measured.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const read = (f: string) => readFileSync(resolve(__dirname, f), "utf8");
const noComments = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const css = noComments(read("task502a.css"));
const rules = [...css.matchAll(/([^{}]+)\{([^}]*)\}/g)].map((m) => ({ sel: m[1].trim().replace(/\s+/g, " "), body: m[2].trim() }));
const rule = (part: string) => rules.find((r) => r.sel.includes(part))?.body ?? "";
const green = noComments(read("site-green.css"));
const tokens = noComments(read("ui-tokens.css"));
const page = readFileSync(resolve(__dirname, "../stock/StockPage.tsx"), "utf8");

describe("task #502 A: scope", () => {
  it("every rule is limited to .co-report and to one theme", () => {
    expect(rules.length).toBeGreaterThanOrEqual(17);
    for (const r of rules) for (const s of r.sel.split(/,(?![^(]*\))/)) {
      if (!s.trim()) continue;
      const whole = r.sel;   // a selector list wrapped in :is() keeps the scope of its rule
      expect(whole, whole).toMatch(/\.co-report/);
      expect(whole, whole).toMatch(/:root(:root)?\[data-theme="(dark|light)"\]/);
    }
  });
  it("writes no raw colour: tokens only", () => {
    expect(css).not.toMatch(/#[0-9a-f]{3,8}\b|\brgba?\(|\bhsla?\(/i);
  });
  it("is loaded by the company report after the sheets it adjusts", () => {
    expect(page.indexOf('import "../styles/task502a.css"')).toBeGreaterThan(page.indexOf('import "../styles/report48.css"'));
    expect(page.indexOf('import "../styles/task502a.css"')).toBeGreaterThan(page.indexOf('import "../styles/company-report-layout.css"'));
  });
});

describe("task #502 C1: dark, one even top area", () => {
  it("reads the page's surface steps once on .co-report (inside the hero, .band makes --s1 see-through white)", () => {
    expect(rule(":root[data-theme=\"dark\"] .co-report")).toBe("--ui-cr-s1: var(--s1); --ui-cr-s2: var(--s2); --ui-cr-s3: var(--s3); --ui-cr-line: var(--border-strong); --ui-cr-inner: var(--border);");
    expect(read("finlit.css")).toMatch(/\.band \{[^}]*--s1: rgba\(255,255,255,\.045\)/);   // the reason
    for (const r of rules.slice(1)) expect(r.body, r.sel).not.toMatch(/var\(--(s1|s2|s3|border|border-strong)\)/);
  });
  it("the hero band shows the page; its boxes, the Prism card and every card are the card colour, flat", () => {
    expect(rule("#hero.band.hero")).toBe("background: transparent;");
    expect(rule("#hero :is(.kpi, .card)")).toBe("background: var(--ui-cr-s1);");
    expect(rule("#hero .hx.hx-d")).toBe("background: var(--ui-cr-s1); border-color: var(--frame);");
    const dk = rule(".report.dk-card");
    for (const d of ["--dk-a: var(--ui-cr-s1)", "--dk-b: var(--ui-cr-s1)", "--dk-border: var(--frame)", "--dk-sep: var(--ui-cr-s1)", "--dk-disc-1: var(--ui-cr-s3)", "--dk-disc-2: var(--ui-cr-s2)", "--dk-disc-3: var(--ui-cr-s1)", "--dk-tick-off: var(--ui-cr-line)"]) expect(dk).toContain(d);
    expect(rule(":is(.card, .qt, .kpi, .bs, .pay):not(svg *)")).toBe("background: var(--ui-cr-s1);");
  });
  it("the section bar shows exactly the body's own background", () => {
    expect(rule("#secnav.secnav")).toBe("background: var(--page-fill);");
    const body = green.match(/:root\[data-theme="dark"\] body \{ background: ([^;]+);/)![1];
    expect(green).toContain(`--page-fill: ${body};`);
  });
  it("the card and tile colours are the team's #0D1B15 / #14241D / #1C3128 (site-green.css)", () => {
    expect(green).toMatch(/--s1: #0D1B15; --s2: #14241D; --s3: #1C3128;/);
    expect(green).toMatch(/--border-strong: #39604F/);
  });
});

describe("task #502 C2: dark, inner tiles one shade lighter than their card", () => {
  it("Decoding ROE rows, Macro tiles, DuPont formula cards and payout cards use --s2", () => {
    expect(rule(":is(.dp-drv li, .mo-tile)")).toBe("background: var(--ui-cr-s2);");
    expect(rule(":is(.dp-deep .card.dp-card, .payouts .pay)")).toBe("background: var(--ui-cr-s2);");
  });
});

describe("task #502 C7: dark, a clear edge on every box that sits on the page", () => {
  it("--frame is the chosen #4A7563, on the palettes that keep the default surfaces only", () => {
    expect(green).toMatch(/--ui-cr-frame: #4A7563;/);
    const r = rules.find((x) => x.body === "--frame: var(--ui-cr-frame);")!;
    expect(r.sel).toContain('[data-theme="dark"]');
    expect(r.sel).toContain(':is(:not([data-palette]), [data-palette="gold"], [data-palette="champagne"], [data-palette="bronze"])');
    for (const own of ["graphite", "midnight", "emerald"]) expect(r.sel).not.toContain(own);
  });
  it("cards inside a card keep today's edge", () => {
    expect(rule(":is(.dp-deep, .payouts)")).toBe("--frame: color-mix(in srgb, var(--ui-cr-line) 65%, var(--ui-cr-inner));");
    expect(read("account.css")).toMatch(/:root \{ --frame: color-mix\(in srgb, var\(--border-strong\) 65%, var\(--border\)\); \}/);   // the same formula as today
  });
  it("the page-level boxes that used the inner-line colour take --frame", () => {
    const r = rules.find((x) => x.sel.includes(".mtr:not(.on)"))!;
    for (const s of [".pc54-t", ".mtr:not(.on)", ".ow-card", ".sp-sec.ws-box", ".sp-sec.ws-head", ".mo-panel", ".fstrip", ".dvk", ".fo-panel", ".rp-plans"]) expect(r.sel).toContain(s);
    expect(r.body).toBe("border-color: var(--frame);");
  });
});

describe("task #502 C6: contrast fixes", () => {
  const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  const lum = (h: string) => { const [r, g, b] = hex(h).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
  const tok = (src: string, t: string) => src.match(new RegExp(`${t}: (#[0-9A-F]{6})`, "i"))![1];
  it("the light inks are the team's values and read at 4.5:1 or more on the light surfaces", () => {
    const want: Record<string, string> = { "--ui-cr-ink-gold": "#7A5B16", "--ui-cr-line-gold": "#C9A24E", "--ui-cr-ink-amber": "#8A5A10", "--ui-cr-ink-green": "#0B5A39", "--ui-cr-ink-ochre": "#6F4100", "--ui-cr-ink-red": "#8F1F25" };
    for (const [t, v] of Object.entries(want)) expect(tok(tokens, t).toUpperCase(), t).toBe(v);
    for (const t of ["--ui-cr-ink-gold", "--ui-cr-ink-amber", "--ui-cr-ink-green", "--ui-cr-ink-ochre", "--ui-cr-ink-red"]) {
      expect(ratio(tok(tokens, t), "#FCFAF5"), t).toBeGreaterThanOrEqual(4.5);   // light --s1
      expect(ratio(tok(tokens, t), "#F7F3EA"), t).toBeGreaterThanOrEqual(4.5);   // light --bg
    }
  });
  it("each fix is on its element, in its theme (the score-history label is C3's pull request: --ui-c1-ink)", () => {
    expect(css).not.toMatch(/\.scm-eb/);
    expect(rule(".dp-qm")).toBe("color: var(--ui-cr-s1);");
    expect(rules.find((r) => r.sel.includes(".dp-qm"))!.sel).toContain('[data-theme="dark"]');
    expect(rule(".tier.gold")).toBe("color: var(--ui-cr-ink-gold); border-color: var(--ui-cr-line-gold);");
    expect(rule(".plain.pl-warn > div > b")).toBe("color: var(--ui-cr-ink-amber);");
    expect(rule("p.mo-bd-k")).toBe("color: var(--ui-cr-ink-amber);");
    expect(rule(".pcx-chip.healthy, .pcx-chip.strong")).toBe("color: var(--ui-cr-ink-green);");
    expect(rule(".pcx-chip.mixed")).toBe("color: var(--ui-cr-ink-ochre);");
    expect(rule(".pcx-chip.weak")).toBe("color: var(--ui-cr-ink-red);");
    for (const s of [".tier.gold", ".pl-warn", "p.mo-bd-k", ".pcx-chip"]) expect(rules.find((r) => r.sel.includes(s))!.sel, s).toContain('[data-theme="light"]');
  });
  it("the dark DuPont tick reads 7.5:1 on its green (was white, 2.4:1)", () => {
    expect(ratio("#0D1B15", "#4FC08C")).toBeGreaterThanOrEqual(7);
  });
});
