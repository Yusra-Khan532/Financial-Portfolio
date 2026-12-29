"""Task #919: every share picture a public page names can be fetched, has the size the page says, and may be shown by other sites and by image search.

A picture that is missing, of another size or held to our own site (Cross-Origin-Resource-Policy: same-site) is a share preview or a Google Images
preview that stays empty, and no page of ours looks wrong."""
import re
import struct
from pathlib import Path
from urllib.robotparser import RobotFileParser

import pytest

from finlit import seo
from finlit.blog_articles import ARTICLES
from finlit.web import shared_image

PUBLIC = Path(__file__).resolve().parents[2] / "frontend" / "public"
BASE = "https://finlitventures.com"
PAGES = {"home": lambda: seo.render_static(BASE, ""), "blog": lambda: seo.render_blog_home(BASE),
         **{f"blog/{a['slug']}": (lambda a=a: seo.render_blog_article(BASE, a)) for a in ARTICLES}}


def _pictures(head: str) -> set:
    found = set(re.findall(r'<meta (?:property="og:image"|name="twitter:image") content="([^"]+)"', head))
    return found | set(re.findall(r'"(https://finlitventures\.com/blog/og/[^"]+)"', head))   # the articles' structured data


def _size(f: Path) -> tuple:
    data = f.read_bytes()[:24]
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f
    return struct.unpack(">II", data[16:24])


@pytest.mark.parametrize("page", sorted(PAGES))
def test_the_share_picture_exists_has_its_size_and_may_be_shown_elsewhere(page):
    head = PAGES[page]().head
    pictures = _pictures(head)
    assert pictures
    robots = RobotFileParser()
    robots.parse((PUBLIC / "robots.txt").read_text().splitlines())
    for url in pictures:
        assert url.startswith(BASE + "/"), url
        rel = url[len(BASE) + 1:].split("?")[0]
        assert _size(PUBLIC / rel) == (1200, 630), rel
        assert shared_image(rel), rel
        assert robots.can_fetch("Googlebot-Image", url), url
    assert '<meta property="og:image:width" content="1200">' in head and '<meta property="og:image:height" content="630">' in head
    assert "max-image-preview:large" in head
