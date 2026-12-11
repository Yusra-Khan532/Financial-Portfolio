// The browser extension's lookup logic (extension/lib): what is selected, the glossary inside the extension, and finding a listed company. Pure functions, no browser.
import { describe, expect, it } from "vitest";

// The extension lives outside the frontend folder (the site's Docker build copies only this folder), so everything is loaded with ignored dynamic imports, never typed ones.
// @ts-ignore: plain JavaScript files shared with the extension (no build step there)
const text = await import("../../extension/lib/text.js");
// @ts-ignore
const gl = await import("../../extension/lib/glossary.js");
// @ts-ignore
const co = await import("../../extension/lib/companies.js");
// @ts-ignore
const fmt = await import("../../extension/lib/format.js");
// @ts-ignore
const glossaryDoc: { terms: { id: string; term: string; topic: string; meaning: string; formula: string; aliases: string[] }[] } = (await import("../../extension/data/glossary.json")).default;

describe("cleanSelection", () => {
  it("keeps a short phrase, trims quotes and sentence punctuation, collapses spaces", () => {
    expect(text.cleanSelection("  “Return on  equity”, ")).toBe("Return on equity");
    expect(text.cleanSelection("EBITDA.")).toBe("EBITDA");
  });
  it("refuses what is not worth looking up and never passes long text on", () => {
    for (const bad of ["", "a", "12345", "₹ 1,200", "name@example.com", "https://example.com/x", "www.example.com", "x".repeat(81), "one two three four five six seven eight nine", null, 5])
      expect(text.cleanSelection(bad as never)).toBeNull();
  });
});

describe("glossary inside the extension", () => {
  const g = gl.makeGlossary(glossaryDoc);
  it("finds a term by name or alias, ignoring case, symbols and a plural", () => {
    expect(g.exact("52-week high")?.id).toBe("52-week-high-and-low");
    expect(g.exact("EBITDA")?.term).toMatch(/EBITDA/i);
    expect(g.exact("dividends")).not.toBeNull();
    expect(g.exact("zzzqqq nothing")).toBeNull();
  });
  it("offers related terms only for a real word and caps them", () => {
    expect(g.related("zz")).toEqual([]);
    expect(g.related("dividend").length).toBeLessThanOrEqual(4);
  });
  it("carries a meaning for every term and nothing the card does not show", () => {
    expect(glossaryDoc.terms.length).toBeGreaterThan(400);
    for (const t of glossaryDoc.terms) { expect(t.meaning.length).toBeGreaterThan(10); expect(Object.keys(t).sort()).toEqual(["aliases", "formula", "id", "meaning", "term", "topic"]); }
  });
});

describe("finding a listed company", () => {
  const rows = [["RELIANCE", "Reliance Industries Ltd", "500325", "RELIANCE"], ["TCS", "Tata Consultancy Services Ltd", "532540", ""], ["RELINFRA", "Reliance Infrastructure Ltd", "500390", ""],
    ["RPOWER", "Reliance Power Ltd", "532939", ""], ["INFY", "Infosys Ltd", "500209", ""],
    ...Array.from({ length: 9 }, (_, i) => [`IND${i}`, `Indian Thing ${i} Ltd`, "", ""])];
  const c = co.makeCompanies(rows);
  it("matches a ticker only when it is written in capitals, and a full name in any case", () => {
    expect(c.find("TCS")?.best[0]).toBe("TCS");
    expect(c.find("tcs")).toBeNull();
    expect(c.find("infosys")?.how).toBe("name");
    expect(c.find("Tata Consultancy Services Limited")?.best[0]).toBe("TCS");
  });
  it("takes the biggest company for a name that starts the same way and offers the others", () => {
    const r = c.find("Reliance");
    expect(r.best[0]).toBe("RELIANCE");
    expect(r.how).toBe("starts");
    expect(r.others.map((x: string[]) => x[0])).toEqual(["RELINFRA", "RPOWER"]);
  });
  it("does not treat a common word that starts many names as a company", () => {
    expect(c.find("Indian")).toBeNull();
    expect(c.find("Indian Thing 3")?.best[0]).toBe("IND3");
    expect(c.find("xy")).toBeNull();
  });
  it("keeps only symbol, name and the two codes of the site's search list", () => {
    expect(co.slimIndex({ rows: [["A", "A Ltd", "1", 1, "AA"], ["B", "B Ltd", null, 0]] })).toEqual([["A", "A Ltd", "1", "AA"], ["B", "B Ltd", "", ""]]);
  });
});

