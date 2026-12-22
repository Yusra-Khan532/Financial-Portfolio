"""Task #665: a glossary term's crawler page carries every part its card shows people: How FinLit measures it, Where to find it on FinLit and the
Worked example (task #621), in the card's words, with the note still last."""
import re
from pathlib import Path

from finlit import seo
from test_seo import BASE
from test_seo_company import visible

PARTS_TSX = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "p1" / "gloss" / "GlossParts.tsx").read_text()
FULL = "return-on-equity-roe"   # a term with all three parts


def _own(r) -> str:
    return visible(r.body.split('<nav aria-label="Main pages">')[0])


def test_the_example_note_and_part_names_are_the_cards():
    assert re.search(r'EXAMPLE_NOTE = "([^"]+)";', PARTS_TSX).group(1) == seo.TERM_EXAMPLE_NOTE
    for name in ("Where to find it on FinLit", "Worked example"):
        assert f">{name}<" in PARTS_TSX
    assert 'symbol: "TCS"' in PARTS_TSX and seo.TERM_COMPANY == "TCS"   # the card's fallback company


def test_a_term_with_every_part_shows_each_on_its_crawler_page():
    t, r = seo.TERMS[FULL], seo.render_term(BASE, FULL)
    own = _own(r)
    assert f"How FinLit measures it {t['finlit']}" in " ".join(own.split()) and "<h2>How FinLit measures it</h2>" in r.body   # task #913: a heading, as on the card
    assert "<h2>Where to find it on FinLit</h2>" in r.body and "<h2>Worked example</h2>" in r.body
    for w in t["where"]:
        assert f'href="{w["href"].replace("{company}", "TCS").replace("&", "&amp;")}"' in r.body and w["label"] in own
    for step in t["example"]:
        assert step.replace("**", "") in own
    assert own.rstrip().endswith(seo.TERM_NOTE) and seo.TERM_EXAMPLE_NOTE in own
    assert r.body.count('href="/compare"') == 1   # a place the parts link to is not repeated by the shared links


def test_a_term_without_the_parts_is_as_before():
    plain = next(k for k, t in seo.TERMS.items() if not t.get("where") and not t.get("example") and not t.get("finlit"))
    r = seo.render_term(BASE, plain)
    assert "Where to find it on FinLit" not in r.body and "Worked example" not in r.body and "How FinLit measures it" not in r.body
    assert _own(r).rstrip().endswith(seo.TERM_NOTE)


def test_every_term_with_parts_renders_them():
    for k, t in seo.TERMS.items():
        if t.get("where") or t.get("example") or t.get("finlit"):
            own = _own(seo.render_term(BASE, k))
            assert (not t.get("finlit") or "How FinLit measures it" in own) and (not t.get("example") or seo.TERM_EXAMPLE_NOTE in own), k
