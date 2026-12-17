// @vitest-environment jsdom
// Task #709 follow-up (15 Dec 2026): two texts on News sentiments (/timeline) were cut off on a phone, seen live at 390 px in light and dark: the filing
// search's placeholder ("Search filings by company or NSE s", 316 px of text in a 194 px field) and the reader's position ("READER · 2 OF 60 LO…" beside
// Auto-play). The placeholder is now the shorter "Company or symbol" on a phone (measured: 152 px, whole from 360 px; "Company or NSE symbol", the
// Concall monitor's phone text, is 188 px and was still cut at 360 px), its accessible name unchanged; the reader drops the word "Reader ·" in the phone layout as it already did in the 350 px reader. Would have caught: the long placeholder on
// a phone, the word shown again at ≤ 688 px.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SEARCH_PLACEHOLDER, SEARCH_PLACEHOLDER_PHONE } from "./content";
import { TopBar } from "./TopBar";
import type { Digest } from "./useDigest";

const CSS = readFileSync(join(__dirname, "../styles/news-sentiments.css"), "utf8");
const digest: Digest = { playing: false, progress: 0, toggle: () => {}, stop: () => {}, restart: () => {} };
const mm = (phone: boolean) => vi.fn((q: string) => ({ matches: phone && q === "(max-width: 760px)", media: q, addEventListener: () => {}, removeEventListener: () => {} }));
const bar = () => render(<MemoryRouter><TopBar query="" onQuery={() => {}} digest={digest} updated={null} tickerItems={[]} onTickerOpen={() => {}} /></MemoryRouter>);

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("task #709 follow-up: nothing cut off on a phone", () => {
  it("the filing search's placeholder is the short one on a phone and the full one on a computer; its accessible name never changes", () => {
    vi.stubGlobal("matchMedia", mm(true));
    bar();
    expect(screen.getByRole("searchbox").getAttribute("placeholder")).toBe(SEARCH_PLACEHOLDER_PHONE);
    expect(SEARCH_PLACEHOLDER_PHONE).toBe("Company or symbol");
    expect(screen.getByText("Search filings by company or NSE symbol", { selector: ".ns-sr" })).toBeTruthy();
    cleanup();
    vi.stubGlobal("matchMedia", mm(false));
    bar();
    expect(screen.getByRole("searchbox").getAttribute("placeholder")).toBe(SEARCH_PLACEHOLDER);
  });

  it("the short placeholder is shorter than the 188 px 'Company or NSE symbol' that was still cut at 360 px", () => {
    expect(SEARCH_PLACEHOLDER_PHONE.length).toBeLessThan("Company or NSE symbol".length);
    expect(SEARCH_PLACEHOLDER.length).toBeGreaterThan(SEARCH_PLACEHOLDER_PHONE.length);
  });

  it("the reader's position drops the word 'Reader ·' in the phone layout (after the 1068 px rule that shows it again)", () => {
    const show = CSS.indexOf("@container ns (max-width: 1068px)"), phone = CSS.indexOf("@container ns (max-width: 688px)");
    expect(show).toBeGreaterThan(-1);
    expect(phone).toBeGreaterThan(show);
    expect(CSS.slice(show, phone)).toMatch(/\.ns-root \.ns-reader__word \{ display: inline; \}/);
    const phoneBlock = CSS.slice(phone, CSS.indexOf("\n}\n", phone));
    expect(phoneBlock).toMatch(/\.ns-root \.ns-reader__word \{ display: none; \}/);
  });
});
