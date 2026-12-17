// @vitest-environment jsdom
// Task #709 (Chinmay Jain, 13 Dec 2026): "remove it from analyse a company section and add it to the news section in the menu". News sentiments
// (/timeline) is listed under Results, IPO & news, right after News & filings, everywhere the site lists its pages, and no longer under Analyse a company.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { HEADER_MENUS, MENU, headerHere, menuMatch } from "../lib/nav";
import { HUBS, TOOL_GROUPS, chipFor, tabFor } from "../lib/mobileNav";
import { PAGES, SECTIONS, findPages } from "../lib/navMenu";
import { NEWS_GROUP } from "./content";
import { SectionMenu } from "./TopBar";

afterEach(cleanup);
const group = (id: string) => MENU.find((g) => g.id === id)!;

describe("task #709: News sentiments sits in the News group of the menu", () => {
  it("the site map: in Results, IPO & news right after News & filings; not in Analyse a company", () => {
    const news = group("news").items.map((i) => i.to);
    expect(news.indexOf("/timeline")).toBe(news.indexOf("/news") + 1);
    expect(group("company").items.some((i) => i.to === "/timeline")).toBe(false);
    expect(MENU.flatMap((g) => g.items).filter((i) => i.to === "/timeline")).toHaveLength(1);   // listed once
    expect(group("news").items.find((i) => i.to === "/timeline")!.label).toBe("News sentiments");
  });
  it("the header: in Results & news (the footer's Markets and news column is built from it), not in Research; the page marks Results & news as where you are", () => {
    const rows = (id: string) => HEADER_MENUS.find((m) => m.id === id)!.cols.flat().flatMap((g) => g.items.map((i) => i.to));
    expect(rows("news")).toContain("/timeline");
    expect(rows("research")).not.toContain("/timeline");
    expect(headerHere("/timeline")).toEqual({ menu: "news", to: "/timeline" });
    expect(headerHere("/timeline/RELIANCE")).toEqual({ menu: "news", to: "/timeline" });
  });
  it("the side menu, its flyouts and Find a page: under the News section; the search still finds it by its old names", () => {
    expect(SECTIONS.find((s) => s.id === "news")!.pages.map((p) => p.to)).toContain("/timeline");
    expect(SECTIONS.find((s) => s.id === "company")!.pages.map((p) => p.to)).not.toContain("/timeline");
    expect(PAGES.find((p) => p.to === "/timeline")!.gid).toBe("news");
    expect(findPages("company timeline").map((p) => p.to)).toContain("/timeline");
    expect(menuMatch("sentiment", group("news").items.find((i) => i.to === "/timeline")!, group("news"))).toBe(true);
  });
  it("the phone app: the Markets tab's News chip lights on /timeline; the Tools list (Analyse a company) no longer lists it", () => {
    expect(chipFor("/timeline")!.chip.label).toBe("News");
    expect(chipFor("/timeline/RELIANCE")!.chip.label).toBe("News");
    expect(tabFor("/timeline")).toBe("markets");
    expect(HUBS.discover.find((c) => c.to === "/tools")!.also).not.toContain("/timeline");
    expect(TOOL_GROUPS.flatMap((g) => g.items).some((i) => i.to === "/timeline")).toBe(false);
  });
  it("the page's own switcher reads Results, IPO & news / News sentiments and lists the News group's pages, this one current", () => {
    render(<MemoryRouter><SectionMenu /></MemoryRouter>);
    const btn = screen.getByRole("button", { name: /Results, IPO & news.*News sentiments/ });
    expect(btn.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(btn);
    const items = screen.getAllByRole("menuitem");
    expect(items.map((a) => a.getAttribute("href"))).toEqual(NEWS_GROUP.items.map((i) => i.to));
    expect(items.map((a) => a.querySelector(".ns-menu__item-title")!.textContent)).toEqual(["Results", "Concall monitor", "IPO", "News & filings", "News sentiments", "News Journal"]);
    expect(items.find((a) => a.getAttribute("aria-current") === "page")!.getAttribute("href")).toBe("/timeline");
    expect(document.body.textContent).not.toMatch(/Analyse a company/);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryAllByRole("menuitem")).toHaveLength(0);   // Esc closes it
  });
});
