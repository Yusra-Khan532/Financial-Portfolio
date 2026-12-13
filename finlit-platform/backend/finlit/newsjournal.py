"""The FinLit News Journal (task #535, 5 Dec 2026): world and market news posts written by the FinLit team, shown on /news/journal beside the live
exchange feed (the content-creation and active-news part of the task; the team chose "a global news journal" over a trading journal, which already
exists inside the Trading Lab as finlit/lab/journal.py and is a different feature).

Posts live in table news_journal_posts (migration 170). Nothing is seeded and nothing is written by a model: a post is shown only once a person
publishes it, and the server refuses to publish one that
  * has no source with a full https address and a date (the site's rule: data shows its source and date),
  * has no author name, a title outside 8 to 140 characters, a summary outside 15 to 60 words or a body under 60 words,
  * reads as advice (describe, never advise: the same words that keep a company brief off the page, company_brief.core.ADVICE, with the few
    market nouns that only describe, such as "sell-off" and "buyback", allowed).
A draft can be saved with any of these open; the Console lists what is left to fix.

The body is Markdown, rendered here by a small escape-first renderer: every character is HTML-escaped before the few tags it knows are added, so no
markup a writer types can reach the page; links are https only and open in a new tab with rel="noopener noreferrer nofollow". The page passes the
result through its own allow-list as well (frontend lib/sanitize.ts).

Public, read-only, free (open to everyone, signed in or not, like the rest of News):
    GET /api/news-journal                 the published posts, newest first (cards only: no body); ?region= filters; ?limit= (1-50), ?offset=
    GET /api/news-journal/{slug}          one published post with its rendered body and its sources; 404 for a draft or an unknown address
Administrators (role + authenticator code + Origin/CSRF like every admin write; every change audited): /api/admin/news-journal
    GET    ""                 every post, drafts too, each with the problems that keep it from being published
    POST   ""                 add one (status "published" asks to publish it; refused with the problems while there are any)
    PUT    /{id}              change one
    DELETE /{id}              remove one
    POST   /preview           the rendered body and the problems of a post being written, without saving it
"""
from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field

from .auth.routes import Ctx, admin_ctx, fail, ip_of
from .auth.service import audit
from .company_brief.core import ADVICE

router = APIRouter()
admin = APIRouter(prefix="/api/admin/news-journal")

REGIONS = ("India", "Global", "Americas", "Europe", "Asia-Pacific", "Middle East & Africa")
TITLE_CHARS = (8, 140)
SUMMARY_WORDS = (15, 60)
BODY_WORDS_MIN = 60
TAGS_MAX, TAG_CHARS = 6, 24
SOURCES_MAX = 20
BODY_MAX = 40_000
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DISCLAIMER = ("Written by the FinLit team from the sources listed with each post. It describes events and markets; it is not a recommendation. "
              "Information only, not investment advice.")
EMPTY_NOTE = ("No journal posts yet. The FinLit team writes world and market news here, each post with its sources and dates; until the first one is "
              "published, the live exchange filings are beside this list.")
HEADERS = {"Cache-Control": "public, max-age=120, stale-while-revalidate=300"}
# Market nouns that describe what happened and are not advice in FinLit's voice ("a global sell-off", "a share buyback"): taken out before the advice check.
DESCRIBES = re.compile(r"\b(?:sell-?offs?|buy-?backs?|buy-?side|sell-?side)\b", re.I)


class Source(BaseModel):
    title: str = Field(..., max_length=300)
    url: str = Field("", max_length=600)
    publisher: str = Field("", max_length=200)
    date: str = Field("", max_length=40)


class PostIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    slug: str = Field("", max_length=120)
    summary: str = Field("", max_length=1200)
    body: str = Field("", max_length=BODY_MAX)
    region: str = Field("Global", max_length=40)
    tags: List[str] = Field(default_factory=list, max_length=20)
    sources: List[Source] = Field(default_factory=list, max_length=SOURCES_MAX)
    author: str = Field("", max_length=120)
    status: str = Field("draft", pattern="^(draft|published)$")


class PreviewIn(BaseModel):
    title: str = Field("", max_length=200)
    summary: str = Field("", max_length=1200)
    body: str = Field("", max_length=BODY_MAX)
    region: str = Field("Global", max_length=40)
    tags: List[str] = Field(default_factory=list, max_length=20)
    sources: List[Source] = Field(default_factory=list, max_length=SOURCES_MAX)
    author: str = Field("", max_length=120)


