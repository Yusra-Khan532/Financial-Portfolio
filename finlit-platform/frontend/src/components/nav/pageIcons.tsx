// The menus' own icon family: every page and section drawn as a small solid object (a bell, a compass, a bank, a pair of scales) in one colour, the site's
// deep green, and its tints: g deep, m mid, a and l lighter, o darker mid; w is a cut or a line on the green, b a pale one, n the ink of a needle. Gold is
// left to the crown (the Gold plan) and the FinLit mark, so in a menu gold always means one of the two. On the dark theme the drawing is near white. The
// grid is 24 units and icons stand at 24 px, so edges fall on whole pixels. A page keeps its drawing in every menu, so an icon can be learned. Trusted strings.
const n2 = (v: number) => +v.toFixed(2);
const P = (k: string, d: string) => `<path class="ix-${k}" d="${d}"/>`, C = (k: string, x: number, y: number, r: number) => `<circle class="ix-${k}" cx="${x}" cy="${y}" r="${r}"/>`,
  R = (k: string, x: number, y: number, w: number, h: number, q = 0) => `<rect class="ix-${k}" x="${x}" y="${y}" width="${w}" height="${h}" rx="${q}"/>`,
  /** a drawn line in a material: `${k}s` */ L = (k: string, d: string, w = 1.8) => `<path class="ix-${k}s" stroke-width="${w}" d="${d}"/>`;
/** a shape with a 1 px gap round it, so it stands clear of the one behind */
const X = (k: string, d: string) => `<path class="ix-w ix-ws" stroke-width="2" d="${d}"/>` + P(k, d);
const star = (x: number, y: number, r: number, q = r * .46) => "M" + Array.from({ length: 10 }, (_, i) => { const a = (-90 + 36 * i) * Math.PI / 180, t = i % 2 ? q : r; return `${n2(x + t * Math.cos(a))} ${n2(y + t * Math.sin(a))}`; }).join("L") + "z";
const hex = (x: number, y: number, r: number) => "M" + Array.from({ length: 6 }, (_, i) => { const a = (-90 + 60 * i) * Math.PI / 180; return `${n2(x + r * Math.cos(a))} ${n2(y + r * Math.sin(a))}`; }).join("L") + "z";
/** a box seen from its corner: `w` wide, its top corner at (x, y); faces: top, left, right */
const box = (x: number, y: number, w: number, [t, l, r]: string[] = ["a", "m", "g"]) => { const h = w / 2, q = w / 4, s = w * .52;
  return P(t, `M${x} ${y}l${h} ${q}l${-h} ${q}l${-h} ${-q}z`) + P(l, `M${x - h} ${y + q}l${h} ${q}v${n2(s)}l${-h} ${-q}z`) + P(r, `M${x + h} ${y + q}l${-h} ${q}v${n2(s)}l${h} ${-q}z`); };
