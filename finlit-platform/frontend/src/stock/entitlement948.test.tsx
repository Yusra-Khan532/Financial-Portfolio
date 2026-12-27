// @vitest-environment jsdom
// Task #948: the page of a rights entitlement says what it is and links its company; no market value is shown for it (the server sends none, with the words).
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { CapValue, EntitlementNote } from "./Hero";

afterEach(cleanup);
const e = { symbol: "NATCOPHARM", company: "Natco Pharma", firstTraded: "2026-10-12", lastTraded: "2026-10-16", exDate: null };

describe("a rights entitlement", () => {
  it("says it is no company, names its dates and links the company", () => {
    const { container } = render(<MemoryRouter><EntitlementNote e={e} /></MemoryRouter>);
    expect(container.textContent).toMatch(/rights entitlement of Natco Pharma: a temporary right to buy new shares of the company in its rights issue, not a company\. FinLit holds closing prices of it from 12 Oct 2026 to 16 Oct 2026\.$/);
    expect(container.querySelector("a")!.getAttribute("href")).toBe("/stocks/NATCOPHARM");
  });
  it("links nothing when the company is not known, and shows no market value", () => {
    const { container } = render(<MemoryRouter><EntitlementNote e={{ ...e, symbol: null, firstTraded: null }} /><CapValue p={{ marketCapCr: null, marketCapNote: "A rights entitlement has no market value of its own." }} /></MemoryRouter>);
    expect(container.querySelector("a")).toBeNull();
    expect(container.textContent).toMatch(/Not available.*no market value of its own/);
  });
});
