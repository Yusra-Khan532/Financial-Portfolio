# Content guide: adding or editing an article

Every article is one entry in `ARTICLES` in `build.py`. Run `python3 pdfbuild.py` after any change: it rebuilds the article page, the blog home, the sitemap, the RSS feed, the share image and the PDF.

## Fields

| Field | What to write | Limit |
|---|---|---|
| `slug` | The URL, lower case with hyphens, such as `gold-silver-etf-inflows-2026` | Never change after publishing |
| `cat` | One of: Hot Topics, Explainers, Myth Busters, Investing Basics, Industry Insights | |
| `type` | `article`, or `report` for data-led pieces (shows the "Report & data" tag) | |
| `title` | The headline on the page: a full sentence that states the point | About 60–90 characters |
| `seo_title` | The search-result title, with the main keyword first | Under 60 characters, before " \| FinLit" |
| `description` | The search snippet: what the reader learns, with one figure | 140–160 characters |
| `keywords` | Five phrases people search for | |
| `date` | Publish date, `YYYY-MM-DD` | |
| `read` | Minutes to read (words ÷ 200) | |
| `card_icon`, `card_tone` | Card cover: icon `prism`, `line`, `bars`, `bolt`, `pie`, `rupee`, `book` or `coin`; tone `dark`, `cream` or `mint` | Vary them across a section |
| `card_desc` | One line under the card title | Under 120 characters |
| `dek` | The line under the headline | One or two sentences |
| `topic` | The gold pill beside the category, such as "AMFI data, October 2026" | |
| `hero` | The key-figure panel: label, "from" figure, "to" figure, one line, three KPIs (figure + label), and the source keys | KPI figures under 10 characters |
| `summary` | "In 30 seconds": four bullets, each with its citation | |
| `sections` | `(id, heading, html)` for each section | Headings state their point |
| `feature` | The FinLit tool the article leads to (`stresslab`, `prism`, `compare`, `mfscore`, `funds`, `glossary`) | |
| `faq` | Three or four real questions people search for, each answered in one to three sentences | Feeds the FAQ rich result |
| `gloss` | Keys of the tough words used in the text | |
| `keep` | The three Keep reading lists: related articles, FinLit tools, and "New to investing" | |

## In the text

- **Tough word** (write the section as a Python f-string, `f'''...'''`): `{g('repo')}` highlights the word and opens its meaning; `{g('float','floating-rate')}` uses your own wording. Add new words to `GLOSS` as `key: (Term, plain meaning in one or two sentences)`.
- **Citation:** `[[source_key]]` after the sentence adds a numbered link to the sources list. Add new sources to `SRC` as `key: (publisher, title, URL, date)`. Numbers are assigned in reading order.
- **Building blocks:** `<div class="stats">` for three figures, `<div class="table-box"><table>` with a `<caption>` for tables, `<blockquote class="pull">` for one quote per article, `{{FEATURE}}` where the tool block goes (`{{{{FEATURE}}}}` inside an f-string).

## Rules

- Every figure needs a source you opened, with its date. Use the source's own numbers.
- Information and education only: no buy, sell or hold advice, no price targets, no "best fund" claims. Questions like "Should I stop my SIP?" are answered by saying it depends on the reader's goals and pointing to a SEBI-registered adviser.
- Plain words: sentences under 25 words, paragraphs of three sentences or fewer, every technical term highlighted the first time it appears.
- Link to at least one other FinLit article and one FinLit tool.
- Update the date and figures when the data changes, and rebuild.
