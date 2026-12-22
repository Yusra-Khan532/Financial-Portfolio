"""Task #786 part 2 (search plan Phase 5): five learning paths through the glossary, each a crawlable page with its own head, in the sitemap and linked
from /glossary. What must hold:
  * the five paths, in order (basics, statements, ratios, valuation, mutual funds), each step a real glossary term or a real public page;
  * each path page and the hub have their own title, description, canonical, H1, breadcrumb and structured data, and 120+ words of their own;
  * an address that is not a path is a 404; every path and the hub are in the sitemap;
  * /glossary links every path (crawler text) and a term on a path says which, with its step;
  * describe, never advise;
  * the React pages read a byte-for-byte copy of the data file.
"""
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from finlit import seo, seo_pages
from test_seo import BASE
from test_seo_company import visible

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "backend" / "finlit" / "data" / "learning_paths.json"
COPY = ROOT / "frontend" / "src" / "learnpaths" / "learningPaths.json"
ADVICE = re.compile(r"\b(buy|sell|hold|accumulate|avoid|target|best|worst|good|bad|top pick|undervalued|overvalued|multibagger|cheap|expensive|"
                    r"should|must|recommend\w*)\b", re.I)
OK = re.compile(r"not a recommendation|not investment advice|shareholders'?|holdings?|threshold", re.I)
SLUGS = ["investing-basics", "reading-financial-statements", "financial-ratios", "valuation-basics", "mutual-funds-basics"]


def _own(body: str) -> str:
    return visible(body.split('<nav aria-label="Main pages">')[0]).replace(" :", ":")


def test_five_paths_in_order_every_step_real():
    paths = seo.learning_paths()
    assert [x["slug"] for x in paths] == SLUGS
    for x in paths:
        assert 10 <= len(x["steps"]) <= 20, x["slug"]
        seen = set()
        for st in x["steps"]:
            key = st.get("term") or st.get("page")
            assert key and key not in seen and st["why"].strip(), (x["slug"], st)
            seen.add(key)
            if st.get("term"):
                assert st["term"] in seo.TERMS, (x["slug"], st["term"])          # a real term, never a 404
            else:
                assert st["page"].lstrip("/") in seo.PUBLIC and seo.PUBLIC[st["page"].lstrip("/")].index and st["title"], st
        assert len(seo.path_steps(x)) == len(x["steps"])


def test_each_path_page_has_its_own_head_and_content():
    titles, descs = set(), set()
    for i, x in enumerate(seo.learning_paths()):
        p = f"learn/paths/{x['slug']}"
        assert seo.is_known(p) is True
        r = seo.render_generic(BASE, p)
        assert r.status == 200 and r.robots == "index"
        title = re.search(r"<title>(.*?)</title>", r.head).group(1)
        desc = re.search(r'name="description" content="(.*?)"', r.head).group(1)
        assert x["title"] in title and len(title) <= 65 and title not in titles
        assert 90 <= len(desc) <= 165 and desc not in descs
        titles.add(title), descs.add(desc)
        assert f'<link rel="canonical" href="{BASE}/{p}">' in r.head
        assert r.body.count("<h1>") == 1 and f"<h1>{x['title']}</h1>" in r.body
        ld = [json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.head, re.S)]
        kinds = {d["@type"] for d in ld}
        assert {"BreadcrumbList", "Course"} <= kinds
        course = next(d for d in ld if d["@type"] == "Course")
        assert [e["url"] for e in course["hasPart"]["itemListElement"]] == [BASE + u for _, u, _, _ in seo.path_steps(x)]
        # the steps in order, each a link with why it comes there and (for a term) its own meaning
        steps = seo.path_steps(x)
        hrefs = re.findall(r'<li><a href="([^"]+)">', r.body.split("<h2>The steps, in order</h2>")[1].split("</ol>")[0])
        assert hrefs == [u for _, u, _, _ in steps]
        own = _own(r.body)
        for n, u, m, w in steps:
            assert f"{n}: {w}" in own
        assert (i == 0) == ("Before this path" not in own) and (i == 4) == ("Next path" not in own)
        assert own.rstrip().endswith(seo.PATHS_NOTE)
        assert len(own.split()) >= 120, (x["slug"], len(own.split()))


