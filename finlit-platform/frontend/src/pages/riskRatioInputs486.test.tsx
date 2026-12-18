// @vitest-environment jsdom
// Task #486 (the team's picture of the Sharpe ratio calculator: "make the calculator input like this"): a titled input card; "Enter returns (%)" and
// "Enter prices / NAVs" as one wide switch; "Returns" with an (i) and a paste button; Frequency as a select (buttons since the owner's decision of 3 Dec 2026, see riskRatioCalculators487.test.tsx); "Risk-free rate (annual)" with a % mark;
// Advanced options folded; a wide "Calculate Sharpe ratio" and a "Clear". Nothing the calculator did before is lost.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: () => undefined }) }));
import { SharpeRatioCalculator, SortinoRatioCalculator } from "./RiskRatioCalculators";
import { NOTE_EXAMPLE } from "../lib/riskRatios";

// task #751 C1: the page opens with an empty Returns box; these checks open it on the note's example through its share link (?d=), the same state as before
const EX = "?d=" + NOTE_EXAMPLE.returnsPct.join(",");
const page = (kind: "sharpe" | "sortino", q = EX) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={[(kind === "sharpe" ? "/sharpe-ratio-calculator" : "/sortino-ratio-calculator") + q]}>{kind === "sharpe" ? <SharpeRatioCalculator /> : <SortinoRatioCalculator />}</MemoryRouter>
  </QueryClientProvider>);
const inputs = () => document.querySelector(".rrc-in") as HTMLElement;
afterEach(() => { cleanup(); localStorage.clear(); vi.restoreAllMocks(); });

describe("task #486: the calculator inputs as in the team's picture", () => {
  it("in this order: the title, the two-way switch, Returns, Frequency with the rate beside it, Advanced options, then Calculate and Clear", () => {
    page("sharpe");
    const el = inputs();
    expect(within(el).getByRole("heading", { level: 2 }).textContent).toBe("Calculate Sharpe ratio");
    expect(within(el).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Enter returns (%)", "Enter prices / NAVs"]);
    const order = ["rrc-h", "rrc-modes", "rrc-tbox", "rrc-grid", "rrc-adv", "rrc-go"].map((c) => [...el.querySelectorAll("*")].findIndex((n) => n.classList.contains(c)));
    expect(order.every((i) => i >= 0)).toBe(true);
    expect(order).toEqual([...order].sort((a, b) => a - b));
    expect(within(el).getByRole("button", { name: /Calculate Sharpe ratio/ })).toBeTruthy();
    expect(within(el).getByRole("button", { name: /^Clear$/ })).toBeTruthy();
  });
  it("Returns: the label with an (i) holding the instructions, the placeholder of the picture, and a paste button", () => {
    page("sharpe");
    const box = screen.getByLabelText(/^Returns, one per period/) as HTMLTextAreaElement;
    expect(box.placeholder).toBe("Enter returns (%) separated by commas, e.g. 1.5, -2, 3 (+ and - allowed)");   // task #751 C1: the hint replaced the sample placeholder
    expect(screen.getByRole("button", { name: "What is Returns?" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Paste returns from the clipboard" })).toBeTruthy();
  });
  it("the paste button puts the clipboard's numbers in the box", async () => {
    Object.defineProperty(navigator, "clipboard", { value: { readText: vi.fn().mockResolvedValue("2, -1, 3"), writeText: vi.fn() }, configurable: true });
    page("sharpe");
    fireEvent.click(screen.getByRole("button", { name: "Paste returns from the clipboard" }));
    await new Promise((r) => setTimeout(r, 0));
    expect((screen.getByLabelText(/^Returns, one per period/) as HTMLTextAreaElement).value).toBe("2, -1, 3");
  });
  it("Frequency offers Monthly, Weekly and Daily (buttons since the owner's decision of 3 Dec 2026); the rate reads 'Risk-free rate (annual)' with a % mark and an (i)", () => {
    page("sharpe");
    const f = screen.getByRole("radiogroup", { name: "Frequency" });
    expect(within(f).getAllByRole("radio").map((o) => o.textContent)).toEqual(["Monthly", "Weekly", "Daily"]);
    expect(within(f).getByRole("radio", { checked: true }).textContent).toBe("Monthly");
    const rate = screen.getByLabelText("Risk-free rate (annual)") as HTMLInputElement;
    expect(rate.closest(".rrc-box")!.querySelector("i")!.textContent).toBe("%");
    expect(screen.getByRole("button", { name: "What is Risk-free rate (annual)?" })).toBeTruthy();
  });
  it("Advanced options holds the deviation choice, the quick 0% / 6% rates, the worked example, Copy link and Download CSV, and is closed at first", () => {
    page("sharpe");
    const adv = document.querySelector(".rrc-adv") as HTMLDetailsElement;
    expect(adv.open).toBe(false);
    expect(adv.querySelector("summary")!.textContent).toBe("Advanced options");
    for (const n of ["Sample (n − 1)", "Population (n)", "0%", "6%", "Use the worked example", "Copy link", "Download CSV"]) expect(within(adv).getByRole("button", { name: n })).toBeTruthy();
  });
  it("Clear empties the box; Calculate says the ratio, or sends the reader to the box when it cannot be worked out", () => {
    page("sharpe");
    fireEvent.click(screen.getByRole("button", { name: /Calculate Sharpe ratio/ }));
    expect(document.body.textContent).toContain("0.4755");
    fireEvent.click(screen.getByRole("button", { name: /^Clear$/ }));
    const box = screen.getByLabelText(/^Returns, one per period/) as HTMLTextAreaElement;
    expect(box.value).toBe("");
    fireEvent.click(screen.getByRole("button", { name: /Calculate Sharpe ratio/ }));
    expect(document.activeElement).toBe(box);
  });
  it("the Sortino page has the same inputs, titled for its ratio, with the MAR as its rate", () => {
    page("sortino");
    expect(within(inputs()).getByRole("heading", { level: 2 }).textContent).toBe("Calculate Sortino ratio");
    expect(screen.getByLabelText("Minimum acceptable return (MAR) (annual)")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Calculate Sortino ratio/ })).toBeTruthy();
  });
  it("Frequency and the rate keep their boxes level when the Sortino label takes two lines, without styling the shared ui- classes", () => {
    const css = readFileSync(join(process.cwd(), "src/styles/risk-ratios.css"), "utf8");
    expect(css).toMatch(/\.rrc-in \.rrc-grid > \.rrc-f \{ grid-row: span 3; grid-template-rows: subgrid;/);
    expect(css.replace(/\/\*[\s\S]*?\*\//g, "")).not.toMatch(/\.ui-/);
  });
});
