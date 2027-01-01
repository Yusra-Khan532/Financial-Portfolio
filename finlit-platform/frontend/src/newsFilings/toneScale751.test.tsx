// @vitest-environment jsdom
// Task #751 E3 (Chinmay Jain, the change spec): "The tone scale" card is the first block of News & filings under its title, open on arrival, with a
// Hide button; Hide folds it to one line with Show, which opens it again; its words are those of the scale itself. The last test would have caught
// the loss of 18 Dec 2026, when the page that held the card was replaced and no test of the new page asked for it.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { DISCLAIMER, DISCLAIMER_SHORT } from "../newsSentiments/content";
import { TONES, TONE_ORDER } from "../newsSentiments/tone";
import { ToneScale, TONE_SCALE_KEY } from "./ToneScale751";

beforeEach(() => localStorage.clear());
afterEach(cleanup);
const body = (c: HTMLElement) => c.querySelector<HTMLElement>(".nfts-rows")!.parentElement!;
const hide = () => screen.getByRole("button", { name: "Hide the tone scale" });
const show = () => screen.getByRole("button", { name: "Show the tone scale" });

describe("task #751 E3: the tone scale card on News & filings", () => {
  it("opens on arrival: its heading, Hide, the four rows and the line under them, word for word, and no advice", () => {
    const { container } = render(<ToneScale />);
    expect(screen.getByRole("heading", { level: 2, name: "The tone scale" })).toBeTruthy();
    expect(hide().textContent).toBe("Hide ▴");
    expect(hide().getAttribute("aria-expanded")).toBe("true");
    expect(body(container).hidden).toBe(false);
    const rows = Array.from(container.querySelectorAll(".nfts-row"));
    expect(rows.map((r) => r.querySelector(".nfts-name")!.textContent)).toEqual(["Neutral–negative", "Neutral", "Neutral–positive", "Not scored"]);
    expect(rows.map((r) => r.querySelector(".nfts-desc")!.textContent)).toEqual(TONE_ORDER.map((k) => TONES[k].desc));
    expect(container.querySelector(".nfts-foot")!.textContent).toContain(DISCLAIMER_SHORT);
    expect(container.textContent).not.toMatch(/\b(buy|sell|hold|reduce|avoid|accumulate|target|best|multibagger|top pick)\b/i);
  });
  it("Hide folds it to the slim line with Show, and Show opens it again", () => {
    const { container } = render(<ToneScale />);
    fireEvent.click(hide());
    expect(body(container).hidden).toBe(true);
    expect(container.querySelector(".nfts.is-folded")!.textContent).toMatch(/^The tone scaleShow ▾/);
    expect(show().getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(show());
    expect(body(container).hidden).toBe(false);
    expect(container.querySelector(".is-folded")).toBeNull();
  });
  it("a visitor who hid it finds it hidden on the next visit, until Show", () => {
    render(<ToneScale />);
    fireEvent.click(hide());
    expect(localStorage.getItem(TONE_SCALE_KEY)).toBe("hidden");
    cleanup();
    const { container } = render(<ToneScale />);
    expect(body(container).hidden).toBe(true);
    fireEvent.click(show());
    expect(localStorage.getItem(TONE_SCALE_KEY)).toBeNull();
  });
  it("Details opens the full disclaimer", () => {
    render(<ToneScale />);
    expect(screen.queryByText(DISCLAIMER)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Details" }));
    expect(screen.getByText(DISCLAIMER)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Less" })).toBeTruthy();
  });
  it("the page puts it right under the title, before the filters and the feed", () => {
    const src = readFileSync(join(__dirname, "NewsFilingsPage.tsx"), "utf8");
    const top = src.indexOf("<Top v={v} />"), card = src.indexOf("<ToneScale />"), filters = src.indexOf("<Filters v={v} />"), feed = src.indexOf("<TheFeed v={v} />");
    expect(top).toBeGreaterThan(0);
    expect(card).toBeGreaterThan(top);
    expect(filters).toBeGreaterThan(card);
    expect(feed).toBeGreaterThan(filters);
    expect(src.slice(top + 12, card)).not.toMatch(/<[A-Za-z]/);   // nothing else between the title and the card
  });
});
