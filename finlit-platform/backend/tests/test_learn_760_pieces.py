"""Task #760 (docs/finlit-ai/PLAN.md B2, "better pieces"): the Learn sections cut at their own sub-headings, searched by FinLit AI.

1. The cut (learn/chunker.pieces): each <h3>/<h4> part, each drop-down (a company profile, a question and its answer) is a piece; a short intro joins
   the next part; a long part is cut between paragraphs; a long table every 12 rows with its header row again; no word of a section is lost; every
   piece keeps its doc, section, heading, access and as-of date; held sections are never cut.
2. The table (migration 250): the loader writes the pieces with the chunks, in the same transaction and with the same page version.
3. The search (learn/search.py): keywords, companies and (when given) our own vectors, fused; only what the plan opens; at most two pieces of one
   section; nothing in a question can break the query.
4. Where FinLit AI reads it: /api/learn/pieces, the pieces of /api/learn/ai (the Full report reaches FinLit AI now), search_documents' "learn",
   and the answer's chips (a shared memory that never holds what only a paid plan may see).
"""

import re
from collections import Counter

import numpy as np
import pytest

from finlit.learn import chunker, content, loader, search, tree
from finlit.learn import api as learn_api
from test_auth import new_client, signed_in  # noqa: F401
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

pg = pytest.mark.integration
BANKS = "A-I-financial-services--banks"
IT = "A-I-information-technology--it-software"


def _doc(sections, title="Test doc", doc_id="T-1"):
    return {"doc_id": doc_id, "title": title, "sections": sections}


def _sec(key, body, access="paid", lead="", title=None, **kw):
    return dict({"key": key, "title": title or key.title(), "access": access, "lead": lead, "body_html": body}, **kw)


def _para(n, word="word"):
    return "<p>" + " ".join(f"{word}{i}" for i in range(n)) + ".</p>"


def _words(text):
    return re.findall(r"[^\s]+", text or "")


# ---------------------------------------------------------------------------------------------------- 1. the cut
def test_a_section_is_cut_at_its_sub_headings_and_each_drop_down_is_a_piece():
    body = (_para(30, "intro") + "<h3>First risk</h3>" + _para(40, "one") + "<h3>Second risk</h3>" + _para(40, "two")
            + '<details class="kd-dd"><summary>DLF<span> ₹1,95,550 Cr</span></summary><div>' + _para(30, "dlf")
            + '<a href="/stocks/DLF">Open</a></div></details>' + _para(25, "after"))
    got = chunker.pieces(_doc([_sec("risk", body, lead="The lead line.")]), "2026-12-17")
    assert [p["heading"] for p in got] == ["Risk", "First risk", "Second risk (part 1)", "DLF ₹1,95,550 Cr", "Second risk (part 2)"]
    assert got[0]["text"].startswith("The lead line.")                     # the section's one-line answer opens its first piece
    assert got[3]["symbols"] == ["DLF"] and "dlf0" in got[3]["text"]
    assert all(p["section_key"] == "risk" and p["access"] == "paid" and p["as_of"] == "2026-12-17" and p["doc_title"] == "Test doc" for p in got)
    assert [p["piece_no"] for p in got] == list(range(1, len(got) + 1)) and all(p["pieces_in_section"] == len(got) for p in got)


def test_a_short_intro_joins_the_part_after_it_and_a_short_section_stays_whole():
    got = chunker.pieces(_doc([_sec("cos", "<p>The 15 largest.</p><h3>TCS</h3>" + _para(60, "tcs")),
                               _sec("glance", _para(40, "g"), access="free")]), "d")
    assert len(got) == 2
    assert got[0]["heading"] == "TCS" and got[0]["text"].startswith("The 15 largest.")
    assert got[1]["heading"] == "Glance" and got[1]["access"] == "free"


def test_a_long_part_is_cut_between_paragraphs_into_numbered_parts():
    body = "<h3>Demand</h3>" + "".join(_para(90, f"p{i}w") for i in range(6))      # 540 words under one heading
    got = chunker.pieces(_doc([_sec("demand", body)]), "d")
    assert len(got) >= 2 and all(len(_words(p["text"])) <= chunker.MAX_WORDS for p in got)
    assert [p["heading"] for p in got] == [f"Demand (part {i})" for i in range(1, len(got) + 1)]
    for p in got:                                                           # never cut inside a paragraph: each paragraph is all in or all out
        for i in range(6):
            assert sum(1 for w in _words(p["text"]) if w.startswith(f"p{i}w")) in (0, 90)