const gear = (x: number, y: number, r: number, q: number, k = 8) => { const o: string[] = []; for (let i = 0; i < k; i++) for (const [t, d] of [[q, -.3], [r, -.19], [r, .19], [q, .3]]) { const a = (i + d) * 2 * Math.PI / k; o.push(`${n2(x + t * Math.cos(a))} ${n2(y + t * Math.sin(a))}`); } return "M" + o.join("L") + "z"; };
const BASKET = L("m", "M8 9 11 3.5M16 9 13 3.5", 2) + P("g", "M4 11h16l-1.45 8.3A2 2 0 0 1 16.6 21H7.4a2 2 0 0 1-1.95-1.7z") + R("m", 2, 8, 20, 3.6, 1.6) + L("w", "M9 14.5v3.5M12 14.5v3.5M15 14.5v3.5", 1.5);
const ASK = L("w", "M9.4 9.5a2.65 2.65 0 0 1 5.2.75c0 1.85-2.6 2.2-2.6 4", 2) + C("a", 12, 17.2, 1.35);
const LENS = L("g", "m16.4 16.4 4.1 4.1", 3.2) + C("l", 10.25, 10.25, 7) + `<circle class="ix-gs" stroke-width="2.4" cx="10.25" cy="10.25" r="7"/>` + L("w", "M6.6 9.6a3.9 3.9 0 0 1 2.9-2.95", 1.5);
const CANDLES = L("g", "M5.5 5v15", 2) + L("a", "M12 3v14", 2) + L("m", "M18.5 6.5v14.5", 2) + R("g", 3, 8, 5, 9, 1) + R("a", 9.5, 5, 5, 9, 1) + R("m", 16, 9.5, 5, 9, 1);
const NEWS = P("m", "M18.5 8H20a1.5 1.5 0 0 1 1.5 1.5v9a2.5 2.5 0 0 1-2.5 2.5h-.5z") + P("g", "M4.5 3H16a1.5 1.5 0 0 1 1.5 1.5V21H5.5A2.5 2.5 0 0 1 3 18.5v-14A1.5 1.5 0 0 1 4.5 3z") + R("a", 5.5, 6, 5, 5, 1) + R("w", 12, 6, 3, 2, .75) + R("w", 12, 9, 3, 2, .75) + R("w", 5.5, 13, 9.5, 2, .75) + R("w", 5.5, 17, 6, 2, .75);
const PIE = P("g", "M10.5 4.5V13a.5.5 0 0 0 .5.5h8.5a8.5 8.5 0 1 1-9-9z") + P("m", "M13 2.5a8.5 8.5 0 0 1 8.5 8.5.5.5 0 0 1-.5.5h-7.5a.5.5 0 0 1-.5-.5z");
const BOOK = P("g", "M2 5a1 1 0 0 1 1-1c4 0 6.8.7 9 2.3 2.2-1.6 5-2.3 9-2.3a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1c-4 0-6.6.6-9 2.3C9.6 19.6 7 19 3 19a1 1 0 0 1-1-1z") + P("m", "M12 6.3C14.2 4.7 17 4 21 4a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1c-4 0-6.6.6-9 2.3z") + L("w", "M5 8.25c1.5.05 2.8.3 4 .75M5 11.75c1.5.05 2.8.3 4 .75M15 9c1.2-.45 2.5-.7 4-.75M15 12.5c1.2-.45 2.5-.7 4-.75", 1.5);
const COMPARE = R("g", 3, 3, 8, 18, 2) + R("m", 13, 3, 8, 18, 2) + [5, 15].map((x) => R("w", x, 7, 4, 2, 1) + R("w", x, 11, 4, 2, 1)).join("");
const CASE = L("g", "M8.5 7V5.5A1.75 1.75 0 0 1 10.25 3.75h3.5A1.75 1.75 0 0 1 15.5 5.5V7", 2) + R("g", 2, 7, 20, 14, 2.75) + P("m", "M4.75 7h14.5A2.75 2.75 0 0 1 22 9.75V11.5c-3 1.6-6.4 2.4-10 2.4S5 13.1 2 11.5V9.75A2.75 2.75 0 0 1 4.75 7z") + R("a", 10, 12, 4, 4, 1);
const FAQ = C("g", 12, 12, 9.5) + ASK;
const TILES = R("g", 3, 3, 8, 10, 2) + R("a", 13, 3, 8, 6, 2) + R("m", 13, 11, 8, 10, 2) + R("l", 3, 15, 8, 6, 2);
const EYE = P("l", "M1.5 12S5 5 12 5s10.5 7 10.5 7S19 19 12 19 1.5 12 1.5 12z") + L("g", "M2 12S5.5 5.5 12 5.5 22 12 22 12", 2) + C("g", 12, 12.25, 4.25) + C("w", 13.4, 10.9, 1.35);
const BARS = R("a", 2.5, 15, 5, 6.5, 1) + R("m", 9.5, 11, 5, 10.5, 1) + R("g", 16.5, 6, 5, 15.5, 1) + L("g", "M3 10.5 9.25 4.75", 2.2) + P("g", "M6 2.5h5.75v5.75z");
/** Plans: a price tag with a second one behind it */
const TAGS = L("m", "M15 3.6 21.3 9.9a3.2 3.2 0 0 1 0 4.5L16 19.75", 2.2) + P("g", "M2 5.5A2.5 2.5 0 0 1 4.5 3h5.6a2.5 2.5 0 0 1 1.77.73l6.9 6.9a2.5 2.5 0 0 1 0 3.54l-6.1 6.1a2.5 2.5 0 0 1-3.54 0l-6.4-6.4A2.5 2.5 0 0 1 2 12.1z") + C("w", 6.6, 7.6, 1.7);
/** What each plan is, not one drawing in six colours: Free is where you start; Gold is the crown that marks its tools in every menu; Platinum is the top, and
 *  the only diamond on the site; the plan for one need (and the two a member may still have, task #959) shows what it is for, with the icons those pages already have. */
