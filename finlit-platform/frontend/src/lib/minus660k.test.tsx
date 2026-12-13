// @vitest-environment jsdom
// Task #660 K (UI/UX pack of 13 Dec 2026): SW-n5 "Hyphen '-' used for negative numbers: Compare (7), Sector page IT – Software (6), SIP Pulse (6),
// Prism company page (5), Reverse valuation (1)", 17-1 "Compare companies: Negatives use hyphen '-' (8 times)", 33-2 "SIP Pulse: Hyphen negatives (7)
// and '−' (31) on the same page", SW-15 (signs). Measured live 13 Dec on 4d177fe: Compare 5 (trend readings -25 / -48 and "from -100 to +100"),
// SIP Pulse 6 (-32.6%, -38.4%, -30.6%, an axis -25%, "29% → -33%"). The site's sign is the minus "−" (lib/format MINUS).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { trendText } from "./scorePrism";
import { mountSipPulse, type SipPulseData } from "../sippulse/engine.js";
import fixture from "../sippulse/fixture550.json";

/** a hyphen-minus right before a figure, at the start or after a space, bracket or separator: how a negative number written with "-" reads */
const HYPHEN_NEG = /(^|[\s(\[:=,/|·•→])-(?=[₹$]?\d)/;
const TIP_HYPHEN_NEG = /(^|[\s(\[:=,/|·•→>])-(?=[₹$]?\d)/;
const textNodes = (root: Node) => { const out: string[] = []; const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); for (let n = w.nextNode(); n; n = w.nextNode()) if (n.nodeValue?.trim()) out.push(n.nodeValue); return out; };

describe("task #660 K: negative numbers carry the minus sign, never a hyphen", () => {
  it("Compare: a trend reading is +34, −12 or 0 (the sign follows the shown whole number)", () => {
    expect(trendText(-25)).toBe("−25");
    expect(trendText(-48.4)).toBe("−48");
    expect(trendText(34)).toBe("+34");
    expect(trendText(-0.4)).toBe("0");
    expect(trendText(0.3)).toBe("0");
    expect(trendText(null)).toBe("—");
  });

  it("Compare: the scale is written from −100 to +100", () => {
    const src = readFileSync(resolve(__dirname, "../pages/Compare.tsx"), "utf8");
    expect(src).not.toContain("from -100 to +100");
    expect(src).toContain("from −100 to +100");
  });

  describe("SIP Pulse: no figure on the page is written with a hyphen", () => {
    let host: HTMLDivElement | null = null; let page: { destroy: () => void } | null = null;
    afterEach(() => { page?.destroy(); host?.remove(); page = null; host = null; });
    // the stored answer, with this month's falls as the live page had them on 13 Dec (a sector fund down 32.6% over a year, sector share 5.2% → −38.4%)
    const data = JSON.parse(JSON.stringify(fixture)) as SipPulseData & Record<string, unknown>;
    const neg = (o: unknown): number => { let k = 0; const walk = (x: unknown) => { if (Array.isArray(x)) x.forEach(walk); else if (x && typeof x === "object") Object.values(x).forEach(walk); else if (typeof x === "number" && x < 0) k++; }; walk(o); return k; };

    it("the stored answer has negative figures to show", () => { expect(neg(data)).toBeGreaterThan(0); });

    it("every text on the page writes a negative figure with −", () => {
      host = document.createElement("div"); document.body.appendChild(host);
      page = mountSipPulse(host, data, { tour: false });
      const all = textNodes(host);
      expect(all.filter((t) => HYPHEN_NEG.test(t))).toEqual([]);
      // the tooltips are kept as markup in data-tip: read as plain strings (never parsed), where a figure can also follow the end of a tag ("<b>-3%</b>")
      const tips = [...host.querySelectorAll("[data-tip]")].map((e) => e.getAttribute("data-tip") || "");
      expect(tips.length).toBeGreaterThan(0);
      expect(tips.filter((t) => TIP_HYPHEN_NEG.test(t))).toEqual([]);
      expect(all.some((t) => /−\d/.test(t))).toBe(true);
    });
  });
});
