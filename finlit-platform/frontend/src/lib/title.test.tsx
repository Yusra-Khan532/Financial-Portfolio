// @vitest-environment jsdom
// One address per page: the canonical address the server sends stays on the first load, and an in-app navigation sets the new page's one address.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render } from "@testing-library/react";

const HOST = "https://finlitventures.com";
const canonical = () => document.querySelector<HTMLLinkElement>('link[rel="canonical"]')?.getAttribute("href");

/** The page as the server sends it: `bar` is the address asked for, `sent` the canonical in its head (none on a page kept out of search). */
async function load(bar: string, sent?: string) {
  document.head.innerHTML = `<title>Served</title><meta name="description" content="Served words">` + (sent ? `<link rel="canonical" href="${HOST}${sent}">` : "");
  window.history.replaceState(null, "", bar);
  vi.resetModules();
  const { useDocTitle } = await import("./title");
  return function Page({ title }: { title: string }) { useDocTitle(title); return null; };
}

beforeEach(() => vi.resetModules());
afterEach(() => { cleanup(); document.head.innerHTML = ""; window.history.replaceState(null, "", "/"); });

describe("the canonical address", () => {
  it.each([["/stocks/tcs", "/stocks/TCS"], ["/stocks/TCS/", "/stocks/TCS"], ["/stocks/TCS?tab=peers", "/stocks/TCS"], ["/companies/A", "/companies/a"], ["/", "/"],
    ["/stocks/M&M", "/stocks/M&M"], ["/stocks/M%26M", "/stocks/M&M"], ["/some-page", "/its-own-canonical"]])("%s keeps the server's %s on the first load", async (bar, sent) => {
    const Page = await load(bar, sent);
    const { rerender } = render(<Page title="One" />);
    expect(document.title).toBe("One · FinLit");
    expect(canonical()).toBe(HOST + sent);
    rerender(<Page title="Two" />);                       // the title changes once the figures are in: the canonical does not
    expect(document.title).toBe("Two · FinLit");
    expect(canonical()).toBe(HOST + sent);
  });

  it("follows an in-app navigation to the new page's one address, and goes back to the server's own", async () => {
    const Page = await load("/stocks/tcs", "/stocks/TCS");
    const { rerender } = render(<Page title="TCS" />);
    for (const [bar, one] of [["/stocks/infy?tab=peers", "/stocks/INFY"], ["/etfs/niftybees/", "/etfs/NIFTYBEES"], ["/stocks/M%26MFIN", "/stocks/M&MFIN"], ["/glossary/pe-ratio/", "/glossary/pe-ratio"],
      ["/funds/119551", "/funds/119551"], ["/", "/"], ["/stocks/TCS", "/stocks/TCS"]]) {
      window.history.pushState(null, "", bar);
      rerender(<Page title={"At " + bar} />);
      expect(canonical()).toBe(HOST + one);
    }
  });

  it("adds none to a page the server sent without one", async () => {
    const Page = await load("/account");
    render(<Page title="Account" />);
    expect(canonical()).toBeUndefined();
  });

  it("writes one address whatever the slashes and case", async () => {
    const { oneAddress } = await import("./title");
    expect(["//stocks//tcs", "/stocks/bse:1/", "///", "/learn/fno-academy/delta/"].map(oneAddress)).toEqual(["/stocks/TCS", "/stocks/BSE:1", "/", "/learn/fno-academy/delta"]);
  });
});