const PLAN_ICON: Record<string, string> = {
  free: L("m", "M12 20.5V11", 2.2) + P("m", "M12 14.5C6.3 14.5 2.75 11.6 2.5 6c5.9 0 9.5 2.9 9.5 8.5z") + P("g", "M12 11.75c0-5.6 3.5-9 9.75-9.25 0 6-3.6 9.25-9.75 9.25z") + P("a", "M4.5 21.5c.8-2.3 3.8-3.5 7.5-3.5s6.7 1.2 7.5 3.5z"),
  gold: P("k", "M3.5 16.5 2 7.9a.75.75 0 0 1 1.2-.72L7.5 10.4l3.85-6.2a.77.77 0 0 1 1.3 0l3.85 6.2 4.3-3.22a.75.75 0 0 1 1.2.72l-1.5 8.6z") + R("k", 3.5, 18, 17, 3, 1) + C("k", 12, 3.5, 1.6) + C("k", 2.6, 7, 1.5) + C("k", 21.4, 7, 1.5) + C("kd", 12, 12.75, 1.6),
  platinum: `<g class="ix-gem"><path d="M7 3.5 2 9.5h6.25z"/><path d="M7 3.5h10l-1.25 6h-7.5z"/><path d="M17 3.5l5 6h-6.25z"/><path d="M2 9.5h6.25L12 21.5z"/><path d="M8.25 9.5h7.5L12 21.5z"/><path d="M15.75 9.5H22L12 21.5z"/></g>`,
  mfetf: PIE, equity: BARS,
  combined: R("a", 1.5, 10, 5, 11.5, 1) + R("m", 8.5, 2.5, 5, 19, 1) + C("w", 15.75, 15.75, 7.5) + P("g", "M14.75 10.6v5.65a.5.5 0 0 0 .5.5h5.65a6 6 0 1 1-6.15-6.15z") + P("m", "M16.75 8.75a6 6 0 0 1 6 6h-5.5a.5.5 0 0 1-.5-.5z"),
};