def test_a_long_table_is_cut_every_twelve_rows_with_its_header_row_again():
    rows = "".join(f'<tr><td><a href="/stocks/CO{i}">Company {i}</a></td><td>{i}.0</td></tr>' for i in range(30))
    body = "<p>The peers.</p><table><thead><tr><th>Company</th><th>P/E</th></tr></thead><tbody>" + rows + "</tbody></table>"
    got = chunker.pieces(_doc([_sec("peer", body)]), "d")
    tables = [p for p in got if p["table_rows"]]
    assert sum(len(p["table_rows"]) - 1 for p in tables) == 30               # every row, none dropped (a chunk keeps 40 rows at most)
    assert all(p["table_rows"][0] == "Company · P/E" and len(p["table_rows"]) <= 1 + chunker.TABLE_ROWS for p in tables)
    assert sorted(s for p in tables for s in p["symbols"]) == sorted(f"CO{i}" for i in range(30))


def test_held_and_unwritten_sections_are_never_cut():
    got = chunker.pieces(_doc([_sec("a", _para(30), held=True), _sec("b", _para(30), writing=True), _sec("c", _para(30))]), "d")
    assert [p["section_key"] for p in got] == ["c"]


def test_every_section_of_every_doc_keeps_every_word_in_its_pieces():
    """Nothing missed: over the whole library (590 views), each section's prose words and table rows are all in its pieces, and no piece is longer
    than a short page."""
    total = 0
    for doc_id, view in content.every_view():
        d = loader.checked(content.stored(doc_id, view))[0]
        ps = chunker.pieces(d, "d")
        total += len(ps)
        by = {}
        for p in ps:
            by.setdefault(p["section_key"], []).append(p)
        for s in d["sections"]:
            if s.get("held") or s.get("writing"):
                assert s["key"] not in by
                continue
            prose, rows = chunker._text(s.get("body_html") or "")
            mine = by.get(s["key"]) or []
            assert mine, (doc_id, view, s["key"])
            have = Counter(" ".join(p["heading"] + " " + p["text"] for p in mine).split())      # a sub-heading's words are its piece's heading
            assert not Counter(prose.split()) - have, (doc_id, view, s["key"])
            got_rows = {r for p in mine for r in p["table_rows"]}
            assert set(rows) <= got_rows, (doc_id, view, s["key"])
            assert all(len(p["text"].split()) + sum(len(r.split()) for r in p["table_rows"]) <= 480 for p in mine), (doc_id, view, s["key"])
    assert total > 11000


def test_the_deep_reports_company_snapshots_are_one_piece_each_with_their_symbol():
    d = loader.checked(content.stored(IT, "full"))[0]
    cos = [p for p in chunker.pieces(d, "d") if p["section_key"] == "cos"]
    named = {p["heading"]: p["symbols"] for p in cos if p["symbols"]}
    assert named["Tata Consultancy Services"] == ["TCS"] and named["Infosys"] == ["INFY"] and len(named) == 15
    faq = [p for p in chunker.pieces(d, "d") if p["section_key"] == "faq"]
    assert len(faq) == 8 and all(p["heading"].endswith("?") for p in faq)


# ---------------------------------------------------------------------------------------------------- 3. the search, pure parts
def test_access_levels_follow_the_plans():
    assert search.access_levels("out") == ["free"] and search.access_levels("free") == ["free"]
    assert search.access_levels("gold") == ["free", "paid"] and search.access_levels("plat") == ["free", "paid"]


def test_nothing_in_a_question_can_break_the_query():
    q = "What's HDFC Bank's NPA? ') | !! & <-> :* \\ ; DROP TABLE x; --"
    tq = search.or_query(q)
    assert all(re.fullmatch(r"'[a-z0-9.&-]+'", t.strip()) for t in tq.split("|"))
    assert search.or_query("what is the") == "" and "hdfc" in tq and "npa" in tq