describe("number wording", () => {
  it("writes market value in crore or lakh crore", () => {
    expect(fmt.crores(1960000)).toBe("₹19.6 L Cr");
    expect(fmt.crores(5430)).toBe("₹5,430 Cr");
    expect(fmt.crores(0)).toBeNull();
    expect(fmt.num(null)).toBeNull();
    expect(fmt.pct(9.84)).toBe("9.8%");
  });
});

describe("the site's Docker build", () => {
  it("copies only the frontend folder, so no typed import may reach into the extension folder", async () => {
    const { readFileSync } = await import("node:fs");
    const own = readFileSync(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"), "utf8");
    expect(own.split("\n").filter((l) => /^\s*import\b.*from\s+["']\.\.\/\.\.\/extension/.test(l))).toEqual([]);
  });
});

describe("the FinLit Ventures logo in the extension (owner, 28 Nov 2026: no background, never on a green or black box, never without VENTURES)", () => {
  const file = async (f: string) => {
    const { readFileSync } = await import("node:fs"); const { fileURLToPath } = await import("node:url");
    return readFileSync(fileURLToPath(new URL(`../../extension/${f}`, import.meta.url)));
  };
  const read = async (f: string) => (await file(f)).toString("utf8");
  /** The top-left pixel of a PNG (RGBA): in the first row every PNG filter leaves the first pixel as it is, so it can be read straight after inflating. */
  const corner = async (f: string) => {
    const { inflateSync } = await import("node:zlib");
    const b = await file(f); const parts: Buffer[] = []; let colourType = -1;
    for (let o = 8; o < b.length;) { const n = b.readUInt32BE(o), type = b.toString("latin1", o + 4, o + 8);
      if (type === "IHDR") colourType = b[o + 17]; if (type === "IDAT") parts.push(b.subarray(o + 8, o + 8 + n)); o += 12 + n; }
    const raw = inflateSync(Buffer.concat(parts));
    return { colourType, alpha: raw[4] };
  };
  it("shows the logo's light and dark versions in the button, the card and the toolbar menu, never the old bar-chart mark", async () => {
    const content = await read("content.js"), popup = await read("popup.html");
    for (const src of [content, popup]) expect(src).not.toMatch(/M5 20v-5|M12 20V10|M19 20V4|icon48\.png/);
    expect(content).toContain("i.src = LOGO[v];");
    for (const v of ["light", "dark"]) {   // the pictures inside the page script are exactly icons/logo-*.png (make-icons.py writes them)
      const b64 = (await file(`icons/logo-${v}.png`)).toString("base64");
      expect(content).toContain(`${v}: "data:image/png;base64,${b64}"`);
    }
    expect(content).toContain('s.textContent = "FinLit Ventures"');   // a page that refuses the pictures gets the name in words
    expect(content).toMatch(/bubble\.appendChild\(logo\(20\)\)/);
    expect(content).toMatch(/lg\.appendChild\(logo\(24\)\)/);
    expect(content).not.toMatch(/background:#0c1f15/);   // no dark box behind the logo
    expect(popup).toContain('srcset="icons/logo-dark.png" media="(prefers-color-scheme: dark)"');
    expect(popup).toContain('src="icons/logo-light.png"');
  });
  it("draws every toolbar icon on a clear background (no box behind the logo)", async () => {
    for (const n of [16, 32, 48, 128]) {
      const c = await corner(`icons/icon${n}.png`);
      expect(c.colourType).toBe(6);   // RGBA
      expect(c.alpha).toBe(0);
    }
  });
  it("opens no extension file to pages (so no page can tell the extension is installed)", async () => {
    const manifest = JSON.parse(await read("manifest.json"));
    expect(manifest.web_accessible_resources).toBeUndefined();
    expect(await read("content.js")).not.toContain("chrome.runtime.getURL");
  });
});
