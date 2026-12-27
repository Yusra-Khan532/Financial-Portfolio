// @vitest-environment jsdom
// Task #635: "The other N holdings" drawn as the team's PDF, on PPFAS's real disclosure of 30 Nov 2026 (scheme 122639): title and line under it, the
// search, the bar and one button per type, sector cards, the three small cards and the debt table with struck-through matured dates.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Holding } from "../../holdings/types";
import fx from "../../lib/__fixtures__/mf122639-portfolio-30nov.json";
import { holdingsModel } from "../../lib/mfReport";
import { OtherHoldings } from "./OtherHoldings";

const holdings = (fx.holdings as Partial<Holding>[]).map((h) => ({ qty: null, prevPct: null, change: null, ...h }) as Holding);
const m = holdingsModel({ holdings, summary: { count: holdings.length, top10Pct: null, assetSplit: { equity: null, debt: null, cash: null, other: null }, industries: [] } });
const draw = () => render(<MemoryRouter><OtherHoldings rest={m.rest} count={m.count} asOf="2026-11-30" /></MemoryRouter>);
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("task #635: the other holdings as the PDF", () => {
  it("title, the line under it, the search and the buttons; no By size row and no mixed list", () => {
    vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-12-10T06:00:00Z"));
    const { container } = draw();
    expect(screen.getByRole("heading", { level: 3 }).textContent).toBe("The other 90 holdings and 2 cash lines");   // 27 Dec 2026, a rule the coordinator changed: a cash line is not a holding (was "The other 92 holdings")
    expect(container.textContent).toContain("Together 46.75% of the fund · grouped by type, largest first inside each group");
    expect(screen.getByPlaceholderText("Search a name, e.g. Kotak")).toBeTruthy();
    const chips = within(screen.getByRole("group", { name: "Show one type" })).getAllByRole("button").map((b) => b.textContent);
    expect(chips).toEqual(["All 92", "Indian shares42", "Shares listed abroad4", "REITs, InvITs & fund units4", "Debt40", "Cash & receivables2"]);
    expect(container.textContent).not.toMatch(/By size|1% of the fund or more|Names only|in this group/);
    expect(container.querySelector(".msr-oh-bar")!.children).toHaveLength(5);
  });
  it("Indian shares in sector cards, the three small types as cards, debt as a table", () => {
    vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-12-10T06:00:00Z"));
    const { container } = draw();
    expect(container.textContent).toContain("Indian shares42 · by sector");
    const cards = [...container.querySelectorAll(".msr-oh-cards h5")].map((h) => h.textContent);
    expect(cards[0]).toBe("Banks & finance10");
    expect(container.querySelectorAll(".msr-oh-three > .msr-oh-card")).toHaveLength(3);
    expect(container.textContent).toContain("Debt40 papers from 21 issuers · dimmed dates have already matured");
    const head = [...container.querySelectorAll(".msr-oh-debt thead th")].map((t) => t.textContent);
    expect(head).toEqual(["Issuer", "Kind", "Papers", "Matures"]);
    const pnb = screen.getByRole("rowheader", { name: "Punjab National Bank" }).closest("tr")!;
    const dates = [...pnb.querySelectorAll(".msr-oh-dates li")];
    expect(dates.map((d) => d.textContent)).toEqual(["2 Dec 26 (already matured)", "15 Jan 27", "5 Feb 27", "24 Feb 27"]);
    expect(dates[0].className).toBe("is-past");
    expect(dates[0].getAttribute("data-tip")).toContain("Matured\t2 Dec 2026");
    expect(container.textContent).not.toMatch(/\b(buy|sell|hold|target|best)\b/i);
  });
  it("a type button shows that type only; the search keeps the names that match", () => {
    const { container } = draw();
    fireEvent.click(screen.getByRole("button", { name: /^Debt/ }));
    expect(container.querySelector(".msr-oh-cards")).toBeNull();
    expect(container.querySelector(".msr-oh-three")).toBeNull();
    expect(container.querySelector(".msr-oh-debt")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /^All 92/ }));
    fireEvent.change(screen.getByPlaceholderText("Search a name, e.g. Kotak"), { target: { value: "kotak" } });
    expect(screen.getByRole("status").textContent).toBe("3 holdings with “kotak” in the name");
    expect([...container.querySelectorAll(".msr-oh-debt tbody th")].map((t) => t.textContent)).toEqual(["Kotak Mahindra Bank", "Kotak Securities"]);
    fireEvent.change(screen.getByPlaceholderText("Search a name, e.g. Kotak"), { target: { value: "zzz" } });
    expect(container.textContent).toContain("No holding among these 92 has “zzz” in its name.");
  });
});