# ------------------------------------------------------------------ text helpers

def words(text: str) -> int:
    return len(re.findall(r"[\w’'%₹$€£.-]+", text or ""))


def _https(url: str) -> bool:
    return bool(re.match(r"^https://[\w.-]+\.[a-z]{2,}(?:[/?#][^\s<>\"]*)?$", (url or "").strip(), re.I))


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:90].rstrip("-") or "post"


_sp = lambda s: re.sub(r"\s+", " ", (s or "")).strip()          # noqa: E731


def clean_tags(tags: List[str]) -> List[str]:
    out: List[str] = []
    for t in tags:
        t = _sp(t)[:TAG_CHARS]
        if t and t.lower() not in (x.lower() for x in out):
            out.append(t)
    return out[:TAGS_MAX]


def _inline(text: str) -> str:
    """One line of Markdown to HTML. `text` is escaped first; only the tags added here can appear."""
    s = html.escape(text, quote=True)
    links: List[str] = []

    def link(m: "re.Match[str]") -> str:
        links.append(f'<a href="{m.group(2)}" target="_blank" rel="noopener noreferrer nofollow">{m.group(1)}</a>')
        return f"\x00{len(links) - 1}\x00"

    s = re.sub(r"\[([^\[\]\n]{1,300})\]\((https://[^\s()<>\"]{4,600})\)", link, s)    # https links only; anything else stays plain text
    s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])", r"<em>\1</em>", s)
    s = re.sub(r"(?<![\w_])_(?=\S)([^_\n]+?)(?<=\S)_(?![\w_])", r"<em>\1</em>", s)
    return re.sub(r"\x00(\d+)\x00", lambda m: links[int(m.group(1))], s)


def _marker(line: str, ch: str) -> Optional[tuple]:
    """(count, text) when the line starts with one or more `ch` then a space and some text: '## Head', '- item'. Plain string work, no regex."""
    n = len(line) - len(line.lstrip(ch))
    rest = line[n:]
    if n and rest[:1] in (" ", "\t") and rest.strip():
        return n, rest.strip()
    return None


def _numbered(line: str) -> Optional[tuple]:
    """(1, text) for '1. item' or '1) item' (up to three digits)."""
    n = len(line) - len(line.lstrip("0123456789"))
    rest = line[n:]
    if 1 <= n <= 3 and rest[:1] in (".", ")") and rest[1:2] in (" ", "\t") and rest[1:].strip():
        return 1, rest[1:].strip()
    return None


def render_markdown(md: str) -> str:
    """A deliberately small Markdown: ## and ### headings (# becomes ##: the page's title is its only h1), paragraphs, - and 1. lists, > quotes,
    --- rules, **bold**, *italic* and [text](https://...) links. Escape-first, so it cannot emit markup the writer typed."""
    out: List[str] = []
    para: List[str] = []
    lst: Optional[str] = None
    quote: List[str] = []

    def flush() -> None:
        nonlocal lst
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()
        if quote:
            out.append("<blockquote><p>" + _inline(" ".join(quote)) + "</p></blockquote>")
            quote.clear()
        if lst:
            out.append(f"</{lst}>")
            lst = None

    for raw in (md or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line:
            flush()
            continue
        h = _marker(line, "#")
        bullet = next((m for m in (_marker(line, "-"), _marker(line, "*")) if m and m[0] == 1), None)   # exactly one - or *
        number = _numbered(line)
        if h and h[0] <= 3:
            flush()
            level = 3 if h[0] == 3 else 2
            out.append(f"<h{level}>{_inline(h[1].rstrip('#').strip())}</h{level}>")
        elif re.match(r"^(?:-{3,}|\*{3,})$", line):
            flush()
            out.append("<hr>")
        elif bullet or number:
            kind = "ul" if bullet else "ol"
            if para or quote or (lst and lst != kind):
                flush()
            if not lst:
                out.append(f"<{kind}>")
                lst = kind
            out.append("<li>" + _inline((bullet or number)[1]) + "</li>")   # type: ignore[index]
        elif line.startswith(">"):
            if para or lst:
                flush()
            quote.append(line.lstrip(">").strip())
        else:
            if lst or quote:
                flush()
            para.append(line)
    flush()
    return "".join(out)


def plain_text(md: str) -> str:
    """The body as plain sentences (crawler HTML, word counts): Markdown marks and link addresses removed."""
    s = re.sub(r"\[([^\[\]\n]{1,300})\]\((?:[^()\s]|\([^()\s]{0,200}\)){1,600}\)", r"\1", md or "")   # text without [ ], bounded: linear
    s = re.sub(r"(?m)^[ \t]*(?:-{3,}|\*{3,})[ \t]*$", "", s)
    s = re.sub(r"(?m)^\s{0,3}(?:#{1,3}\s+|[-*]\s+|\d{1,3}[.)]\s+|>\s*)", "", s)
    s = s.replace("**", "").replace("__", "")
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"\1", s)
    return s


