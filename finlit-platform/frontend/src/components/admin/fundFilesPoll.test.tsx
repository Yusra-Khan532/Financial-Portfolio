// @vitest-environment jsdom
// 27 Dec 2026 (the coordinator): a large fund-house file answers at once with "Being read" (Cloudflare ends a request after about 100 s); the card asks
// for the row every 5 s until it says how the read ended ("read" with the counts, "not read" with the reason) or that the read stopped.
import { afterEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ get: vi.fn(), send: vi.fn() }));
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: api.get, apiSend: api.send }));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ toast: () => {} }) }));
import { MAX_FAILED_CHECKS, NOT_CHECKED, POLL, untilRead } from "./FundFiles";

afterEach(() => { api.get.mockReset(); });
const head = { id: 7, why: "", houseTitle: "HDFC Mutual Fund", monthLabel: "November 2026", file: "HDFC MF Factsheet - November 2026.pdf" };

describe("a file being read", () => {
  it("is asked for every few seconds until it is read, then shows the counts", async () => {
    POLL.ms = 1;
    api.get.mockResolvedValueOnce({ ...head, status: "Being read" })
      .mockResolvedValueOnce({ ...head, status: "read", why: "Every portfolio in the file was matched to AMFI's list, checked and stored.", portfolios: 53, stored: 53 });
    const r = await untilRead({ ...head, status: "Being read" } as never);
    expect(api.get).toHaveBeenCalledTimes(2);
    expect(api.get).toHaveBeenCalledWith("/api/admin/fund-files/7");
    expect([r.status, r.portfolios, r.stored, r.rejected]).toEqual(["read", 53, 53, []]);
  });
  it("a read that stopped says so, with nothing missing for the table", async () => {
    POLL.ms = 1;
    api.get.mockResolvedValueOnce({ ...head, status: "stopped", why: "Reading stopped. Upload the file again." });
    const r = await untilRead({ ...head, status: "Being read" } as never);
    expect([r.status, r.why, r.stored, r.errors]).toEqual(["stopped", "Reading stopped. Upload the file again.", 0, []]);
  });
  it("a small file's answer is already the result: no asking again", async () => {
    const r = await untilRead({ ...head, status: "read", portfolios: 1, stored: 1 } as never);
    expect(api.get).not.toHaveBeenCalled();
    expect(r.stored).toBe(1);
  });
  it("two failed checks in a row are let pass, then the result shows", async () => {
    POLL.ms = 1;
    api.get.mockRejectedValueOnce(new Error("503")).mockRejectedValueOnce(new Error("network"))
      .mockResolvedValueOnce({ ...head, status: "read", portfolios: 53, stored: 53 });
    const r = await untilRead({ ...head, status: "Being read" } as never);
    expect(api.get).toHaveBeenCalledTimes(3);
    expect([r.status, r.stored]).toEqual(["read", 53]);
  });
  it("seven failed checks in a row: the card says it could not check, and that the file may still be being read", async () => {
    POLL.ms = 1;
    expect(MAX_FAILED_CHECKS).toBe(6);
    api.get.mockRejectedValue(new Error("503"));
    const r = await untilRead({ ...head, status: "Being read" } as never);
    expect(api.get).toHaveBeenCalledTimes(7);
    expect([r.status, r.why]).toEqual(["not checked", NOT_CHECKED]);
    expect(NOT_CHECKED).toBe("FinLit couldn't check on the file. It may still be being read: reload this page to see.");
  });
});
