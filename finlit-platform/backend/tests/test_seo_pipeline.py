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
# Stage S1 (brand and wording in search and sharing, task #661, 13 Dec 2026) emptied these lists: the share picture and the publisher logos are the
# 6 Dec pack's, and llms.txt names nothing retired. The tests below now hold that.
KNOWN_GAPS_RETIRED_IMAGES: set = set()
RETIRED_WORDS = ("FinLit IQ", "Silver", "Basic plan", "Everything stays free",     # task #283 retired the IQ; task #410 changed the plans
                 "Health Score")                                                  # the fund score is the Mutual Fund Score (S1 found the old name)
KNOWN_GAPS_LLMS_WORDS: set = set()
# Stage S2 (duplicates and soft 404s, task #662, 13 Dec 2026) emptied these lists. Measured live on 12 Dec: /sectors/zz-not-a-sector, /etfs/ZZNOTREAL,
# /funds/zz-made-up, /legal/zz-not-a-doc ... all answered 200, and /etfs/NIFTYBEES and /etfs/GOLDBEES shared one title. Now each value is looked up (web.py
# looked_up; tests/test_seo_values_662.py fetches a made-up value of every kind through the app and expects a 404) and each real one has its own head.
KNOWN_GAPS_GENERIC_HEAD: set = set()
KNOWN_GAPS_SOFT_404: set = set()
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
        if img.startswith("/share/"):       # task #919: a page's own picture, drawn on request (tests/test_share_pictures_919.py)
            continue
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


def test_the_share_picture_is_the_logo_packs_lockup_under_a_new_name_and_every_head_names_it():
    """S1: the share picture is made from the pack's lockup (make-share-images.py) under a name the 28 Nov picture never had, so WhatsApp, LinkedIn and
    X fetch it afresh; the site shell (index.html) names the same picture; the publisher logos are the pack's lockup PNG."""
    from PIL import Image
    # task #961 fix 13: the line under the logo changed, so a new name again (finlit-share-961-...) so share previews fetch it afresh
    assert seo.OG_IMAGE == "/brand/finlit-share-961-1200x630.png" and seo.PUBLISHER_LOGO == "/brand/finlit-lockup-light@1x.png"
    with Image.open(PUBLIC_DIR / seo.OG_IMAGE.lstrip("/")) as im:
        assert im.size == (1200, 630)
    shell = (PUBLIC_DIR.parent / "index.html").read_text()
    assert f'<meta property="og:image" content="{BASE}{seo.OG_IMAGE}">' in shell
    assert "og-finlit-1200x630" not in shell and "FinLit IQ" not in shell
    script = (PUBLIC_DIR.parent / "scripts" / "make-share-images.py").read_text()
    assert 'LOCKUP = "public/brand/finlit-lockup-dark@1x.png"' in script and "scripts/assets/finlit-ventures-logo" not in script.split("def pdf_logo")[0]
    head = seo.render_static(BASE, "").head
    assert f'<meta property="og:image:alt" content="{seo.OG_IMAGE_ALT}">' in head and f'<meta name="twitter:image:alt" content="{seo.OG_IMAGE_ALT}">' in head


def test_the_social_banners_exist_at_the_addresses_browser_prompt_p5_uses():
    from PIL import Image, ImageChops
    for name, size in {"linkedin-cover-1128x191.png": (1128, 191), "x-header-1500x500.png": (1500, 500),
                       "youtube-banner-2560x1440.png": (2560, 1440), "facebook-cover-1640x624.png": (1640, 624)}.items():
        f = PUBLIC_DIR / "brand" / "social" / name
        assert f.is_file(), f"/brand/social/{name} (browser prompt P5 opens it)"
        assert f"https://finlitventures.com/brand/social/{name}" in (PUBLIC_DIR.parents[1] / "docs" / "search-growth" / "BROWSER-PROMPTS-2026-12.md").read_text()
        with Image.open(f) as im:
            assert im.size == size
            if name.startswith("youtube"):                 # everything that is not background sits inside the 1546 x 423 middle every screen shows
                rgb = im.convert("RGB")
                bg = rgb.getpixel((0, 0))
                left, top, right, bottom = ImageChops.difference(rgb, Image.new("RGB", rgb.size, bg)).getbbox()   # the drawn part
                assert (left, top) >= ((2560 - 1546) // 2, (1440 - 423) // 2) and (right, bottom) <= ((2560 + 1546) // 2, (1440 + 423) // 2)


def test_the_blog_describes_and_never_advises():
    """S1: the gold and silver ETF article told the reader what to do before buying ("Four things to check before you buy any gold or silver ETF",
    "Decide how much of your savings belongs in metals"). The blog describes; this holds every article's words, as the server and the page carry them."""
    from finlit.blog_articles import ARTICLES
    advice = re.compile(r"before you (buy|sell|invest|pick)|you should (buy|sell|hold|invest)|\bdecide how much\b|tempts you", re.I)
    words = json.dumps(ARTICLES, ensure_ascii=False)
    pages = "".join(p.read_text() for p in (PUBLIC_DIR.parent / "src" / "content" / "blog594").glob("*.html"))
    pages += (PUBLIC_DIR.parent / "src" / "content" / "blog594" / "articles.json").read_text()
    for text in (words, pages):
        assert not advice.search(text), advice.search(text).group(0)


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
