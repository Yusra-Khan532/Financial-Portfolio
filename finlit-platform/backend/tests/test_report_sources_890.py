"""Task #890 (FinLit AI A14, step c): the figure-source contract (finlit/learn/sources.py, docs/finlit-ai/SOURCES.md). A figure with a document
and page links to that page; with a document only, to the document; with neither, its source and date stay as text. A src that would mislead is
refused and the figure is written unmarked. The mark survives the report sanitizer and the nightly live-figure fill."""
from finlit.learn import figures, sanitize, sources

SRC = {"doc": "HDFC Bank, results for Jul–Sep 2026", "url": "https://www.bseindia.com/xml-data/corpfiling/AttachLive/abc.pdf", "page": 5,
       "date": "2026-10-18", "kind": "results"}


def test_check_keeps_a_good_src_and_drops_a_fragment():
    s = sources.check(dict(SRC, url=SRC["url"] + "#page=9"))
    assert s == dict(SRC)


def test_check_refuses_what_would_mislead():
    assert sources.check(None) is None
    assert sources.check(dict(SRC, doc="")) is None
    assert sources.check(dict(SRC, date="Oct 2026")) is None
    assert sources.check(dict(SRC, url="http://www.bseindia.com/a.pdf")) is None            # not https
    assert sources.check(dict(SRC, url="https://www.screener.in/company/HDFCBANK/")) is None  # another research site is never the source
    assert sources.check(dict(SRC, url="https://multibagg.ai/x")) is None
    assert sources.check(dict(SRC, page=0)) is None and sources.check(dict(SRC, page="5")) is None and sources.check(dict(SRC, page=True)) is None


def test_a_page_without_a_document_is_dropped_and_the_kind_defaults():
    s = sources.check({"doc": "FinLit data (the screener's figures)", "date": "2026-12-17", "page": 3})
    assert s["page"] is None and s["url"] is None and s["kind"] == "finlit"
    assert sources.check(dict(SRC, kind="blog"))["kind"] == "filing"


def test_href_and_label():
    s = sources.check(SRC)
    assert sources.href(s) == SRC["url"] + "#page=5"
    assert sources.label(s) == "HDFC Bank, results for Jul–Sep 2026, 18 Oct 2026, page 5"
    nopage = sources.check(dict(SRC, page=None))
    assert sources.href(nopage) == SRC["url"] and sources.label(nopage) == "HDFC Bank, results for Jul–Sep 2026, 18 Oct 2026"
    assert sources.href(sources.check({"doc": "RBI", "date": "2026-12-04"})) is None


def test_mark_links_to_the_page_or_names_the_source():
    assert sources.mark("₹1,22,534 Cr", SRC) == (
        f'<a class="fsrc" href="{SRC["url"]}#page=5" title="HDFC Bank, results for Jul–Sep 2026, 18 Oct 2026, page 5">₹1,22,534 Cr</a>')
    assert sources.mark("6.00%", {"doc": "Reserve Bank of India, monetary policy statement", "date": "2026-12-04", "kind": "official"}) == (
        '<span class="fsrc" title="Reserve Bank of India, monetary policy statement, 4 Dec 2026">6.00%</span>')
    assert sources.mark("9.4", {"doc": "x", "date": "nope"}) == "9.4"                        # refused: the figure stays as it was
    assert '&quot;' in sources.mark("1", dict(SRC, doc='The "quoted" report'))               # the title is escaped


def test_the_mark_survives_the_sanitizer_and_the_live_fill():
    lv = '<span class="lv" data-lv="a:median_pe:1">9.2</span>'
    body = f"<p>The median P/E is {sources.mark(lv, SRC)}×.</p>"
    clean = sanitize.clean(body)
    assert 'class="fsrc"' in clean and 'href="' + SRC["url"] + '#page=5"' in clean and 'target="_blank"' in clean and 'rel="noopener noreferrer"' in clean
    assert 'data-lv="a:median_pe:1"' in clean
    filled = figures.fill(clean, {"as_of": "2026-12-18", "group": {"median_pe": 9.4}, "companies": {}}, "2026-12-17")
    assert 'class="fsrc"' in filled and ">9.4<" in filled


def test_matched_links_a_record_only_to_its_own_document():
    # A13's KPI cells carry both their own src and the document they are printed in (#1975); the figure links to its document
    other = "https://www.bseindia.com/xml-data/corpfiling/AttachLive/other.pdf"
    assert sources.matched(SRC, SRC["url"])["url"] == SRC["url"]                            # same file: the cell's src
    assert sources.matched(SRC, SRC["url"] + "#page=9")["page"] == 5                        # the page fragment is not the file
    assert sources.matched(SRC, other) is None                                              # another file, the document undated: unmarked
    assert sources.matched(SRC, other, dict(SRC, url=other, page=2))["page"] == 2           # the document's own source: its page, not the src's
    assert sources.matched(SRC, "http://insecure.example/x.pdf") is None                    # the document fails the check: unmarked
    assert sources.matched(dict(SRC, url="http://insecure.example/x.pdf"), SRC["url"], dict(SRC))["url"] == SRC["url"]   # src fails: the document
    assert sources.matched(SRC, None)["url"] == SRC["url"]                                  # no document given: the src, checked
    assert sources.matched(None, SRC["url"], dict(SRC)) == sources.check(SRC)               # no src: the document's
    assert sources.matched(None, SRC["url"]) is None
