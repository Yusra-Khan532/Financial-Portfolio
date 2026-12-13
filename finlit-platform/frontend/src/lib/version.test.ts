import { describe, expect, it, vi } from "vitest";
import { builtOn, fetchServerVersion, isCrawler, isStale, nextDelay, parseServerVersion, versionLine } from "./version";

describe("parseServerVersion", () => {
  it("accepts the build's file", () => expect(parseServerVersion({ version: "abc1234", builtAt: "2026-10-31T08:00:00Z" })).toEqual({ version: "abc1234", builtAt: "2026-10-31T08:00:00Z" }));
  it("rejects anything else", () => { for (const b of [null, "x", 5, {}, { version: 5 }, { version: "<html>" }, { version: "" }]) expect(parseServerVersion(b)).toBeNull(); });
});
describe("isStale", () => {
  it("is true only when versions differ", () => { expect(isStale("a1", { version: "b2", builtAt: "" })).toBe(true); expect(isStale("a1", { version: "a1", builtAt: "" })).toBe(false); });
  it("never nags a dev build or when the server answer is unknown", () => { expect(isStale("dev", { version: "b2", builtAt: "" })).toBe(false); expect(isStale("a1", null)).toBe(false); });
});
describe("nextDelay", () => {
  it("stays within +-20% of 5 minutes", () => { expect(nextDelay(() => 0)).toBe(240_000); expect(nextDelay(() => 1)).toBe(360_000); });
});
describe("fetchServerVersion", () => {
  const res = (ok: boolean, body: unknown) => ({ ok, json: async () => { if (body === "bad") throw new Error("not json"); return body; } }) as unknown as Response;
  it("bypasses caches and returns the version", async () => {
    const f = vi.fn().mockResolvedValue(res(true, { version: "x9", builtAt: "t" }));
    expect(await fetchServerVersion(f as unknown as typeof fetch, "/")).toEqual({ version: "x9", builtAt: "t" });
    expect(f.mock.calls[0][0]).toMatch(/^\/version\.json\?_=\d+$/); expect(f.mock.calls[0][1]).toMatchObject({ cache: "no-store" });
  });
  it("returns null on 404, HTML, or a network error", async () => {
    expect(await fetchServerVersion(vi.fn().mockResolvedValue(res(false, {})) as unknown as typeof fetch, "/")).toBeNull();
    expect(await fetchServerVersion(vi.fn().mockResolvedValue(res(true, "bad")) as unknown as typeof fetch, "/")).toBeNull();
    expect(await fetchServerVersion(vi.fn().mockRejectedValue(new TypeError("offline")) as unknown as typeof fetch, "/")).toBeNull();
  });
});
describe("footer line", () => {
  it("formats the build date", () => { expect(builtOn("2026-10-31T08:00:00Z")).toBe("31 Oct 2026"); expect(builtOn("nope")).toBe(""); });
  it("reads like the support line", () => { expect(versionLine("abc1234", "2026-10-31T08:00:00Z")).toBe("Version abc1234 · Built 31 Oct 2026"); expect(versionLine("dev", "")).toBe("Version dev"); });
});

describe("isCrawler (task #681: crawlers never run the update check)", () => {
  it("knows the search and AI crawlers that draw pages", () => {
    for (const ua of [
      "Mozilla/5.0 (Linux; Android 6.0.1; Nexus 5X Build/MMB29P) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.6778.69 Mobile Safari/537.36 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
      "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/13.1.1 Safari/605.1.15 (Applebot/0.1; +http://www.apple.com/go/applebot)",
      "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm) Chrome/116.0.1938.76 Safari/537.36",
      "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.1; +https://openai.com/gptbot",
      "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot",
      "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)",
      "Mozilla/5.0 (compatible; YandexBot/3.0; +http://yandex.com/bots)",
      "Mozilla/5.0 (Linux; Android 11; moto g power (2022)) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36 Chrome-Lighthouse",
      "Mozilla/5.0 (compatible; Google-InspectionTool/1.0;)",
    ]) expect(isCrawler(ua), ua).toBe(true);
  });
  it("leaves people's browsers alone, a Cubot phone included", () => {
    for (const ua of [
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1",
      "Mozilla/5.0 (Linux; Android 13; CUBOT KINGKONG 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
      "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:133.0) Gecko/20100101 Firefox/133.0",
      "",
    ]) expect(isCrawler(ua), ua).toBe(false);
  });
});
