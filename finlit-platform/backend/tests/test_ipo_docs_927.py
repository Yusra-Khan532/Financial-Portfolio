"""Task #927: whose document it is, which one it is, which sites may be asked, and the careful fetch. No database, no network."""
import asyncio
import time
from datetime import date

import httpx
import pytest

from finlit import netguard
from finlit.ipodocs import find, remote, rules
from ipo_docs_fakes import Sites, cover, pdf

SEBI = "https://www.sebi.gov.in/sebi_data/attachdocs/jun-2026/1.pdf"


# ------------------------------------------------------------------------------------------------ sites and addresses
@pytest.mark.parametrize("url,ok", [
    (SEBI, True), ("https://nsearchives.nseindia.com/a.pdf", True), ("https://www.axiscapital.co.in/x.pdf", True),
    ("http://www.sebi.gov.in/a.pdf", False), ("https://www.sebi.gov.in:8443/a.pdf", False), ("https://u:p@www.sebi.gov.in/a.pdf", False),
    ("https://sebi.gov.in.evil.com/a.pdf", False), ("https://evil.com/?sebi.gov.in", False), ("https://notsebi.gov.in/a.pdf", False),
    ("https://127.0.0.1/a.pdf", False), ("https://[::1]/a.pdf", False), ("file:///etc/passwd", False), ("", False), ("https://www.sebi.gov.in:x/a.pdf", False)])
def test_only_https_and_only_approved_sites(url, ok):
    assert rules.allowed(url) is ok


def test_the_companys_own_site_is_approved_for_that_company_only():
    u = "https://files.examplecables.com/drhp.pdf"
    assert rules.allowed(u, "www.examplecables.com") and rules.source_name(u, "http://examplecables.com/") == "the company's website"
    assert not rules.allowed(u) and not rules.allowed(u, "https://other.com")
    assert rules.source_name("https://x.kotak.com/a.pdf") == "Kotak Mahindra Capital"


def test_sebis_wrapper_gives_the_inner_address():
    assert rules.unwrap(f"https://www.sebi.gov.in/web/?file={SEBI}") == SEBI
    assert rules.unwrap("https://www.sebi.gov.in/web/?file=/sebi_data/attachdocs/a.pdf") == "https://www.sebi.gov.in/sebi_data/attachdocs/a.pdf"
    assert rules.unwrap(SEBI) == SEBI


# ------------------------------------------------------------------------------------------------ names
@pytest.mark.parametrize("page,name,ok", [
    ("EXAMPLE CABLES LIMITED\nCIN: U1", "Example Cables Ltd.", True), ("TATA STEEL LIMITED", "Steel", False), ("EXAMPLE CABLES HOLDINGS LIMITED", "Example Cables", False),
    ("NEXA DEFENCE (I) LIMITED", "Nexa Defence", True), ("SHRINGAR HOUSE OF\nMANGALSUTRA LIMITED", "Shringar House of Mangalsutra", True),
    ("A & B Foods Limited", "A and B Foods", True), ("NDR InvIT Trust", "NDR InvIT Trust", True), ("", "Example", False)])
def test_a_page_names_exactly_this_company(page, name, ok):
    assert rules.names_company(page, name) is ok


# ------------------------------------------------------------------------------------------------ the cover
@pytest.mark.parametrize("text,kind,dated", [
    ("DRAFT RED HERRING PROSPECTUS\nDated: June 27, 2026", "DRHP", date(2026, 6, 27)), ("RED HERRING PROSPECTUS\nDated December 4th, 2026", "RHP", date(2026, 12, 4)),
    ("UPDATED DRAFT RED HERRING PROSPECTUS - I\nDated: 3 July 2026", "UDRHP", date(2026, 7, 3)), ("PROSPECTUS\nDated August 21, 2026", "PROSPECTUS", date(2026, 8, 21)),
    ("DRAFT PROSPECTUS\nDated: May 5, 2026", "DRAFT PROSPECTUS", date(2026, 5, 5)), ("DRAFT RED HERRING\nPROSPECTUS\nDated: June 27, 2026", "DRHP", date(2026, 6, 27)),
    ("(Please scan this QR code to view the Draft Red Herring Prospectus)\nPROSPECTUS\nDated August 21, 2026", "PROSPECTUS", date(2026, 8, 21)),
    ("Terms not defined here have the meaning given in this red herring prospectus of the issuer.", None, None), ("", None, None)])
def test_the_cover_says_which_document_it_is(text, kind, dated):
    c = rules.read_cover(text)
    assert (c.doc_type, c.dated, c.not_full) == (kind, dated, None)


LATE = "EXAMPLE CABLES LIMITED\n" + "\n".join(f"Box {i} of the cover" for i in range(60)) + "\ncertificate dated December 1, 2026.\n"


