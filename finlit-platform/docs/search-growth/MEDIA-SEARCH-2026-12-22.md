# Pictures and videos in search: what was measured (task #919, 22 Dec 2026)

Measured with single requests to the live site (11, with pauses), from the code, and on 30 kinds of public page in a local demo build. The demo build holds sample data, so a part of a page that needs live data was not seen.

| What | Finding | What was done |
|---|---|---|
| Alt texts | Every picture on the 30 pages has an alt text, or an empty one where the name stands beside it (company logos) or on its link (the header logo). Every chart, video and picture-like graphic has a name or is hidden from screen readers. | Nothing to change |
| Share pictures (`og:image`, `twitter:image`) | The two shared pictures and every blog article's own one exist, are 1200 x 630 PNG and carry the current logo and the article's title. Fetched live: the shared picture, the blog's and one article's, each 200 `image/png` and the same file as in the repository. | A test now holds this for the home page, the blog and each article |
| Pictures shown on other sites | `/brand/` pictures may be shown anywhere (task #717), but the blog's share pictures said `Cross-Origin-Resource-Policy: same-site`, so a browser refuses to draw them on another site's page, which is how an image search can show the full picture. | `/blog/og/` pictures now say `cross-origin`, like `/brand/`. Clips, PDFs and every other file stay as they were |
| robots.txt and robots tags | No public picture or clip is blocked for Googlebot or Googlebot-Image, and public pages say `max-image-preview:large`. | The test checks the share pictures against robots.txt |
| Video data (`VideoObject`) | None added, see below. | Nothing to change |

## Why there is no video data

Google shows video results for a *watch page*: "A watch page's main purpose is to show users a single video." Its examples of pages that are not one include a blog post with an embedded video and a product page with a video, because "the video is complementary to the rest of the content on the page" (developers.google.com/search/docs/appearance/video, read 22 Dec 2026).

FinLit's only videos are on the home page: the product tour beside the headline, and the short tool clips that open in a box. The home page's purpose is to introduce FinLit, not to show one video, so no page qualifies. This changes only if FinLit publishes a page made for one video.

## Left for later

- **A share picture of its own for more page types.** Company, fund, glossary and Learn pages all name the same logo picture. Google asks for a picture that represents the page and advises against "a generic image (for example, your site logo)" (docs/appearance/google-images, same day). It needs `seo.py`, which other open pull requests are changing. **Done in a pull request of its own (22 Dec 2026): `SHARE-PICTURES-919.md`.**
- **An image sitemap**, after the sitemap index (task #664 part 3).
