// @vitest-environment jsdom
// Task #450 (team, 28 Nov 2026): "we need to hide the red boxes ... we need to show but we need to hide. In 2nd image the red box shall be like the
// yellow box in length so as to look uniform". The two reading notes of Result at a glance are folded behind an (i) on each heading (shown on hover,
// focus or tap by the shared popover), the enlarged scatter still prints its note, and the flow rows fill their half of the card.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Info, InfoProvider } from "../../components/Info";
import { RISK_RETURN_HELP, RiskReturn, flowHelp } from "./Graphics";

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
afterEach(cleanup);
const css = readFileSync(join(__dirname, "..", "..", "styles", "mfscreen.css"), "utf8");
const scatter = { points: [[1, "Alpha", 10, 12, "equity"], [2, "Beta", 6.8, 0.2, "debt"], [3, "Gamma", -12, 9, "hybrid"]] as [number, string, number, number, "equity" | "debt" | "hybrid"][], eligible: 3, shown: 3 };

describe("task #450: Result at a glance notes behind an (i)", () => {
  it("the (i) on each heading shows the note in the shared popover", () => {
    const flows = flowHelp([{ key: "liquid", label: "Liquid", months: ["2026-10"], net: [518] }])!;
    render(<InfoProvider><h3>Return against risk</h3><Info g={RISK_RETURN_HELP} /><h3>Where the money is moving</h3><Info g={flows} /></InfoProvider>);
    fireEvent.mouseEnter(screen.getByRole("button", { name: "What is Return against risk?" }));
    expect(screen.getByRole("tooltip", { hidden: true }).textContent).toMatch(/Across: volatility, 3 years.*does not rank it\./);
    fireEvent.focus(screen.getByRole("button", { name: "What is Where the money is moving?" }));
    expect(screen.getByRole("tooltip", { hidden: true }).textContent).toMatch(/Money in on the right, money out on the left\. Each bar is the category's latest month \(Oct 2026\)\./);
  });
  it("the page shows no note under the scatter; the enlarged scatter prints it in full", async () => {
    render(<MemoryRouter><div className="mfs-glance"><div><RiskReturn data={scatter} /></div></div></MemoryRouter>);
    expect(document.querySelector("figcaption")).toBeNull();
    fireEvent.click(await screen.findByRole("button", { name: /Enlarge chart/ }));
    await waitFor(() => expect(screen.getByRole("dialog").querySelector("figcaption")!.textContent).toMatch(/Across: volatility, 3 years · Up: return, 3 years a year\. .*does not rank it\./));
  });
  it("the flow rows fill their half of the card so both halves end level", () => {
    expect(css).toMatch(/\.mfs-glance > div \{ display: flex; flex-direction: column; \}/);
    expect(css).toMatch(/\.mfs-glance \.mfs-flows \{ flex: 1 1 auto; align-content: space-between; \}/);
    expect(readFileSync(join(__dirname, "Graphics.tsx"), "utf8")).not.toMatch(/mfs-fl-note/);
  });
});
