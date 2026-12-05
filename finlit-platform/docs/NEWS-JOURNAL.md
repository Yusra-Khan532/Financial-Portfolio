# The FinLit News Journal (task #535, 5 Dec 2026)

World and market news written by the FinLit team (content creation), shown beside the site's live exchange feed (active news).
The task offered "a trading journal or a global news journal"; the global news journal was chosen (the owner: go with the recommendation),
because a trading journal already exists inside the invitation-only Trading Lab (`finlit/lab/journal.py`, `/lab/flow?view=journal`, table `lab_journal`).
The two are separate features with separate tables and addresses.

## Where it shows

| Address | What |
|---|---|
| `/news/journal` | The published posts, newest first, with region chips; the live exchange filings on the right (below on a phone). With no posts it says why. |
| `/news/journal/<address>` | One post: region, title, summary, writer, published and updated dates, reading time, body, tags, sources (title, publisher, date, link) and the disclaimer; the live filings and more posts beside it. A draft or unknown address shows "This post is not published" (and a real 404 to search engines). |
| `/news` | "From the FinLit News Journal": the three newest posts above the filings, or one line saying what the journal is while it has none; "News Journal" is the first quick link. |
| Menus | Results, IPOs & news > News Journal (side menu, top bar, phone Menu, Find a page, footer). |
| Search engines | `/news/journal` and every published post are in `/sitemap.xml` (a post dated by its last change); a post's crawler HTML carries its own title, summary, writer, dates, body text, sources and `NewsArticle` JSON-LD. |

Open to everyone, signed in or not, on every plan (like the rest of News).

## How a team member writes and publishes a post

1. Sign in as an administrator with the authenticator code, open **Console > News journal** (`/console?tab=journal`).
2. **Write a post**. Fill in the title (8 to 140 characters), region, writer's name (shown under the title), tags (up to 6, with commas),
   summary (15 to 60 words), body (Markdown, 60 words or more) and sources, one a line: `title | https address | publisher | date`.
3. **Preview** shows the body as readers will see it and lists anything that still stops it being published.
4. **Save and publish**. The post is live at once on `/news/journal`, at the top of `/news` and in the sitemap.
   **Save as draft** keeps it private. A published post's address is fixed, so links keep working; editing it keeps its first publication
   date and shows "Updated <date>". **Save as draft (takes it off the site)** hides it; **Remove** deletes it for good.

The server refuses to publish a post that has no source with a title, a full https address and a date, no writer, a summary or body outside
the limits, or wording that reads as advice (describe, never advise: buy, sell, hold, target, "best", top picks, undervalued, recommend...
"sell-off" and "buyback", which only describe, are allowed). Every change is in the audit log (`news_journal.add / edit / publish / unpublish / delete`).

## Code

- Backend: `backend/finlit/newsjournal.py` (public `/api/news-journal`, `/api/news-journal/{slug}`; admin `/api/admin/news-journal*`, admin + MFA + CSRF),
  table `news_journal_posts` (migration `170_news_journal.sql`), crawler HTML and sitemap in `seo.py` / `web.py`. Tests: `tests/test_news_journal_535.py`.
- The body is Markdown rendered on the server by an escape-first renderer (only h2, h3, p, lists, quotes, rules, bold, italic and https links can come out);
  the page passes it through `lib/sanitize.ts` as well.
- Frontend: `pages/NewsJournal.tsx` (list, post, live feed, strip), `lib/newsJournal.ts`, `components/admin/NewsJournalAdmin.tsx`, `styles/news-journal.css` (`nj-`).
- Nothing is seeded and nothing is written by a model.
