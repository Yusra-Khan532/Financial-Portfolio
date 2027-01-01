// @vitest-environment jsdom
// Task #549 (6 Dec 2026, the team's picture of the home page footer): "add these buttons at the bottom", Follow on LinkedIn and Follow on Instagram,
// with the links the team gave: linkedin.com/company/finlitventures and instagram.com/finlit.ventures (kept without the admin-only "viewAsMember" view
// and the share-tracking part, which are for the team's own browser, not for visitors).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { SocialFollow } from "./SocialFollow";

const layout = readFileSync(join(__dirname, "Layout.tsx"), "utf8");
const css = readFileSync(join(__dirname, "../styles/social-follow.css"), "utf8");
const mobile = readFileSync(join(__dirname, "../styles/mobile-app.css"), "utf8");
const main = readFileSync(join(__dirname, "../main.tsx"), "utf8");

afterEach(cleanup);

describe("task #549: Follow on LinkedIn and Follow on Instagram at the bottom of every page", () => {
  it("draws the two buttons with the team's profiles, each opening in a new tab", () => {
    render(<SocialFollow />);
    // task #671 (WCAG 2.5.3, label in name): the name starts with the visible words, so a voice user saying "Follow on LinkedIn" reaches it
    const li = screen.getByRole("link", { name: /^Follow on LinkedIn: FinLit Ventures \(opens in a new tab\)$/ });
    const ig = screen.getByRole("link", { name: /^Follow on Instagram: FinLit Ventures \(opens in a new tab\)$/ });
    expect(li.getAttribute("href")).toBe("https://www.linkedin.com/company/finlitventures/");
    expect(ig.getAttribute("href")).toBe("https://www.instagram.com/finlit.ventures/");
    for (const a of [li, ig]) {
      expect(a.getAttribute("target")).toBe("_blank");
      expect(a.getAttribute("rel")).toBe("noopener noreferrer");
      expect(a.querySelectorAll("svg").length).toBe(2);   // the network's mark and the "opens elsewhere" arrow, as in the picture
    }
    expect(li.textContent).toBe("Follow on LinkedIn");
    expect(ig.textContent).toBe("Follow on Instagram");
  });

  it("the Instagram mark's gradient has its own id each time, so two copies on one page both draw", () => {
    const { container } = render(<><SocialFollow /><SocialFollow phone /></>);
    const ids = [...container.querySelectorAll("radialGradient")].map((g) => g.id);
    expect(ids.length).toBe(2);
    expect(new Set(ids).size).toBe(2);
    for (const id of ids) expect(container.querySelector(`rect[fill="url(#${id})"]`)).not.toBeNull();
  });

  it("is in every footer: the home page's (right of the logo, links under the rule), every other page's, and both phone footers", () => {
    expect(layout).toMatch(/<div className="fslim">[\s\S]*?<h2>Research for Indian stocks and mutual funds<\/h2><\/div>\s*<SocialFollow \/>\s*<\/div>\s*<div className="fslim-nav">/);
    expect(layout).toMatch(/\{COMPANY\.email\}<\/a><SocialFollow \/><\/div>/);
    expect(layout).toMatch(/<PhoneFootLinks landing \/>\s*<SocialFollow phone \/>/);
    expect(layout.match(/<SocialFollow phone \/>/g)?.length).toBe(2);   // task #660 (P20): the other pages' phone footer has the six closed headings in place of the second list of links
    expect(layout).not.toMatch(/>LinkedIn<\/a>/);   // the plain text link it replaces
  });

  it("the desktop footer's pieces stay hidden on a phone, where the smaller pair shows instead; the stylesheet is loaded", () => {
    expect(mobile).toMatch(/:root:root footer\.band :is\(\.fcta, \.fcols, \.fslim, \.fslim-nav\) \{ display: none; \}/);
    expect(css).toMatch(/^\.fsoc-ph \{ display: none; \}/m);
    expect(css).toMatch(/@media \(max-width: 860px\) \{\s*\.fsoc\.fsoc-ph \{ display: flex;/);
    expect(css).toMatch(/min-height: 44px/);   // a full-size tap target on desktop (40px plus the gap on a phone, as the phone footer's links)
    expect(main).toMatch(/import "\.\/styles\/social-follow\.css";/);
  });
});

describe("task #549 upgrade: the Contact page names both profiles", () => {
  it("FinLit on LinkedIn and FinLit on Instagram, each in a new tab", () => {
    const contact = readFileSync(join(__dirname, "../pages/Contact.tsx"), "utf8");
    expect(contact).toMatch(/href=\{COMPANY\.linkedin\} target="_blank" rel="noopener noreferrer">FinLit on LinkedIn</);
    expect(contact).toMatch(/href=\{COMPANY\.instagram\} target="_blank" rel="noopener noreferrer">FinLit on Instagram</);
  });
});