@pytest.mark.parametrize("text,kind,dated", [
    ("Prospectus\nDated: 16.10.2026\nPlease read Section 26 & 32", "PROSPECTUS", date(2026, 10, 16)), ("PROSPECTUS\nDated 01/09/2026", "PROSPECTUS", date(2026, 9, 1)),
    ("PROSPECTUS\nDated: 16.13.2026", "PROSPECTUS", None),                                          # no such month: no date, never a guess
    ("PROSPECTUS\nIssue opens 12.10.2026", "PROSPECTUS", None),                                     # figures that do not follow "Dated" are something else
    (LATE + "PROSPECTUS \nDated: November 30, 2026\n100% Book Built", "PROSPECTUS", date(2026, 11, 30)), (LATE + "RED HERRING PROSPECTUS\nDated December 9, 2026", "RHP", date(2026, 12, 9)),
    (LATE + "as stated in the Prospectus\ndated November 30, 2026", None, None), (LATE + "PROSPECTUS\nA copy is filed", None, None)])
def test_a_date_in_figures_and_a_title_that_stands_late_in_the_text_are_read(text, kind, dated):
    assert rules.read_cover(text)[:2] == (kind, dated)


def test_an_addendum_or_an_abridged_one_is_not_the_document():
    assert rules.read_cover("ADDENDUM TO THE DRAFT RED HERRING PROSPECTUS DATED JUNE 27, 2026").not_full == "addendum"
    assert rules.read_cover("ABRIDGED PROSPECTUS\nDated June 27, 2026").not_full == "abridged prospectus"


def test_a_name_drawn_as_a_picture_is_read_from_the_companys_own_address():
    pages = ["RED HERRING PROSPECTUS\nDated December 20, 2026\nE-mail: cs@oswalcables.com  Website: www.oswalcables.com"]
    assert rules.judge(pages, "Oswal Cables", "https://www.oswalcables.com")[1] and not rules.judge(pages, "Oswal Cables", "https://www.other.com")[1]
    assert not rules.judge(pages, "Example Foods", "https://www.oswalcables.com")[1]


def test_best_is_one_of_each_type_the_newest_stage_first():
    def d(i, kind, day, by="record", status="ok"):
        return {"id": i, "doc_type": kind, "filing_date": day, "found_by": by, "status": status}
    got = rules.best([d(1, "DRHP", date(2026, 1, 1)), d(2, "DRHP", date(2026, 3, 1), "sebi"), d(3, "RHP", None), d(4, "RHP", None, "sebi"), d(5, "PROSPECTUS", date(2026, 9, 1), status="broken")])
    assert [x["id"] for x in got] == [3, 2]


# ------------------------------------------------------------------------------------------------ SEBI and the other sites' pages
def _row(day, slug, title):
    return f"<tr><td>{day}</td><td><a href=\"https://www.sebi.gov.in/filings/public-issues/{slug}.html\" target='_blank' title=\"{title}\" class='points'>{title}</a></td></tr>"


def test_a_sebi_list_gives_the_filings_without_addenda():
    page = _row("Dec 30, 2026", "a", "Chandan Steel Limited - UDRHP - 1") + _row("Dec 29, 2026", "b", "Example Cables Limited &ndash; DRHP") + _row("Dec 28, 2026", "c", "Example Cables Limited - Addendum to DRHP")
    got = find.sebi_list(page)
    assert [(f.company, f.doc_type, f.filed_on) for f in got] == [("Chandan Steel Limited", "UDRHP", date(2026, 12, 30)), ("Example Cables Limited", "DRHP", date(2026, 12, 29))]


def test_a_sebi_page_with_several_pdfs_gives_the_full_one():
    at = "https://www.sebi.gov.in/filings/public-issues/a.html"
    page = f"<title>SEBI | Example Cables Limited - DRHP</title><a href='/sebi_data/attachdocs/abridged_1.pdf'>x</a><iframe src='../../../web/?file={SEBI}'></iframe><a href='/sebi_data/attachdocs/addendum.pdf'>y</a>"
    assert find.sebi_pdf(page, at) == SEBI and find.sebi_title(page) == "DRHP"
    assert find.sebi_pdf("<a href='/sebi_data/attachdocs/abridged_1.pdf'></a><a href='/sebi_data/attachdocs/full.pdf'></a>", at).endswith("/full.pdf") and find.sebi_pdf("<p>none</p>", at) is None


def test_a_filing_is_matched_by_exact_name_and_only_when_one_issue_fits():
    def f(name, day):
        return {"url": "u", "name_key": rules.name_key(name), "doc_type": "DRHP", "filed_on": day}
    issues = [{"ig_id": 1, "name": "Example Cables", "open_date": date(2026, 9, 1)}, {"ig_id": 2, "name": "Twin Foods", "open_date": date(2026, 9, 1)}, {"ig_id": 3, "name": "Twin Foods", "open_date": None}]
    got = find.match_filings([f("Example Cables Limited", date(2026, 3, 1)), f("Example Cables Holdings Limited", date(2026, 3, 1)), f("Twin Foods Ltd", date(2026, 3, 1)), f("Example Cables Limited", date(2020, 3, 1))], issues)
    assert [x.ipo_id for x in got] == [1]


