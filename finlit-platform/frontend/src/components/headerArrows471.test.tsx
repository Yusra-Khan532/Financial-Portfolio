// @vitest-environment jsdom
// Task #471 (the team, 28 Nov 2026: "remove these arrows from the header in home page"): the header menus (My portfolio, Research, Markets,
// Results & news, Funds, More) show their name only, with no down arrow, and each still opens its menu by mouse, keyboard and touch.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { MORE, SECTIONS } from "../lib/nav";
import { Menu } from "./Layout";

afterEach(cleanup);

function Bar() {
  const [open, setOpen] = useState<string | null>(null);
  return <MemoryRouter initialEntries={["/"]}><nav className="topnav">
    {[...SECTIONS, MORE].map((m) => <Menu key={m.id} m={m} open={open === m.id} setOpen={setOpen} path="/" />)}
  </nav></MemoryRouter>;
}

describe("task #471: no arrows on the header menus", () => {
  it("every header menu button is its name only, with no icon", () => {
    const { container } = render(<Bar />);
    const btns = [...container.querySelectorAll<HTMLButtonElement>(".topnav .ddb")];
    expect(btns.map((b) => b.textContent)).toEqual([...SECTIONS, MORE].map((m) => m.label));
    for (const b of btns) expect(b.querySelector("svg"), b.textContent!).toBeNull();
  });
  it("each menu still opens on a click (or tap) and closes on Escape, and says so to screen readers", () => {
    const { container } = render(<Bar />);
    for (const m of [...SECTIONS, MORE]) {
      const b = screen.getByRole("button", { name: m.label });
      expect(b.getAttribute("aria-haspopup")).toBe("true");
      fireEvent.click(b);
      expect(b.getAttribute("aria-expanded")).toBe("true");
      expect(b.parentElement!.querySelector(".ddm.open"), m.label).toBeTruthy();
      expect(container.querySelectorAll(".ddm.open")).toHaveLength(1);
      fireEvent.keyDown(b, { key: "Escape" });
      expect(b.getAttribute("aria-expanded")).toBe("false");
    }
  });
  it("leaves no styling behind for the removed arrow", () => {
    const tools = readFileSync(join(__dirname, "..", "styles", "tools.css"), "utf8");
    const luxe = readFileSync(join(__dirname, "..", "styles", "luxe.css"), "utf8");
    expect(tools).not.toMatch(/(^|[\s}])\.ddb svg/);
    expect(luxe).not.toMatch(/\.topnav \.ddb svg/);
  });
});
