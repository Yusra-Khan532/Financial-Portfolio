"""Task #665 (search stage S5): every public page opens with its own answer and says what is on it, before the site's shared links.

The done line of the stage is 120 words of a page's own in the live audit (backend/scripts/seo_audit.py counts a sentence as shared when it is on
more than a third of the pages). Here: the page's text before the shared links, less the lines every page carries."""
import html
import re
from collections import Counter

from finlit import seo, seo_pages
from test_seo import BASE

ADVICE = re.compile(r"\b(buy|sell|hold|accumulate|avoid|target|best|top pick|undervalued|overvalued|multibagger|cheap|expensive|should|recommend\w*)\b", re.I)
HYPE = re.compile(r"\b(powerful|ultimate|best-in-class|seamless|cutting-edge|revolutionary)\b", re.I)
# Fixed phrases where a listed word describes, never advises (the same idea as the audit's ADVICE_OK)
OK = re.compile(r"not a recommendation[^.]*\.|not investment advice|buy, sell or hold any security|does not recommend|shareholding|holdings?\b|holders?\b|threshold|stakeholders?", re.I)
SKIP = {"blog", "mcp", "learn/paths"}   # pages with a renderer of their own (seo.render_blog_home, seo.render_mcp, seo.render_paths_hub: task #786, its own guard in test_learning_paths_786.py)


def _text(page: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).strip()


def _own(path: str) -> str:
    return _text(seo.render_static(BASE, path).body.split('<nav aria-label="Main pages">')[0])


def _pages():
    return [p for p, pg in seo.PUBLIC.items() if pg.index and p not in SKIP]


def test_every_public_page_has_its_own_text():
    assert sorted(set(_pages()) - set(seo_pages.TEXT)) == []
    assert sorted(set(seo_pages.TEXT) - set(seo.PUBLIC)) == []


def test_each_answer_is_40_to_60_new_words():
    seen = Counter(t.answer for t in seo_pages.TEXT.values())
    for p, t in seo_pages.TEXT.items():
        n = len(t.answer.split())
        assert 40 <= n <= 60, (p, n)
        pg = seo.PUBLIC[p]
        assert t.answer not in (pg.intro, pg.description) and pg.intro not in t.answer, p
        assert seen[t.answer] == 1 or p in ("plans", "pricing"), p   # /pricing is the same page as /plans


def test_the_answer_opens_the_page_and_the_note_ends_its_own_text():
    for p in seo_pages.TEXT:
        r = seo.render_static(BASE, p)
        paras = re.search(r"<h1>.*?</h1><p>(.*?)</p><p>(.*?)</p>", r.body)
        first = paras.group(2) if p == "about" else paras.group(1)   # About opens with what FinLit is (task #686), then its answer
        assert seo_pages.TEXT[p].answer.split(".")[0][:40] in _text(first), p
        assert _own(p).endswith(seo.SITE_NOTE), p


def test_every_page_has_at_least_120_words_of_its_own():
    pages = list(seo_pages.TEXT)
    sentences = {p: set(x for x in re.split(r"(?<=[.!?:])\s+", _own(p)) if x) for p in pages}
    common = Counter(x for s in sentences.values() for x in s)
    for p in pages:
        own = sum(len(x.split()) for x in sentences[p] if common[x] <= max(2, len(pages) // 3))
        assert own >= 120, (p, own)


def test_describe_never_advise_and_no_hype():
    for p, t in seo_pages.TEXT.items():
        words = " ".join([t.answer] + [h + " " + " ".join(lines) for h, lines in t.sections] + [x for x, _ in t.examples])
        clean = OK.sub(" ", words)
        assert not ADVICE.search(clean), (p, ADVICE.search(clean).group(0))
        assert not HYPE.search(words), (p, HYPE.search(words).group(0))


def test_sections_and_examples_are_well_formed():
    for p, t in seo_pages.TEXT.items():
        assert 2 <= len(t.sections) + len(t.lists) <= 10, p          # a hub's linked lists (task #665, /calculators and /methodology) are parts too
        for heading, lines in t.sections:
            assert heading.strip() and lines and all(x.strip() for x in lines), (p, heading)
        for heading, items in t.lists:
            assert heading.strip() and items and all(n.strip() and x.strip() for n, _, x in items), (p, heading)
        assert len(t.examples) <= 3, p
        for href in [h for _, h in t.examples] + [h for _, items in t.lists for _, h, _ in items]:
            path = href.lstrip("/").split("#")[0].split("?")[0]
            assert href.startswith("/") and seo.is_known(path) is not False, (p, href)
            if path.startswith("glossary/"):
                assert path.split("/", 1)[1] in seo.TERMS, (p, href)                 # a real term, not a 404
