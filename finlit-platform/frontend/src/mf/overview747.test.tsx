// @vitest-environment jsdom
// Task #747 (Chinmay Jain, 16 Dec 2026, /funds): "give this a drop box and take it above quick screens and intially it shall be closed and dont
// change anything else even by mistake". The Mutual fund market overview is a drop-down, closed at first, placed above the filter bar that starts
// with the quick screens; its figures, title, (i), count line and the views it shows in are unchanged.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import type { FundRow } from "../lib/mf";
import { SummaryCards } from "./Summary";

afterEach(cleanup);
const row = (o: Partial<FundRow>) => ({ name: "Fund", r1y: null, r3y: null, r5y: null, sip3y: null, ter: null, aum: null, ...o }) as unknown as FundRow;
const items = [row({ name: "SBI Nifty 50 ETF", r1y: 0.05, r3y: 0.12, r5y: 0.13, ter: 0.0007, aum: 212777e7 }), row({ name: "Small fund", r1y: -0.01, ter: 0.009, aum: 1e9 })];

function Page() {   // the page keeps the open state, as pages/Funds.tsx does
  const [open, setOpen] = useState(false);
  return <SummaryCards items={items} total={14076} plan="" scope="across all categories" meta={<>14,076 schemes • NAV as of 17 Dec 2026</>} open={open} onToggle={() => setOpen((o) => !o)} />;
}
const cells = () => document.querySelector<HTMLElement>(".mf-ov468-row")!;

describe("Mutual fund market overview as a drop-down above the quick screens (task #747)", () => {
  it("starts closed: the header line shows, the five figures are hidden", () => {
    render(<Page />);
    expect(screen.getByRole("heading", { level: 2 }).textContent).toMatch(/^Mutual fund market overview/);
    expect(document.querySelector(".mf-ov468-meta")!.textContent).toBe("14,076 schemes • NAV as of 17 Dec 2026");
    const btn = screen.getByRole("button", { name: "Show the overview figures" });
    expect(btn.getAttribute("aria-expanded")).toBe("false");
    expect(btn.getAttribute("aria-controls")).toBe(cells().id);
    expect(cells().hidden).toBe(true);
    expect(document.querySelectorAll(".mf-ov468-cell")).toHaveLength(5);   // still there, only hidden: the same five figures
  });

  it("the Show / Hide button and a click on the header line open and close it; the (i) only opens its note", () => {
    render(<Page />);
    fireEvent.click(screen.getByRole("button", { name: "Show the overview figures" }));
    expect(cells().hidden).toBe(false);
    expect(screen.getByRole("button", { name: "Hide the overview figures" }).getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(document.querySelector(".mf-ov468-meta")!);
    expect(cells().hidden).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "What is Mutual fund market overview?" }));
    expect(cells().hidden).toBe(true);
  });

  it("without onToggle it is the panel it was (always open, no Show / Hide)", () => {
    render(<SummaryCards items={items} total={14076} plan="" />);
    expect(cells().hidden).toBe(false);
    expect(screen.queryByRole("button", { name: /overview figures/ })).toBeNull();
  });

  it("/funds draws it above the filter bar (which starts with the quick screens), closed at first, and no longer above the table", () => {
    const page = readFileSync(resolve(__dirname, "../pages/Funds.tsx"), "utf8");
    const ov = page.indexOf("{overview && d && <SummaryCards"), bar = page.indexOf("<FundsBar "), howto = page.indexOf('<details className="mf-howto">');
    expect(howto).toBeGreaterThan(0);
    expect(ov).toBeGreaterThan(howto);
    expect(bar).toBeGreaterThan(ov);
    expect(page.match(/<SummaryCards /g)).toHaveLength(1);
    expect(page).toContain("useState(false);   // task #747");
    expect(page).toContain('import "../styles/task747.css"');
  });

  it("the stylesheet hides the closed figures (task468.css gives the row display: grid) and spaces the box like How to read", () => {
    const css = readFileSync(resolve(__dirname, "../styles/task747.css"), "utf8");
    expect(css).toMatch(/\.mf-ov747 > \.mf-ov468-row\[hidden\] \{ display: none; \}/);
    expect(css).toMatch(/\.mf-list > \.mf-ov747 \{ margin: 0 0 16px; \}/);
  });
});