def paragraphs(md: str) -> List[str]:
    return [p for p in (_sp(x) for x in re.split(r"\n\s*\n", plain_text(md))) if p]


# ------------------------------------------------------------------ rules

def problems(p: PostIn | PreviewIn) -> List[str]:
    """Why this post cannot be published (empty: it can). Drafts may be saved with problems; publishing needs none."""
    out: List[str] = []
    title = _sp(p.title)
    if not TITLE_CHARS[0] <= len(title) <= TITLE_CHARS[1]:
        out.append(f"The title is {len(title)} characters; it needs {TITLE_CHARS[0]} to {TITLE_CHARS[1]}.")
    n = words(p.summary)
    if not SUMMARY_WORDS[0] <= n <= SUMMARY_WORDS[1]:
        out.append(f"The summary is {n} words; it needs {SUMMARY_WORDS[0]} to {SUMMARY_WORDS[1]}.")
    b = words(plain_text(p.body))
    if b < BODY_WORDS_MIN:
        out.append(f"The body is {b} words; a post needs at least {BODY_WORDS_MIN}.")
    if not _sp(p.author):
        out.append("Add the writer's name: every post shows who wrote it.")
    if _sp(p.region) not in REGIONS:
        out.append("Choose a region: " + ", ".join(REGIONS) + ".")
    if not any(_sp(s.title) and _https(s.url) and _sp(s.date) for s in p.sources):
        out.append("Add at least one source with its title, its address (https://...) and its date: a post is never published without one.")
    bad = [s.url for s in p.sources if s.url.strip() and not _https(s.url)]
    if bad:
        out.append(f"A source address is not a full https:// address: {bad[0][:80]}")
    if len([t for t in p.tags if _sp(t)]) > TAGS_MAX:
        out.append(f"At most {TAGS_MAX} tags: remove {len([t for t in p.tags if _sp(t)]) - TAGS_MAX}.")
    text = " ".join([p.title, p.summary, plain_text(p.body), *p.tags])
    hit = ADVICE.search(DESCRIBES.sub(" ", text))
    if hit:
        out.append(f"\"{hit.group(0)}\" reads as advice; FinLit describes, never advises.")
    return out


def _clean(p: PostIn) -> Dict[str, Any]:
    body = "\n".join(x.rstrip(" \t") for x in (p.body or "").replace("\r\n", "\n").split("\n")).strip()
    return {"title": _sp(p.title), "summary": _sp(p.summary), "body": body, "region": _sp(p.region) or "Global", "tags": clean_tags(p.tags),
            "sources": [{"title": _sp(s.title), "url": s.url.strip(), "publisher": _sp(s.publisher), "date": _sp(s.date)} for s in p.sources if _sp(s.title)],
            "author": _sp(p.author)}


# ------------------------------------------------------------------ shapes

