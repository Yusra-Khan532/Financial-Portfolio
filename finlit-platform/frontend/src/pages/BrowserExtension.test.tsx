// @vitest-environment jsdom
// The FinLit extension is on the Chrome Web Store (22 Nov 2026): every "get it" button opens the store listing, where one click installs it, and the manual
// install (download the ZIP, unzip, Developer mode, Load unpacked) is gone from the page.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EXTENSION, extensionOutdated, installTarget } from "../lib/extension";

vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title }: { title: string }) => <h1>{title}</h1> }));
import { BrowserExtensionPage } from "./BrowserExtension";

const CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
const EDGE = CHROME + " Edg/131.0.0.0";
const STORE = "https://chromewebstore.google.com/detail/kbhfebaigibcikomgkommpgfhgkmbkbo";

beforeEach(() => { vi.spyOn(navigator, "userAgent", "get").mockReturnValue(CHROME); });
afterEach(() => { cleanup(); vi.restoreAllMocks(); document.documentElement.removeAttribute("data-finlit-extension"); });

describe("the browser extension from the Chrome Web Store", () => {
  it("every button goes to the store listing, in Chrome and in Edge", () => {
    expect(EXTENSION.chromeStoreUrl).toBe(STORE);
    expect(installTarget(CHROME)).toEqual({ href: STORE, external: true, label: "Add to Chrome" });
    expect(installTarget(EDGE).href).toBe(STORE);
  });

  it("the page offers one click from the store and no manual install", () => {
    const { container } = render(<MemoryRouter><BrowserExtensionPage /></MemoryRouter>);
    const add = screen.getByRole("link", { name: /Add to Chrome/ });
    expect(add.getAttribute("href")).toBe(STORE);
    expect(add.getAttribute("target")).toBe("_blank");
    const text = container.textContent ?? "";
    for (const gone of ["Load unpacked", "Developer mode", "Download the ZIP", "Download the extension", "four steps", "unzip", "coming soon"]) expect(text).not.toContain(gone);
    expect(container.querySelector("a[download]")).toBeNull();
    expect(container.querySelector(".ext-steps")).toBeNull();
  });
});

// 27 Dec 2026: the store served 1.6.0 while the owner's browser still had 1.5.0; the page said "You're all set" and had no store button.
describe("an installed extension", () => {
  const show = (v: string) => { document.documentElement.setAttribute("data-finlit-extension", v); return render(<MemoryRouter><BrowserExtensionPage /></MemoryRouter>); };

  it("an older copy is told which version is available and how to get it", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", Object.assign(Object.create(navigator), { clipboard: { writeText } }));
    const { container } = show("1.5.0");
    expect(container.textContent).toContain(`Installed · Version 1.5.0 · ${EXTENSION.storeVersion} is available`);
    expect(screen.getByRole("heading", { name: `Update FinLit to version ${EXTENSION.storeVersion}` })).toBeTruthy();
    expect(container.textContent).not.toContain("You're all set");
    expect(container.querySelector(".ext-badge")?.classList.contains("upd")).toBe(false);   // .upd is the site's fixed "new version" pop-up: it threw the badge to the bottom of the screen
    expect(screen.getByRole("link", { name: /Open in Chrome Web Store/ }).getAttribute("href")).toBe(STORE);
    fireEvent.click(screen.getByRole("button", { name: /Copy the address/ }));
    expect(writeText).toHaveBeenCalledWith("chrome://extensions");
    expect(await screen.findByText("Copied")).toBeTruthy();
    vi.unstubAllGlobals();
  });

  it("the current version is all set and still has the store button", () => {
    const { container } = show(EXTENSION.storeVersion);
    expect(container.textContent).toContain("You're all set");
    expect(container.textContent).not.toContain("is available");
    expect(screen.getByRole("link", { name: /Open in Chrome Web Store/ }).getAttribute("href")).toBe(STORE);
  });

  it("versions are compared number by number, and an unreadable one is never called old", () => {
    expect(extensionOutdated("1.5.0", "1.6.0")).toBe(true);
    expect(extensionOutdated("1.9.0", "1.10.0")).toBe(true);
    expect(extensionOutdated("1.10.0", "1.9.0")).toBe(false);
    expect(extensionOutdated("1.6", "1.6.0")).toBe(false);
    expect(extensionOutdated("1.7.0", "1.6.0")).toBe(false);
    expect(extensionOutdated(null, "1.6.0")).toBe(false);
    expect(extensionOutdated("dev", "1.6.0")).toBe(false);
  });

  it("the store version is never ahead of the package in the repository", () => {
    expect(extensionOutdated(EXTENSION.version, EXTENSION.storeVersion)).toBe(false);
  });
});
