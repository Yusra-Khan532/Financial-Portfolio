// @vitest-environment jsdom
// Task #666 (23 Dec 2026): on a first visit the home page flashed up for 0.3 to 0.5 s before the opening logo played. The site's "content settles in"
// rule (styles/luxe.css, main > *) also caught the logo's cover, which then started see-through over the page.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { LandingMarkup } from "./r926/Landing926";
import { OpeningAnimation } from "./OpeningAnimation";
import { TOURS } from "../pages/Home";

const css = readFileSync(join(__dirname, "..", "styles", "luxe.css"), "utf8");
let sheet: HTMLStyleElement;
beforeEach(() => {
  sessionStorage.clear(); window.history.replaceState(null, "", "/?splash=1");   // task #926: the opening logo plays for ?splash=1 only
  sheet = document.createElement("style"); sheet.textContent = css; document.head.append(sheet);
});
afterEach(() => { cleanup(); sheet.remove(); sessionStorage.clear(); window.history.replaceState(null, "", "/"); });
const settles = (el: Element) => /luxe-in/.test(getComputedStyle(el).animation || getComputedStyle(el).animationName);

describe("the home page does not flash up before the opening logo (task #666)", () => {
  it("the logo's cover and the landing page under it are drawn at once, as the page renders them", () => {
    const { container } = render(<MemoryRouter><main><LandingMarkup tour={TOURS.light} /><OpeningAnimation /></main></MemoryRouter>);
    const cover = container.querySelector('main > [data-testid="opening-animation"]')!, page = container.querySelector("main > .hh")!;
    expect(cover).not.toBeNull(); expect(page).not.toBeNull();
    expect([settles(cover), settles(page)]).toEqual([false, false]);
  });

  it("every other page still settles in, and only as a direct part of the page", () => {
    const { container } = render(<><main><div id="a" /><section id="b" /></main><div className="gate"><div id="c" /></div><div className="wrap oc"><div id="d" /></div></>);
    for (const id of ["a", "b", "c", "d"]) expect(settles(container.querySelector("#" + id)!), id).toBe(true);
  });
});
