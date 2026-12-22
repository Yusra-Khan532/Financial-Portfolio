// @vitest-environment jsdom
// Task #685: Google Analytics only after Accept. Nothing from Google before a choice or after Decline; Consent Mode starts denied; the page
// address reaches Google without its query string; the sign-in, account-email, admin and member pages send nothing; a choice is remembered.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  GA_ID, GA_SCRIPT, HELD, choose, cleanUrl, consentChoice, isHeld, notePage, openCookieSettings, resetAnalyticsForTest, setAnalyticsActiveForTest,
  startAnalytics, useConsent,
} from "./analytics";
import { saveUi } from "./persist";

type W = Window & { dataLayer?: IArguments[] } & Record<string, unknown>;
const w = () => window as unknown as W;
const KILL = `ga-disable-${GA_ID}`;
const calls = () => (w().dataLayer || []).map((a) => Array.from(a));
const pageViews = () => calls().filter((c) => c[0] === "event" && c[1] === "page_view").map((c) => c[2] as Record<string, string>);
const hostOf = (src: string) => { try { return new URL(src, location.href).hostname; } catch { return ""; } };
const gaScripts = () => Array.from(document.querySelectorAll("script")).filter((s) => s.src && hostOf(s.src) === "www.googletagmanager.com");

beforeEach(() => {
  resetAnalyticsForTest();
  setAnalyticsActiveForTest(true);
  localStorage.clear();
  delete w().dataLayer;
  delete w()[KILL];
  gaScripts().forEach((s) => s.remove());
  history.replaceState(null, "", "/");
  Object.defineProperty(navigator, "globalPrivacyControl", { configurable: true, value: undefined });
  Object.defineProperty(document, "referrer", { configurable: true, get: () => "" });
});
afterEach(() => { vi.useRealTimers(); setAnalyticsActiveForTest(null); });

describe("before a choice", () => {
  it("loads nothing from Google and opens the banner", () => {
    expect(consentChoice()).toBeNull();
    notePage(location.href, true);
    expect(gaScripts()).toHaveLength(0);
    expect(w().dataLayer).toBeUndefined();
  });

  it("starts nothing in tests, the demo build or on the dev server (not the live site)", () => {
    setAnalyticsActiveForTest(null);   // the test run itself: not a production build
    choose("accepted");
    expect(gaScripts()).toHaveLength(0);
    expect(w().dataLayer).toBeUndefined();
  });
});

