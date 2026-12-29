// @vitest-environment jsdom
// Task #671 part 8: on the Learn hub's industry map a macro-sector's line held its link inside a <summary> (a control inside a control). The line is
// now the link and a button side by side; the button opens and shuts the card, and filters still open every card. The figures are the demo's saved hub.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import saved from "../../public/demo/learn-hub.json";
import { HubView } from "./LearnHub";
import type { Hub } from "./learnApi";

const hub = saved as unknown as Hub;
let phone = false;
beforeEach(() => { vi.stubGlobal("matchMedia", (q: string) => ({ matches: phone && q.includes("max-width"), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); phone = false; });
const show = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><HubView h={hub} /></MemoryRouter></QueryClientProvider>).container;
const first = hub.macros[0];
const toggle = () => screen.getByRole("button", { name: `${first.companies} companies in ${first.name}` });
const box = () => document.getElementById(toggle().getAttribute("aria-controls")!)!;

it("no link or button sits inside a summary or a button, anywhere on the hub", () => {
  const c = show();
  expect(c.querySelectorAll(".kh-mc")).toHaveLength(hub.macros.length);
  expect(c.querySelectorAll("summary a, summary button, button a, button button, a button, a a")).toHaveLength(0);
});

it("the button's name holds its visible words and says which macro-sector it opens", () => {
  show();
  expect(toggle().getAttribute("aria-label")).toContain(toggle().textContent!);
});

it("a wide screen starts open and the button shuts the card; the browser's find-in-page can still open it", () => {
  show();
  expect(toggle().getAttribute("aria-expanded")).toBe("true");
  expect(box().hasAttribute("hidden")).toBe(false);
  fireEvent.click(toggle());
  expect(toggle().getAttribute("aria-expanded")).toBe("false");
  expect(box().getAttribute("hidden")).toBe("until-found");
  fireEvent(box(), new Event("beforematch"));
  expect(toggle().getAttribute("aria-expanded")).toBe("true");
});

it("a phone starts shut; a filter opens every card and clearing it shuts them again", () => {
  phone = true;
  show();
  expect(toggle().getAttribute("aria-expanded")).toBe("false");
  fireEvent.click(screen.getByRole("button", { name: "20+ companies" }));
  expect(document.querySelectorAll('.kh-mtog[aria-expanded="false"]')).toHaveLength(0);
  fireEvent.click(screen.getByRole("button", { name: "20+ companies" }));
  expect(document.querySelectorAll('.kh-mtog[aria-expanded="true"]')).toHaveLength(0);
});

it("the day's change chip by the price has a light tint in both themes, so its green and red figures read at 4.5:1 or more", () => {
  const css = readFileSync("src/styles/report216.css", "utf8");
  for (const [theme, tint] of [["dark", 8], ["light", 5]]) expect(css).toContain(`:root[data-theme="${theme}"] .hx-d .hxd-px .chip { background: color-mix(in srgb, currentColor ${tint}%, transparent); }`);
});

it("the alert button's name starts with its visible words; the small bell without words keeps its own", () => {
  const src = readFileSync("src/components/AlertComposer.tsx", "utf8");
  expect(src).toContain("aria-label={label ? `${label} for ${symbol}` : `Create an alert for ${symbol}`}");
});
