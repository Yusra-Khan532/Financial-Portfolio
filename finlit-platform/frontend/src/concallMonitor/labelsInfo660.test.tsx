// @vitest-environment jsdom
// Task #660 (26-i): the Deck / AI summary labels on a call card had hover-only tips (nothing on a phone tap, and the labels could not be focused). Each
// card now has the site's i beside its button, which opens both labels' meaning on tap and closes on a tap outside.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DeckCard } from "./DeckWall";
import { InfoProvider } from "../components/Info";
import type { DeckCall } from "./calls";

afterEach(cleanup);
const call = (o: Partial<DeckCall> = {}) => ({ id: "c1", date: "2026-12-16", company: "Reliance Industries", symbol: "RELIANCE", type: "earnings", quarter: "Q2 FY27", time: null,
  hasDeck: true, deckUrl: null, deckFiled: null, deckPages: null, intimationUrl: null, letterKind: null, letterFiled: null, hasAiSummary: false, note: null,
  timeWhy: "Time not stated in the filings", deckWhy: "No investor presentation filed with this call.", summaryWhy: "The transcript is not filed yet.", upcoming: false, mine: null, raw: {}, ...o }) as unknown as DeckCall;

describe("26-i: the call card's labels have a tap-open i", () => {
  it("the i sits beside the card's button, not inside it, and a tap opens both labels' meaning", () => {
    const onOpen = vi.fn();
    const { container } = render(<InfoProvider><DeckCard call={call()} index={0} selected={false} onOpen={onOpen} /><p>outside</p></InfoProvider>);
    const card = container.querySelector("button.cdw-deck")!;
    expect(card.querySelector("button")).toBeNull();
    const i = screen.getByRole("button", { name: "What the Deck and AI summary labels mean for Reliance Industries" });
    expect(i.className).toBe("info");
    expect(i.closest(".cdw-dk")).toBe(card.parentElement);
    fireEvent(i, Object.assign(new Event("pointerdown", { bubbles: true }), { pointerType: "touch" }));   // jsdom's PointerEvent has no pointerType
    fireEvent.click(i);
    expect(onOpen).not.toHaveBeenCalled();
    const pop = document.querySelector(".pop")!;
    expect(pop.hasAttribute("hidden")).toBe(false);
    expect(pop.textContent).toContain("Deck: The company filed an investor presentation for this call.");
    expect(pop.textContent).toContain("No summary: The transcript is not filed yet.");
    fireEvent.pointerDown(screen.getByText("outside"));
    expect(pop.hasAttribute("hidden")).toBe(true);
  });
  it("SW-n10: on a phone a day row wraps instead of running past the column, and its count stays on one line (live 18 Dec: 375 px in 347)", () => {
    const css = readFileSync(join(__dirname, "deckwall.css"), "utf8");
    const phone = [...css.matchAll(/@media \(max-width: 720px\) \{([\s\S]*?)\n\}/g)].map((m) => m[1]).join("\n");
    expect(phone).toMatch(/\.cdw \.cdw-day \{ flex-wrap: wrap;/);
    expect(phone).toMatch(/\.cdw \.cdw-day > \.cdw-num \{ white-space: nowrap; \}/);
  });
  it("the i is placed in line with the labels and the labels leave room for it", () => {
    const css = readFileSync(join(__dirname, "deckwall.css"), "utf8");
    expect(css).toMatch(/\.cdw \.cdw-dkinfo \{ position: absolute; right: 18px; bottom: 21px;/);
    expect(css).toMatch(/\.cdw \.cdw-dk > \.cdw-deck \.cdw-row \{ padding-right: 30px; \}/);
  });
});
