// @vitest-environment jsdom
// Task #660 01-ph4 (live check of 18 Dec 2026): a Dashboard line that keeps its cut carries its full words on hover. After #748's company-name rework
// (PR 1742) the small line under a name ("JUNIPER · Raising of funds through Qualified Institutions Pl…") had no title on it or above it.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render } from "@testing-library/react";
vi.mock("../../../lib/screener", async (orig) => ({ ...(await orig<typeof import("../../../lib/screener")>()), useUniverse: () => ({ data: { rows: [{ symbol: "JUNIPER", name: "Juniper Hotels Ltd" }] } }) }));
import { CoName } from "./CoName";

afterEach(cleanup);
const small = (el: React.ReactElement) => render(el).container.querySelector("small")!;

describe("task #660 01-ph4: CoName's small line", () => {
  it("carries the code and its words as a title when the words are plain text", () => {
    const s = small(<CoName sym="JUNIPER" line="Raising of funds through Qualified Institutions Placement" lineClass="fd-n2" />);
    expect(s.textContent).toBe("JUNIPER · Raising of funds through Qualified Institutions Placement");
    expect(s.getAttribute("title")).toBe(s.textContent);
    expect(s.className).toBe("fd-n2");
  });
  it("the code alone is its own title; a line of elements gets none (its parts carry their own)", () => {
    expect(small(<CoName sym="JUNIPER" />).getAttribute("title")).toBe("JUNIPER");
    cleanup();
    expect(small(<CoName sym="JUNIPER" line={<span>₹2 a share</span>} />).hasAttribute("title")).toBe(false);
  });
  it("the bold name keeps the full name on hover", () => {
    const { container } = render(<CoName sym="JUNIPER" line="x" />);
    expect(container.querySelector("b")!.getAttribute("title")).toBe("Juniper Hotels Ltd");
  });
});
