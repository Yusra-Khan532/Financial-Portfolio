// @vitest-environment jsdom
// Task #918: while a page's figures load, a stand-in of the usual size keeps their room, unseen and unread; it is gone once they are there.
import { cleanup, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { ScreenerHead } from "./ScreenerHead";

afterEach(cleanup);
const src = (p: string) => readFileSync(resolve(__dirname, "../../", p), "utf8");
const head = (p: { date: string | null; dateLoading: boolean }) => render(<MemoryRouter initialEntries={["/screener"]}><ScreenerHead title="Stock screener" desc="x" {...p} /></MemoryRouter>).container;

describe("room kept while loading", () => {
  it("the screener's date line: a hidden stand-in, then the real line alone; none when there is no date to come", () => {
    const wait = head({ date: null, dateLoading: true }).querySelector(".xsh-date")!;
    expect([wait.classList.contains("room-kept"), wait.getAttribute("aria-hidden")]).toEqual([true, "true"]);
    cleanup();
    const real = head({ date: "Prices of the 21 Dec close", dateLoading: false }).querySelectorAll(".xsh-date");
    expect([...real].map((e) => [e.textContent, e.classList.contains("room-kept")])).toEqual([["Prices of the 21 Dec close", false]]);
    cleanup();
    expect(head({ date: null, dateLoading: false }).querySelector(".xsh-date")).toBeNull();
  });
  it("the stand-ins are never seen, and stand only while loading", () => {
    expect(src("styles/finlit.css")).toContain(".room-kept { visibility: hidden; }");
    expect(src("pages/ScreenerPro.tsx")).toContain('{cat.isLoading && <div className="room-kept" aria-hidden="true"><ChecksBar');
    expect(src("mf/report/FundReport.tsx")).toContain('{r.factsLoading && <li className="room-kept" aria-hidden="true">');
  });
});
