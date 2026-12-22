// @vitest-environment jsdom
// Task #671 (launch pipeline L5, axe-core): the SIP calculator's two accessibility findings.
//   aria-valid-attr-value (critical): the "Change" link pointed aria-controls at #sipOpts, which exists only while "More options" is open.
//   scrollable-region-focusable (serious, phone width): the year-by-year table scrolls inside its box, and a keyboard could not reach it.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: () => undefined }) }));
import { SipCalculator } from "./SipCalculator";

const page = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={["/sip-calculator"]}><SipCalculator /></MemoryRouter>
  </QueryClientProvider>);
afterEach(cleanup);

describe("task #671: SIP calculator accessibility", () => {
  it("the Change link names #sipOpts only while it exists, and says whether it is open", () => {
    page();
    const change = screen.getByRole("button", { name: "Change" });
    expect(document.getElementById("sipOpts")).toBeNull();
    expect(change.hasAttribute("aria-controls")).toBe(false);
    expect(change.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(change);
    expect(document.getElementById("sipOpts")).not.toBeNull();
    expect(change.getAttribute("aria-controls")).toBe("sipOpts");
    expect(change.getAttribute("aria-expanded")).toBe("true");
  });

  it("the year-by-year table's scroll box is a named region a keyboard can reach", () => {
    page();
    const box = screen.getByRole("region", { name: "Year-by-year table" });
    expect(box.classList.contains("sip-tw")).toBe(true);
    expect(box.getAttribute("tabindex")).toBe("0");
    expect(box.querySelector("table")).not.toBeNull();
  });
});
