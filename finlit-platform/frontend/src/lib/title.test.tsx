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

describe("a title the server writes with the page's data (a fund's page, task #922)", () => {
  it("is the whole tab title after an in-app navigation; the visit figures keep the page's own name", async () => {
    await load("/funds", "/funds");
    const { useDocTitle, pageTitle } = await import("./title");
    const Page = ({ whole }: { whole?: string }) => { useDocTitle("HSBC Midcap Fund", undefined, whole); return null; };
    window.history.pushState(null, "", "/funds/151034");
    const { rerender } = render(<Page />);
    expect([document.title, pageTitle()]).toEqual(["HSBC Midcap Fund · FinLit", "HSBC Midcap Fund · FinLit"]);
    rerender(<Page whole="HSBC Midcap Fund Regular Growth NAV and Returns | FinLit" />);
    expect(document.title).toBe("HSBC Midcap Fund Regular Growth NAV and Returns | FinLit");
    expect(pageTitle()).toBe("HSBC Midcap Fund · FinLit");
  });
});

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

/** The page as the server sends it with its own text, as Google first reads it. */
async function loadServed(bar: string, sent: string | null = bar) {
  document.head.innerHTML = `<title>Words for search | FinLit</title><meta name="description" content="Served words">` + (sent ? `<link rel="canonical" href="${HOST}${sent}">` : "");
  document.body.innerHTML = '<div id="root"><main data-seo="1"><h1>x</h1></main></div>';
  window.history.replaceState(null, "", bar);
  vi.resetModules();
  const lib = await import("./title");
  document.body.innerHTML = '<div id="root"></div>';      // the app replaces the server's copy on start
  return { ...lib, Page: ({ title, words }: { title: string; words?: string }) => { lib.useDocTitle(title, words); return null; } };
}
const words = () => document.querySelector<HTMLMetaElement>('meta[name="description"]')?.content;

describe("the title and description the server sent", () => {
  afterEach(() => { document.body.innerHTML = ""; });

  it.each([["/", "/"], ["/stocks/tcs", "/stocks/TCS"], ["/stocks/M&M", "/stocks/M&M"], ["/stocks/M%26M", "/stocks/M&M"], ["/stocks/TCS?tab=peers", "/stocks/TCS"]])("%s keeps them, also once its figures are in", async (bar, sent) => {
    const { Page, pageTitle } = await loadServed(bar, sent);
    const { rerender } = render(<Page title="One" words="App words" />);
    expect([document.title, words(), pageTitle()]).toEqual(["Words for search | FinLit", "Served words", "One · FinLit"]);
    rerender(<Page title="Two" words="More app words" />);
    expect([document.title, words(), pageTitle()]).toEqual(["Words for search | FinLit", "Served words", "Two · FinLit"]);
  });

  it("gives the next page its own, and the first page the server's again", async () => {
    const { Page, pageTitle } = await loadServed("/stocks/TCS");
    const { rerender } = render(<Page title="TCS" words="App words" />);
    window.history.pushState(null, "", "/stocks/INFY");
    rerender(<Page title="INFY" words="Infosys words" />);
    expect([document.title, words(), pageTitle()]).toEqual(["INFY · FinLit", "Infosys words", "INFY · FinLit"]);
    window.history.pushState(null, "", "/stocks/TCS");
    rerender(<Page title="TCS" words="App words" />);
    expect([document.title, words()]).toEqual(["Words for search | FinLit", "Served words"]);
  });

  it.each([["another address's page (offline)", "/stocks/TCS"], ["a page sent without a canonical address", null]])("never keeps %s", async (_what, sent) => {
    const { Page, servedTitle } = await loadServed("/funds/119551", sent);
    render(<Page title="A fund" words="Fund words" />);
    expect([document.title, words(), servedTitle()]).toEqual(["A fund · FinLit", "Fund words", null]);
  });
});
