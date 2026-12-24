"""A piece's text and table rows are stored as a reader sees them ("P&K", not "P&amp;K"), like its heading (#2576). Before this, about 3,400
pieces carried an entity in their text: FinLit AI's no-model answer already unescaped them (ladder.plain_pieces), but a section card quoting a
piece (ask/cards.section_card) showed "P&amp;K fertilisers" to a member, and our own vectors embedded the escaped text. Postgres's keyword index
reads "&amp;" and "&" alike (to_tsvector parses the entity), so search ranking does not move. content_hash "v6" writes the pieces again
(AI-CONTENT, 24 Dec 2026, the coordinator's decision)."""
import html
import html.entities
import re

import pytest

from finlit.ask import cards
from finlit.learn import chunker, content, loader
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

FERT = "A-B-chemicals--fertilizers-agrochemicals--fertilizers"
ENTITY = re.compile(r"&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]*);")


def _entities(text: str) -> list:
    """Real HTML entities in a text ("&amp;", "&#x27;"), not a name followed by a semicolon ("L&T;")."""
    return [m.group(0) for m in ENTITY.finditer(text) if m.group(0).startswith("&#") or m.group(0)[1:] in html.entities.html5]


def test_text_and_table_rows_are_read_as_a_reader_sees_them():
    prose, rows = chunker._text("<p>P&amp;K fertilisers &gt; urea</p><table><tr><th>R&amp;D</th><th>Share</th></tr>"
                                "<tr><td>Coromandel &amp; Co</td><td>1.2%</td></tr></table>")
    assert prose == "P&K fertilisers > urea"
    assert rows == ["R&D · Share", "Coromandel & Co · 1.2%"]


def test_no_stored_piece_text_or_table_row_in_the_library_carries_an_entity():
    """Every entity is read once, as the page shows it. The only ones left are those the page itself shows, because its HTML escapes them twice
    ("&amp;amp;" shows "&amp;"): a fault in the report's text, routed to its generator's owner and listed here, so a new one fails this test."""
    bad, shown = [], []
    for doc_id, view in content.every_view():
        d = loader.checked(content.stored(doc_id, view))[0]
        body = {s["key"]: s.get("body_html") or "" for s in d["sections"]}
        for p in chunker.pieces(d, "d"):
            for t in [p["text"], *p["table_rows"], chunker.embed_text(p["text"], p["table_rows"])]:
                for e in _entities(t):
                    (shown if "&amp;" + e[1:] in body[p["section_key"]] else bad).append((doc_id, view, p["section_key"], e))
    assert not bad, bad[:10]
    # 24 Dec 2026: one link text in the refineries report, "Mangalore Refinery &amp;amp; Petrochemicals", read in its text and in what it embeds
    assert {(d, s) for d, _, s, _ in shown} <= {("A-B-oil-gas-consumable-fuels--petroleum-products--refineries-marketing", "cos")}, shown


def test_the_content_hash_moves_so_the_pieces_are_written_again():
    import inspect
    assert 'h.update(b"v6")' in inspect.getsource(content.content_hash)


@pytest.mark.integration
async def test_a_section_card_quoting_a_piece_shows_no_entity(store):  # noqa: F811
    """The whole path a member sees: the loader stores the pieces, cards.section_card quotes them. Fails on the old code ("P&amp;K")."""
    await _seed(store)
    async with store.pool.acquire() as conn:
        lib = await cards.library(conn, fresh=True)
        card = await cards.section_card(conn, "pol", lib.docs[FERT], ["free", "paid"])
        stored = await conn.fetchval("SELECT string_agg(text, ' ') FROM ai_piece WHERE doc_id = $1 AND section_key = 'pol'", FERT)
    assert card and "P&K" in card["text"] and not ENTITY.search(card["text"]), card
    assert "P&K" in stored and not ENTITY.search(stored)
