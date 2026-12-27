// Coordinator, 27 Dec 2026 (the ROCE change-over): "High return on equity" is return on equity alone, on both screeners, as its name promises.
import { describe, expect, it } from "vitest";
import { READY as PRO_READY } from "./proscreen";
import { QUICK as READY } from "./screener";

describe("High return on equity", () => {
  it("is one range, ROE above 15%, with the same sentence on both screeners", () => {
    const pro = PRO_READY.find((x) => x.id === "roe")!;
    const basic = READY.find((x) => x.id === "roe")!;
    expect(pro.says).toBe("Return on equity above 15%.");
    expect(basic.says).toBe("Return on equity above 15%.");
    expect(JSON.stringify(pro.state)).not.toContain("roce");
    expect(JSON.stringify(basic.state)).not.toContain("roce");
  });
});
