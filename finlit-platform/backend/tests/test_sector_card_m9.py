"""The sector card (the coordinator's train-36 queue, item 4; M9 O2 and Q7 of the owner's 25 Dec member run): "Explain the aerospace and defence
sector in India and the companies in it", "Explain India's defence and aerospace sector: the listed companies, what drives their orders, and the
main risks." FinLit's Learn doc on the industry holds every part asked, but no card answered: the section card takes one topic of one doc, and the
doc is named "Aerospace & Defense" while members write "defence". The card (ask/sectorcard.py) gives the doc's own lines in the answer shape,
each with the doc's section and date, and links the doc: the overview's answer line leads; the company snapshots follow it; the growth drivers
are what it means; the risks are the context. Any published sector's "risks and drivers of <sector>" works the same way. Made-up lines."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.ask import cards, sectorcard as SC


@pytest.fixture(autouse=True)
def _shape_on(monkeypatch):
    """The card renders in the house shape with ASK_EXPLAIN on (the tests below read its parts); the plain form with it off is tested apart."""
    monkeypatch.setenv("ASK_EXPLAIN", "on")

O2 = "Explain the aerospace and defence sector in India and the companies in it"
Q7 = "Explain India's defence and aerospace sector: the listed companies, what drives their orders, and the main risks."
AD = cards.Doc("AD", "Aerospace & Defense", "Aerospace & Defense", "/learn/sectors/capital-goods/aerospace-defense", "industry",
               cards.doc_keys("Aerospace & Defense"))
CEM = cards.Doc("CEM", "Cement & Cement Products", "Cement & Cement Products", "/learn/sectors/construction-materials/cement", "industry",
                cards.doc_keys("Cement & Cement Products"))
LIB = cards.Library(docs={"AD": AD, "CEM": CEM})
ASOF = date(2026, 12, 24)
SECTIONS = {
    "overview": ("The industry today", "India's aerospace and defence makers build aircraft, ships, missiles and electronics, mostly for the armed forces.",
                 [("Who buys", "The Ministry of Defence buys most of what the industry makes.")]),
    "cos": ("Company snapshots", "Hindustan Aeronautics, Bharat Electronics and Mazagon Dock are the largest listed makers.",
            [("Hindustan Aeronautics (HAL)", "Builds fighter aircraft and helicopters; the largest by revenue."),
             ("Bharat Electronics (BEL)", "Makes radars and defence electronics."),
             ("Mazagon Dock Shipbuilders", "Builds warships and submarines.")]),
    "drivers": ("Growth drivers", "Orders follow the defence budget and the push to buy Indian-made equipment.",
                [("The capital budget", "The government's capital budget for defence sets how much new equipment is ordered."),
                 ("Buying Indian", "Lists of items that must be bought from Indian makers move orders to local companies.")]),
    "risk": ("Risks and who is most exposed", "Delays in government orders and payments are the main risk.",
             [("Order delays", "A delayed contract moves revenue to later years."),
              ("One buyer", "Most revenue comes from one customer, the government."),
              ("Export rules", "Exports need government clearance.")]),
}


class Conn:
    def __init__(self, sections=None):
        self.sections = sections or SECTIONS

    async def fetch(self, sql, *args):
        doc, key = args[0], (args[1] if "FROM doc_section" in sql else args[2])
        if doc not in ("AD", "CEM") or key not in self.sections:
            return []
        title, line, subs = self.sections[key]
        if "FROM doc_section" in sql:
            return [{"view": "full", "section_key": key, "title": title, "access": "free", "as_of": ASOF, "answer_line": line}]
        return [{"heading": title, "text": line, "table_rows": None, "as_of": ASOF}] + \
            [{"heading": h, "text": t, "table_rows": None, "as_of": ASOF} for h, t in subs]


@pytest.mark.parametrize("q, keys", [
    (O2, ["overview", "cos"]),
    (Q7, ["overview", "cos", "drivers", "risk"]),
    ("What are the risks and drivers of the cement industry?", ["risk", "drivers"]),
    ("Tell me about the aerospace and defence industry: its key companies and its risks", ["overview", "cos", "risk"]),
    ("Describe India's aerospace and defense sector, its growth drivers and the main risks", ["overview", "drivers", "risk"]),
    ("Give me an overview of the cement sector and its main players", ["overview", "cos"]),
])
def test_the_owners_wordings_and_others_name_one_doc_and_its_parts(q, keys):
    got = SC.sector_ask(q, LIB)
    assert got is not None, q
    assert got[0] == keys and got[1].doc_id in ("AD", "CEM")


@pytest.mark.parametrize("q", ["What are the risks of the cement industry?",            # one topic: the section card's
                               "Should I buy defence stocks for their growth drivers?",   # advice
                               "Compare the cement and aerospace sectors' risks and drivers",   # two docs
                               "What is the aerospace sector's P/E and its risks?",        # a figure FinLit's lines do not hold here
                               "Explain the sector and its risks"])                       # no doc named
def test_not_this_card(q):
    assert SC.sector_ask(q, LIB) is None


async def test_q7_the_docs_own_lines_in_the_answer_shape_each_cited():
    c = await SC.sector_card(Conn(), ["overview", "cos", "drivers", "risk"], AD, ["free"])
    lines = c["text"].splitlines()
    assert lines[0].startswith("India's aerospace and defence makers build aircraft, ships, missiles and electronics, mostly for the armed forces. "
                               "[FinLit Learn: Aerospace & Defense › The industry today · 24 Dec 2026]")
    assert lines[1].startswith("- Hindustan Aeronautics (HAL): Builds fighter aircraft and helicopters") and "Company snapshots" in lines[1]
    assert "1. What it means" in lines and "2. Context" in lines
    means = lines[lines.index("1. What it means") + 1:lines.index("2. Context") - 1]
    assert len(means) == 2 and all("Growth drivers" in l for l in means)
    assert means[0].startswith("- Growth driver (The capital budget): The government's capital budget")     # each point names its part
    ctx = lines[lines.index("2. Context") + 1:]
    assert len(ctx) == 3 and all("Risks and who is most exposed" in l and "· 24 Dec 2026]" in l for l in ctx)
    assert all(l.startswith("- Risk (") for l in ctx)
    assert c["pages"] == [{"to": "/learn/sectors/capital-goods/aerospace-defense?view=full", "label": "Learn: Aerospace & Defense"}]
    assert c["kind"] == "sector" and c["subject"]["kind"] in ("industry", "sector")
    from finlit.ask import answershape as A
    assert A.problems(c["text"], c.get("followups") or ["What is the order book?", "Who are the largest companies?"], Q7) == []


async def test_a_part_the_doc_does_not_hold_is_said_and_no_part_means_no_card():
    c = await SC.sector_card(Conn(), ["overview", "cos", "money"], AD, ["free"])         # "money" not held in this doc's rows
    assert "1. What it means" in c["text"] and c["text"].splitlines()[c["text"].splitlines().index("1. What it means") + 1].startswith("- No ")
    assert await SC.sector_card(Conn(), ["money", "demand"], AD, ["free"]) is None


MORE = {**SECTIONS,
        "cos": ("Company snapshots", "Six listed makers.", [(f"Maker {i}", f"Maker {i} builds parts.") for i in range(1, 7)]),
        "policy": ("Policy and regulation", "Policy sets what must be bought from Indian makers.",
                   [("Positive indigenisation lists", "Items on the lists must be bought from Indian makers."),
                    ("Export licences", "Exports need a licence.")])}


async def test_more_company_snapshots_than_shown_are_counted_and_the_section_linked():
    c = await SC.sector_card(Conn(MORE), ["overview", "cos"], AD, ["free"])
    lines = c["text"].splitlines()
    assert [l for l in lines if l.startswith("- Maker ")] == [l for l in lines if l.startswith("- Maker ")][:4] and \
        sum(1 for l in lines if l.startswith("- Maker ")) == 4
    assert ("- 4 of the 6 company snapshots in FinLit's report on Aerospace & Defense; all 6 are in its section \"Company snapshots\" (linked)."
            in lines)
    assert {"to": "/learn/sectors/capital-goods/aerospace-defense?view=full#cos", "label": "Learn: Aerospace & Defense, companies"} in c["pages"]


async def test_risks_and_policy_asked_each_get_a_point_labelled_with_its_part():
    c = await SC.sector_card(Conn(MORE), ["overview", "risk", "pol"], AD, ["free"])
    lines = c["text"].splitlines()
    ctx = lines[lines.index("1. Context") + 1:] if "1. Context" in lines else lines[lines.index("2. Context") + 1:]
    assert len(ctx) == 3
    assert ctx[0].startswith("- Risk (Order delays): ") and ctx[1].startswith("- Policy (Positive indigenisation lists): ")
    assert ctx[2].startswith("- Risk (One buyer): ")                 # a second risk only after policy has its first point
    assert not any("left out" in l for l in lines)


async def test_a_part_asked_and_not_held_is_named_beside_the_parts_held():
    c = await SC.sector_card(Conn(), ["overview", "risk", "pol"], AD, ["free"])          # no policy section in this doc
    lines = c["text"].splitlines()
    assert "- No policy notes are held in FinLit's report on Aerospace & Defense." in lines
    assert all(l.startswith("- Risk (") for l in lines[lines.index("1. Context") + 1:])


def test_a_part_left_out_for_space_is_named_with_its_link():
    got = {"risk": {"title": "Risks", "view": "full", "key": "risk", "items": [("Order delays", "A delay. [c]")]},
           "pol": {"title": "Policy and regulation", "view": "full", "key": "policy", "items": [("Lists", "Lists. [c]")]}}
    points, notes, links, reason = SC._part(AD, ["risk", "pol"], got, 1)
    assert points == ["Risk (Order delays): A delay. [c]"] and reason == ""
    assert notes == ["Policy: left out here for space; FinLit's report on Aerospace & Defense has it in its section \"Policy and regulation\" (linked)."]
    assert links == [{"to": "/learn/sectors/capital-goods/aerospace-defense?view=full#policy", "label": "Learn: Aerospace & Defense, Policy and regulation"}]


async def test_library_card_answers_o2_with_it(monkeypatch):
    async def lib(conn, fresh=False):
        return LIB
    monkeypatch.setattr(cards, "library", lib)

    async def none(*a, **k):
        return None
    from finlit.ask import ownreports
    monkeypatch.setattr(ownreports, "sums_card", none)
    monkeypatch.setattr(cards, "cyclical_card", none)
    got = await cards.library_card(Conn(), O2, ["free"])
    assert got is not None and got["kind"] == "sector"


def _real_library():
    import glob
    import json
    docs = {}
    for f in glob.glob("finlit/learn/data/deep/*.json"):
        d = json.load(open(f, encoding="utf-8"))
        name = d.get("title") or d["doc_id"]
        docs[d["doc_id"]] = cards.Doc(d["doc_id"], name, name, "/x", d.get("level") or "industry", cards.doc_keys(name))
    return cards.Library(docs=docs)


@pytest.mark.parametrize("q, doc", [(O2, "Aerospace & Defense"), (Q7, "Aerospace & Defense"),
                                    ("What are the risks and drivers of the cement industry?", "Cement & Cement Products"),
                                    ("What are the growth drivers and risks of the pharmaceuticals industry?", "Pharmaceuticals")])
def test_on_finlits_published_docs_the_one_doc_named(q, doc):
    got = SC.sector_ask(q, _real_library())                  # a doc named "Private Sector Bank" never blocks the word "sector"
    assert got is not None and got[1].name == doc, q


class PaidConn(Conn):
    """The overview free, the risks paid."""
    async def fetch(self, sql, *args):
        rows = await super().fetch(sql, *args)
        key = args[1] if "FROM doc_section" in sql else args[2]
        if "FROM doc_section" in sql and key == "risk":
            return [{**r, "access": "paid"} for r in rows] if "paid" in args[2] else []
        if "FROM ai_piece" in sql and key == "risk" and "paid" not in args[3]:
            return []
        return rows


async def test_the_card_takes_the_strictest_access_of_every_section_it_quotes():
    c = await SC.sector_card(PaidConn(), ["overview", "drivers", "risk"], AD, ["free", "paid"])
    assert any(l.startswith("- Risk (") for l in c["text"].splitlines())
    assert c["access"] == "paid"                     # first section free, a later one paid: the card is paid
    free = await SC.sector_card(PaidConn(), ["overview", "drivers", "risk"], AD, ["free"])
    assert free["access"] == "free" and "- Risk (" not in free["text"]


def test_strictest():
    assert SC.strictest([{"access": "free"}, None, {"access": "paid"}]) == "paid"
    assert SC.strictest([{"access": "free"}]) == "free"



async def test_with_the_switch_off_the_card_is_the_plain_card_form(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "off")
    c = await SC.sector_card(Conn(), ["overview", "cos", "drivers", "risk"], AD, ["free"])
    lines = c["text"].splitlines()
    assert lines[0].startswith("India's aerospace and defence makers build aircraft") and all(l.startswith("- ") for l in lines[1:])
    assert not any(l[:2] in ("1.", "2.") for l in lines) and "parts" not in c and "followups" not in c
    assert any(l.startswith("- Growth driver (The capital budget):") for l in lines) and any(l.startswith("- Risk (") for l in lines)
    off = await SC.sector_card(Conn(), ["overview", "cos", "money"], AD, ["free"])
    assert any(l.startswith("- No notes on how its companies make money are held") for l in off["text"].splitlines())


async def test_a_lead_line_holding_html_is_shown_as_text():
    # A14's audit, F4 (26 Dec 2026): a section's lead line can hold the page's HTML (a live figure's <span>, a link); the card shows the text
    raw = dict(SECTIONS)
    raw["risk"] = ("Risks and who is most exposed", 'Delays in <b>government</b> orders cost <span class="live-fig">₹1,200 Cr</span> &amp; more '
                   '(<a href="/x">payments</a>).', SECTIONS["risk"][2])
    got = await SC._section(Conn(raw), AD, "risk", ["free"])
    assert got["lead"].startswith("Delays in government orders cost ₹1,200 Cr & more (payments). [")
    assert "<" not in got["lead"].split(" [")[0]
