"""COM company profile cards (B3, 22 Dec 2026; ask/profilecards.py): "What does Reliance do?" from its published brief (each line with its
document and page) and its NSE classification; "What are XYZ's business segments?" and "XYZ revenue by geography" from its own quarterly
results filings (each share with its filing, date and page). One company and nothing else asked; never advice; a blank never filled."""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from finlit.ask import briefs, cards, profilecards as PC
from finlit.kpireg import mix as MX
from test_company_brief_tool_883 import _published
from test_company_mix_889 import SG, VERTICALS
from finlit.company_brief import api as brief_api


@pytest.mark.parametrize("q, kind", [("What does Reliance do?", "about"), ("what does TCS do", "about"),
                                     ("What business is Infosys in?", "about"), ("What is Reliance's business?", "about"),
                                     ("Describe HDFC Bank's business", "about"), ("What are Reliance's business segments?", "business"),
                                     ("TCS revenue mix", "business"), ("Infosys revenue by segment", "business"), ("HCLTech segments", "business"),
                                     ("TCS revenue by geography", "geography"), ("Infosys geographical split", "geography"),
                                     ("Where does Wipro earn its revenue?", "geography")])
def test_what_a_company_does_and_its_revenue_mix_are_asked(q, kind):
    assert PC.asks_profile(q) == kind


@pytest.mark.parametrize("q", ["Should I buy Reliance?", "Why did TCS's revenue mix change?", "How has Infosys's segment growth been?",
                               "What will Reliance's segments look like next year?", "Compare TCS and Infosys segments",
                               "Which segment of TCS grew fastest?", "Is Reliance a good business?", "What is TCS's share price?",
                               "Tell me about Infosys", "What is ROE?"])
def test_anything_beyond_describing_goes_to_the_written_answer(q):
    assert PC.asks_profile(q) is None


def test_the_about_card_quotes_the_published_brief_with_its_sources_and_classification():
    b = briefs.compact(_published())
    cls = {"symbol": "RELIANCE", "macro_sector": "Energy", "sector": "Oil Gas & Consumable Fuels", "industry": "Petroleum Products",
           "basic_industry": "Refineries & Marketing", "updated_at": "2026-12-01T00:00:00+00:00"}
    c = PC.about_card("RELIANCE", b, cls)
    lines = c["text"].splitlines()
    assert lines[0].startswith("Reliance Industries Ltd (RELIANCE): what the company does, from FinLit's brief written from its own filings (")
    body = lines[1:]
    assert 1 <= len(body) - 1 <= PC.MOST_ABOUT
    assert all(x.startswith("- ") and x.endswith("]") for x in body)                 # every line ends with its source
    first = b["about"][0]
    assert body[0].startswith(f"- {first['text']} [") and "p." in body[0]
    assert body[-1] == "- NSE classification: Energy › Oil Gas & Consumable Fuels › Petroleum Products › Refineries & Marketing [NSE industry classification, 1 Dec 2026]"
    assert c["kind"] == "profile" and c["shared"] is False and c["subject"] == {"kind": "company", "id": "RELIANCE"}
    assert c["pages"] == [{"to": "/stocks/RELIANCE#about", "label": "RELIANCE: About"}]


def test_no_published_brief_no_card():
    for code in ("not_written", "in_review", "held_back", "failed_checks"):          # a draft or a held brief is never quoted
        assert PC.about_card("TCS", briefs.compact(brief_api.empty("TCS", code, "Tata Consultancy Services Ltd")), None) is None, code
    assert PC.about_card("TCS", {"symbol": "TCS", "about": [{"text": "A line with no source.", "sources": []}], "documents": {}}, None) is None


def test_brief_sources_name_the_document_date_and_page():
    docs = {"AR": {"title": "Annual report 2025-26", "kind": "annual report", "date": "2026-06-12"}, "PR": {"kind": "press release"}}
    assert PC._brief_source(["AR p.4", "PR", "AR p.4", "AR p.2", "XX p.2"], docs) == "Annual report 2025-26, 12 Jun 2026, p.4, p.2; press release"


def _mix(page=VERTICALS):
    rows, _ = SG.read([page], date(2026, 10, 9))
    vals = [dict(r, link="https://x/q2.pdf", filed=date(2026, 10, 9)) for r in rows]
    docs = [{"link": "https://x/q2.pdf", "kind": "Results filing", "filed": date(2026, 10, 9), "title": "Q2"}]
    return {"symbol": "XYZ", "name": "XYZ Ltd", **MX.mix_table("XYZ Ltd", vals, docs, {"https://x/q2.pdf": "rules"}, date(2026, 12, 21))}


def test_the_mix_card_gives_each_segments_share_with_its_filing():
    body = _mix()
    c = PC.mix_card("XYZ", body, "business")
    lines = c["text"].splitlines()
    assert lines[0] == ("XYZ Ltd (XYZ), revenue by segment, Q2 FY27: each segment's share of the sum of the segments the company prints, from its "
                        "own quarterly results filing:")
    segs = body["mix"]["business"]["segments"]
    want = sorted(((s["segment"], s["quarters"][0]) for s in segs if s["quarters"][0].get("share") is not None), key=lambda r: -r[1]["share"])
    assert len(lines) - 1 == min(len(want), PC.MOST_SEGMENTS)
    seg, cell = want[0]
    assert lines[1].startswith(f"- {seg}: {cell['shareText']}") and lines[1].endswith("[Results filing for Q2 FY27, filed 9 Oct 2026, p.1]")
    assert all(x.endswith("]") for x in lines[1:])
    assert c["kind"] == "mix" and c["pages"][0] == {"to": "/stocks/XYZ", "label": "XYZ company report"} and c["pages"][1]["to"].startswith("/filing/")


