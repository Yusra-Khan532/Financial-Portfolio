// @vitest-environment jsdom
// Task #537 (dev-47 G7 and I3, "calmer words"): a reader sees Below trend, Bouncing back after a deep fall, Behind and slowing, "after a fall", Heads-up and Worth
// watching, never Sold off, crash, sell-off, washout, capitulation, slipping or "sliding fast". The codes (washout, thrust_cap, behind_slipping, sold_off, crash as a key)
// and the colours stay. These tests fail if an old word comes back in a word table, in the text of a sector page, or in a note's kind on a sector page.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { BOX, COLOUR, MEANING, OF_CODE, WORD, bouncedShort } from "../../../lib/pulsePack";
import { FILTERS, STATE_WORD, stateParts, thrustHelp, thrustText } from "../../../lib/sectors";
import { PULSE_SAY, PULSE_WORDS } from "../../../lib/pulseWords";
import { CORNER_WORD } from "../../../lib/rotation";
import { PULSE_WORD } from "../../../lib/rotation449";
import { CORNER_WORDS } from "../../../lib/watchlistPack";
import { CORNERS, pulseWord } from "../../../discovery/model";
import { MENU } from "../../../lib/nav";
import { SEARCH_HINT } from "../../../lib/glossaryPack";
import glossary from "../../../content/glossary.json";
import type { GroupRow } from "../../../lib/sectors";
import { InsightCard, KIND_WORD, QuietList, SECTOR_KIND_WORD, SectorKindWords } from "./Common";

afterEach(cleanup);
const OLD = /[Ss]old[ -]off|\bcrash|sell-off|selling is spreading|being sold|slipping|sliding fast|Lead lost quickly|capitulation|washout|[Hh]eavily sold/i;
const words = (o: object) => Object.values(o).map((v) => (typeof v === "string" ? v : (v as { word: string }).word));

describe("the word tables read the calmer words and keep the codes", () => {
  it("states", () => {
    expect(WORD.sold_off).toBe("Below trend");
    expect(WORD.crash).toBe("Bouncing back after a deep fall");
    expect(STATE_WORD).toMatchObject({ Washout: "Below trend", "Thrust CAP": "Bouncing back after a deep fall" });   // keys: the stored state names
    expect(PULSE_WORDS).toMatchObject({ washout: "Below trend", thrust_cap: "Bouncing back after a deep fall" });
    expect(PULSE_WORD).toMatchObject({ sold_off: "Below trend", crash: "Bouncing back after a deep fall" });
    expect(pulseWord(null, "washout")).toBe("Below trend");
    expect(OF_CODE).toMatchObject({ washout: "sold_off", thrust_cap: "crash" });
    expect(COLOUR).toMatchObject({ sold_off: "#E9B949", crash: "#2E7D57" });                                         // colours unchanged
    expect(FILTERS.find((f) => f.key === "washout")?.label).toBe("Below trend");
    expect(stateParts("Thrust CAP")).toEqual({ main: "Bouncing back", note: "after a deep fall" });
    expect(stateParts("Washout")).toEqual({ main: "Below trend" });
  });
  it("boxes", () => {
    expect(BOX.behind_slipping.word).toBe("Behind and slowing");
    expect(BOX.behind_gaining.word).toBe("Behind but gaining");                                                         // kept
    expect(CORNER_WORD.behind_slipping).toBe("Behind and slowing");
    expect(CORNERS.behind_slipping).toBe("Behind and slowing");
    expect(CORNER_WORDS).toContain("Behind and slowing");
  });
  it("the kept words stay", () => {
    expect(WORD.losing).toBe("Losing steam");
    expect(KIND_WORD.watch).toBe("Watch out");
    expect(KIND_WORD.warning).toBe("Warning");
  });
  it("no table holds an old word", () => {
    const all = [...words(WORD), ...words(MEANING), ...words(STATE_WORD), ...words(PULSE_WORDS), ...PULSE_SAY.map((p) => p.say), ...words(PULSE_WORD), ...words(BOX),
      ...words(CORNER_WORD), ...CORNER_WORDS, ...words(CORNERS), ...FILTERS.map((f) => f.label), ...words(SECTOR_KIND_WORD), SEARCH_HINT(10),
      ...MENU.flatMap((g) => g.items.map((i) => i.sub))];
    expect(all.filter((s) => OLD.test(s))).toEqual([]);
  });
  it("the bounce cell and its hover text", () => {
    const r = (type: string) => ({ last_thrust: { type, sessions_ago: 3 } }) as unknown as GroupRow;
    expect(bouncedShort(r("CAP"))).toBe("3d · Deep fall");
    expect(bouncedShort(r("C"))).toBe("3d · Fall");
    const t = { type: "CAP", sessions_ago: 3 } as Parameters<typeof thrustText>[0];
    expect(thrustText(t)).toMatch(/^After a deep fall/);
    expect(OLD.test(thrustHelp(t))).toBe(false);
  });
  it("the glossary names the states with the new words (old names stay only as search aliases and the history note)", () => {
    const terms = (glossary as { terms: { term: string; short?: string; meaning?: string }[] }).terms;
    const names = terms.map((t) => t.term);
    expect(names).toContain("Capitulation (deep fall)");
    expect(names).not.toContain("Crash (capitulation)");
    expect(names.filter((n) => /Sold off|Behind and slipping|Washout/.test(n))).toEqual([]);
    expect(JSON.stringify(glossary)).not.toMatch(/Sold off|sold-off|Behind and slipping|after a crash|sliding fast/);
  });
});

