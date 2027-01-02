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
  it("the statement-row words open what they opened on 26 Dec 2026, and 'profit', 'investing' and 'debenture' open their own entries (the coordinator, 26 Dec 2026)", () => {
    const opens = (w: string) => g.exact(w)?.term;
    expect([opens("Net profit"), opens("Cash from investing"), opens("Cash from financing"), opens("P&L"), opens("Investments"), opens("Company bond")])
      .toEqual(["Net income (net profit, PAT)", "Cash flow statement", "Cash flow statement", "Profit and loss statement (P&L)", "Asset", "Corporate bond"]);
    expect([opens("profit"), opens("investing"), opens("Debenture"), opens("savings"), opens("PPF")]).toEqual(["Profit", "Investing", "Debenture", "Saving", "PPF"]);
    expect(opens("Investing activities")).toBeUndefined();   // none before either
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

describe("the FinLit logo in the extension (the site's own logo files, task #677: never stretched, recoloured or put on a box)", () => {
  const file = async (f: string) => {
    const { readFileSync } = await import("node:fs"); const { fileURLToPath } = await import("node:url");
    return readFileSync(fileURLToPath(new URL(`../../extension/${f}`, import.meta.url)));
  };
  const brand = async (f: string) => {
    const { readFileSync } = await import("node:fs"); const { fileURLToPath } = await import("node:url");
    return readFileSync(fileURLToPath(new URL(`../public/brand/${f}`, import.meta.url)));
  };
  const read = async (f: string) => (await file(f)).toString("utf8");
  /** The top-left pixel of a PNG (RGBA): in the first row every PNG filter leaves the first pixel as it is, so it can be read straight after inflating. */
  const png = async (b: Buffer) => {
    const { inflateSync } = await import("node:zlib");
    const parts: Buffer[] = []; let colourType = -1, width = 0, height = 0;
    for (let o = 8; o < b.length;) { const n = b.readUInt32BE(o), type = b.toString("latin1", o + 4, o + 8);
      if (type === "IHDR") { width = b.readUInt32BE(o + 8); height = b.readUInt32BE(o + 12); colourType = b[o + 17]; }
      if (type === "IDAT") parts.push(b.subarray(o + 8, o + 8 + n)); o += 12 + n; }
    const raw = inflateSync(Buffer.concat(parts));
    return { colourType, width, height, alpha: raw[4] };
  };
  const corner = async (f: string) => png(await file(f));
  const b64 = (b: Buffer) => `data:image/svg+xml;base64,${b.toString("base64")}`;
  it("shows the pack's lockup in the card and the toolbar menu and its mark on the button, byte for byte, never the retired 28 Nov logo", async () => {
    const content = await read("content.js"), popup = await read("popup.html");
    for (const src of [content, popup]) expect(src).not.toMatch(/M5 20v-5|M12 20V10|M19 20V4|icon48\.png|logo-light\.png|logo-dark\.png|1758 \/ 1065|data:image\/png/);
    expect(content).toContain(`light: "${b64(await brand("finlit-lockup-light.svg"))}"`);
    expect(content).toContain(`dark: "${b64(await brand("finlit-lockup-dark.svg"))}"`);
    expect(content).toContain(`mark: "${b64(await brand("finlit-mark-light.svg"))}"`);
    // drawn at the proportions of the site's own logo files, read from each file's viewBox, so a new logo cannot leave a stale number here
    const ratio = async (f: string) => { const [, , w, h] = /viewBox="([^"]+)"/.exec((await brand(f)).toString("utf8"))![1].trim().split(/\s+/).map(Number); return +(w / h).toFixed(4); };
    expect(content).toContain(`const RATIO = { lockup: ${await ratio("finlit-lockup-light.svg")}, mark: ${await ratio("finlit-mark-light.svg")} };`);
    expect(await ratio("finlit-lockup-dark.svg")).toBe(await ratio("finlit-lockup-light.svg"));
    expect(content).toMatch(/i\.style\.width = `\$\{\(height \* RATIO\[kind\]\)\.toFixed\(2\)\}px`/);
    expect(content).toContain('s.textContent = "FinLit Ventures"');   // a page that refuses the pictures gets the name in words
    expect(content).toMatch(/bubble\.appendChild\(logo\(20, "mark"\)\)/);
    expect(content).toMatch(/lg\.appendChild\(logo\(28\)\)/);
    expect(content).not.toMatch(/background:#0c1f15/);   // no dark box behind the logo
    expect(popup).toContain('<source srcset="icons/finlit-lockup-dark.svg" media="(prefers-color-scheme: dark)"><img src="icons/finlit-lockup-light.svg" height="28" alt="">');
    expect(await read("popup.css")).toContain(".logo img{height:28px;width:auto}");   // no fixed width: never stretched
    for (const v of ["light", "dark"]) expect((await file(`icons/finlit-lockup-${v}.svg`)).equals(await brand(`finlit-lockup-${v}.svg`))).toBe(true);
  });
  it("makes the toolbar and store icons from the pack's mark: 32 px as given, 128 px with the store's 16 px margin", async () => {
    expect((await file("icons/icon32.png")).equals(await brand("favicon-32.png"))).toBe(true);
    for (const n of [16, 32, 48, 128]) { const c = await corner(`icons/icon${n}.png`); expect([c.width, c.height]).toEqual([n, n]); }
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