def test_geography_asked_of_a_company_that_prints_business_says_why_and_gives_its_business_mix():
    c = PC.mix_card("XYZ", _mix(), "geography")
    lines = c["text"].splitlines()
    assert lines[0].startswith("XYZ Ltd (XYZ), revenue by segment, Q2 FY27:")
    assert lines[1].startswith("- XYZ Ltd's quarterly results print its segments by business, not by geography; an annual report gives revenue by "
                               "geography.") and lines[1].endswith("[FinLit company mix: XYZ Ltd]")


def test_no_segment_table_no_card():
    empty = {"symbol": "XYZ", "name": "XYZ Ltd", **MX.mix_table("XYZ Ltd", [], [], {}, date(2026, 12, 21))}
    assert PC.mix_card("XYZ", empty, "business") is None and PC.mix_card("XYZ", empty, "geography") is None


# ------------------------------------------------------------------------------------------------ through card_for, the same order as every card
class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Conn:
    async def fetchrow(self, *a):
        return None

    async def fetchval(self, *a):
        return None

    async def fetch(self, *a):
        return []


class _Pool:
    def acquire(self):
        return self

    async def __aenter__(self):
        return _Conn()

    async def __aexit__(self, *a):
        return False


class _Store:
    redis, pool = _Redis(), _Pool()


class _Gw:
    def __init__(self, answers):
        self.answers, self.paths = answers, []

    async def json(self, path, params=None, **k):
        self.paths.append(path)
        a = self.answers.get(path)
        if a is None:
            raise LookupError(path)
        return a


INDEX = {"rows": [["RELIANCE", "Reliance Industries Ltd", "500325", True], ["XYZ", "XYZ Ltd", "500001", True]]}


@pytest.fixture
def cards_on(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")
    from finlit.ask import companies
    companies._cache.update(at=0.0, names=[], symbols=set())
    yield
    companies._cache.update(at=0.0, names=[], symbols=set())


async def test_card_for_answers_what_a_company_does_and_its_mix(cards_on):
    gw = _Gw({"/api/stocks/search-index": INDEX, "/api/stocks/RELIANCE/brief": _published(),
              "/api/taxonomy/company/RELIANCE": {"symbol": "RELIANCE", "macro_sector": "Energy", "sector": "Oil Gas & Consumable Fuels",
                                                  "industry": "Petroleum Products", "basic_industry": "Refineries & Marketing", "updated_at": None},
              "/api/company-mix/XYZ": _mix()})
    c = await cards.card_for(_Store(), gw, "What does Reliance do?", ["free"])
    assert c["kind"] == "profile" and c["subject"]["id"] == "RELIANCE" and "/api/stocks/RELIANCE/brief" in gw.paths
    c = await cards.card_for(_Store(), gw, "What are XYZ's business segments?", ["free"])
    assert c["kind"] == "mix" and "/api/company-mix/XYZ" in gw.paths
    assert await cards.card_for(_Store(), gw, "Should I buy Reliance?", ["free"]) is None


async def test_a_route_that_does_not_answer_gives_no_card_never_an_error(cards_on):
    gw = _Gw({"/api/stocks/search-index": INDEX})                 # the brief route fails
    assert await cards.card_for(_Store(), gw, "What does Reliance do?", ["free"]) is None
    assert await cards.card_for(_Store(), gw, "What does Reliance and XYZ do?", ["free"]) is None       # two companies: not one


# ------------------------------------------------------------------------------------------------ never half a card (B3's launch run, 22 Dec 2026)
# The question bank's COM-02 asks for the revenue split by segment AND by geography, and COM-01 what the company does AND where its revenue
# comes from: each got a card answering one half. Both halves now, or the reason a half is missing.
def test_both_kinds_asked_get_both():
    assert PC.asks_profile("What is Reliance's revenue split by segment and by geography?") == "both"
    assert PC.asks_profile("What does Titan do, and where does most of its revenue come from?") == "about+business"
    assert PC.asks_profile("Where does most of Titan's revenue come from?") == "business"


def test_the_mix_card_for_both_kinds_gives_each_or_says_why_one_is_missing():
    body = _mix()
    c = PC.mix_card("XYZ", body, "both")
    lines = c["text"].splitlines()
    assert lines[0].startswith("XYZ Ltd (XYZ), revenue by segment, Q2 FY27:")
    assert any(l.startswith("- XYZ Ltd's quarterly results print its segments by business, not by geography;") for l in lines)   # the half not printed
    assert sum(1 for l in lines if l.endswith("p.1]")) == 4                                 # the business mix itself


def test_about_and_where_revenue_comes_from_gets_the_brief_and_the_mix():
    b = briefs.compact(_published())
    c = PC.combined_card(PC.about_card("RELIANCE", b, None), PC.mix_card("RELIANCE", _mix(), "business"))
    assert c["kind"] == "profile" and "what the company does" in c["text"].splitlines()[0]
    assert "revenue by segment, Q2 FY27" in c["text"] and c["text"].count("[Results filing for Q2 FY27") == 4
    assert PC.combined_card(PC.about_card("RELIANCE", b, None), None) is None              # half missing: no card, the written answer
