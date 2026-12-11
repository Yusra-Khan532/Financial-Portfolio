// @vitest-environment jsdom
// Task #496 (Chinmay Jain, 1 Dec 2026): the company history timeline in section 01 "Company description". Built from structured milestone data
// (the API), never hard-coded; cards above one line with a marker and the year below; the summary visible without clicking; the full report loaded
// only when a milestone is selected, in a large slide-out panel with an obvious way back, only the parts that have content, in the task's order;
// the selected milestone marked; vertical on a phone (CSS); an empty company says why. The data is invented for the test.
import { readFileSync } from "node:fs";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { dateLine, safeUrl } from "../lib/milestones";
import { EMPTY_LINE, HistoryTimeline } from "./HistoryTimeline";

const SUM = "The company was set up as a small trading business in one city and began to make its first products, laying the base for the group that grew.";
const LIST = { symbol: "DEMO", count: 3, disclaimer: "History drawn from the sources listed with each milestone. It is not investment advice.", items: [
  { id: 11, year: 1945, date: null, category: "Foundation", title: "The Beginning", summary: SUM, order: 1 },
  { id: 12, year: 1972, date: "1972-03", category: "Expansion", title: "A New Chapter", summary: SUM, order: 2 },
  { id: 13, year: 1998, date: null, category: "Transformation", title: "Looking Ahead", summary: SUM, order: 3 }] };
const REPORT = { ...LIST.items[1], disclaimer: "History drawn from the sources listed. Not investment advice.", sections: [
  { key: "overview", title: "Historical overview", text: "The second works opened.\n\nIt doubled output." },
  { key: "developments", title: "Major developments", items: [{ date: "March 1972", text: "The plant started." }] },
  { key: "significance", title: "Historical significance", text: "It set the pattern." },
  { key: "media", title: "Supporting images and documents", images: [{ url: "https://example.com/p.jpg", caption: "The plant" }, { url: "http://example.com/bad.jpg" }],
    documents: [{ url: "https://example.com/deed.pdf", title: "Deed" }] },
  { key: "sources", title: "Sources and references", items: [{ title: "Annual report 1972", url: "https://example.com/ar.pdf", publisher: "Demo Ltd", date: "1973" }] }] };

const calls: string[] = [];
const api = vi.hoisted(() => ({ list: null as unknown, one: null as unknown }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: async (p: string) => { calls.push(p); return /\/milestones\/\d+$/.test(p) ? api.one : api.list; } }));

const draw = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><HistoryTimeline symbol="DEMO" name="Demo Industries Limited" /></QueryClientProvider>);
beforeEach(() => { calls.length = 0; api.list = LIST; api.one = REPORT; });
afterEach(() => { cleanup(); document.body.style.overflow = ""; });

