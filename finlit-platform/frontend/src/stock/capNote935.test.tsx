// @vitest-environment jsdom
// Task #935: the words beside a market value whose share count was settled from the company's filing.
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { CapValue } from "./Hero";

afterEach(cleanup);
const text = (p: Parameters<typeof CapValue>[0]["p"]) => render(<CapValue p={p} />).container.textContent;

describe("Market cap with a settled share count (task #935)", () => {
  it("says what the figure leaves out, and why there is none while it is checked", () => {
    expect(text({ marketCapCr: 3638.93, marketCapNote: "Share price x 2,46,90,797 fully paid shares; without 1,02,87,832 partly paid rights shares." }))
      .toMatch(/3,639.*without 1,02,87,832 partly paid rights shares\.$/);
    expect(text({ marketCapCr: null, marketCapNote: "Not available, being checked: the share count is not settled." })).toBe("Not availableNot available, being checked: the share count is not settled.");
  });
  it("adds nothing for every other company", () => {
    expect(render(<CapValue p={{ marketCapCr: 5000 }} />).container.querySelector(".hx-capn")).toBeNull();
    expect(text({ marketCapCr: null })).toBe("Not reported");
  });
});
