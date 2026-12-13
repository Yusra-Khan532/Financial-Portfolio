"""Task #560 (13 Dec 2026): 6 filings failed with "the text could not be kept (database)". A PDF's text can hold a NUL or a lone UTF-16
surrogate, and PostgreSQL's jsonb refuses both, so the whole document was lost. docstore.pg_text makes the text storable."""
import asyncio
import json

from finlit.ask import docstore
from finlit.ask.docstore import pg_text


def test_plain_text_is_unchanged():
    s = "Revenue up 12% · ₹1,234 crore — Q2 FY27 😀"
    assert pg_text(s) is s


def test_nul_is_dropped():
    assert pg_text("a\x00b") == "ab"


def test_lone_surrogates_become_replacement_char():
    out = pg_text("x\ud800y\udfffz")
    assert out == "x�y�z"
    out.encode("utf-8")                              # storable: no surrogate left
    assert "\\ud" not in json.dumps([out])           # jsonb sees no surrogate escape


def test_non_text_becomes_empty():
    assert pg_text(None) == "" and pg_text(5) == ""


class _Conn:
    def __init__(self, seen):
        self.seen = seen

    async def execute(self, sql, *args):
        if sql.lstrip().upper().startswith("INSERT INTO DOCUMENT_PAGES"):
            pages = json.loads(args[5])
            for p in pages:                            # what jsonb would refuse
                assert "\x00" not in p
                p.encode("utf-8")
            self.seen.append(pages)

    async def fetch(self, *a, **k):
        return []

    async def fetchrow(self, *a, **k):
        return None


class _Acq:
    def __init__(self, seen):
        self.c = _Conn(seen)

    async def __aenter__(self):
        return self.c

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, seen):
        self.seen = seen

    def acquire(self):
        return _Acq(self.seen)


class _Store:
    def __init__(self):
        self.seen = []
        self.pool = _Pool(self.seen)


def test_put_pages_keeps_a_document_with_bad_characters():
    st = _Store()
    ok = asyncio.run(docstore.put_pages(st, "https://example.com/a.pdf", "tcs", "Results filing", "t", "2026-10-10",
                                        ["page one\x00", "broken \ud835 font"]))
    assert ok is True
    assert st.seen == [["page one", "broken � font"]]
