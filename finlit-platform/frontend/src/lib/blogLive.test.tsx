// @vitest-environment jsdom
// Task #542 (item 4): the Blog link is hidden in the menus and footers until a post is live, and comes back by itself with the first post.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { HEADER_MENUS, MENU } from "./nav";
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
    const all = [...MENU.flatMap((g) => g.items), ...HEADER_MENUS.find((m) => m.id === "more")!.cols.flat().flatMap((g) => g.items)].map((it) => it.to);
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
    // task #553: the header, its folded menu and the phone menu read their rows through one reader (components/header/shared.tsx useMenuReader)
    expect(src("components/header/shared.tsx")).toMatch(/const blog = useBlogLive\(\);[\s\S]*blogLinkShown\(blog\)\(it\)/);
    for (const f of ["components/header/Menus.tsx", "components/header/PhoneMenu.tsx"]) expect(src(f), f).toMatch(/\.filter\(shown\)/);
    expect(src("components/nav/SideNav.tsx")).toMatch(/blogLinkShown\(useBlogLive\(\)\)/);
  });
});