def test_a_symbol_counts_in_capitals_or_when_it_is_not_a_plain_word():
    assert search.symbols_in("how did TCS and m&m do? a good idea. persistent", ["TCS", "M&M", "IDEA", "PERSISTENT", "INFY"]) == ["TCS", "M&M", "PERSISTENT"]
    assert search.symbols_in("tcs results", ["TCS"]) == []


def test_a_finance_acronym_meant_as_the_acronym_is_not_the_company():
    # OWN-AI, 22 Dec 2026 (AI-CONTENT's PFT-24): "TCS" is tax collected at source when the question says so, Tata Consultancy Services otherwise
    for q in ("TCS on foreign remittance under LRS", "How much can a resident Indian send abroad each year under LRS, and what TCS applies?",
              "How is TCS collected on overseas tour packages?", "Can I claim TCS in my ITR?"):
        assert search.symbols_in(q, ["TCS", "INFY"]) == [] and search.means_the_acronym("TCS", q)
    for q in ("What is TCS's Q3 margin?", "TCS revenue from overseas clients", "How has TCS done this year?", "Compare TCS and INFY"):
        assert "TCS" in search.symbols_in(q, ["TCS", "INFY"]) and not search.means_the_acronym("TCS", q)
    assert not search.means_the_acronym("INFY", "INFY on foreign remittance under LRS")         # only the acronyms in the table


def test_a_rare_word_counts_for_more_than_a_common_one():
    assert search.idf(13000, 5) > 3 * search.idf(13000, 2000) > 0


def test_fusion_and_spread():
    assert search.fuse(["a", "b", "c"], ["c", "a"])[:2] == ["a", "c"]
    refs = ["d#cos~1", "d#cos~2", "d#cos~3", "d#risk~1"]
    assert search.spread(refs, 3) == ["d#cos~1", "d#cos~2", "d#risk~1"]


def test_the_citation_names_doc_section_heading_and_day():
    assert search.cite_of("Banks", "Risks", "2. Bad loans", "2026-12-17T10:00:00+00:00") == "FinLit Learn: Banks › Risks › 2. Bad loans · 17 Dec 2026"
    assert search.cite_of("Banks", "Risks", "Risks", None) == "FinLit Learn: Banks › Risks"
    assert search.link_of("/learn/x", "full", "cos") == "/learn/x?view=full#cos" and search.link_of("/learn/x", "quick", "g") == "/learn/x#g"


def test_the_website_makes_no_query_vector_unless_switched_on(monkeypatch):
    monkeypatch.delenv("OWN_QUERY_VECTORS", raising=False)
    assert search.query_vector("gross npa of banks") == (None, None)


# ---------------------------------------------------------------------------------------------------- 2 and 3. the table and the search, live
@pg
async def test_the_loader_writes_the_pieces_with_the_chunks_and_the_same_page_version(store):  # noqa: F811
    got = await _seed(store)
    assert got["pieces"] > got["chunks"] > 9000
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM ai_piece") == got["pieces"]
        assert await conn.fetchval("SELECT count(*) FROM ai_piece p WHERE NOT EXISTS (SELECT 1 FROM ai_chunk c WHERE c.chunk_id = p.chunk_id)") == 0
        assert await conn.fetchval("SELECT count(*) FROM ai_piece p JOIN ai_chunk c USING (chunk_id) WHERE p.page_version <> c.page_version "
                                   "OR p.access <> c.access OR p.as_of <> c.as_of") == 0
        assert await conn.fetchval("SELECT count(DISTINCT chunk_id) FROM ai_piece") == await conn.fetchval("SELECT count(*) FROM ai_chunk")
        r = await conn.fetchrow("SELECT * FROM ai_piece WHERE piece_id LIKE $1 AND heading = 'Tata Consultancy Services'", f"{IT}:full#cos~%")
        assert r["symbols"] == ["TCS"] and r["view"] == "full" and r["access"] == "paid"
        # a second write replaces a doc's pieces, never adds to them
        again = await loader.sync(store.pool, force=True)
        assert again["pieces"] == got["pieces"] and await conn.fetchval("SELECT count(*) FROM ai_piece") == got["pieces"]


