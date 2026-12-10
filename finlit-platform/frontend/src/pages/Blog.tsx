import "../styles/blog.css";
import { Link, useParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import DOMPurifyless from "../lib/sanitize";
import { apiUrl } from "../lib/api";
import { getContentItem, type ContentItem } from "../lib/siteApi";
import { dateIN } from "../lib/format";
import { useDocTitle } from "../lib/title";
import { blogArticle } from "../lib/blog594";
import { BlogArticlePage, BlogHome } from "./Blog594";

/** Task #594: the blog home is the handoff's (pages/Blog594.tsx); posts the team publishes from the admin's content screen join their topic's section. */
export function Blog() {
  return <BlogHome />;
}

export function BlogPost() {
  const { slug = "" } = useParams();
  const a = blogArticle(slug);
  return a ? <BlogArticlePage key={a.slug} a={a} /> : <CmsPost slug={slug} />;
}

/** A post from the admin's content screen (an article, a PDF, a picture or a file), as before task #594. */
function CmsPost({ slug }: { slug: string }) {
  const { data: c, isLoading, isError } = useQuery<ContentItem>({ queryKey: ["content", slug], queryFn: () => getContentItem(slug), retry: 1 });
  useDocTitle(c?.title || "Post", c?.excerpt);
  if (isLoading) return <div className="wrap state"><div className="skeleton" style={{ height: 300 }} /></div>;
  if (isError || !c) return <div className="wrap state"><h2>We couldn't find that post</h2><p><Link to="/blog">Back to the blog</Link></p></div>;
  const file = c.fileUrl && (c.fileUrl.startsWith("/api/content/assets/") || /^https:\/\//.test(c.fileUrl)) ? apiUrl(c.fileUrl) : null;
  return (
    <>
      <section className="pagehead"><div className="wrap" style={{ maxWidth: 760 }}><Link className="chip gold" to="/blog">← Blog</Link><h1 className="ui-title ui-title--read" style={{ maxWidth: "none" }}>{c.title}</h1><p>{c.excerpt}</p><p className="faint" style={{ marginTop: 12, fontSize: "var(--fs-13)" }}>{c.author} · {c.publishedAt ? dateIN(c.publishedAt) : ""}</p></div></section>
      <section className="sec" style={{ paddingTop: 0 }}><div className="wrap">
        {c.contentType === "ARTICLE" && <article className="article" dangerouslySetInnerHTML={{ __html: DOMPurifyless(c.articleHtml || "") }} />}
        {c.contentType === "PDF" && file && <><iframe title={c.title} src={file} style={{ width: "100%", height: "78vh", border: "1px solid var(--border)", borderRadius: "var(--r-card)", background: "#fff" }} /></>}
        {c.contentType === "IMAGE" && file && <img src={file} alt={c.title} style={{ maxWidth: "100%", borderRadius: "var(--r-card)", display: "block", margin: "0 auto" }} />}
        {c.contentType !== "ARTICLE" && file && <p style={{ textAlign: "center", marginTop: 20 }}><a className="btn primary" href={file} download={c.originalFileName || undefined}>Download {c.originalFileName || "file"}</a></p>}
      </div></section>
    </>
  );
}
