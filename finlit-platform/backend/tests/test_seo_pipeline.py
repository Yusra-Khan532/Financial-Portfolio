"""Search pipeline guard (re-audit of 12 Dec 2026, docs/search-growth/AUDIT-2026-12-12.md and PROGRESS.md "Pipeline").

The 6 Dec logo pack, the design-pack pages and the moved addresses changed the site without anyone noticing what search engines and share previews
then received. These tests stop that happening again. Each one has a KNOWN_GAPS list: the problems found on 12 Dec, each with the pipeline stage that
fixes it.
- A problem that is not on the list fails the build (something new broke).
- A problem on the list that is gone also fails the build, so the stage that fixes it empties its line in the same pull request and the guard then
  holds the fix.
"""
import hashlib
import json
import re
from pathlib import Path

from finlit import seo

BASE = "https://finlitventures.com"
PUBLIC_DIR = Path(__file__).resolve().parents[2] / "frontend" / "public"

# The 28 Nov 2026 walking-figure artwork, by content, so a file renamed or copied is still recognised (CLAUDE.md: the 6 Dec pack replaced it).
RETIRED_ART_SHA1 = {
    "698e6229d56adc0403e76597504ba62687b83761": "og-finlit-1200x630.png (28 Nov share image)",
    "17f4cc7f113e5d7e8ad4088d1b660597127fee8f": "brand/finlit-ventures-logo-dark.png",
    "a5cec6ad16d56487b0f625249caa51cbc58b2a71": "brand/finlit-ventures-logo-dark.webp",
    "4ee05dbb038eee2c0a5cdc5399f629f3217e5e46": "brand/finlit-ventures-logo-light.png",
    "396712f9b72aa2f57085f1700e03871dd7cb9a5e": "brand/finlit-ventures-logo-light.webp",
    "4a7c13a80dc643d15397caccc0ed913d688285c7": "brand/finlit-ventures-logo-on-dark.png",
    "29714839d36ae3c82767c56da6ca3e8c9ed87936": "brand/finlit-ventures-logo-on-light.png",
    "2c5ce1ae90afc4b7faad7aed88175b89710b3b1b": "brand/finlit-ventures-pdf-logo.jpg",
}
# Stage S1 (brand and wording in search and sharing) removes these and empties the lists.
KNOWN_GAPS_RETIRED_IMAGES = {"/og-finlit-1200x630.png", "/brand/finlit-ventures-logo-light.png"}
RETIRED_WORDS = ("FinLit IQ", "Silver", "Basic plan", "Everything stays free")    # task #283 retired the IQ; task #410 changed the plans
KNOWN_GAPS_LLMS_WORDS = {"FinLit IQ", "Silver"}
# Stage S2 (duplicates and soft 404s): addresses with a value in them that get one generic, indexable head for every value, and a made-up value that
# answers 200 instead of 404 (measured live on 12 Dec: /sectors/zz-not-a-sector, /etfs/ZZNOTREAL, /funds/zz-made-up, /legal/zz-not-a-doc ... all 200).
KNOWN_GAPS_GENERIC_HEAD = {"learn/fno-academy", "ipo", "funds", "etfs", "prism", "sectors", "blog", "superinvestors", "superinvestors/name", "timeline"}
KNOWN_GAPS_SOFT_404 = KNOWN_GAPS_GENERIC_HEAD | {"legal"}
# A permanent redirect lands on a page search may index, except where the new page is deliberately kept out of search.
REDIRECT_TO_PRIVATE_OK = {
    "sector-rotation": "Sector Rotation is a Gold-only page (SectorGoldOnly), noindex on purpose; the old link from stock pages still reaches it",
    "score-screener": "the Advanced stock screener is plan-gated and noindex; the retired Basic screener's address opens it (task #283)",
    "screener/advanced": "the same Advanced stock screener (task #394)",
}


def _images_in(html: str) -> set:
    found = set(re.findall(r'<meta property="og:image" content="([^"]+)"', html))
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        def walk(v, key=""):
            if isinstance(v, dict):
                for k, x in v.items():
                    walk(x, k)
            elif isinstance(v, list):
                for x in v:
                    walk(x, key)
            elif isinstance(v, str) and key in ("logo", "image", "url") and re.search(r"\.(png|jpe?g|webp|svg)(\?|$)", v):
                found.add(v)
        walk(json.loads(raw))
    return {u.replace(BASE, "").split("?")[0] for u in found}