describe("company history timeline (task #496)", () => {
  it("draws one card per milestone from the data, in order, with category, title, summary and the call to action; years below the markers", async () => {
    draw();
    await screen.findByText("The Beginning");
    const title = screen.getByRole("heading", { name: "Company history" });   // task #532 (dev-44c H2): sentence case, no kicker repeating it
    expect(title.tagName).toBe("H3");
    expect(document.querySelector(".cht .cht-head .cht-kicker")).toBeNull();
    expect(screen.queryByText(/Journey Through the Years/)).toBeNull();
    expect(screen.getByText("Select any milestone to read the full story.")).toBeTruthy();
    expect(screen.getByRole("button", { name: /View full history/ })).toBeTruthy();
    const items = [...document.querySelectorAll(".cht-item")];
    expect(items.map((li) => li.querySelector(".cht-year")!.textContent)).toEqual(["1945", "1972", "1998"]);
    expect(items.map((li) => li.querySelector(".cht-cat")!.textContent)).toEqual(["Foundation", "Expansion", "Transformation"]);
    for (const li of items) {                                         // a pointer from the card to its marker, the marker on the line, the year below
      const kids = [...li.children].map((c) => c.className);
      expect(kids).toEqual(["cht-card", "cht-ptr", "cht-dot", "cht-year"]);
      expect(li.querySelector(".cht-sum")!.textContent).toBe(SUM);   // the summary is visible without clicking
      expect(li.textContent).toContain("Explore milestone");
    }
    expect(screen.getByText(/not investment advice/)).toBeTruthy();
    expect(calls).toEqual(["/api/stocks/DEMO/milestones"]);            // the full report is not loaded with the list
  });

  it("selecting a card loads that milestone only then, opens the slide-out report with its parts in order, and marks the card", async () => {
    draw();
    fireEvent.click(await screen.findByRole("button", { name: /1972, Expansion: A New Chapter/ }));
    const dlg = screen.getByRole("dialog", { name: "A New Chapter" });
    expect(dlg.getAttribute("aria-modal")).toBe("true");
    await screen.findByText("Major developments");
    expect(calls).toEqual(["/api/stocks/DEMO/milestones", "/api/stocks/DEMO/milestones/12"]);
    expect([...dlg.querySelectorAll(".cht-part h3")].map((h) => h.textContent)).toEqual(
      ["1Historical overview", "2Major developments", "3Historical significance", "4Supporting images and documents", "5Sources and references"]);
    expect(dlg.textContent).not.toContain("Background and context");      // only the parts that have content
    expect(dlg.querySelectorAll(".cht-overview p").length).toBe(2);
    expect(dlg.textContent).toContain("March 1972");                       // key dates
    expect([...dlg.querySelectorAll("img")].map((i) => i.getAttribute("src"))).toEqual(["https://example.com/p.jpg"]);   // an http image is not drawn
    expect(dlg.querySelector('a[href="https://example.com/deed.pdf"]')).not.toBeNull();
    expect(dlg.querySelector('a[href="https://example.com/ar.pdf"]')!.textContent).toContain("Annual report 1972");
    expect(dlg.textContent).toContain("Expansion · March 1972");
    expect(dlg.textContent).toContain("Not investment advice.");
    expect(document.querySelectorAll(".cht-item")[1].className).toContain("on");    // the selected milestone is marked
    expect(document.body.style.overflow).toBe("hidden");
    // the neighbours: previous and next milestone
    expect(screen.getByRole("button", { name: /1945 · The Beginning/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: /1998 · Looking Ahead/ })).toBeTruthy();
  });

  it("closes with the back button, the close button or Escape, and the card stays marked", async () => {
    draw();
    fireEvent.click(await screen.findByRole("button", { name: /1945, Foundation/ }));
    fireEvent.click(screen.getByRole("button", { name: /Back to the timeline/ }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.querySelectorAll(".cht-item")[0].className).toContain("on");
    fireEvent.click(screen.getByRole("button", { name: /1998, Transformation/ }));
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /1972, Expansion/ }));
    act(() => { document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })); });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.body.style.overflow).toBe("");
  });

  it("View full history lists every milestone, and any of them opens its report", async () => {
    draw();
    fireEvent.click(await screen.findByRole("button", { name: /View full history/ }));
    const dlg = screen.getByRole("dialog", { name: "Demo Industries' full history" });
    expect(dlg.querySelectorAll(".cht-list li").length).toBe(3);
    fireEvent.click(dlg.querySelectorAll(".cht-list button")[1]);
    await screen.findByRole("dialog", { name: "A New Chapter" });
    await waitFor(() => expect(calls).toContain("/api/stocks/DEMO/milestones/12"));
  });

  it("task #532 (dev-44c H1): a company with no published milestones gets one quiet line that says why, not a full card", async () => {
    api.list = { symbol: "DEMO", items: [], count: 0, disclaimer: "x", note: "anything the server says" };
    draw();
    const line = await screen.findByText(EMPTY_LINE);
    expect(EMPTY_LINE).toBe("No milestones yet. They are added only from the company's own reports and other named sources.");
    const box = document.getElementById("history")!;
    expect(box.className).toBe("cht-mini");                              // one line, not the card (.card.cht)
    expect(box.contains(line)).toBe(true);
    expect(box.querySelector(".cht-mk")!.textContent).toBe("Company history");
    expect(box.querySelectorAll("h3, .cht-track, .cht-lede, .cht-wait").length).toBe(0);
    expect(screen.queryByText(/never guessed/)).toBeNull();
  });

  it("task #532 (dev-44c H1): while the history loads, and if it fails, the same one line (no 120 px placeholder)", async () => {
    let done!: (v: unknown) => void;
    api.list = new Promise((r) => { done = r; });
    draw();
    expect(document.getElementById("history")!.className).toBe("cht-mini");
    expect(screen.getByText("Loading the company's history…")).toBeTruthy();
    expect(document.querySelector(".cht-wait")).toBeNull();
    await act(async () => { done(LIST); });
    await screen.findByText("The Beginning");
    cleanup();
    api.list = Promise.reject(Object.assign(new Error("down"), { status: 500, body: {} }));
    (api.list as Promise<unknown>).catch(() => {});
    draw();
    // the hook retries once (about a second) before it gives up
    expect(await screen.findByRole("button", { name: "Try again" }, { timeout: 4000 })).toBeTruthy();
    expect(document.getElementById("history")!.className).toBe("cht-mini");
  });

  it("a milestone taken down while the panel was opening says so", async () => {
    api.one = Promise.reject(Object.assign(new Error("gone"), { status: 404, body: {} }));
    (api.one as Promise<unknown>).catch(() => {});
    draw();
    fireEvent.click(await screen.findByRole("button", { name: /1945, Foundation/ }));
    expect(await screen.findByText("This milestone is no longer published.")).toBeTruthy();
  });

  it("dates and links", () => {
    expect(dateLine("1972-03")).toBe("March 1972");
    expect(dateLine("1966-05-08")).toBe("8 May 1966");
    expect(dateLine("Spring 1980")).toBe("Spring 1980");
    expect(dateLine(null)).toBeNull();
    expect(safeUrl("https://example.com/a")).toBe("https://example.com/a");
    expect(safeUrl("http://example.com/a")).toBeNull();
    expect(safeUrl("javascript:alert(1)")).toBeNull();
  });

  it("the styles: cards above one line, a phone layout that runs down the page, a hover lift and a marked selection, colours only from tokens", () => {
    const css = readFileSync("src/styles/history-496.css", "utf8");
    expect(css).toMatch(/@media \(max-width: 860px\)[\s\S]*grid-auto-flow: row/);
    expect(css).toMatch(/\.cht-card:hover \{[^}]*translateY/);
    expect(css).toMatch(/\.cht-item\.on \.cht-card/);
    expect(css.replace(/\/\*[\s\S]*?\*\//g, "")).not.toMatch(/#[0-9a-f]{3,8}\b|rgba?\(/i);
  });

  it("task #532 (dev-44c H2): the report's own colours (gold, text, muted, the card surface and edge), no teal palette left", () => {
    const css = readFileSync("src/styles/history-496.css", "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    expect(css).not.toMatch(/--ui-hist-/);
    expect(readFileSync("src/styles/ui-tokens.css", "utf8")).not.toMatch(/--ui-hist-/);
    const rule = (sel: string) => (css.match(new RegExp(sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*\\{([^}]*)\\}")) ?? ["", ""])[1];
    expect(rule(".cht-kicker")).toContain("color: var(--gold)");
    expect(rule(".cht-cat")).toContain("color: var(--gold)");
    expect(rule(".cht-dot")).toContain("border: 2px solid var(--gold)");
    expect(rule(".cht-t")).toContain("color: var(--text)");
    expect(rule(".cht-sum")).toContain("color: var(--muted)");
    expect(rule(".cht")).toContain("background: var(--s1)");
    expect(rule(".cht")).not.toContain("border-color");                  // the report's card edge applies (1 px), as on every other card
    expect(rule(".cht .cht-head h3")).toContain("var(--ui-fs-h3)/var(--lh-18)"); expect(rule(".cht-head")).toContain("--ui-fs-h3: var(--fs-18)");
    expect(rule(".cht-mini")).toMatch(/border: 1px solid var\(--border\)[\s\S]*background: var\(--s1\)/);
    expect(rule(".cht-mk")).toContain("color: var(--gold)");
    expect(rule(".cht-mt")).toContain("color: var(--muted)");
  });
});
