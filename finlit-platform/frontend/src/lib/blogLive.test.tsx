// @vitest-environment jsdom
// Task #542 (item 4): the Blog link is hidden in the menus and footers until a post is live, and comes back by itself with the first post.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MENU, MORE } from "./nav";
import { blogHasPosts, blogLinkShown, useBlogLive } from "./blogLive";

const withPosts = (posts: unknown) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } });
  qc.setQueryData(["content"], posts);
  return ({ children }: { children: ReactNode }) => <QueryClientProvider client={qc}>{children}</QueryClientProvider>;
};
const src = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");

describe("task #542 item 4: the Blog link follows the posts", () => {
  it("counts only published posts", () => {
    expect(blogHasPosts([])).toBe(false);
    expect(blogHasPosts(undefined)).toBe(false);
    expect(blogHasPosts([{ status: "DRAFT" }])).toBe(false);
    expect(blogHasPosts([{ status: "PUBLISHED" }])).toBe(true);
  });

  it("drops /blog (and pages under it) from a link list only while no post is live", () => {
    const links = [{ to: "/about" }, { to: "/blog" }, { to: "/blog/first-post" }, { to: "/blogger" }];
    expect(links.filter(blogLinkShown(false)).map((l) => l.to)).toEqual(["/about", "/blogger"]);
    expect(links.filter(blogLinkShown(true))).toEqual(links);
  });

  it("the site map still lists the Blog, so the menus get it back without a code change", () => {
    const all = [...MENU.flatMap((g) => g.items), ...MORE.groups.flatMap((g) => g.items)].map((it) => it.to);
    expect(all).toContain("/blog");
  });

  it("is hidden with no posts, shown with one, and hidden outside the data provider", () => {
    expect(renderHook(() => useBlogLive(), { wrapper: withPosts([]) }).result.current).toBe(false);
    expect(renderHook(() => useBlogLive(), { wrapper: withPosts([{ status: "PUBLISHED", slug: "a" }]) }).result.current).toBe(true);
    expect(renderHook(() => useBlogLive()).result.current).toBe(false);
  });

  it("every menu and footer that lists the Blog asks the posts first (no hard-coded Blog link left)", () => {
    const layout = src("components/Layout.tsx");
    expect(layout).not.toMatch(/(?<!blog && )<Link to="\/blog">Blog<\/Link>/);
    expect(layout.match(/\{blog && <Link to="\/blog">Blog<\/Link>\}/g)).toHaveLength(2);   // the home page's slim footer and the full footer
    expect(layout).toMatch(/withBlog\(forPlan\(SECTIONS, gold\), blog\)/);
    expect(layout).toMatch(/<Menu m=\{more\}/);
    for (const f of ["components/nav/TopNav.tsx", "components/nav/SideNav.tsx", "components/mobile/MobileApp.tsx"]) expect(src(f), f).toMatch(/blogLinkShown\(useBlogLive\(\)\)/);
  });
});