describe("a note's kind reads Heads-up and Worth watching on the sector pages only", () => {
  const cards = [{ kind: "warning", title: "One", text: "a" }, { kind: "watch", title: "Two", text: "b" }] as const;
  it("inside the sector pages' wrapper", () => {
    render(<SectorKindWords><InsightCard c={cards[0]} /><InsightCard c={cards[1]} /><QuietList items={[...cards]} /></SectorKindWords>);
    expect(screen.getAllByText("Heads-up")).toHaveLength(2);
    expect(screen.getAllByText("Worth watching")).toHaveLength(2);
    expect(screen.queryByText("Warning")).toBeNull();
    expect(screen.queryByText("Watch out")).toBeNull();
  });
  it("elsewhere the words stay", () => {
    render(<><InsightCard c={cards[0]} /><InsightCard c={cards[1]} /></>);
    expect(screen.getByText("Warning")).toBeTruthy();
    expect(screen.getByText("Watch out")).toBeTruthy();
  });
  it("the three sector pages wrap their body", () => {
    for (const p of ["SectorPulse", "SectorRotation", "SectorIndustry"]) expect(readFileSync(join(process.cwd(), `src/pages/${p}.tsx`), "utf8")).toMatch(/<SectorKindWords>/);
  });
});

// The source of every sector page, part and text: comments and codes are left out, then no old word may remain.
const SRC = join(process.cwd(), "src");
const PLACES = ["components/sectors", "components/rotation", "pages/SectorPulse.tsx", "pages/SectorRotation.tsx", "pages/SectorIndustry.tsx", "pages/LearnSectorSignals.tsx",
  "pages/MarketsToday.tsx", "stock/pack/IndustryNow.tsx", "discovery", "landing/goliveData.js", "content/discoverFaqs.ts", "components/dashboard/Snapshot.tsx",
  "components/screener/presets/PsxInfo.tsx", "lib/pulsePack.ts", "lib/sectors.ts", "lib/pulseWords.ts", "lib/rotationPack.ts", "lib/rotation449.ts", "lib/rotation.ts",
  "lib/industryPack.ts", "lib/yourSectors.ts", "lib/standsPack.ts", "lib/watchlistPack.ts", "lib/glossaryPack.ts", "lib/nav.ts", "lib/platformTools.ts", "lib/dashPack.ts",
  "lib/chartHelp.ts"];
const files = (p: string): string[] => (statSync(p).isDirectory() ? readdirSync(p).flatMap((f) => files(join(p, f))) : [p])
  .filter((f) => /\.(tsx?|jsx?)$/.test(f) && !/\.test\./.test(f));
// codes and keys that keep the old spelling on purpose (the server's codes, the pack's state keys, CSS classes)
const CODE = /\b(behind_slipping|sold_off|thrust_cap|washout)\b|["'`]crash["'`]|\bcrash\s*[:.\[)=,;?\]]|\bcrash\s*&&|const crash|\(crash|\.crash\b|\$\{crash|"Washout"|\.Washout|\bWashout\s*[:?]/g;
const strip = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "").split("\n").map((l) => l.replace(/(^|[^:"'`\\])\/\/.*$/, "$1").replace(CODE, "")).join("\n");

describe("no sector page, card or help text shows an old word", () => {
  it.each(PLACES)("%s", (place) => {
    const hits = files(join(SRC, place)).flatMap((f) => strip(readFileSync(f, "utf8")).split("\n").filter((l) => OLD.test(l)).map((l) => `${relative(SRC, f)}: ${l.trim()}`));
    expect(hits).toEqual([]);
  });
});
