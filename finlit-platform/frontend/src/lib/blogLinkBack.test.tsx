// @vitest-environment jsdom
// Founder, 6 Dec 2026: "Insights & blog" must be on the site again. Task #542 (item 4) had hidden the Blog link in every menu, footer and the
// Glossary while no post was published, and the live blog has none, so the link was gone everywhere. It is listed always now; the Blog page
// itself says "Nothing published yet" until the first post.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("./auth", async (orig) => {
  const real = await orig<typeof import("./auth")>();
  const auth = () => ({ user: null, planKey: "free", isAdmin: false, ready: true, plan: "basic", limits: real.LIMITS.basic, features: [] });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
vi.mock("./planGate", async (orig) => ({ ...(await orig<typeof import("./planGate")>()), useIsGold: () => false, usePlanLocked: () => true }));

import { HEADER_MENUS, MENU } from "./nav";
import { useMenuReader } from "../components/header/shared";

const src = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");

describe("Insights & blog is always listed", () => {
  it("the side menu and the header's More menu list /blog", () => {
    expect(MENU.flatMap((g) => g.items).map((it) => it.to)).toContain("/blog");
    expect(HEADER_MENUS.find((m) => m.id === "more")!.cols.flat().flatMap((g) => g.items).map((it) => it.to)).toContain("/blog");
  });

  it("the header, its folded menu and the phone menu keep the row with no published post (no data provider, no posts)", () => {
    const { result } = renderHook(() => useMenuReader());
    expect(result.current.shown({ to: "/blog", label: "Insights & blog" } as never)).toBe(true);
  });

  it("no menu, footer or page hides the Blog link behind the posts any more", () => {
    for (const f of ["components/Layout.tsx", "components/header/shared.tsx", "components/nav/SideNav.tsx", "pages/Glossary.tsx"]) {
      expect(src(f), f).not.toMatch(/useBlogLive|blogLinkShown|blogLive &&|blog && <Link/);
    }
    const layout = src("components/Layout.tsx");
    expect(layout.match(/<Link to="\/blog">Blog<\/Link>/g)).toHaveLength(2);   // the home page's slim footer and the full footer
    expect(src("pages/Glossary.tsx")).toMatch(/<Link to="\/blog">Insights &amp; blog →<\/Link>/);
  });

  it("the Blog page explains an empty search instead of showing nothing", () => {
    // task #594: the blog home is the handoff's, with its four articles always there; a search or a filter that finds nothing says so
    expect(src("pages/Blog594.tsx")).toMatch(/Nothing matches that yet/);
  });
});