def test_a_lead_managers_page_gives_only_links_that_carry_the_company():
    page = "<a href='/docs/Example-Cables-DRHP.pdf'>DRHP</a><a href='/docs/other.pdf'>Other Foods DRHP</a><a href='/docs/Example-Cables-Abridged-Prospectus.pdf'>Abridged</a>"
    assert find.documents_on(page, "https://www.kotak.com/", "examplecables") == [("DRHP", "https://www.kotak.com/docs/Example-Cables-DRHP.pdf")]


# ------------------------------------------------------------------------------------------------ the careful fetch
async def test_a_first_page_is_read_from_a_few_parts_of_a_large_file():
    s = Sites({SEBI: cover(pad=6_000_000)})
    async with s.client() as h:
        x = await remote.look(h, SEBI)
    assert x.ranges and x.pages == 2 and x.bytes > 6_000_000 and "Example Cables Limited" in x.text[0]
    assert 0 in x.first_parts and max(x.first_parts) == (x.bytes - 1) // remote.PART and len(s.asked) <= 3        # never the whole file


async def test_pdfium_reads_one_document_at_a_time_and_never_waits_for_a_site(monkeypatch):
    """PDFium may not be used from two threads: the job's four sites at a time ended it with SIGSEGV on 2 Jan 2027."""
    inside, seen, real = [], [], remote._read_first

    def watched(f):
        inside.append(1)
        seen.append(len(inside))
        time.sleep(0.02)
        try:
            return real(f)
        finally:
            inside.pop()
    monkeypatch.setattr(remote, "_read_first", watched)
    urls = [SEBI.replace(".pdf", f"-{i}.pdf") for i in range(6)]
    s = Sites({u: cover(pad=3_000_000) for u in urls})
    async with s.client() as h:
        got = await asyncio.gather(*(remote.look(h, u) for u in urls))
    assert [x.pages for x in got] == [2] * 6 and all("Example Cables Limited" in x.text[0] for x in got)
    assert len(seen) >= 12 and max(seen) == 1                  # each was read again once its missing part had come, and never two at once


async def test_a_source_without_parts_is_read_whole():
    s = Sites({SEBI: cover()}, ranges=False)
    async with s.client() as h:
        x = await remote.look(h, SEBI)
    assert not x.ranges and x.pages == 2 and len(s.asked) == 1


@pytest.mark.parametrize("answer,err,words", [
    ((403, b"no"), remote.Refused, "HTTP 403"), ((401, b"no"), remote.Refused, "401"), ((404, b"no"), remote.NotThere, "404"), ((503, b"no"), remote.NoAnswer, "503"),
    ((200, b"<!doctype html><html>moved</html>"), remote.NotThere, "a web page"), ((200, b"PK\x03\x04zip"), remote.NotThere, "a zip"), ((200, b"%PDF-1.4 then nothing"), remote.NotThere, "not a PDF"),
    (httpx.ConnectTimeout("t"), remote.NoAnswer, "in time"), (httpx.ConnectError("x"), remote.NoAnswer, "could not be reached"),
    ((302, b"", {"Location": "https://evil.com/a.pdf"}), remote.Refused, "evil.com is not on the list"), ((302, b"", {"Location": "http://www.sebi.gov.in/a.pdf"}), remote.Refused, "approved"),
    ((302, b"", {"Location": SEBI}), remote.NotThere, "redirects again and again")])
async def test_each_way_it_can_fail_has_its_own_name(answer, err, words):
    async with Sites({SEBI: answer}).client() as h:
        with pytest.raises(err, match=words):
            await remote.look(h, SEBI)


async def test_an_approved_name_that_points_inside_our_network_is_never_asked(monkeypatch):
    async def inside(host):
        return ["169.254.169.254"]
    monkeypatch.setattr(netguard, "resolve", inside)
    async with remote.client() as h:                # the real client: netguard.PinnedTransport
        with pytest.raises((remote.NoAnswer, remote.Refused)):
            await remote.look(h, SEBI)


async def test_a_file_over_the_size_limit_is_not_read(monkeypatch):
    monkeypatch.setattr(remote, "MAX_BYTES", 1000)
    async with Sites({SEBI: cover(pad=400_000)}).client() as h:
        with pytest.raises(remote.NotThere, match="larger than"):
            await remote.look(h, SEBI)


def test_a_picture_only_document_has_no_words():
    assert rules.judge([""], "Example Cables")[0].doc_type is None and pdf([""]).startswith(b"%PDF-")
