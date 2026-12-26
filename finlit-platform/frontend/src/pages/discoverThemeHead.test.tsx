import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Board } from "../discovery/model";
import { headOf } from "./Discovery";

const theme = (name: string, n: number, also: number) => ({ name, label: name, short: name, broad: false, n, also, news: { filings: 0, positive: 0, negative: 0 }, verify: [], merged: [] });
const BOARD = { themes: [theme("Defence & Aerospace", 31, 48), theme("Nuclear Energy", 1, 1), theme("Quantum & Frontier Computing", 0, 2)] } as unknown as Board;
const src = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");

describe("a theme page's own title and heading (Discover)", () => {
  it("names the theme and its counts, in the words the server sends", () => {
    expect(headOf("/discover/themes/defence-and-aerospace", BOARD)).toEqual(["Defence & Aerospace: Listed Indian Companies",
      "31 listed Indian companies have Defence & Aerospace as their main theme, and 48 more mention it. Placed by their own investor presentations. Information only."]);
    expect(headOf("/discover/themes/nuclear-energy/", BOARD)[1]).toMatch(/^1 listed Indian company has Nuclear Energy as its main theme, and 1 more mentions it\./);
    expect(headOf("/discover/themes/quantum-and-frontier-computing", BOARD)[1]).toMatch(/^No company on FinLit Discover has .* as its main theme now; 2 mention it\./);
  });
  it("keeps Discover's own title everywhere else, and until the board is in", () => {
    for (const p of ["/discover", "/discover/sectors/energy", "/discover/themes/not-a-theme", "/discover/themes"]) expect(headOf(p, BOARD)[0]).toBe("Discover");
    expect(headOf("/discover/themes/defence-and-aerospace", undefined)[0]).toBe("Discover");
  });
  it("has one h1 on a theme's page: the theme, not the box above it", () => {
    expect(src("../discovery/Views.tsx")).toContain('<h1 className="ui-title dsc-th1">{t.label}');
    expect(src("../components/discover/v715/Shell.tsx")).toContain('const Name = c.route.theme ? "p" : "h1"');
  });
});