def _j(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else (v or [])


def _iso(v: Optional[datetime]) -> Optional[str]:
    return v.astimezone(timezone.utc).isoformat() if v else None


def card(r: Any) -> Dict[str, Any]:
    """What a list card shows (no body)."""
    srcs = _j(r["sources"])
    return {"id": r["id"], "slug": r["slug"], "title": r["title"], "summary": r["summary"], "region": r["region"], "tags": _j(r["tags"]), "author": r["author"],
            "publishedAt": _iso(r["published_at"]), "updatedAt": _iso(r["updated_at"]), "sourceCount": len(srcs),
            "readMinutes": max(1, round(words(plain_text(r["body"])) / 200))}


def full(r: Any) -> Dict[str, Any]:
    return {**card(r), "bodyHtml": render_markdown(r["body"]), "sources": _j(r["sources"])}


def _admin_row(r: Any) -> Dict[str, Any]:
    p = PostIn(title=r["title"] or "", slug=r["slug"], summary=r["summary"], body=r["body"], region=r["region"], tags=_j(r["tags"]),
               sources=_j(r["sources"]), author=r["author"], status=r["status"])
    return {**full(r), "status": r["status"], "problems": problems(p), "slugLocked": r["published_at"] is not None,
            "fields": {"title": r["title"], "slug": r["slug"], "summary": r["summary"], "body": r["body"], "region": r["region"], "tags": _j(r["tags"]),
                       "sources": _j(r["sources"]), "author": r["author"], "status": r["status"]},
            "createdAt": _iso(r["created_at"]), "updatedBy": r["updated_by"], "createdBy": r["created_by"]}


# ------------------------------------------------------------------ public

@router.get("/api/news-journal")
async def public_list(request: Request, region: str = Query("", max_length=40), limit: int = Query(20, ge=1, le=50), offset: int = Query(0, ge=0, le=5000)):
    reg = _sp(region)
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM news_journal_posts WHERE status = 'published' AND ($1 = '' OR region = $1) "
                                "ORDER BY published_at DESC, id DESC LIMIT $2 OFFSET $3", reg, limit, offset)
        total = await conn.fetchval("SELECT count(*) FROM news_journal_posts WHERE status = 'published' AND ($1 = '' OR region = $1)", reg)
        regions = await conn.fetch("SELECT region, count(*) AS n FROM news_journal_posts WHERE status = 'published' GROUP BY region")
    counts = {r["region"]: r["n"] for r in regions}
    items = [card(r) for r in rows]
    body: Dict[str, Any] = {"items": items, "count": len(items), "total": total, "offset": offset,
                            "regions": [[k, counts[k]] for k in REGIONS if counts.get(k)], "disclaimer": DISCLAIMER}
    if not total:
        body["note"] = EMPTY_NOTE
    return Response(json.dumps(body), media_type="application/json", headers=HEADERS)


@router.get("/api/news-journal/{slug}")
async def public_one(request: Request, slug: str):
    if not SLUG.match(slug or "") or len(slug) > 120:
        raise fail(404, "not_found", "This journal post is not published.")
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT * FROM news_journal_posts WHERE slug = $1 AND status = 'published'", slug)
    if not r:
        raise fail(404, "not_found", "This journal post is not published.")
    return Response(json.dumps({**full(r), "disclaimer": DISCLAIMER}), media_type="application/json", headers=HEADERS)


async def published_for_seo(pool: Any, slug: str) -> Optional[Dict[str, Any]]:
    """One published post for the crawler HTML (web.py), or None."""
    if not SLUG.match(slug or "") or len(slug) > 120:
        return None
    async with pool.acquire() as conn:
        r = await conn.fetchrow("SELECT * FROM news_journal_posts WHERE slug = $1 AND status = 'published'", slug)
    if not r:
        return None
    return {**full(r), "paragraphs": paragraphs(r["body"])}


async def sitemap_rows(pool: Any) -> List[tuple]:
    """(slug, last changed) of every published post, for /sitemap.xml."""
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT slug, updated_at FROM news_journal_posts WHERE status = 'published' ORDER BY published_at DESC LIMIT 5000")
    return [(r["slug"], r["updated_at"].date() if r["updated_at"] else None) for r in rows]


# ------------------------------------------------------------------ administrators

