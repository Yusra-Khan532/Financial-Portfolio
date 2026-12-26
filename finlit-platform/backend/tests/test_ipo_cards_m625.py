"""M6-25 (task #873; B3, 23 Dec 2026, the coordinator's queue from OWN-AI's analysis): "Which recent IPOs in capital goods listed in 2026, and
how have they performed since listing?" answered by a no-model card from FinLit's IPO records (ask/ipocards.py): the sector's issues that listed in
the year, each with its listing date, issue price, listing-day move and move since listing as the record holds them, the record's page, and a
plain line when the records hold none. A figure not held is said, never filled; advice goes to the written answer."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.ask import cards, ipocards as IC


@pytest.fixture(autouse=True)
def _explain_off(monkeypatch):
    """These tests pin today's unshaped card text: the explain switch is held off here, whatever the environment says (B7's finding, 24 Dec
    2026: with ASK_EXPLAIN=on set, 11 of them read the shaped text). The shaped forms are pinned in tests/test_shaped_cards.py."""
    monkeypatch.setenv("ASK_EXPLAIN", "off")

M6_25 = "Which recent IPOs in capital goods listed in 2026, and how have they performed since listing?"
NAMES = {"Industrials", "Capital Goods", "Electrical Equipment", "Heavy Electrical Equipment", "Financial Services", "Banks", "Information Technology",
         "IT - Software", "Construction", "Industrial Products"}
TODAY = date(2026, 12, 23)
CLASSES = {"ZZPOWER": ("Industrials", "Capital Goods", "Electrical Equipment", "Heavy Electrical Equipment"),
           "ZZBANK": ("Financial Services", "Financial Services", "Banks", "Private Sector Bank"),
           "ZZTOOLS": ("Industrials", "Capital Goods", "Industrial Products", "Industrial Products")}


def _it(i, name, nse, listing, sector="", status="listed", **f):
    base = {"id": i, "name": name, "nse": nse, "symbol": nse, "board": "mainboard", "sector": sector, "status": status, "listingDate": listing,
            "issuePrice": 450.0, "listingPct": 12.4, "sinceIpoPct": -8.25, "lastClose": 412.85, "lastDay": "2026-12-22"}
    return {**base, **f}


ITEMS = [
    _it(1, "ZZ Power Systems Ltd", "ZZPOWER", "2026-09-18"),
    _it(2, "ZZ Bank Ltd", "ZZBANK", "2026-08-02", sector="Capital Goods"),              # NSE says a bank: its own sector text never wins
    _it(3, "ZZ Tools Ltd", "ZZTOOLS", "2026-03-04", issuePrice=120.0, listingPct=-3.0, sinceIpoPct=41.7, lastClose=170.0),
    _it(4, "ZZ Pumps (SME) Ltd", None, "2026-05-11", sector="Capital Goods - Pumps", board="sme", sinceIpoPct=None, lastClose=None, lastDay=None),
    _it(5, "ZZ Old Gears Ltd", "ZZGEARS", "2025-06-30", sector="Capital Goods"),       # listed in 2025
    _it(6, "ZZ Soon Ltd", None, "2027-01-08", sector="Capital Goods", status="upcoming"),
]


@pytest.mark.parametrize("q, want", [
    (M6_25, ("Capital Goods", 2026)),
    ("Capital goods IPOs in 2026", ("Capital Goods", 2026)),
    ("How did banks' IPOs do in 2025?", ("Banks", 2025)),
    ("Recent IPOs in heavy electrical equipment", ("Heavy Electrical Equipment", None)),
    ("Which capital goods IPOs listed this year?", ("Capital Goods", 2026)),
])
def test_a_sector_and_a_year_of_ipos_are_asked(q, want):
    assert IC.asks_ipo(q, NAMES, 2026) == want


@pytest.mark.parametrize("q", [
    "Should I apply for the next capital goods IPO?", "What is the GMP of capital goods IPOs?", "Which capital goods IPOs open next week?",
    "Which IPOs listed in 2026?",                                       # no sector: a list of hundreds is not this card
    "Capital goods IPOs in 2025 and 2026",                              # two years
    "What are capital goods?", "Which capital goods companies are the largest?", "Is the capital goods IPO a good buy?",
    "How many times was the capital goods IPO subscribed?",
])
def test_anything_else_is_not_the_ipo_card(q):
    assert IC.asks_ipo(q, NAMES, 2026) is None


def test_the_longest_classification_name_wins():
    assert IC.sector_asked("Heavy electrical equipment IPOs", NAMES) == "Heavy Electrical Equipment"
    assert IC.sector_asked("Electrical equipment IPOs", NAMES) == "Electrical Equipment"
    assert IC.sector_asked("IT IPOs", NAMES) is None                        # "IT - Software" is not "IT"


def test_m6_25_the_sectors_2026_issues_newest_first_each_with_its_record():
    c = IC.card(ITEMS, "Capital Goods", 2026, CLASSES, TODAY, "2026-12-23")
    lines = c["text"].splitlines()
    assert lines[0] == ("IPOs in Capital Goods listed in 2026, from FinLit's IPO records (the sector by NSE's classification of the listed share, "
                        "else the issue's own):")
    assert lines[1] == ("- ZZ Power Systems Ltd (ZZPOWER): listed 18 Sep 2026; issue price ₹450; listing day +12.4% on its listing price; since listing "
                        "-8.2% on the issue price, to ₹412.85 (22 Dec 2026) [FinLit IPO record, as of 23 Dec 2026]")
    assert lines[2] == ("- ZZ Pumps (SME) Ltd (SME): listed 11 May 2026; issue price ₹450; listing day +12.4% on its listing price; no close since "
                        "listing held yet [FinLit IPO record, as of 23 Dec 2026]")                 # a figure not held is said, never filled
    assert lines[3].startswith("- ZZ Tools Ltd (ZZTOOLS): listed 4 Mar 2026; issue price ₹120; listing day -3.0% on its listing price; since listing "
                               "+41.7% on the issue price, to ₹170 (22 Dec 2026)")
    assert len(lines) == 4 and "ZZ Bank" not in c["text"] and "Old Gears" not in c["text"] and "Soon" not in c["text"]
    assert all(l.endswith("]") for l in lines[1:])
    assert c["pages"] == [{"to": "/ipo/1", "label": "IPO: ZZ Power Systems Ltd"}, {"to": "/ipo/4", "label": "IPO: ZZ Pumps (SME) Ltd"},
                          {"to": "/ipo/3", "label": "IPO: ZZ Tools Ltd"}, {"to": "/ipo/all", "label": "All IPOs"}]
    assert c["kind"] == "ipos" and c["shared"] is False and c["subject"] == {"kind": "sector", "id": "capital-goods"}


def test_no_issue_found_says_so_plainly():
    c = IC.card(ITEMS, "Construction", 2026, CLASSES, TODAY, "2026-12-23")
    assert c["text"].splitlines()[1] == "- FinLit's IPO records hold no Construction IPO listed in 2026. [FinLit IPO records, as of 23 Dec 2026]"
    assert c["pages"] == [{"to": "/ipo/all", "label": "All IPOs"}]


def test_the_last_12_months_when_no_year_is_named_and_more_than_ten_are_counted():
    many = [_it(100 + i, f"ZZ Unit {i} Ltd", None, f"2026-{1 + i % 12:02d}-10", sector="Capital Goods") for i in range(14)]
    c = IC.card(many + [_it(99, "ZZ Year Ago Ltd", None, "2025-12-20", sector="Capital Goods")], "Capital Goods", None, {}, TODAY, "2026-12-23")
    lines = c["text"].splitlines()
    assert "listed in the last 12 months" in lines[0] and len([l for l in lines if l.startswith("- ZZ Unit")]) == 10
    assert lines[-1] == "- 4 more on the IPO page. [FinLit IPO records]" and "Year Ago" not in c["text"]


# ------------------------------------------------------------------------------------------------ through card_for, after the other cards
class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Conn:
    async def fetch(self, sql, *a):
        if "DISTINCT" in sql:
            return [{"macro_sector": "Industrials", "sector": "Capital Goods", "industry": "Electrical Equipment", "basic_industry": "Heavy Electrical Equipment"}]
        if "company_classification WHERE symbol" in sql:
            return [{"symbol": s, "macro_sector": v[0], "sector": v[1], "industry": v[2], "basic_industry": v[3]} for s, v in CLASSES.items() if s in a[0]]
        return []

    async def fetchrow(self, *a):
        return None

    async def fetchval(self, *a):
        return None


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


@pytest.fixture
def cards_on(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")
    from finlit import calendars
    from finlit.ask import companies
    monkeypatch.setattr(calendars, "today_ist", lambda: TODAY)
    companies._cache.update(at=0.0, names=[], symbols=set())
    yield
    companies._cache.update(at=0.0, names=[], symbols=set())


async def test_card_for_answers_m6_25_from_the_ipo_records(cards_on):
    gw = _Gw({"/api/stocks/search-index": {"rows": [["ZZPOWER", "ZZ Power Systems Ltd"]]}, "/api/ipos/history": {"items": ITEMS, "asOf": "2026-12-23"}})
    c = await cards.card_for(_Store(), gw, M6_25, ["gold"])
    assert c is not None and c["kind"] == "ipos" and "/api/ipos/history" in gw.paths
    assert "ZZ Power Systems Ltd (ZZPOWER): listed 18 Sep 2026" in c["text"] and "ZZ Bank" not in c["text"]
    assert await cards.card_for(_Store(), gw, "Should I apply for the next capital goods IPO?", ["gold"]) is None


async def test_the_records_not_answering_gives_no_card_never_an_error(cards_on):
    gw = _Gw({"/api/stocks/search-index": {"rows": []}})
    assert await cards.card_for(_Store(), gw, M6_25, ["gold"]) is None


def test_an_unclassified_issue_is_placed_by_its_records_basic_industry_through_nses_tree():
    """24 Dec 2026 (the coordinator, from AI-CONTENT's harness on M6-25): the IPO records name each issue's sector with NSE's basic industry
    ("Industrial Products", "Heavy Electrical Equipment", "Aerospace & Defense"), and a share listed this year is often not in FinLit's
    classification yet. Its record's name is placed in NSE's tree (finlit/taxonomy.py) and matched at every level, so "capital goods" finds it;
    a classified share still goes by its classification, and one placed in no basic industry yet falls back to its record."""
    items = [_it(11, "ZZ Presses Ltd", "ZZPRESS", "2026-10-01", sector="Industrial Products"),            # not classified yet
             _it(12, "ZZ Turbines Ltd", None, "2026-07-01", sector="Heavy Electrical Equipment"),          # no NSE symbol on the record
             _it(13, "ZZ Defence Ltd", "ZZDEF", "2026-06-01", sector="Aerospace & Defense"),
             _it(14, "ZZ Cables Ltd", "ZZCAB", "2026-05-01", sector="Cables - Electricals"),               # an industry named Industrial Products' basic
             _it(15, "ZZ Builders Ltd", "ZZBUILD", "2026-04-01", sector="Civil Construction"),             # Construction, not Capital Goods
             _it(16, "ZZ Half Placed Ltd", "ZZHALF", "2026-03-01", sector="Industrial Products"),          # classified only one level up
             _it(17, "ZZ Bank Two Ltd", "ZZBANK", "2026-02-01", sector="Industrial Products")]             # NSE says a bank: the record never wins
    classes = {**CLASSES, "ZZHALF": ("Industrials", None, None, None)}
    got = [it["name"] for it in IC.picked(items, "Capital Goods", 2026, classes, TODAY)]
    assert got == ["ZZ Presses Ltd", "ZZ Turbines Ltd", "ZZ Defence Ltd", "ZZ Cables Ltd", "ZZ Half Placed Ltd"]
    assert [it["name"] for it in IC.picked(items, "Electrical Equipment", 2026, classes, TODAY)] == ["ZZ Turbines Ltd"]
    assert [it["name"] for it in IC.picked(items, "Construction", 2026, classes, TODAY)] == ["ZZ Builders Ltd"]
    assert [it["name"] for it in IC.picked(items, "Industrials", 2026, classes, TODAY)] == [
        "ZZ Presses Ltd", "ZZ Turbines Ltd", "ZZ Defence Ltd", "ZZ Cables Ltd", "ZZ Builders Ltd", "ZZ Half Placed Ltd"]