def _every_head() -> str:
    """The heads of every page type seo.py can build without the database: each public page, the blog and its articles, a journal post, a Learn doc."""
    from finlit.blog_articles import ARTICLES
    out = [seo.render_static(BASE, p).head for p in seo.PUBLIC]
    out += [seo.render_blog_article(BASE, a).head for a in ARTICLES]
    out.append(seo.render_journal_post(BASE, {"slug": "a-post", "title": "A post", "summary": "A summary of the post for the test.", "body": "<p>Text.</p>",
                                               "sources": [], "published_at": "2026-12-01T00:00:00+00:00", "updated_at": "2026-12-02T00:00:00+00:00"}).head)
    out.append(seo.render_learn_doc(BASE, {"to": "/learn/economy/a-doc", "title": "A doc", "sections": []}).head)
    return "\n".join(out)


def test_every_image_named_in_the_crawler_html_exists_and_only_known_gaps_use_the_retired_logo():
    retired = set()
    for img in _images_in(_every_head()):
        f = PUBLIC_DIR / img.lstrip("/")
        assert f.is_file(), f"{img} is named in the crawler HTML but is not in frontend/public"
        if hashlib.sha1(f.read_bytes(), usedforsecurity=False).hexdigest() in RETIRED_ART_SHA1:
            retired.add(img)
    assert retired - KNOWN_GAPS_RETIRED_IMAGES == set(), f"new use of the retired 28 Nov logo artwork: {retired - KNOWN_GAPS_RETIRED_IMAGES} (use the 6 Dec pack)"
    assert KNOWN_GAPS_RETIRED_IMAGES - retired == set(), f"fixed: remove {KNOWN_GAPS_RETIRED_IMAGES - retired} from KNOWN_GAPS_RETIRED_IMAGES (stage S1)"


def test_the_organization_logo_is_from_the_current_logo_pack():
    logo = seo.organization(BASE)[0]["logo"].replace(BASE, "")
    data = (PUBLIC_DIR / logo.lstrip("/")).read_bytes()
    assert hashlib.sha1(data, usedforsecurity=False).hexdigest() not in RETIRED_ART_SHA1
    assert data == (PUBLIC_DIR / "brand" / "icon-512.png").read_bytes(), "the Organization logo is the pack's icon-512.png, served as given"


def test_llms_txt_names_nothing_retired_beyond_the_known_gaps():
    text = (PUBLIC_DIR / "llms.txt").read_text()
    found = {w for w in RETIRED_WORDS if re.search(r"\b" + re.escape(w) + r"\b", text)}
    assert found - KNOWN_GAPS_LLMS_WORDS == set(), f"llms.txt names something retired: {found - KNOWN_GAPS_LLMS_WORDS}"
    assert KNOWN_GAPS_LLMS_WORDS - found == set(), f"fixed: remove {KNOWN_GAPS_LLMS_WORDS - found} from KNOWN_GAPS_LLMS_WORDS (stage S1)"


def test_no_new_page_type_gets_a_generic_duplicate_head_or_answers_200_to_a_made_up_value():
    generic, soft = set(), set()
    for prefix in seo.PARAM_PREFIXES:
        path = prefix + "/zz-made-up"
        if seo.is_private(path):
            continue
        if seo.render_generic(BASE, path).robots == "index":
            generic.add(prefix)      # one title and H1 for every value: Google folds them together
        if seo.is_known(path) is True:
            soft.add(prefix)         # known without a lookup, so any value answers 200
    assert generic - KNOWN_GAPS_GENERIC_HEAD == set(), f"a new kind of page has a generic indexable head: {generic - KNOWN_GAPS_GENERIC_HEAD} (give it its own head, or noindex it)"
    assert KNOWN_GAPS_GENERIC_HEAD - generic == set(), f"fixed: remove {KNOWN_GAPS_GENERIC_HEAD - generic} from KNOWN_GAPS_GENERIC_HEAD (stage S2)"
    assert soft - KNOWN_GAPS_SOFT_404 == set(), f"a new kind of page answers 200 to any value: {soft - KNOWN_GAPS_SOFT_404} (look the value up; unknown is 404)"
    assert KNOWN_GAPS_SOFT_404 - soft == set(), f"fixed: remove {KNOWN_GAPS_SOFT_404 - soft} from KNOWN_GAPS_SOFT_404 (stage S2)"


def test_every_moved_address_lands_on_a_real_page_that_search_may_index():
    for old, new in {**seo.REDIRECTS, **seo.KEEP_QUERY}.items():
        target = seo.clean(new.split("?")[0])
        assert seo.is_known(target) is not False, f"/{old} moves to /{target}, which is not a known address"
        assert target not in seo.REDIRECTS and target not in seo.KEEP_QUERY, f"/{old} moves to /{target}, which moves again (a redirect chain)"
        if seo.is_private(target):
            assert old in REDIRECT_TO_PRIVATE_OK, f"/{old} moves to /{target}, which is noindex: point it at a public page or record why in REDIRECT_TO_PRIVATE_OK"
