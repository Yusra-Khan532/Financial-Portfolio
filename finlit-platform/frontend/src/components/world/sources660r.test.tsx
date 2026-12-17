// @vitest-environment jsdom
// Task #660 part R, Global Desk sources (/world/sources) and the World pages' sheets: 24-d4 (the table view shows 25 rows, then "Show 25 more" and
// "Show all", and pins its header), 24-3 / 24-d4 (topic boxes side by side are the same height, and a long backup chain shows 3 sources then "Show all
// N sources"), 24-ph3 (phone: the sources table's cards keep "Topic · Area" and "Daily · API" on one line each; World markets' tab chips are one
// sideways row), 24-d2 / 24-ph2 (signed-in views, checked with fixtures in pages/WorldCalendar.test.tsx: the calendar's tiles size to their content and
// its phone cards are shorter).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import type { WorldSource, WorldTopic } from "../../lib/world";
import { SourceTable, TopicCard } from "./SourcesParts";

const S = (i: number, o: Partial<WorldSource> = {}): WorldSource => ({ id: `s${i}`, name: `Source ${String(i).padStart(3, "0")}`, kind: "official", uses: ["Official announcements"],
  region: "US", homepage: "https://example.com/", method: "RSS feed", refresh: "Every 5 minutes", delay: "On release", limits: "", attribution: "Source: Example.", note: "",
  part: 3, status: "active", health: "ok", lastSuccess: null, newestItem: null, ...o });
const css = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
afterEach(cleanup);

describe("task #660 R: Global Desk sources", () => {
  it("24-d4: the table shows 25 sources, then 25 more, then all; it pins its header", () => {
    const rows = Array.from({ length: 60 }, (_, i) => S(i));
    render(<SourceTable rows={rows} topicOf={new Map()} areaName={() => ""} />);
    const t = document.querySelector("table.wd-table")!;
    expect(t.hasAttribute("data-pin-head")).toBe(true);
    const n = () => t.querySelectorAll("tbody tr").length;
    expect(n()).toBe(25); expect(screen.getByText("25 of 60 sources")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Show 25 more" })); expect(n()).toBe(50);
    fireEvent.click(screen.getByRole("button", { name: "Show 10 more" })); expect(n()).toBe(60);
    fireEvent.click(screen.getByRole("button", { name: "Show the first 25 only" })); expect(n()).toBe(25);
    fireEvent.click(screen.getByRole("button", { name: "Show all 60" })); expect(n()).toBe(60);
  });
  it("24-3: a chain of 6 sources shows the first 3 and 'Show all 6 sources'; a chain of 4 shows whole; a filter match further down opens it", () => {
    const srcs = Array.from({ length: 6 }, (_, i) => S(i));
    const t: WorldTopic = { id: "t", name: "Topic", line: "", area: "official", serving: null, sources: srcs.map((s) => s.id) };
    const { unmount } = render(<ul><TopicCard t={t} srcs={srcs} match={() => true} /></ul>);
    const chain = () => screen.getByRole("list", { name: /Sources for Topic/ });
    expect(within(chain()).getAllByRole("listitem")).toHaveLength(3);
    fireEvent.click(screen.getByRole("button", { name: "Show all 6 sources" }));
    expect(within(chain()).getAllByRole("listitem")).toHaveLength(6);
    expect(screen.getByRole("button", { name: "Show the first 3 only" }).getAttribute("aria-expanded")).toBe("true");
    unmount();
    const r2 = render(<ul><TopicCard t={t} srcs={srcs.slice(0, 4)} match={() => true} /></ul>);
    expect(within(chain()).getAllByRole("listitem")).toHaveLength(4); expect(screen.queryByRole("button", { name: /Show all/ })).toBeNull();
    r2.unmount();
    render(<ul><TopicCard t={t} srcs={srcs} match={(s) => s.id === "s5"} /></ul>);
    expect(within(chain()).getAllByRole("listitem")).toHaveLength(6);
  });
  it("24-3: boxes in a row are stretched to the same height, content at the top", () => {
    const c = css("styles/world.css");
    expect(c).toMatch(/\.wd-topics \{ align-items: stretch; \}/);
    expect(c).toMatch(/\.wd-topic \{ align-content: start; \}/);
  });
  it("24-ph3: phone sources cards keep each pair on one line; World markets' tabs are one sideways row", () => {
    expect(css("styles/world.css")).toMatch(/\.wd-table tr:not\(\.wd-row-more\) td \.wd-c-sub \{ display: inline; \}/);
    expect(css("styles/world-markets.css")).toMatch(/\.wmk-tabs \{ flex-wrap: nowrap; overflow-x: auto;/);
  });
});
