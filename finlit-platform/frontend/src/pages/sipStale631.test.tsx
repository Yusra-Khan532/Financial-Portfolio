// @vitest-environment jsdom
// Task #631 SIP1: "Typing 0 or 999999999999 shows an error, but the field keeps the bad value while results silently use ₹2,500.
// Fix: revert the field on blur or grey out results." The box keeps what was typed (task #399), so the results are dimmed and say which value they use.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: () => undefined }) }));
import { SipCalculator, staleText } from "./SipCalculator";
import { fromQuery } from "../lib/sip";

const page = (q = "") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={["/sip-calculator" + q]}><SipCalculator /></MemoryRouter>
  </QueryClientProvider>);
const type = (label: string, v: string) => { const b = screen.getByLabelText(label) as HTMLInputElement; fireEvent.focus(b); fireEvent.change(b, { target: { value: v } }); fireEvent.blur(b); return b; };

afterEach(cleanup);

describe("task #631 SIP1: results say when they still use the last valid value", () => {
  it("the audit's case: 999999999999 a month keeps the box, dims the results and names the ₹2,500 they still use", () => {
    const { container } = page("?p=2500");
    const big = container.querySelector(".sip-big b")!.textContent;
    const box = type("Monthly investment", "999999999999");
    expect(box.value).toBe("999999999999");                                  // task #399: what was typed stays in the box
    expect(screen.getByRole("alert").textContent).toMatch(/₹2,500 is used until then/);
    const note = screen.getByTestId("sip-stale");
    expect(note.textContent).toBe("These results still use ₹2,500 a month: a box above holds a number outside the range. They update when the box holds a number in range.");
    expect(container.querySelector(".sip-out")!.classList.contains("sip-stale")).toBe(true);
    expect(container.querySelector(".sip-mid")!.classList.contains("sip-stale")).toBe(true);
    expect(container.querySelector(".sip-big b")!.textContent).toBe(big);      // the figures are the last valid ones, not the typed one
    type("Monthly investment", "5,000");
    expect(screen.queryByTestId("sip-stale")).toBeNull();
    expect(container.querySelector(".sip-out")!.classList.contains("sip-stale")).toBe(false);
  });
  it("0 years: the note names the period in use", () => {
    page("?y=10");
    type("Investment period", "0");
    expect(screen.getByTestId("sip-stale").textContent).toMatch(/^These results still use 10 years:/);
  });
  it("two bad boxes are both named", () => {
    page("?p=2500&y=10");
    type("Monthly investment", "0"); type("Investment period", "200");
    expect(screen.getByTestId("sip-stale").textContent).toMatch(/^These results still use ₹2,500 a month and 10 years: boxes above hold numbers outside the range\./);
  });
  it("a box that is not on screen does not count", () => {
    const s = fromQuery(new URLSearchParams("p=2500"));
    expect(staleText(s, { lumpSum: true }, false, false)).toBeNull();
    expect(staleText(s, { stepValue: true }, false, true)).toBeNull();
    expect(staleText(s, {}, true, true)).toBeNull();
  });
  it("the goal box: an out-of-range goal dims the goal results and names the goal in use", () => {
    const { container } = page();
    fireEvent.click(screen.getByRole("tab", { name: /goal/i }));
    type("Your goal", "0");
    expect(container.querySelector(".sip-goal-out")!.classList.contains("sip-stale")).toBe(true);
    expect(container.querySelector(".sip-goal-out .sip-stale-note")!.textContent).toMatch(/^Still worked out for a goal of ₹1,00,00,000/);
    fireEvent.click(screen.getByRole("button", { name: "₹50 L" }));
    expect(container.querySelector(".sip-goal-out")!.classList.contains("sip-stale")).toBe(false);
    expect((screen.getByLabelText("Your goal") as HTMLInputElement).value).toBe("50,00,000");   // a preset replaces the bad entry in the box
  });
});
