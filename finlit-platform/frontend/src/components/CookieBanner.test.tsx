// @vitest-environment jsdom
// Task #685: the cookie banner. Accept and Decline equally easy (same button, same size, side by side), remembered, open again from Cookie settings.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { CookieBanner, CookieSettingsLink } from "./CookieBanner";
import { consentChoice, resetAnalyticsForTest, setAnalyticsActiveForTest } from "../lib/analytics";

const view = () => render(<MemoryRouter><CookieBanner /><footer><CookieSettingsLink /></footer></MemoryRouter>);
const hostOf = (src: string) => { try { return new URL(src, location.href).hostname; } catch { return ""; } };
const gaScripts = () => Array.from(document.querySelectorAll("script")).filter((s) => s.src && hostOf(s.src) === "www.googletagmanager.com");

beforeEach(() => { resetAnalyticsForTest(); setAnalyticsActiveForTest(true); localStorage.clear(); gaScripts().forEach((s) => s.remove()); });
afterEach(() => { cleanup(); setAnalyticsActiveForTest(null); });

describe("CookieBanner", () => {
  it("asks on a first visit, with Accept and Decline as the same button side by side, and a link to the privacy notice", () => {
    view();
    const region = screen.getByRole("region", { name: "Cookie choice" });
    const accept = screen.getByRole("button", { name: "Accept" });
    const decline = screen.getByRole("button", { name: "Decline" });
    expect(accept.className).toBe(decline.className);
    expect(accept.parentElement).toBe(decline.parentElement);
    expect(region.textContent).toContain("Nothing is sent to Google unless you choose Accept");
    expect(screen.getByRole("link", { name: "Privacy notice" }).getAttribute("href")).toBe("/legal/privacy#google-analytics");
    // task #918: the words, the link, then the buttons, in this order; on a phone all three are items of one wrapping line, never placed over each other
    expect(region.querySelector(".ck-text > p + a")!.textContent).toBe("Privacy notice");
    const css = readFileSync(resolve(__dirname, "../styles/cookie.css"), "utf8");
    expect(css).not.toMatch(/position: absolute/);
    expect(css).toMatch(/\.ck-in \{ flex-wrap: wrap;/);
    expect(gaScripts()).toHaveLength(0);
  });

  it("closes on Decline, loads nothing, and Cookie settings opens it again with the choice shown and the focus on it", () => {
    view();
    fireEvent.click(screen.getByRole("button", { name: "Decline" }));
    expect(screen.queryByRole("region", { name: "Cookie choice" })).toBeNull();
    expect(consentChoice()).toBe("declined");
    expect(gaScripts()).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Cookie settings" }));
    expect(screen.getByRole("region", { name: "Cookie choice" }).textContent).toContain("Your choice now: Declined.");
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Accept" }));
  });

  it("closes on Accept and loads Google Analytics", () => {
    view();
    act(() => { fireEvent.click(screen.getByRole("button", { name: "Accept" })); });
    expect(screen.queryByRole("region", { name: "Cookie choice" })).toBeNull();
    expect(gaScripts()).toHaveLength(1);
  });

  it("stays closed on the next visit once a choice is made", () => {
    view();
    fireEvent.click(screen.getByRole("button", { name: "Decline" }));
    cleanup(); resetAnalyticsForTest();
    view();
    expect(screen.queryByRole("region", { name: "Cookie choice" })).toBeNull();
  });

  it("shows nothing (no banner, no Cookie settings) where there is no Google Analytics: tests, the demo build, the dev server", () => {
    setAnalyticsActiveForTest(null);
    view();
    expect(screen.queryByRole("region", { name: "Cookie choice" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Cookie settings" })).toBeNull();
  });
});
