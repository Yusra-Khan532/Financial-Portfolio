// @vitest-environment jsdom
// Task #246 (reopened 11 Dec 2026): on /superinvestors a BSE-only company (its symbol is a BSE code) leads with its NAME. The investor cards' chips show
// the short name ("Asm Technologies 12%") with the full name and "BSE 526433" on hover, and the small line under a company in Latest moves, They agree
// and an investor's tables reads "BSE 526433 · Filing Sep 2026". An NSE symbol is unchanged in both.
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { Cards, LatestMoves } from "./TrackedTab";
import { Co } from "./parts";
import type { TrackedTab } from "./types";

afterEach(cleanup);
const wrap = (el: React.ReactNode) => render(<MemoryRouter>{el}</MemoryRouter>);

const card = (key: string, name: string, top: { symbol: string; name: string; weightPct: number | null }[]) => ({ key, name, names: [{ key, name, kind: "person", companies: 2 }], groupedNames: 1, companies: 2,
  valueCr: 100, moves: { new: 1, added: 0, reduced: 0, exited: 0 }, movesTotal: 1, namedStakes1y: { pct: 10.5, coverPct: 100, why: null }, sameSizeMarketPct: -3.2, sizes: [], sectors: [], top });
const mv = (symbol: string, name: string) => ({ investor: "mukul-agrawal", investorName: "Mukul Agrawal", symbol, name, asOf: "Sep 2026", move: "new", moveText: "New stake", stakeThen: null, stakeNow: 2.5,
  changePts: 2.5, changeValueCr: 50, changeAbout: false, size: "Small", prism: { label: "Healthy", score: 65.2 } });
const TAB = { asOf: "Sep 2026", tiles: { tracked: 2, companies: 3, moves: 2, heldBy2: 0 }, moveCounts: { new: 2, added: 0, reduced: 0, exited: 0 }, sourceErrors: 0,
  medians: { Large: 1, Mid: 1, Small: 1, Micro: 1 }, since: "year", sinceText: "Since a year ago",
  investors: [card("mukul-agrawal", "Mukul Agrawal", [{ symbol: "526433", name: "Asm Technologies Ltd", weightPct: 12 }, { symbol: "TIPSMUSIC", name: "Tips Music Ltd", weightPct: 5 }]),
    card("radhakishan-damani", "Radhakishan Damani", [{ symbol: "544937", name: "National Stock Exchange of India Ltd", weightPct: 98 }])],
  moves: [mv("526433", "Asm Technologies Ltd"), mv("TIPSMUSIC", "Tips Music Ltd")], agree: { held: [], added: [], cut: [] } } as unknown as TrackedTab;

describe("task #246: name first on /superinvestors", () => {
  it("an investor card's chips show a BSE-only company by its short name, the full name and code on hover; an NSE symbol stays", () => {
    wrap(<Cards d={TAB} />);
    const chips = [...document.querySelectorAll(".si-chip")];
    expect(chips.map((c) => c.textContent)).toEqual(["Asm Technologies 12%", "TIPSMUSIC 5%", "National Stock Exchan… 98%"]);
    expect(chips.map((c) => c.getAttribute("title"))).toEqual(["Asm Technologies Ltd · BSE 526433", "Tips Music Ltd", "National Stock Exchange of India Ltd · BSE 544937"]);
  });

  it("Latest moves: the small line under a BSE-only company reads 'BSE 526433 · Filing Sep 2026'; an NSE company keeps its symbol", () => {
    wrap(<LatestMoves d={TAB} names={{ "mukul-agrawal": "Mukul Agrawal" }} />);
    const lines = [...document.querySelectorAll("th.fp-l small")].map((s) => s.textContent);
    expect(lines).toContain("BSE 526433 · Filing Sep 2026");
    expect(lines).toContain("TIPSMUSIC · Filing Sep 2026");
    expect(document.body.textContent).not.toMatch(/(^|[^E ])526433 · Filing/);
  });

  it("the shared company cell: name linked to /stocks/<code>, code as 'BSE 526433' in the small line with size, filing and names", () => {
    wrap(<table><tbody><tr><th className="fp-l"><Co symbol="526433" name="Asm Technologies Ltd" size="Micro" asOf="Sep 2026" names={2} /></th></tr></tbody></table>);
    expect(document.querySelector("th a")!.textContent).toBe("Asm Technologies");
    expect(document.querySelector("th a")!.getAttribute("href")).toBe("/stocks/526433");
    expect(document.querySelector("th small")!.textContent).toBe("BSE 526433 · Micro · Filing Sep 2026 · 2 names");
  });
});
