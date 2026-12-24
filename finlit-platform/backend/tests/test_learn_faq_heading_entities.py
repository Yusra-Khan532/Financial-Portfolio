"""A FAQ question asked word for word finds its own answer even when the page writes it with an entity: "Metals &amp; Mining" in the HTML is
"Metals & Mining" to a reader and to a member typing it. The stored piece heading (ai_piece.heading) is what ladder.written_for, learn.search.is_asked
and the search's FAQ-first lead (search._asked_faq_first) compare with the question, so chunker stores it as a reader sees it (AI-CONTENT, 24 Dec
2026, the coordinator's ask; 37 drop-down and 298 sub-headings across the library changed, none now carries an entity)."""
import re

import pytest

from finlit.ask import ladder
from finlit.learn import chunker, content, loader, search
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

Q = "What does the Metals & Mining sector include?"
ENTITY = re.compile(r"&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z]+);")


def _faq_piece(doc_id: str, view: str, question: str):
    d = loader.checked(content.stored(doc_id, view))[0]
    return next(p for p in chunker.pieces(d, "d") if p["section_key"] == "faq" and p["heading"] == question)


def test_a_heading_is_stored_as_a_reader_sees_it():
    assert chunker._heading("Why did BEL&#x27;s order book fall?") == "Why did BEL's order book fall?"
    assert chunker._heading('Lloyds Metals &amp; Energy<span class="kd-mut kd-sm"> · NSE</span>') == "Lloyds Metals & Energy · NSE"
    parts = chunker.parts_of("<h3>Oil &amp; Gas</h3><p>x</p><details><summary>What changed in SEBI&#x27;s F&amp;O rules?</summary><p>y</p></details>")
    assert {h for h, _ in parts if h} == {"Oil & Gas", "What changed in SEBI's F&O rules?"}


def test_the_asked_question_matches_its_faq_heading_word_for_word():
    p = _faq_piece("A-S-metals-mining", "quick", Q)
    assert ladder.written_for(p, Q) and search.is_asked(Q, p["heading"])
    # the heading as it was stored before: the member's exact question did not match it
    assert not ladder.written_for(dict(p, heading="What does the Metals &amp; Mining sector include?"), Q)


def test_no_stored_heading_in_the_library_carries_an_entity():
    bad = []
    for doc_id, view in content.every_view():
        for p in chunker.pieces(loader.checked(content.stored(doc_id, view))[0], "d"):
            if ENTITY.search(p["heading"]):
                bad.append((doc_id, view, p["heading"][:80]))
    assert not bad, bad[:10]


def test_the_content_hash_moves_so_the_pieces_are_written_again():
    # loader.sync writes again only when content.content_hash() changes; "v5" carries this change to every stored heading on the next sync
    import inspect
    assert 'h.update(b"v5")' in inspect.getsource(content.content_hash)


@pytest.mark.integration
async def test_learn_search_leads_with_the_faq_asked_word_for_word(store):  # noqa: F811
    """The whole path: the loader stores the pieces, search._asked_faq_first reads ai_piece.heading, and the FAQ asked word for word comes first."""
    await _seed(store)
    async with store.pool.acquire() as conn:
        stored = await conn.fetchval("SELECT heading FROM ai_piece WHERE doc_id = 'A-S-metals-mining' AND view = 'quick' AND section_key = 'faq' "
                                     "AND heading LIKE 'What does the Metals%'")
        top = await search.search(conn, Q, "free", limit=6)
    assert stored == Q
    assert top[0]["doc_id"] == "A-S-metals-mining" and top[0]["heading"] == Q, [p["piece"] for p in top]
