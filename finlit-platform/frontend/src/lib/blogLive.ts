// Task #542 (item 4): the Blog link in the menus and footers shows only once a post is live. It is driven by the posts themselves (the same request
// the Blog page makes, so the two share one cache entry), not by a switch: the first published post brings the link back by itself.
import { useContext } from "react";
import { QueryClientContext, useQuery } from "@tanstack/react-query";
import { getContent, type ContentItem } from "./siteApi";

export const BLOG_PATH = "/blog";

/** True when at least one post is published (drafts never count). */
export const blogHasPosts = (posts: readonly Pick<ContentItem, "status">[] | null | undefined): boolean =>
  Array.isArray(posts) && posts.some((p) => p && p.status !== "DRAFT");

/** A filter for menu or footer links: drops the Blog link (and anything under /blog) while no post is live. */
export const blogLinkShown = (live: boolean) => (it: { to: string }): boolean =>
  live || (it.to !== BLOG_PATH && !it.to.startsWith(BLOG_PATH + "/") && !it.to.startsWith(BLOG_PATH + "?") && !it.to.startsWith(BLOG_PATH + "#"));

/** Whether the Blog has a live post. Hidden while the answer is loading or the request failed, so the link never flashes in and out. A tree without the
 *  data provider (a unit test of one menu) has no posts to show. The provider never comes or goes in a live page, so the hook order is stable. */
export function useBlogLive(): boolean {
  const qc = useContext(QueryClientContext);
  if (!qc) return false;
  // eslint-disable-next-line react-hooks/rules-of-hooks
  const { data } = useQuery({ queryKey: ["content"], queryFn: () => getContent(), staleTime: 60_000, retry: 1 });
  return blogHasPosts(data);
}