@pg
async def test_the_search_finds_the_piece_and_keeps_paid_text_from_free_plans(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        paid = await search.search(conn, "How did TCS do in its latest quarter?", "plat", doc_ids=[IT], limit=6)
        assert any(p["heading"] == "Tata Consultancy Services" and p["view"] == "full" for p in paid)
        top = paid[0]
        assert top["cite"].startswith("FinLit Learn: ") and top["link"].startswith(tree.by_id()[IT]["slug"]) and top["as_of"]
        free = await search.search(conn, "How did TCS do in its latest quarter?", "free", doc_ids=[IT], limit=6)
        assert free and all(p["access"] == "free" for p in free)
        both = await search.search(conn, "What is the H-1B fee change?", "out", limit=6)
        assert any(p["doc_id"] == IT and p["section"] for p in both) and all(p["access"] == "free" for p in both)
        sym = await search.search(conn, "latest quarter", "gold", symbols=["INFY"], limit=6)
        assert sym and "INFY" in sym[0]["symbols"]
        many = await search.search(conn, "company snapshot revenue profit margin", "plat", doc_ids=[IT], limit=8)
        per = {}
        for p in many:
            per[p["piece"].rsplit("~", 1)[0]] = per.get(p["piece"].rsplit("~", 1)[0], 0) + 1
        assert max(per.values()) <= search.MAX_PER_SECTION
        assert isinstance(await search.search(conn, "') | !! & <-> :* DROP", "plat"), list)       # any text is a safe query
        assert await search.search(conn, "the of and", "plat") == []


@pg
async def test_a_tax_question_about_tcs_finds_the_tax_piece_not_the_companys(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        added = await conn.execute(
            "INSERT INTO ai_piece (piece_id, chunk_id, doc_id, view, section_key, piece_no, heading, access, as_of, text, table_rows, symbols, "
            "tokens_est, page_version, embed_sha, tsv) SELECT 'lrs-test#faq~1', chunk_id, doc_id, view, 'faq', 1, 'What TCS applies under LRS?', "
            "'free', as_of, $2, '{}', '{}', 40, page_version, 'x', "
            "setweight(to_tsvector('english', 'What TCS applies under LRS?'), 'A') || setweight(to_tsvector('english', $2), 'B') FROM ai_piece WHERE piece_id LIKE $1 AND access = 'free' LIMIT 1",
            f"{IT}:%", "A resident may send up to $250,000 abroad a year under the Liberalised Remittance Scheme (LRS); tax collected at "
            "source (TCS) applies on remittances above ₹10 lakh.")
        assert added == "INSERT 0 1"
        q = "How much can a resident Indian send abroad each year under LRS, and what TCS applies?"
        got = await search.search(conn, q, "plat", limit=6)
        assert got and got[0]["heading"] == "What TCS applies under LRS?"
        assert not any(p["heading"] == "Tata Consultancy Services" for p in got)
        co = await search.search(conn, "How did TCS do in its latest quarter?", "plat", doc_ids=[IT], limit=6)
        assert any(p["heading"] == "Tata Consultancy Services" for p in co)                       # the company question still finds it


@pg
async def test_the_meaning_list_joins_when_a_query_vector_is_given(store, monkeypatch):  # noqa: F811
    await _seed(store)
    from finlit.ask import ownvec
    seen = {}

    async def fake(conn, src, qv, model, refs=None, top=60):
        seen["args"] = (src, model, len(refs or []))
        return [(r, 0.9) for r in sorted(r for r in refs if r.startswith(f"{BANKS}:full#risk~"))[:3]]
    monkeypatch.setattr(ownvec, "search", fake)
    async with store.pool.acquire() as conn:
        got = await search.search(conn, "zzzz qqqq", "gold", qv=np.zeros(384, dtype=np.float32), model="m1", limit=3)
    assert seen["args"][0] == "learn" and seen["args"][1] == "m1" and seen["args"][2] > 9000
    assert got and all(p["piece"].startswith(f"{BANKS}:full#risk~") for p in got)


# ---------------------------------------------------------------------------------------------------- 4. where FinLit AI reads it
@pg
async def test_the_pieces_route_and_the_ai_read_bring_the_full_report_to_finlit_ai(app):  # noqa: F811
    await _seed(app.state.store)
    slug = tree.by_id()[IT]["slug"]
    async with new_client(app) as out:
        r = await out.get("/api/learn/pieces", params={"q": "How did TCS do in its latest quarter?"})
        assert r.status_code == 200 and "no-store" in r.headers["cache-control"]
        assert r.json()["pieces"] and all(p["access"] == "free" for p in r.json()["pieces"])     # signed out: the free sections only
        assert (await out.get("/api/learn/pieces", params={"q": "x"})).json()["pieces"] == []
    g = await signed_in(app, "pieces760g@example.com", plan="gold")
    try:
        r = (await g.get("/api/learn/pieces", params={"q": "How did TCS do in its latest quarter?", "id": slug})).json()
        assert r["searched"] == "one doc" and any(p["heading"] == "Tata Consultancy Services" for p in r["pieces"])
        ai = (await g.get("/api/learn/ai", params={"id": slug, "q": "Why did Persistent's profit fall when its revenue rose?"})).json()
        assert ai["found"] and any(p["view"] == "full" for p in ai["pieces"]) and "pieces:" in ai["rule"]
        lib = (await g.get("/api/learn/ai", params={"q": "Why did Persistent's profit fall when its revenue rose?"})).json()
        assert lib["found"] is False and lib["pieces"]
        chips = learn_api.chips({"id": "", "query": "Why did Persistent's profit fall when its revenue rose?"})
        assert chips and chips[0]["to"].startswith("/learn/")
    finally:
        await g.aclose()


def test_the_shared_chip_memory_never_holds_a_paid_pieces_heading():
    learn_api.PIECE_LINKS.clear()
    learn_api.remember_pieces("Q one", [
        {"link": "/learn/x?view=full#cos", "cite": "FinLit Learn: X › Company snapshots › Infosys · 17 Dec 2026", "access": "paid",
         "doc": "X", "section": "Company snapshots", "as_of": "2026-12-17T10:00:00+00:00"},
        {"link": "/learn/x?view=full#faq", "cite": "FinLit Learn: X › Questions › Why? · 17 Dec 2026", "access": "free",
         "doc": "X", "section": "Questions", "as_of": "2026-12-17T10:00:00+00:00"}])
    got = learn_api.piece_chips("q  ONE")
    assert got[0] == {"to": "/learn/x?view=full#cos", "label": "FinLit Learn: X › Company snapshots · 17 Dec 2026"}
    assert got[1]["label"].endswith("Why? · 17 Dec 2026")
    from finlit.ask.pages import page_links
    links = page_links([("search_documents", {"query": "Q one"})])
    assert links[0]["to"] == "/documents" and links[1]["to"] == "/learn/x?view=full#cos"
    learn_api.PIECE_LINKS.clear()


async def test_search_documents_adds_the_learn_pieces_and_says_how_to_cite_them(monkeypatch):
    from finlit.ask import passages

    async def funnel(store, query, a, **kw):
        return {"pages": [], "searched": 0}, None
    monkeypatch.setattr(passages, "funnel_search", funnel)

    class GW:
        app = None
        calls = []

        async def json(self, path, params=None, **kw):
            self.calls.append((path, params))
            return {"pieces": [{"piece": "p1", "cite": "FinLit Learn: Banks › Risks · 17 Dec 2026", "link": "/learn/b#risk"}] * 5}
    gw = GW()
    out = await passages.search_documents(gw, {"query": "bank bad loans", "symbol": "HDFCBANK"})
    body = out.data
    assert len(body["learn"]) == 3 and gw.calls[0] == ("/api/learn/pieces", {"q": "bank bad loans", "symbols": "HDFCBANK", "limit": 3})
    assert any("never as a company filing" in n for n in out.notes)

    class Empty(GW):
        async def json(self, path, params=None, **kw):
            raise RuntimeError("down")
    out = await passages.search_documents(Empty(), {"query": "bank bad loans"})
    assert "learn" not in out.data                                              # a Learn outage never breaks the filing search
