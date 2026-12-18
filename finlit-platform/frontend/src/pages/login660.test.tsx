// @vitest-environment jsdom
// Task #660 (part V): sign-up says what is wrong when a field is left with a wrong value and ticks no password rule on an empty box (37-g2); the tab
// title follows the tab and the phone form starts higher (37-g3); signed out, the bottom bar's Portfolio opens the sign-in at once with a preview of
// what Portfolio shows (37-g4).
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ user: null as null | { email: string }, ready: true, titles: [] as string[] }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ refresh: vi.fn(), user: st.user }), useAuthMaybe: () => ({ user: st.user, ready: st.ready }) }));
vi.mock("../lib/title", () => ({ useDocTitle: (t: string) => { st.titles.push(t); } }));
import { Login, PORTFOLIO_PREVIEW } from "./Login";
import { PW_RULES } from "./PasswordField";
import { BottomBar, PORTFOLIO_SIGNIN } from "../components/header/BottomBar";

afterEach(() => { cleanup(); st.user = null; st.ready = true; st.titles = []; });
const at = (url: string) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[url]}>
  <Routes><Route path="/login" element={<Login />} /><Route path="/dashboard" element={<p>the dashboard</p>} /></Routes></MemoryRouter></QueryClientProvider>);

describe("37-g2: messages on leaving a field; no tick on an empty password", () => {
  it("mobile 123 and email abc get a message and aria-invalid when left; a right value clears it", () => {
    at("/login?mode=signup");
    const mob = screen.getByLabelText(/Mobile number/) as HTMLInputElement, mail = screen.getByLabelText(/Email address/) as HTMLInputElement;
    fireEvent.change(mob, { target: { value: "123" } }); fireEvent.blur(mob);
    expect(mob.getAttribute("aria-invalid")).toBe("true");
    expect(document.getElementById(mob.getAttribute("aria-describedby")!)!.textContent).toBe("Enter a valid 10-digit Indian mobile number.");
    fireEvent.change(mail, { target: { value: "abc" } }); fireEvent.blur(mail);
    expect(mail.getAttribute("aria-invalid")).toBe("true");
    expect(document.getElementById(mail.getAttribute("aria-describedby")!)!.textContent).toBe("Enter an email address like you@example.com.");
    fireEvent.change(mob, { target: { value: "9876543210" } });
    expect(mob.getAttribute("aria-invalid")).toBeNull();
    fireEvent.change(mail, { target: { value: "a@b.co" } });
    expect(mail.getAttribute("aria-invalid")).toBeNull();
  });
  it("an empty field left alone gets no message", () => {
    at("/login?mode=signup");
    const mob = screen.getByLabelText(/Mobile number/);
    fireEvent.blur(mob);
    expect(mob.getAttribute("aria-invalid")).toBeNull();
  });
  it("the password rules tick nothing on an empty box", () => {
    expect(PW_RULES.map(([, ok]) => ok(""))).toEqual([false, false]);
    expect(PW_RULES.map(([, ok]) => ok("a-long-passphrase"))).toEqual([true, true]);
    at("/login?mode=signup");
    expect(document.querySelectorAll(".pw-h i.ok")).toHaveLength(0);
  });
});

describe("37-g3: the tab title and the phone form", () => {
  it("Create account reads Create account; Sign in reads Sign in", () => {
    at("/login?mode=signup");
    expect(st.titles.at(-1)).toBe("Create account");
    cleanup();
    at("/login");
    expect(st.titles.at(-1)).toBe("Sign in");
  });
  it("on a phone the title is 28 px and the long lede is left out, so the form starts higher", () => {
    const css = readFileSync(join(__dirname, "../styles/site.css"), "utf8");
    const phone = css.slice(css.indexOf("/* task #660 (37-g3)"));
    expect(phone).toMatch(/\.login-l h1\.ui-title--marketing \{ font-size: var\(--fs-28\); line-height: var\(--lh-28\);/);
    expect(phone).toMatch(/\.login-l \.lede-xl \{ display: none; \}/);
  });
});

describe("37-g4: Portfolio, signed out", () => {
  it("the bottom bar's Portfolio goes to the sign-in with the preview, not through the dashboard's loader", () => {
    render(<MemoryRouter><BottomBar /></MemoryRouter>);
    expect(screen.getByRole("link", { name: "Portfolio" }).getAttribute("href")).toBe(PORTFOLIO_SIGNIN);
    cleanup();
    st.user = { email: "a@b.c" };
    render(<MemoryRouter><BottomBar /></MemoryRouter>);
    expect(screen.getByRole("link", { name: "Portfolio" }).getAttribute("href")).toBe("/dashboard");
  });
  it("the sign-in shows what Portfolio shows; signed in already, it opens the dashboard", () => {
    at(PORTFOLIO_SIGNIN);
    for (const x of PORTFOLIO_PREVIEW) expect(screen.getByText(x)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeTruthy();
    cleanup();
    st.user = { email: "a@b.c" };
    at(PORTFOLIO_SIGNIN);
    expect(screen.getByText("the dashboard")).toBeTruthy();
  });
});