def test_the_hub_lists_every_path_and_has_its_own_head():
    assert seo.is_known("learn/paths") is True and seo.PUBLIC["learn/paths"].index
    r = seo.render_static(BASE, "learn/paths")
    assert r.status == 200 and "<h1>Learning paths</h1>" in r.body and f'<link rel="canonical" href="{BASE}/learn/paths">' in r.head
    for x in seo.learning_paths():
        assert f'<a href="/learn/paths/{x["slug"]}">{x["title"]}</a>' in r.body
    assert '"@type": "ItemList"' in r.head and len(_own(r.body).split()) >= 120


def test_a_made_up_path_is_a_404():
    assert seo.is_known("learn/paths/not-a-path") is False
    assert seo.render_learning_path(BASE, "not-a-path") is None


def test_the_sitemap_lists_the_hub_and_every_path():
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 18))
    for p in ["learn/paths"] + [f"learn/paths/{s}" for s in SLUGS]:
        assert f"<loc>{BASE}/{p}</loc>" in xml, p


def test_the_glossary_links_every_path_and_a_term_on_a_path_says_which():
    r = seo.render_static(BASE, "glossary")
    own = r.body.split('<nav aria-label="Main pages">')[0]
    assert "<h2>Learning paths</h2>" in own
    for x in seo.learning_paths():
        assert f'href="/learn/paths/{x["slug"]}"' in own
    t = seo.render_term(BASE, "return-on-equity-roe")
    assert 'Learning path: <a href="/learn/paths/financial-ratios">Financial ratios</a>, step 3 of 14.' in t.body
    off = next(k for k in seo.TERMS if seo.path_of(k) is None)
    assert "Learning path:" not in seo.render_term(BASE, off).body


def test_describe_never_advise():
    """The paths' own words (the glossary's meanings they quote are checked with the glossary, and describe orders such as "buy and sell orders")."""
    d = json.loads(DATA.read_text())
    words = json.dumps(d, ensure_ascii=False) + " " + seo.PATHS_NOTE + " " + " ".join(x["title"] + " " + x["short"] for x in seo.learning_paths())
    for s in SLUGS:     # each page's text around its steps: the intro, the near paths and the closing lines
        own = _own(seo.render_generic(BASE, f"learn/paths/{s}").body)
        words += " " + own.split("The steps, in order")[0] + " " + own[own.rfind("All learning paths"):]
    words += " " + _own(seo.render_static(BASE, "learn/paths").body)
    clean = OK.sub(" ", words)
    assert not ADVICE.search(clean), ADVICE.search(clean)


def test_the_react_pages_read_the_same_file():
    assert COPY.read_bytes() == DATA.read_bytes()
    tsx = (ROOT / "frontend" / "src" / "learnpaths" / "LearningPaths.tsx").read_text()
    assert f'PATHS_NOTE = "{seo.PATHS_NOTE}"' in tsx
    assert seo_pages.PATH_LINKS == tuple((x["title"], f"/learn/paths/{x['slug']}", x["short"]) for x in seo.learning_paths())


def test_the_markdown_copy_exists_for_a_path():
    from finlit import seo_md
    p = "learn/paths/financial-ratios"
    r = seo.render_generic(BASE, p)
    assert seo_md.copied(p) and seo_md.canonical_of(r.head) == f"{BASE}/{p}"
    md = seo_md.to_markdown(r.body, BASE, f"{BASE}/{p}")
    assert "Return on equity" in md and "financial-ratios" in md


def test_no_two_paths_share_a_sentence_of_their_own():
    sents = Counter()
    for s in SLUGS:
        own = _own(seo.render_generic(BASE, f"learn/paths/{s}").body)
        for x in set(re.split(r"(?<=[.!?])\s+", own.split("The steps, in order")[0])):
            sents[x] += 1
    assert all(n == 1 for x, n in sents.items() if len(x.split()) > 6), [x for x, n in sents.items() if n > 1 and len(x.split()) > 6]