export const PAGE_ICON: Record<string, string> = {
  "/dashboard": TILES,
  "/my-investments": P("g", "M12 11.5 21.5 16.25 12 21 2.5 16.25z") + P("m", "M12 7.25 21.5 12 12 16.75 2.5 12z") + P("a", "M12 3 21.5 7.75 12 12.5 2.5 7.75z"),
  "/holdings": BARS,
  "/mf-portfolio": P("g", "M10.5 4.08v4.17A4.5 4.5 0 1 0 15.75 13.5h4.17A8.5 8.5 0 1 1 10.5 4.08z") + P("m", "M13 2.5a8.5 8.5 0 0 1 8.5 8.5h-4.25A4.25 4.25 0 0 0 13 6.75z"),
  "/etf-portfolio": BASKET,
  "/watchlist": EYE,
  "/alerts": P("g", "M12 2c-.75 0-1.35.6-1.35 1.35v.55A6.25 6.25 0 0 0 5.75 10v3.35c0 .85-.3 1.68-.84 2.34L3.9 16.9c-.8.98-.1 2.45 1.16 2.45h13.88c1.26 0 1.96-1.47 1.16-2.45l-1.01-1.21a3.7 3.7 0 0 1-.84-2.34V10a6.25 6.25 0 0 0-4.9-6.1v-.55C13.35 2.6 12.75 2 12 2z") + P("m", "M9.2 20.6h5.6a2.85 2.85 0 0 1-5.6 0z"),
  "/screener": P("g", "M4 5h16l-6 8v5l-4 3v-8z") + P("m", "M10 16h4v2l-4 3z") + R("m", 2.5, 3, 19, 4, 2),
  "/advanced-score-screener": [[6, 14.5], [12, 9.5], [18, 14.5]].map(([y, x]) => R("m", 2.5, y - 1, 19, 2, 1) + C("w", x, y, 4) + C("g", x, y, 3) + C("w", x, y, 1.25)).join(""),
  "/query-builder": R("g", 2, 4, 20, 16, 3) + P("m", "M5 4h14a3 3 0 0 1 3 3v1.5H2V7a3 3 0 0 1 3-3z") + C("w", 5.25, 6.25, 1) + C("w", 8.25, 6.25, 1) + L("w", "m6.25 11.5 2.5 2.25-2.5 2.25", 1.9) + L("a", "M11.5 16.25h5", 1.9),
  "/discover": C("g", 12, 12, 9.5) + C("w", 12, 12, 7) + P("m", "M17 7l-3.25 6.75L10.25 10.25z") + P("g", "M7 17l3.25-6.75L13.75 13.75z") + C("w", 12, 12, 1),
  "/superinvestors": C("m", 9, 7.5, 4) + P("g", "M1.5 21c0-5 3-7.75 7.5-7.75S16.5 16 16.5 21a.5.5 0 0 1-.5.5H2a.5.5 0 0 1-.5-.5z") + P("m", star(18.5, 6.75, 4.75)),
  "/research": P("g", "M6.5 2H14l6 6v11.5a2.5 2.5 0 0 1-2.5 2.5h-11A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z") + P("b", "M14 2l6 6h-4a2 2 0 0 1-2-2z") + R("w", 7, 14.5, 2, 4, .5) + R("w", 11, 11, 2, 7.5, .5) + R("a", 15, 12.5, 2, 6, .5),
  "/prism": P("m", "M12 2.5 12 17 2 20.5z") + P("g", "M12 2.5 22 20.5 12 17z") + P("a", "M2 20.5 12 17l10 3.5z"),
  "/outlook": P("g", "M3 18l5-5 4 3 9-7v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z") + L("m", "m3 12.5 5-5 4 3 6-5.5", 2.2) + P("m", "M15 2.5h6.5V9z"),
  "/research/stress-lab": P("l", "M9 4h6v5l5.25 9.25A1.9 1.9 0 0 1 18.6 21H5.4a1.9 1.9 0 0 1-1.65-2.75L9 9z") + P("g", "M7.25 12.5h9.5l3.5 5.75A1.9 1.9 0 0 1 18.6 21H5.4a1.9 1.9 0 0 1-1.65-2.75z") + R("a", 7.5, 2, 9, 2.75, 1.3) + C("w", 10, 17, 1.35) + C("w", 14, 15.25, 1),
  "/documents": R("m", 3, 6, 13, 16, 2) + R("w", 7, 1, 15, 18, 3) + R("g", 8, 2, 13, 16, 2) + R("w", 11, 6, 7, 2, 1) + R("w", 11, 10, 7, 2, 1) + R("w", 11, 14, 4, 2, 1),
  "/sectors": C("g", 12, 12, 9.5) + L("b", "M5 12.5h3l2-4.5 3.25 8.5 2-4h3.75", 2),
  "/sectors/rotation": L("g", "M19.75 10.5A8 8 0 0 0 6.5 6.25", 2.6) + P("g", "M3 3v7h7z") + L("m", "M4.25 13.5A8 8 0 0 0 17.5 17.75", 2.6) + P("m", "M21 21v-7h-7z") + C("m", 12, 12, 2.75),
  "/learn#industries": P("m", "M15 21 16 3h4l1 18z") + P("g", "M2 11.5a.7.7 0 0 1 1.05-.6L8 14v-2.5a.7.7 0 0 1 1.05-.6L15 14.5V21H3a1 1 0 0 1-1-1z") + R("b", 4.5, 16, 2.5, 2.5, .4) + R("b", 9.5, 16, 2.5, 2.5, .4) + R("a", 15.6, 6, 4.8, 2),
  "/compare": COMPARE,
  "/graphs": R("m", 2.5, 13, 5, 8, 1) + R("g", 9.5, 8, 5, 13, 1) + R("a", 16.5, 14, 5, 7, 1) + C("w", 18.5, 6, 5) + C("g", 18.5, 6, 4) + R("w", 17.5, 3.5, 2, 5, .5) + R("w", 16, 5, 5, 2, .5),
  "/graphs/advanced": L("g", "M4 3v15a2 2 0 0 0 2 2h15", 2.2) + L("m", "M8 15.5 20 5", 2) + C("a", 9.5, 9.5, 2) + C("a", 14, 5.5, 2) + C("a", 14, 15, 2) + C("a", 18.75, 11, 2),
  "/eps-calculator": C("g", 12, 12, 9.5) + L("w", "M7.5 12h9", 2.2) + C("a", 12, 7.5, 1.75) + C("a", 12, 16.5, 1.75),
  "/dcf-calculator": C("m", 12, 13, 9) + C("g", 12, 11.5, 9) + L("w", "M8.5 7.5h7M8.5 10.5h7M13 7.5h-2a3 3 0 0 1 0 6H8.75l4.5 3.5", 1.7),
  "/reverse-valuation": L("g", "M7 8h7a6 6 0 0 1 0 12H7.5", 2.8) + P("g", "M8.5 2.75 2 8l6.5 5.25z") + C("a", 13.5, 14, 3),
  "/sip-calculator": R("l", 3, 4, 18, 17, 3) + P("g", "M6 4h12a3 3 0 0 1 3 3v3H3V7a3 3 0 0 1 3-3z") + R("a", 7, 2, 2, 5, 1) + R("a", 15, 2, 2, 5, 1) + L("g", "m6.5 17.75 3.5-3.25 2.5 1.75 4.5-4", 2),
  "/sharpe-ratio-calculator": L("g", "M5 6.5 2.5 13M5 6.5 7.5 13M19 6.5 16.5 13M19 6.5 21.5 13", 1.5) + L("g", "M12 4v15.5M4.5 6.5h15", 2) + R("g", 7, 19, 10, 2.5, 1.25) + P("m", "M1.5 13h7a3.5 3.5 0 0 1-7 0zM15.5 13h7a3.5 3.5 0 0 1-7 0z") + C("g", 12, 4, 2),
  "/sortino-ratio-calculator": P("g", "M12 2v20c-4.7-1.5-8-5.3-8-10.25V5z") + P("m", "M12 2v20c4.7-1.5 8-5.3 8-10.25V5z") + L("w", "M12 7.5v8M8.5 12.25 12 15.75l3.5-3.5", 2.1),
  "/markets": CANDLES,
  "/premium/markets": P("g", "M2.5 18l5-4.5 4.5 3 9.5-5.5v9a1 1 0 0 1-1 1h-17a1 1 0 0 1-1-1z") + L("g", "M11.5 15.5V2.75", 1.7) + P("m", "M12.3 2.5H21l-2.25 3.25L21 9h-8.7z"),
  "/fii-dii": P("g", "M7 2.5 12 9H9v12H5V9H2z") + P("m", "M17 21.5 12 15h3V3h4v12h3z"),
  "/markets/block-bulk-deals": box(12, 1.5, 10) + box(6.5, 11, 10, ["l", "m", "g"]) + box(17.5, 11, 10, ["l", "m", "g"]),
  "/world/markets": C("g", 12, 12, 9.5) + L("w", "M3 12h18M12 3c2.8 2.5 4.2 5.5 4.2 9s-1.4 6.5-4.2 9c-2.8-2.5-4.2-5.5-4.2-9S9.2 5.5 12 3z", 1.7),
  "/macro": P("g", "M12 2 22 7.5V9.5H2V7.5z") + C("w", 12, 6.25, 1.2) + R("m", 4, 10.5, 3, 6.5) + R("m", 10.5, 10.5, 3, 6.5) + R("m", 17, 10.5, 3, 6.5) + R("a", 3, 17, 18, 2) + R("g", 2, 19, 20, 2.5, .6),
  "/learn#economy": BOOK,
  "/world/gauges": L("m", "M4 16.5a8 8 0 0 1 3.15-6.37", 4.4) + L("g", "M8.7 9.21a8 8 0 0 1 6.6 0", 4.4) + L("a", "M16.85 10.13A8 8 0 0 1 20 16.5", 4.4) + P("n", "M11 16 16 10.5 13.75 17.5z") + C("n", 12, 17, 2.25) + C("a", 12, 17, .9),
  "/world/sources": C("g", 12, 12, 3) + L("g", "M7.75 16.25a6 6 0 0 1 0-8.5M16.25 7.75a6 6 0 0 1 0 8.5", 2.2) + L("m", "M4.6 19.4a10.5 10.5 0 0 1 0-14.8M19.4 4.6a10.5 10.5 0 0 1 0 14.8", 2.2),
  "/results": R("g", 4, 4, 16, 18, 2.75) + R("w", 6.5, 7, 11, 12.5, 1) + R("a", 8, 2, 8, 4, 1.5) + L("g", "m9 13.25 2.25 2.25L15.25 11", 2.1),
  "/concalls": L("m", "M5 11a7 7 0 0 0 14 0M12 18v3", 2.1) + R("m", 8, 20, 8, 2, 1) + R("g", 8, 2, 8, 13, 4) + L("w", "M11 6h2M11 9h2", 1.6),
  "/ipo": P("g", "M4 6h11v12H4a2 2 0 0 1-2-2v-1.5a2.5 2.5 0 0 0 0-5V8a2 2 0 0 1 2-2z") + P("m", "M15 6h5a2 2 0 0 1 2 2v1.5a2.5 2.5 0 0 0 0 5V16a2 2 0 0 1-2 2h-5z") + `<path class="ix-ws" stroke-width="1.5" stroke-dasharray=".1 3" d="M15 7.5v10"/>` + P("w", star(8.75, 12, 3.25)),
  "/news": NEWS,
  "/news/journal": P("g", "M14.5 5 19 9.5 8.5 20 4 15.5z") + P("m", "M15.75 3.75a2 2 0 0 1 2.8 0l1.7 1.7a2 2 0 0 1 0 2.8L19 9.5 14.5 5z") + P("m", "M4 15.5 8.5 20 2.5 21.5z") + P("g", "M3.2 18.8l2 2-2.7.7z") + R("m", 13, 19.5, 9, 2, 1),
  "/funds": PIE,
  "/funds/screener": [[6, 14.5], [12, 9.5], [18, 14.5]].map(([x, y]) => R("m", x - 1, 2.5, 2, 19, 1) + C("w", x, y, 4) + C("g", x, y, 3) + C("w", x, y, 1.25)).join(""),
  "#mf-score": P("m", "M7 12 5.5 21.5l4-2L12 22V14z") + P("a", "M17 12l1.5 9.5-4-2L12 22V14z") + C("g", 12, 9, 7) + L("w", "m9 9.25 2.1 2.1L15.25 7", 2.1),
  "/funds/compare": C("g", 8.5, 12, 6.5) + C("a", 15.5, 12, 6.5) + P("o", "M12 6.52a6.5 6.5 0 0 1 0 10.96 6.5 6.5 0 0 1 0-10.96z"),
  "/etfs": BASKET,
  "/sip-pulse": L("a", "M2.5 7c3.2-3 6.3-3 9.5 0s6.3 3 9.5 0", 2.6) + L("m", "M2.5 12.25c3.2-3 6.3-3 9.5 0s6.3 3 9.5 0", 2.6) + L("g", "M2.5 17.5c3.2-3 6.3-3 9.5 0s6.3 3 9.5 0", 2.6),
  "/learn": R("g", 2, 3, 5, 18, 1) + R("a", 8, 5, 5, 16, 1) + `<g transform="rotate(-14 17.5 13)">${R("m", 15.25, 4.5, 5, 17, 1)}${L("w", "M16.75 8.5h2M16.75 17.5h2", 1.4)}</g>` + R("w", 3.5, 6, 2, 2, .5) + R("w", 3.5, 16, 2, 2, .5) + R("w", 9.5, 8, 2, 2, .5) + R("w", 9.5, 16, 2, 2, .5),
  "/glossary": R("g", 2.5, 2.5, 19, 19, 4.5) + L("w", "M5.75 16.5 9.25 7.5l3.5 9M7 13.5h4.5", 1.9) + `<circle class="ix-bs" stroke-width="1.8" cx="16" cy="14.25" r="2.2"/>` + L("b", "M18.25 11.75v4.9", 1.8),
  "/glossary#your-bookmarks": P("g", "M7 2h10a2 2 0 0 1 2 2v17.5l-7-4.5-7 4.5V4a2 2 0 0 1 2-2z") + P("a", star(12, 9.25, 4.5)),
  "/blog": P("g", "M12 2a7 7 0 0 0-4 12.75c.7.5 1 1.2 1 2V17h6v-.25c0-.8.3-1.5 1-2A7 7 0 0 0 12 2z") + L("w", "M8.25 8.75A3.9 3.9 0 0 1 11 5.25", 1.6) + R("m", 9, 17.5, 6, 2, 1) + R("m", 10, 20, 4, 2, 1),
  "/forum": P("a", "M11 8h9a2 2 0 0 1 2 2v6.5a2 2 0 0 1-2 2v3.5l-4-3.5h-5a2 2 0 0 1-2-2V10a2 2 0 0 1 2-2z") + X("g", "M4 2.5h11.5a2 2 0 0 1 2 2V11a2 2 0 0 1-2 2H9l-4.25 3.75V13H4a2 2 0 0 1-2-2V4.5a2 2 0 0 1 2-2z") + C("w", 6.25, 7.75, 1.15) + C("w", 9.75, 7.75, 1.15) + C("w", 13.25, 7.75, 1.15),
  "/browser-extension": P("g", "M5 7h11a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-3.5a2.5 2.5 0 0 0 0-5V9a2 2 0 0 1 2-2z") + C("a", 10.5, 5.25, 2.75) + R("a", 9.25, 5.5, 2.5, 3) + C("m", 19.5, 14, 2.5) + R("m", 16.5, 12.75, 3, 2.5),
  "#raise-a-query": P("g", "M12.5 2.5A9.25 9.25 0 1 1 8.2 20L2.5 21.5 4.2 16A9.25 9.25 0 0 1 12.5 2.5z") + L("w", "M10 9.25a2.6 2.6 0 0 1 5.1.75c0 1.8-2.55 2.15-2.55 3.75", 2) + C("a", 12.55, 16.5, 1.3),
  "/feedback": P("g", "M4.5 3.5h15A2.5 2.5 0 0 1 22 6v8.5a2.5 2.5 0 0 1-2.5 2.5H11l-5 4.5V17H4.5A2.5 2.5 0 0 1 2 14.5V6a2.5 2.5 0 0 1 2.5-2.5z") + L("w", "M6.5 8.5h11M6.5 12.25h7", 1.7),
  "#side-menu": R("l", 2.5, 4, 19, 16, 3) + P("g", "M5.5 4H9v16H5.5a3 3 0 0 1-3-3V7a3 3 0 0 1 3-3z") + R("a", 11.5, 7, 7, 3, 1) + R("m", 11.5, 12, 7, 5, 1),
  "#top-menu": R("l", 2.5, 4, 19, 16, 3) + P("g", "M5.5 4h13a3 3 0 0 1 3 3v2h-19V7a3 3 0 0 1 3-3z") + R("a", 5, 11.5, 6, 5.5, 1) + R("m", 13, 11.5, 6, 5.5, 1),
  "/about": C("a", 17, 8.5, 3.25) + P("a", "M15 13.7c.6-.15 1.3-.2 2-.2 3.3 0 5.5 2 5.5 6a.5.5 0 0 1-.5.5h-5z") + C("w", 8.5, 7.5, 5) + C("m", 8.5, 7.5, 4) + X("g", "M1 21c0-5 3-7.75 7.5-7.75S16 16 16 21a.5.5 0 0 1-.5.5h-14A.5.5 0 0 1 1 21z"),
  "/why-we-exist": C("g", 11, 13, 9) + C("w", 11, 13, 6.5) + C("g", 11, 13, 4) + L("m", "M11 13 18.5 5.5", 2) + P("m", "M17.5 2 17 5.5l1.5 1.5 3.5-.5-2-1.5-1-1z") + P("g", "M22 6.5l-3.5.5-1.5-1.5L20 4z"),
  "/services": box(12, 1.5, 19),
  "/contact": R("g", 2, 4.5, 20, 15, 2.5) + L("w", "m4.5 8 7.5 5.75L19.5 8", 2),
  "/plans": TAGS,
  "#plans-all": R("g", 2.5, 3, 19, 18, 3) + P("m", "M5.5 3h13a3 3 0 0 1 3 3v2.5h-19V6a3 3 0 0 1 3-3z") + P("a", "M14 8.5h7.5V18a3 3 0 0 1-3 3H14z") + R("w", 5.5, 11, 5.5, 2, 1) + R("w", 5.5, 15.5, 5.5, 2, 1) + L("w", "m15.75 14.75 1.5 1.5 2.75-3", 1.8),
  "#add-ons": R("g", 2.5, 2.5, 19, 19, 5) + L("w", "M12 7.5v9M7.5 12h9", 2.4),
  "/faq": FAQ,
  // the header's small buttons, the account menu and the phone's bar and list, from the same family
  "#moon": P("g", "M20.5 15.2A9 9 0 1 1 8.8 3.5a.8.8 0 0 1 1.02 1.04 7.6 7.6 0 0 0 9.64 9.64.8.8 0 0 1 1.04 1.02z"),
  "#sun": C("g", 12, 12, 4.5) + L("g", "M12 2.25v2M12 19.75v2M2.25 12h2M19.75 12h2M5.1 5.1l1.42 1.42M17.48 17.48l1.42 1.42M18.9 5.1l-1.42 1.42M6.52 17.48 5.1 18.9", 2),
  "#word": P("g", "M11.1 6.35C9.1 4.95 6.7 4.3 3.4 4.25A1.4 1.4 0 0 0 2 5.65v11.6c0 .77.62 1.38 1.38 1.4 3.05.07 5.6.7 7.72 2.1z") + P("m", "M12.9 6.35c2-1.4 4.4-2.05 7.7-2.1A1.4 1.4 0 0 1 22 5.65v11.6c0 .77-.62 1.38-1.38 1.4-3.05.07-5.6.7-7.72 2.1z"),
  "#home": P("m", "M4.5 10.5h15V20a1.5 1.5 0 0 1-1.5 1.5H6A1.5 1.5 0 0 1 4.5 20z") + P("g", "M11 2.4a1.5 1.5 0 0 1 2 0l9 8.1a.7.7 0 0 1-.5 1.2h-19a.7.7 0 0 1-.5-1.2z") + R("w", 9.75, 14, 4.5, 7.5, .8),
  "#portfolio": CASE,
  "#menu": R("g", 3, 5, 18, 2.5, 1.25) + R("g", 3, 10.75, 18, 2.5, 1.25) + R("g", 3, 16.5, 18, 2.5, 1.25),
  "#spark": P("g", "M10.5 4c.75 5 2.75 7 7.5 7.75-4.75.75-6.75 2.75-7.5 7.75-.75-5-2.75-7-7.5-7.75C7.75 11 9.75 9 10.5 4z") + P("m", "M18.75 2c.35 2.2 1.2 3.05 3.25 3.5-2.05.45-2.9 1.3-3.25 3.5-.35-2.2-1.2-3.05-3.25-3.5 2.05-.45 2.9-1.3 3.25-3.5zM18.5 16c.28 1.7.95 2.35 2.5 2.75-1.55.35-2.22 1.05-2.5 2.75-.28-1.7-.95-2.4-2.5-2.75 1.55-.4 2.22-1.05 2.5-2.75z"),
  "#tools": [4.5, 12, 19.5].map((y) => [4.5, 12, 19.5].map((x) => C(x === 12 && y === 12 ? "a" : "g", x, y, 2.25)).join("")).join(""),
  "#monitor": R("m", 10, 16, 4, 4) + R("g", 6.5, 19.5, 11, 2.25, 1.1) + R("g", 2, 3, 20, 14, 2.5) + R("l", 4, 5, 16, 10, 1) + L("g", "m6.5 12.5 3.5-3 2.5 1.75 5-4", 1.7),
  "#sign-out": R("g", 3, 2, 11, 20, 2.25) + C("a", 11, 12, 1.25) + L("m", "M15.5 12h5", 2.4) + P("m", "M18 7.5 22.5 12 18 16.5z"),
  "#account": C("m", 12, 7.5, 4.5) + P("g", "M3.5 21c0-5 3.3-7.5 8.5-7.5s8.5 2.5 8.5 7.5a.5.5 0 0 1-.5.5H4a.5.5 0 0 1-.5-.5z"),
  "#eye": EYE,
  "#settings": P("g", gear(12, 12, 10.5, 7.75)) + C("a", 12, 12, 4) + C("w", 12, 12, 1.75),
  "#search": LENS,
};
/** The side menu's section icons, from the same family. */
export const SECTION_PIC: Record<string, string> = {
  dash: TILES, mine: CASE, find: LENS,
  company: P("m", "M15 9h4.5a2 2 0 0 1 2 2v10.5H15z") + P("g", "M5 2h7a2 2 0 0 1 2 2v17.5H3V4a2 2 0 0 1 2-2z") + [5, 9.5].map((y) => R("w", 5.5, y, 2, 2.5, .3) + R("w", 9.5, y, 2, 2.5, .3)).join("") + P("w", "M7 21.5v-5.5a1 1 0 0 1 1-1h1a1 1 0 0 1 1 1v5.5z") + R("w", 17.5, 12, 2, 2, .3) + R("w", 17.5, 16, 2, 2, .3),
  sectors: P("a", hex(12, 6.75, 5.25)) + P("g", hex(7.1, 15.75, 5.25)) + P("m", hex(16.9, 15.75, 5.25)), compare: COMPARE,
  calc: R("g", 4, 2, 16, 20, 3) + R("w", 7, 5, 10, 4, 1) + [13, 17.5].map((y) => [8, 12, 16].map((x) => C(x === 16 && y > 17 ? "a" : "w", x, y, 1.4)).join("")).join(""),
  markets: CANDLES, news: NEWS, funds: PIE, learn: BOOK, help: FAQ, plans: TAGS, more: C("g", 5, 12, 2.5) + C("m", 12, 12, 2.5) + C("a", 19, 12, 2.5),
};

const Svg = ({ html, size, className, plan }: { html: string; size: number; className?: string; plan?: string }) =>
  <svg className={"nvp" + (className ? " " + className : "")} data-plan={plan} aria-hidden="true" focusable="false" width={size} height={size} viewBox="0 0 24 24" dangerouslySetInnerHTML={{ __html: html }} />;
/** A page's icon. The Mutual Fund Score and the plan menu's rows share an address with another page, so they are found by name. */
export const PageIcon = ({ to, label, size = 24, className }: { to: string; label?: string; size?: number; className?: string }) => {
  const k = label === "Mutual Fund Score" ? "#mf-score" : label === "Compare all plans" ? "#plans-all" : label === "Add-ons" ? "#add-ons" : to;
  return PAGE_ICON[k] ? <Svg html={PAGE_ICON[k]} size={size} className={className} /> : null;
};
export const SectionPic = ({ id, size = 24 }: { id: string; size?: number }) => <Svg html={SECTION_PIC[id] ?? SECTION_PIC.help} size={size} />;
/** A plan's own icon. */
export const PlanIcon = ({ plan, size = 24 }: { plan: string; size?: number }) => <Svg html={PLAN_ICON[plan] ?? TAGS} size={size} plan={plan} />;