@admin.get("")
async def a_list(request: Request, ctx: Ctx = Depends(admin_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM news_journal_posts ORDER BY (status = 'draft') DESC, coalesce(published_at, updated_at) DESC, id DESC")
    return {"items": [_admin_row(r) for r in rows], "regions": list(REGIONS), "summaryWords": list(SUMMARY_WORDS), "bodyWordsMin": BODY_WORDS_MIN,
            "titleChars": list(TITLE_CHARS), "tagsMax": TAGS_MAX}


@admin.post("/preview")
async def a_preview(body: PreviewIn, ctx: Ctx = Depends(admin_ctx)):
    return {"html": render_markdown(body.body), "problems": problems(body), "words": words(plain_text(body.body)), "summaryWords": words(body.summary)}


async def _save(request: Request, body: PostIn, ctx: Ctx, pid: Optional[int] = None) -> Dict[str, Any]:
    probs = problems(body)
    publish = body.status == "published"
    if publish and probs:
        raise fail(422, "not_publishable", "Not published: " + " ".join(probs), problems=probs)
    v = _clean(body)
    want = slugify(body.slug or v["title"])
    who = str(getattr(ctx, "email", None) or ctx.user_id)
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            old = None
            if pid is not None:
                old = await conn.fetchrow("SELECT * FROM news_journal_posts WHERE id = $1 FOR UPDATE", pid)
                if not old:
                    raise fail(404, "not_found", "No such journal post.")
                if old["published_at"] is not None and body.slug and slugify(body.slug) != old["slug"]:
                    raise fail(409, "slug_locked", "This post has been published, so its address stays the same and links to it keep working.")
                if old["published_at"] is not None:
                    want = old["slug"]
                elif not body.slug and old["slug"]:
                    want = old["slug"] if old["title"] == v["title"] else want
            clash = await conn.fetchval("SELECT 1 FROM news_journal_posts WHERE slug = $1 AND ($2::bigint IS NULL OR id <> $2)", want, pid)
            if clash:
                raise fail(409, "slug_taken", f"Another post already uses the address /news/journal/{want}. Change the title or the address.")
            vals = (want, v["title"], v["summary"], v["body"], v["region"], json.dumps(v["tags"]), json.dumps(v["sources"]), v["author"], body.status)
            if pid is None:
                r = await conn.fetchrow(
                    "INSERT INTO news_journal_posts (slug, title, summary, body, region, tags, sources, author, status, published_at, created_by, updated_by) "
                    "VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7::jsonb, $8, $9, CASE WHEN $9 = 'published' THEN now() END, $10, $10) RETURNING *", *vals, who)
            else:
                r = await conn.fetchrow(
                    "UPDATE news_journal_posts SET slug = $2, title = $3, summary = $4, body = $5, region = $6, tags = $7::jsonb, sources = $8::jsonb, author = $9, "
                    "status = $10, published_at = coalesce(published_at, CASE WHEN $10 = 'published' THEN now() END), updated_at = now(), updated_by = $11 "
                    "WHERE id = $1 RETURNING *", pid, *vals, who)
    action = "news_journal." + ("add" if pid is None else "edit")
    if publish and (old is None or old["status"] != "published"):
        action = "news_journal.publish"
    elif not publish and old is not None and old["status"] == "published":
        action = "news_journal.unpublish"
    await audit(store.pool, str(ctx.user_id), action, f"news_journal#{r['id']}", ip_of(request), slug=r["slug"], title=v["title"], status=body.status)
    await _forget_sitemap(store)
    return _admin_row(r)


async def _forget_sitemap(store: Any) -> None:
    """A post published or taken down changes /sitemap.xml: drop the cached copy (web.py keeps it an hour)."""
    try:
        from . import seo
        await store.redis.delete(seo.SITEMAP_KEY)
    except Exception:   # nosec B110 - Redis down: the sitemap is rebuilt within the hour anyway
        pass


@admin.post("")
async def a_add(request: Request, body: PostIn, ctx: Ctx = Depends(admin_ctx)):
    return await _save(request, body, ctx)


@admin.put("/{pid}")
async def a_edit(request: Request, pid: int, body: PostIn, ctx: Ctx = Depends(admin_ctx)):
    return await _save(request, body, ctx, pid)


@admin.delete("/{pid}")
async def a_delete(request: Request, pid: int, ctx: Ctx = Depends(admin_ctx)):
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow("DELETE FROM news_journal_posts WHERE id = $1 RETURNING id, slug, title", pid)
    if not r:
        raise fail(404, "not_found", "No such journal post.")
    await audit(store.pool, str(ctx.user_id), "news_journal.delete", f"news_journal#{pid}", ip_of(request), slug=r["slug"], title=r["title"])
    await _forget_sitemap(store)
    return {"ok": True, "id": pid}