describe("Accept", () => {
  it("sets Consent Mode to denied first, grants analytics storage only, and loads the one Google Analytics script", () => {
    history.replaceState(null, "", "/stocks/TCS?tab=peers&utm_source=newsletter#notes");
    choose("accepted");
    const c = calls();
    const iDefault = c.findIndex((x) => x[0] === "consent" && x[1] === "default");
    const iUpdate = c.findIndex((x) => x[0] === "consent" && x[1] === "update");
    const iConfig = c.findIndex((x) => x[0] === "config");
    expect(c[iDefault][2]).toEqual({ ad_storage: "denied", ad_user_data: "denied", ad_personalization: "denied", analytics_storage: "denied" });
    expect(c[iUpdate][2]).toEqual({ analytics_storage: "granted" });
    expect(iDefault).toBeLessThan(iUpdate);
    expect(iUpdate).toBeLessThan(iConfig);
    expect(c[iConfig][1]).toBe(GA_ID);
    expect(c[iConfig][2]).toMatchObject({ send_page_view: false, allow_google_signals: false, allow_ad_personalization_signals: false });
    // and as a "set" before config, which is the form this Google tag obeys (inside config alone it still sent a page view)
    expect(c.findIndex((x) => x[0] === "set" && x[1] === "send_page_view" && x[2] === false)).toBeLessThan(iConfig);
    expect(gaScripts().map((s) => s.src)).toEqual([GA_SCRIPT]);
    expect(GA_SCRIPT).toBe("https://www.googletagmanager.com/gtag/js?id=G-5LBVRHGNM0");
    // the page the visitor is on is counted at once, without its query string (the campaign tag stays) or #part
    expect(pageViews()).toEqual([expect.objectContaining({ page_location: `${location.origin}/stocks/TCS?utm_source=newsletter` })]);
    expect(JSON.stringify(calls())).not.toMatch(/tab=peers|#notes|user_id|email/);
    expect(w()[KILL]).toBe(false);
    expect(JSON.parse(localStorage.getItem("finlit:ui:consent-analytics") || "{}")).toMatchObject({ v: 1, data: { choice: "accepted" } });
  });

  it("loads the script once however often it is started", () => {
    choose("accepted"); startAnalytics(); startAnalytics();
    expect(gaScripts()).toHaveLength(1);
  });

  it("sends each new page a moment later (once its title is set), and not again when only the query string changes", () => {
    vi.useFakeTimers();
    choose("accepted");
    history.pushState(null, "", "/screener?pe=10");
    notePage(location.href);
    expect(pageViews()).toHaveLength(1);           // not yet: the page is still setting its title
    document.title = "Stock screener · FinLit";
    vi.advanceTimersByTime(1000);
    expect(pageViews()).toHaveLength(2);
    expect(pageViews()[1]).toEqual({ page_location: `${location.origin}/screener`, page_referrer: `${location.origin}/`, page_title: "Stock screener · FinLit" });
    history.pushState(null, "", "/screener?pe=12");
    notePage(location.href); vi.advanceTimersByTime(1000);
    expect(pageViews()).toHaveLength(2);
  });

  // Task #692: the founder's live test of 13 Dec 2026 (P8 part 2) saw every page after the first recorded under the previous page's title: a lazily
  // loaded page sets its title after its code arrives, later than the 1 s the page view used to wait.
  it("waits for a page that sets its title late (its code still loading) and sends it with its own title, not the previous page's", () => {
    vi.useFakeTimers();
    document.title = "Investing glossary · FinLit";
    choose("accepted");
    expect(pageViews()[0].page_title).toBe("Investing glossary · FinLit");
    history.pushState(null, "", "/screener");
    notePage(location.href);
    vi.advanceTimersByTime(3000);                  // the screener's code is still on its way: the title is still the glossary's
    expect(pageViews()).toHaveLength(1);
    document.title = "Stock screener · FinLit";
    vi.advanceTimersByTime(700);
    expect(pageViews()).toHaveLength(1);           // the title has to hold a moment
    vi.advanceTimersByTime(200);
    expect(pageViews()).toHaveLength(2);
    expect(pageViews()[1].page_title).toBe("Stock screener · FinLit");
    history.pushState(null, "", "/about");
    notePage(location.href);
    document.title = "About · FinLit";
    vi.advanceTimersByTime(1000);
    expect(pageViews().map((p) => [p.page_location, p.page_title])).toEqual([
      [`${location.origin}/`, "Investing glossary · FinLit"], [`${location.origin}/screener`, "Stock screener · FinLit"], [`${location.origin}/about`, "About · FinLit"]]);
  });

  it("on the first page, waits for the page's own title rather than the crawler title it arrived with", () => {
    vi.useFakeTimers();
    history.replaceState(null, "", "/about");
    document.title = "About FinLit Ventures: Who We Are and Why | FinLit";   // the server's title for crawlers
    resetAnalyticsForTest(); setAnalyticsActiveForTest(true);
    saveUi("consent-analytics", 1, { choice: "accepted", at: new Date().toISOString().slice(0, 10) });
    startAnalytics();
    notePage(location.href);                       // a visit that accepted earlier: the layout notes the first page
    vi.advanceTimersByTime(2000);
    expect(pageViews()).toHaveLength(0);
    document.title = "About · FinLit";
    vi.advanceTimersByTime(1000);
    expect(pageViews()).toEqual([{ page_location: `${location.origin}/about`, page_referrer: "", page_title: "About · FinLit" }]);
  });

  it("sends the title the page settles on when it changes twice (a name that arrives with the data)", () => {
    vi.useFakeTimers();
    document.title = "Home · FinLit";
    choose("accepted");
    history.pushState(null, "", "/funds/119551/similar");
    notePage(location.href);
    document.title = "All plans and similar funds · FinLit";
    vi.advanceTimersByTime(500);
    document.title = "All plans and similar funds: Example Bluechip Fund · FinLit";
    vi.advanceTimersByTime(1000);
    expect(pageViews()).toHaveLength(2);
    expect(pageViews()[1].page_title).toBe("All plans and similar funds: Example Bluechip Fund · FinLit");
  });

  it("never loses a page view: a page that keeps the same title is sent after 5 s, and leaving or moving on sends at once", () => {
    vi.useFakeTimers();
    document.title = "Compare companies · FinLit";
    choose("accepted");
    history.pushState(null, "", "/compare/TCS-INFY");
    notePage(location.href);
    vi.advanceTimersByTime(4900);
    expect(pageViews()).toHaveLength(1);
    vi.advanceTimersByTime(100);
    expect(pageViews()).toHaveLength(2);
    expect(pageViews()[1]).toMatchObject({ page_location: `${location.origin}/compare/TCS-INFY`, page_title: "Compare companies · FinLit" });
    history.pushState(null, "", "/sectors");
    notePage(location.href);
    history.pushState(null, "", "/ipo");
    notePage(location.href);                       // moved on before /sectors set its title: /sectors is still sent
    dispatchEvent(new Event("pagehide"));          // and the visitor leaves: /ipo is sent too
    expect(pageViews().map((p) => p.page_location)).toEqual([`${location.origin}/`, `${location.origin}/compare/TCS-INFY`, `${location.origin}/sectors`, `${location.origin}/ipo`]);
    vi.advanceTimersByTime(6000);
    expect(pageViews()).toHaveLength(4);           // nothing twice
  });

  it("cuts the previous page's query string too (a same-site referrer can carry a one-time token)", () => {
    Object.defineProperty(document, "referrer", { configurable: true, get: () => `${location.origin}/reset-password?token=abc&email=someone%40example.com` });
    choose("accepted");
    expect(pageViews()[0].page_referrer).toBe(`${location.origin}/reset-password`);
    expect(JSON.stringify(calls())).not.toMatch(/token=|example\.com/);
  });
});

describe("pages where Google Analytics sends nothing", () => {
  it("lists the sign-in, account-email, admin and member pages", () => {
    for (const p of ["/login", "/reset-password", "/forgot-password", "/verify-email", "/unsubscribe", "/admin", "/admin/feedback", "/account/alerts",
      "/dashboard", "/watchlist", "/holdings", "/my-investments", "/world/alerts", "/brief", "/Login/"]) expect(isHeld(p), p).toBe(true);
    for (const p of ["/", "/stocks/TCS", "/portfolio", "/world", "/world/gauges", "/briefing", "/logins", "/accounting", "/legal/privacy"]) expect(isHeld(p), p).toBe(false);
    expect(HELD).toContain("reset-password");
  });

  it("switches Google Analytics off as the address changes to one of them (before the page's own code runs), and on again after", () => {
    vi.useFakeTimers();
    document.title = "Home · FinLit";
    choose("accepted");
    // the router's own call, as on "Forgot your password?" (the address carries the email): the switch is on straight after the change itself,
    // before notePage, so whatever Google Analytics does on a change of address is dropped
    history.pushState(null, "", "/forgot-password?email=someone%40example.com");
    expect(w()[KILL]).toBe(true);
    notePage(location.href); vi.advanceTimersByTime(2000);
    expect(pageViews()).toHaveLength(1);           // only the first page
    expect(JSON.stringify(calls())).not.toContain("someone");
    history.pushState(null, "", "/glossary");
    notePage(location.href); document.title = "Investing glossary · FinLit"; vi.advanceTimersByTime(1000);   // the page sets its title (task #692)
    expect(w()[KILL]).toBe(false);
    expect(pageViews().map((p) => p.page_location)).toEqual([`${location.origin}/`, `${location.origin}/glossary`]);
    history.replaceState(null, "", "/admin/feedback");
    expect(w()[KILL]).toBe(true);
  });

  it("does not even load Google Analytics while the first page is one of them, and loads it at the next page", () => {
    history.replaceState(null, "", "/reset-password?token=abc");
    choose("accepted");
    expect(w()[KILL]).toBe(true);
    expect(gaScripts()).toHaveLength(0);
    expect(w().dataLayer).toBeUndefined();          // Google never sees this address, not even as the page it started on
    history.pushState(null, "", "/login");
    notePage(location.href, true);
    expect(gaScripts()).toHaveLength(0);
    history.pushState(null, "", "/glossary");
    notePage(location.href, true);
    expect(gaScripts()).toHaveLength(1);
    expect(pageViews().map((p) => p.page_location)).toEqual([`${location.origin}/glossary`]);
    expect(JSON.stringify(calls())).not.toMatch(/token|reset-password|login/);
  });
});

describe("when Google's own history tracking is on (a setting of the web stream)", () => {
  it("switches Google Analytics off for the rest of the page load as soon as the script wraps the history, and puts the page's own back", () => {
    vi.useFakeTimers();
    choose("accepted");                              // the first page view goes, with its clean address
    const ours = history.pushState;
    const seen: string[] = [];
    // what gtag.js does when the setting is on: wrap pushState and report every change of address (measured with the stream's script)
    history.pushState = function (this: History, ...a: Parameters<History["pushState"]>) { ours.apply(this, a); seen.push(location.href); };
    history.pushState(null, "", "/forgot-password?email=someone%40example.com");   // the router's call goes through Google's wrapper first
    expect(w()[KILL]).toBe(true);                   // set inside the call, before the wrapper could report it
    expect(history.pushState).toBe(ours);           // and Google's wrapper is out of the way from then on
    history.pushState(null, "", "/glossary");
    notePage(location.href); vi.advanceTimersByTime(2000);
    expect(seen).toHaveLength(1);
    expect(w()[KILL]).toBe(true);                   // stays off: Google would send the previous address as the referrer
    expect(pageViews()).toHaveLength(1);
  });
});

describe("Decline", () => {
  it("loads nothing, and remembers the choice", () => {
    choose("declined");
    expect(gaScripts()).toHaveLength(0);
    expect(w().dataLayer).toBeUndefined();
    resetAnalyticsForTest();
    expect(consentChoice()).toBe("declined");
  });

  it("after Accept: switches Google Analytics off, sets consent back to denied and removes its cookies", () => {
    choose("accepted");
    document.cookie = "_ga=GA1.1.111.222; path=/";
    document.cookie = "_ga_5LBVRHGNM0=GS1.1.333; path=/";
    document.cookie = "finlit_other=keep; path=/";
    choose("declined");
    expect(w()[KILL]).toBe(true);
    expect(calls().at(-1)).toEqual(["consent", "update", { analytics_storage: "denied" }]);
    expect(document.cookie).not.toMatch(/_ga/);
    expect(document.cookie).toContain("finlit_other=keep");
    const before = pageViews().length;
    history.pushState(null, "", "/glossary"); notePage(location.href, true);
    expect(pageViews()).toHaveLength(before);
    choose("accepted");                              // and back on, without a second script
    expect(w()[KILL]).toBe(false);
    expect(gaScripts()).toHaveLength(1);
    document.cookie = "finlit_other=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";
  });
});

describe("the remembered choice", () => {
  it("is kept for a year, then the banner asks again", () => {
    saveUi("consent-analytics", 1, { choice: "accepted", at: new Date(Date.now() - 200 * 86_400_000).toISOString().slice(0, 10) });
    resetAnalyticsForTest();
    expect(consentChoice()).toBe("accepted");
    saveUi("consent-analytics", 1, { choice: "accepted", at: new Date(Date.now() - 400 * 86_400_000).toISOString().slice(0, 10) });
    resetAnalyticsForTest();
    expect(consentChoice()).toBeNull();
    expect(localStorage.getItem("finlit:ui:consent-analytics")).toBeNull();
  });

  it("ignores anything that is not a valid choice", () => {
    localStorage.setItem("finlit:ui:consent-analytics", JSON.stringify({ v: 1, data: { choice: "yes please", at: "2026-12-13" } }));
    expect(consentChoice()).toBeNull();
  });

  it("treats Global Privacy Control as Decline until the visitor chooses otherwise", () => {
    Object.defineProperty(navigator, "globalPrivacyControl", { configurable: true, value: true });
    expect(consentChoice()).toBe("declined");
    choose("accepted");
    resetAnalyticsForTest();
    expect(consentChoice()).toBe("accepted");
  });

  it("Cookie settings opens the banner again", () => {
    choose("declined");
    openCookieSettings();
    expect(useConsent).toBeTypeOf("function");
    expect(consentChoice()).toBe("declined");
  });
});

describe("cleanUrl", () => {
  it("keeps the address and the utm_ campaign tags only", () => {
    expect(cleanUrl("https://finlitventures.com/ipo?view=deals&client=x&utm_campaign=launch&utm_medium=email#top"))
      .toBe("https://finlitventures.com/ipo?utm_medium=email&utm_campaign=launch");   // in the utm_ order
    expect(cleanUrl("https://finlitventures.com/")).toBe("https://finlitventures.com/");
    expect(cleanUrl("")).toBe("");
    expect(cleanUrl("javascript:alert(1)")).toBe("");
  });
});
