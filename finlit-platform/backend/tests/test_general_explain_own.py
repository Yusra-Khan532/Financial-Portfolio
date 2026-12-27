"""OWN-AI (the coordinator's go, 26 Dec 2026): general explanation questions answered from their one Learn page and the Glossary (ask/general.py).

The 623-question bank with ASK_EXPLAIN on had about 83 questions asking how something works, why, what the difference is or what something is,
with no company and no figure in them, that only got reshaped data lines or "FinLit does not hold". The coordinator's seven points, each pinned:
the order follows what is asked; a difference gives both sides or neither; the page is picked by its whole name or a listed synonym, never by a
word, and two pages tied or none give no page; a choice gets the no-advice line first and never a Yes or No; one file, called at one place;
a new page needs only its name and synonyms; behind ASK_EXPLAIN. Twenty of the questions below are worded as a beginner would, Hinglish
included, not as the bank words them."""
from __future__ import annotations

import time

import pytest

from finlit.ask import general as G
from finlit.ask import ladder as L

# ------------------------------------------------------------------------------------------------ recognising
BEGINNER = [
    ("how do mutual funds actually work? i'm new to this", "how"),
    ("Can you explain what an ETF is in simple words", "how"),
    ("why do bond prices go down when interest rates go up", "why"),
    ("what's the difference between a stock and a bond?", "diff"),
    ("whats the meaning of compounding", "what"),
    ("is a REIT better than an FD for someone starting out?", "choice"),
    ("SIP or lump sum: which is better?", "choice"),
    ("what are the risks of investing in small caps", "risks"),
    ("Explain how options work, I have never traded", "how"),
    ("What does diversification mean?", "what"),
    ("tell me how a stock exchange works", "how"),
    ("what happens when the RBI raises the repo rate?", "how"),
    ("NAV kya hota hai?", "what"),
    ("mutual fund kaise kaam karta hai?", "how"),
    ("SIP aur lump sum mein kya fark hai?", "diff"),
    ("REIT ya FD, kaun sa better hai?", "choice"),
    ("inflation kyun badhta hai?", "why"),
    ("ETF ka matlab kya hai?", "what"),
    ("what is a direct plan and how is it different from a regular plan", "diff"),
    ("walk me through how an IPO allotment works", "how"),
]


@pytest.mark.parametrize("q,kind", BEGINNER)
def test_a_beginner_s_general_question_is_recognised_by_its_kind(q, kind):
    assert G.kind_of(q) == kind


@pytest.mark.parametrize("q", [
    "How is my portfolio doing?",                                  # the member's own money
    "Which banks have the highest CASA ratio?",                    # a list of companies
    "How many IPOs listed this year?",                             # a count
    "What is India VIX now?",                                      # a figure now
    "Why is the stock market down today?",                         # a day's move
    "Why did India restrict rice exports?",                        # one event's reason
    "Is the US yield curve inverted now?",                         # a claim to judge: no Yes or No here
    "What is the outlook for gold next year?",                     # a forecast
    "What is the company's ROCE trend?",                           # one company, unnamed
    "What is India's general government debt to GDP?",             # one country's figure
    "What is the market cap to GDP ratio for India and the US?",   # a figure for named places
    "What is the US housing market doing?",                        # the state of things now
])
def test_what_is_not_a_general_question_is_left_to_the_other_rungs(q):
    assert G.kind_of(q) is None


def test_compared_with_is_a_difference_and_a_what_question_naming_two_terms_is_not_made_one():
    assert G.kind_of("What is a REIT, and how have its payouts compared with a bank fixed deposit?") == "diff"
    assert G.kind_of("What are GPs, LPs, capital calls and distributions?") == "what"


@pytest.mark.parametrize("q,sides", [
    ("What is the difference between direct and regular plans?", ("direct", "regular plans")),
    ("What is private equity, and how is it different from venture capital?", ("private equity", "venture capital")),
    ("Is a REIT better than a fixed deposit?", ("REIT", "fixed deposit")),
    ("SIP vs lump sum?", ("SIP", "lump sum")),
    ("REIT ya FD, kaun sa better hai?", ("REIT", "FD")),
    ("How is an ETF different from an index fund?", ("ETF", "index fund")),
])
def test_the_two_sides_of_a_difference_or_a_choice(q, sides):
    assert G.sides_of(q) == sides


def test_the_subject_of_a_difference_carries_the_shared_noun_and_both_together():
    assert G.subjects_of("What is the difference between direct and regular plans?", "diff") == ["direct plans", "regular plans",
                                                                                                "direct and regular plans"]
    assert G.subjects_of("How does an iron condor work, and what is its maximum loss?", "how") == ["iron condor"]
    assert G.subjects_of("What are the risks of investing in small caps", "risks") == ["investing in small caps"]


# ------------------------------------------------------------------------------------------------ picking the page
PAGES = [
    {"doc_id": "B91", "name": "Mutual fund basics: direct and regular plans, NAV, IDCW", "slug": "/learn/economy/mutual-fund-basics", "level": "economy",
     "synonyms": ["direct plan", "regular plan", "nav", "idcw", "units", "expense ratio", "rolling returns"]},
    {"doc_id": "B94", "name": "Options arithmetic and SEBI's F&O rules", "slug": "/learn/economy/options-arithmetic", "level": "economy",
     "synonyms": ["iron condor", "option greeks", "options", "expense ratio"]},
    {"doc_id": "B04", "name": "Interest rates and bond yields", "slug": "/learn/economy/interest-rates", "level": "economy",
     "synonyms": ["bond yields", "growth", "expense ratio"]},
    {"doc_id": "B07", "name": "GDP and GVA", "slug": "/learn/economy/gdp", "level": "economy", "synonyms": ["growth", "gross value added"]},
]


@pytest.mark.parametrize("q,doc", [
    ("How does an iron condor work, and what is its maximum loss?", "B94"),        # a listed synonym
    ("What is the difference between direct and regular plans?", "B91"),          # the plans, with the shared noun
    ("What is the difference between GDP and GVA, and why do they diverge?", "B07"),   # the page's whole name
    ("What is NAV, and does a low NAV make a fund cheap?", "B91"),                # a short synonym written as an acronym
    ("What is the difference between growth and IDCW options?", "B91"),           # "growth" is a fragment, IDCW is the topic
])
def test_the_page_whose_whole_name_or_listed_synonym_the_subject_names(q, doc):
    assert (G.pick_page(q, PAGES) or {}).get("doc_id") == doc


@pytest.mark.parametrize("q", [
    "How many units does a fund issue?",                                      # not general (a count), and 'units' is a word, not a topic
    "What is an expense ratio, and why does it matter?",                      # a synonym on three pages names none of them
    "How do Japanese government bond yields affect global markets?",          # another country's yields: not the page's topic
    "What does deglobalisation mean for trade and growth?",                   # 'growth' is a word in the question, not its subject
    "How does a wind turbine work?",                                          # no page names it
])
def test_no_page_when_none_names_the_topic_or_the_match_is_only_a_word(q):
    assert G.pick_page(q, PAGES) is None


def test_two_pages_tied_give_no_page():
    pages = PAGES + [{"doc_id": "X1", "name": "Options trading", "slug": "/learn/x", "level": "economy", "synonyms": ["iron condor"]}]
    assert G.pick_page("How does an iron condor work?", pages) is None


def test_a_new_page_needs_only_its_name_and_synonyms():
    kc = {"doc_id": "K01", "name": "Credit scores explained", "slug": "/learn/knowledge/credit-scores", "level": "knowledge",
          "synonyms": ["cibil score", "credit score"]}
    assert G.pick_page("How does a CIBIL score work?", PAGES + [kc])["doc_id"] == "K01"


def test_a_title_s_parts_either_side_of_a_colon_or_a_dash_name_the_page_with_no_synonyms_listed():
    kc = [{"doc_id": "K001", "name": "GDP – Gross Domestic Product", "slug": "/learn/knowledge/macroeconomics/gdp", "level": "knowledge",
           "synonyms": []},
          {"doc_id": "K111", "name": "Share Buybacks", "slug": "/learn/knowledge/x/share-buybacks", "level": "knowledge", "synonyms": []}]
    assert G.pick_page("What is GDP, and why does it matter?", kc)["doc_id"] == "K001"
    assert G.pick_page("What is gross domestic product?", kc)["doc_id"] == "K001"
    assert G.pick_page("Why do companies do share buybacks?", kc)["doc_id"] == "K111"


def test_the_learn_index_s_pages_leave_out_sector_and_industry_pages():
    rows = G.learn_pages()
    assert rows and not any(d.get("level") in ("sub", "industry", "sector", "macro", "index") for d in rows)
    assert any(d["doc_id"] == "B91" for d in rows) and all(d.get("synonyms") is not None for d in rows if d["doc_id"] == "B91")


# ------------------------------------------------------------------------------------------------ composing, in the order asked
PIECE = {"text": "An iron condor sells a call spread and a put spread together. Its largest loss is the wider spread less the premiums.",
         "cite": "FinLit Learn: Options arithmetic › Questions people ask › How does an iron condor work? · 24 Dec 2026",
         "link": "/learn/economy/options-arithmetic#faq", "section": "Questions people ask"}
NAV = {"term": "Net asset value (NAV)", "id": "nav", "meaning": "A fund's net assets divided by its units outstanding."}
REIT = {"term": "Real estate investment trust (REIT)", "id": "reit", "meaning": "A trust that owns income-producing property."}
FD = {"term": "Fixed deposit", "id": "fixed-deposit", "meaning": "A bank deposit of a lump sum for a fixed period at an agreed rate."}


def test_how_leads_with_the_page_s_answering_part_and_gives_the_meanings_after_it():
    got = G.compose("How does an iron condor work?", "how", PAGES[1], [PIECE], [NAV])["text"].split("\n")
    assert got[0].startswith("An iron condor sells a call spread") and "(FinLit Learn: Options arithmetic" in got[0]
    assert "What the terms mean" in got and got[-1].startswith("Read more: FinLit Learn, Options arithmetic")


def test_what_leads_with_the_glossary_meaning_then_the_page():
    got = G.compose("What is NAV, and does a low NAV make a fund cheap?", "what", PAGES[0], [PIECE], [NAV])["text"].split("\n")
    assert got[0].startswith("Net asset value (NAV): A fund's net assets") and "(FinLit Glossary: Net asset value (NAV)" in got[0]
    assert got[1].startswith("- An iron condor")


def test_a_difference_with_both_sides_held_is_a_table_of_sourced_cells():
    got = G.compose("What is the difference between a REIT and a fixed deposit?", "diff", None, [], [], (REIT, FD), ("REIT", "fixed deposit"))
    lines = got["text"].split("\n")
    assert lines[0] == ("REIT: A trust that owns income-producing property. Fixed deposit: A bank deposit of a lump sum for a fixed period at an "
                        "agreed rate. (FinLit Glossary: Real estate investment trust (REIT); FinLit Glossary: Fixed deposit, finlitventures.com/glossary)")
    assert "| | Real estate investment trust (REIT) | Fixed deposit |" in lines
    assert "FinLit Glossary: Real estate investment trust (REIT)" in got["text"] and "FinLit Glossary: Fixed deposit" in got["text"]


def test_a_difference_with_one_side_held_says_first_which_is_not_and_makes_no_table():
    got = G.compose("What is the difference between NAV and a widget?", "diff", PAGES[0], [PIECE], [], (NAV, None), ("NAV", "a widget"))
    lines = got["text"].split("\n")
    assert lines[0] == ("FinLit's Glossary holds no entry for a widget, so the two are not set side by side here; what FinLit holds on "
                        "Net asset value (NAV) follows.")
    assert not any(x.startswith("|") for x in lines)


def test_a_difference_with_neither_side_and_no_page_gives_nothing():
    assert G.compose("What is the difference between a widget and a gadget?", "diff", None, [], [], (None, None), ("widget", "gadget")) is None


def test_a_choice_gets_the_no_advice_line_first_then_both_sides_and_never_a_yes_or_no():
    got = G.compose("Is a REIT better than a fixed deposit?", "choice", None, [], [], (REIT, FD), ("REIT", "fixed deposit"))["text"]
    assert got.split("\n")[0] == G.NO_ADVICE and got.split("\n")[1].startswith("REIT: A trust that owns")
    assert "| | Real estate investment trust (REIT) | Fixed deposit |" in got
    assert not any(w in got.split() for w in ("Yes,", "No,", "Yes.", "No.", "better.", "choose:"))


def test_a_name_the_question_asks_figures_of_that_finlit_does_not_hold_is_said_first():
    q = "What is a REIT in India, and how have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?"
    assert G.unheld_name(q) == "Embassy Office Parks REIT"
    terms = G.terms_in(q, strict=True)
    assert [t["term"] for t in terms] == ["Real estate investment trust (REIT)", "Fixed deposit"]      # 'payouts' pulls in no entry
    got = G.compose(q, "diff", None, [], terms, (terms[0], terms[1]), None)["text"].split("\n")
    assert got[0] == "FinLit does not hold figures for Embassy Office Parks REIT. What FinLit's pages explain on the rest of the question follows."
    assert any(x.startswith("| | Real estate investment trust (REIT) |") for x in got)


def test_glossary_terms_are_found_in_the_question_s_order_and_short_lowercase_words_pull_nothing():
    assert [t["term"] for t in G.terms_in("Is a REIT better than a fixed deposit?")] == ["Real estate investment trust (REIT)", "Fixed deposit"]
    assert G.terms_in("how many units and what cost?") == []


def test_the_sources_list_is_never_an_answer_and_an_off_topic_part_is_dropped():
    src = dict(PIECE, link="/learn/economy/options-arithmetic#src", section="Sources and dates")
    assert G._usable([src, PIECE]) == [PIECE]
    off = dict(PIECE, text="Taiwan's export orders rose in November.", heading="Taiwan exports")
    assert G.on_topic("How does an iron condor work?", [off]) == []


# ------------------------------------------------------------------------------------------------ the one call
class _GW:
    def __init__(self, pieces):
        self.pieces, self.calls = pieces, []

    async def json(self, path, params=None, **k):
        self.calls.append((path, dict(params or {})))
        return {"pieces": self.pieces}


async def test_answer_reads_the_picked_page_s_pieces_through_the_search_that_keeps_no_question(monkeypatch):
    monkeypatch.setattr(G, "learn_pages", lambda: PAGES)
    gw = _GW([PIECE])
    got = await G.answer(gw, "How does an iron condor work, and what is its maximum loss?", (), time.monotonic() + 5)
    assert got["kind"] == "how" and got["page"] == "B94" and got["text"].startswith("An iron condor sells")
    assert gw.calls == [("/api/learn/pieces", {"q": "How does an iron condor work, and what is its maximum loss?",
                                               "id": "/learn/economy/options-arithmetic", "limit": 4})]
    assert {"to": "/learn/economy/options-arithmetic", "label": "Learn: Options arithmetic and SEBI's F&O rules"} in got["pages"]


async def test_answer_gives_nothing_for_a_company_named_no_page_or_no_part_on_the_question(monkeypatch):
    monkeypatch.setattr(G, "learn_pages", lambda: PAGES)
    t = time.monotonic() + 5
    assert await G.answer(_GW([PIECE]), "How does an iron condor work?", ["INFY"], t) is None          # a company named: the data rungs
    assert await G.answer(_GW([PIECE]), "How does a wind turbine work?", (), t) is None               # no page: today's reply stays
    off = dict(PIECE, text="Taiwan's export orders rose in November.", heading="Taiwan exports")
    assert await G.answer(_GW([off]), "How does an iron condor work?", (), t) is None                 # the page has no part on it


async def test_answer_never_raises():
    class Broken:
        async def json(self, *a, **k):
            raise RuntimeError("down")
    assert await G.answer(Broken(), "How does an iron condor work?", (), time.monotonic() + 5) is None


# ------------------------------------------------------------------------------------------------ the hook, behind ASK_EXPLAIN
HAVE = {"rung": "have", "text": "FinLit does not hold a figure that answers this directly", "calls": [], "tools": [], "pages": []}
OTHER = {"rung": "data", "text": "- Taiwan's export orders rose. (FinLit Learn: Taiwan: exports › Orders · 24 Dec 2026, finlitventures.com/x)",
         "calls": [("search_documents", {"query": "q"})], "tools": ["search_documents"], "pages": []}
SAME = dict(OTHER, text="- An iron condor sells two spreads. (FinLit Learn: Options arithmetic and SEBI's F&O rules › FAQ · 24 Dec 2026, x)")
CO = dict(OTHER, calls=[("get_company_card", {"symbol": "INFY"})])
IND = dict(OTHER, calls=[("search_documents", {"query": "q", "industry_doc": "/learn/x"})])


def test_only_a_reply_that_leaves_the_question_unanswered_is_replaceable():
    page = PAGES[1]
    assert G.replaceable(HAVE, page) and G.replaceable(HAVE, None)          # the honest reply
    assert G.replaceable(OTHER, page)                                         # Learn lines from another page
    assert not G.replaceable(SAME, page)                                      # already led by the page itself: kept
    assert not G.replaceable(CO, page) and not G.replaceable(IND, page)       # a company's or an industry's figures: kept
    assert not G.replaceable(OTHER, None)                                     # no page: a data reply is never replaced by the Glossary alone
    assert not G.replaceable({"rung": "own", "text": "x"}, page) and not G.replaceable({"rung": "card", "text": "x"}, page)


async def test_no_model_explains_a_general_question_the_rungs_left_unanswered_only_with_the_switch_on(monkeypatch):
    from finlit.ask import general
    gave = {}

    async def rungs(*a, **k):
        return dict(gave["res"])
    monkeypatch.setattr(L, "_rungs", rungs)
    monkeypatch.setattr(general, "learn_pages", lambda: PAGES)
    seen = []

    async def fake(gw, question, who, until):
        seen.append(question)
        return {"text": "An iron condor sells a call spread. (FinLit Learn: x)", "pages": [], "calls": [("search_documents", {})], "kind": "how"}
    monkeypatch.setattr(general, "answer", fake)
    q = "How does an iron condor work?"
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    gave["res"] = HAVE
    got = await L.no_model(None, q, read_more=False)
    assert got["rung"] == "data" and got["text"].startswith("An iron condor") and got["general"] == "how" and seen == [q]
    gave["res"] = SAME
    assert await L.no_model(None, q, read_more=False) == SAME                 # the page already leads: kept, not even asked
    gave["res"] = HAVE
    seen.clear()
    assert await L.no_model(None, q, named=["INFY"], read_more=False) == HAVE and seen == []     # a company named: never asked
    monkeypatch.setenv("ASK_EXPLAIN", "off")
    assert await L.no_model(None, q, read_more=False) == HAVE and seen == []                     # off: the ladder exactly as before


def test_a_part_that_opens_with_this_period_s_figure_is_the_page_s_data_not_an_explanation():
    data = dict(PIECE, text="Mainly food: food inflation rose to 8.94% in October 2026. Restaurants also passed 10%.")
    rule = dict(PIECE, text="SEBI caps overseas investment at US$7 billion together. A fund house's limit sits inside it.")
    assert G._usable([data, rule, PIECE]) == [PIECE]


def test_what_keeps_the_meaning_first_even_with_the_house_shape_on(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    q = "What is NAV, and does a low NAV make a fund cheap?"
    out = G.compose(q, "what", PAGES[0], [PIECE], [NAV])
    assert G.shaped(q, "what", PAGES[0], [PIECE], [NAV], out)["text"].split("\n")[0].startswith("Net asset value (NAV): ")


def test_one_side_held_and_nothing_from_the_page_gives_nothing():
    assert G.compose("What is the difference between GDP and GVA?", "diff", PAGES[3], [], [], (NAV, None), ("GDP", "GVA")) is None


# ------------------------------------------------------------------------------------------------ near pairs (the coordinator's probe, 26 Dec 2026)
def test_growth_against_dividend_plans_is_the_growth_option_against_idcw_never_a_company_s_dividend():
    a, b = G.side_meanings(G.sides_of("What is the difference between growth and dividend plans?"))
    assert a["term"] == "Growth option" and b["term"].startswith("IDCW")


def test_sides_the_glossary_does_not_hold_give_no_table():
    assert G.side_meanings(G.sides_of("What is the difference between a zorvane and a velvet ladder?")) == (None, None)   # (profit and cash
                                                                                                                      # flow: entries since #2735)


@pytest.mark.parametrize("side,not_term", [
    ("cash flow", "Cash and cash equivalents"),         # cash flow is not cash
    ("dividend plan", "Dividend"),                      # a fund's plan, not a company's dividend
    ("bond fund", "Bond"),
    ("index option", "Index"),
    ("gold fund", "Gold"),
    ("tax-saving fund", "Tax"),
    ("market price", "Market capitalisation (market cap)"),
    ("book building", "Book value"),
    ("right share", "Rights issue"),
    ("face value", "Fair value"),
])
def test_a_side_is_never_held_by_a_shorter_or_neighbouring_entry(side, not_term):
    got = G.side_meanings((side, "x y"))[0]
    assert got is None or got["term"] != not_term
    assert G.side_meanings(("dividend plan", "x y"))[0]["term"].startswith("IDCW")      # a fund's dividend plan is its IDCW option


@pytest.mark.parametrize("side,term", [("book value", "Book value"), ("face value", "Face value"), ("fair value", "Fair value"),
                                       ("rights issue", "Rights issue"), ("market cap", "Market capitalisation (market cap)"),
                                       ("FD", "Fixed deposit"), ("debt fund", "Debt fund"), ("growth plan", "Growth option")])
def test_a_side_s_own_entry_is_held(side, term):
    assert G.exact_entry(side)["term"] == term


def test_a_last_word_is_dropped_only_where_its_loss_keeps_the_meaning():
    a, b = G.side_meanings(("CPI", "WPI inflation"))
    assert a is b and a["term"].startswith("CPI and WPI")             # one entry defines both
    got = G.compose("What is the difference between CPI and WPI inflation?", "diff", None, [], [], (a, b), ("CPI", "WPI inflation"))
    assert got["text"].startswith("CPI and WPI (consumer and wholesale price indices): ") and "holds no entry" not in got["text"]


# ------------------------------------------------------------------------------------------------ everyday words (the coordinator, 26 Dec 2026)
def test_stock_against_bond_is_a_share_against_a_bond_never_inventory():
    a, b = G.side_meanings(G.sides_of("What is the difference between a stock and a bond?"))
    assert a["term"] == "Stock (share)" and b["term"] == "Bond"
    assert G.exact_entry("stocks")["term"] == "Stock (share)"
    assert G.exact_entry("securities")["term"] == G.exact_entry("security")["term"] == "Securities"


@pytest.mark.parametrize("word", ["interest", "financing", "offer", "sponsor", "carry", "retention", "gap", "average", "terms",
                                  "pipeline", "sovereign", "investments", "reserves", "float"])
# (investing and profit left this list when #2735, train 36B, made each its own Glossary entry)
def test_an_everyday_word_listed_only_as_another_entry_s_alias_holds_no_side(word):
    assert G.exact_entry(word) is None


def test_a_support_meaning_is_never_another_entry_s_corner():
    assert [x["term"] for x in G.terms_in("How does a security get listed?")] == []
    assert [x["term"] for x in G.terms_in("What are the risks of investing in small caps?")] == ["Large cap, mid cap, small cap and micro cap"]


@pytest.mark.parametrize("a,b,term", [("large cap", "mid cap", "Large cap, mid cap, small cap and micro cap"),
                                      ("market order", "limit order", "Market order and limit order"),
                                      ("CPI", "WPI", "CPI and WPI (consumer and wholesale price indices)")])
def test_two_sides_one_joint_entry_lists_are_held_by_it_and_given_once(a, b, term):
    x, y = G.side_meanings((a, b))
    assert x is y and x["term"] == term
    got = G.compose(f"What is the difference between {a} and {b}?", "diff", None, [], [], (x, y), (a, b))
    assert got["text"].startswith(term + ": ") and got["text"].count("(FinLit Glossary: ") == 1


def test_a_joint_entry_s_one_word_part_counts_only_in_capitals():
    assert G.side_meanings(("call", "put")) == (None, None) and G.exact_entry("large") is None


# ------------------------------------------------------------------------------------------------ wider shapes (the coordinator, 27 Dec 2026)
@pytest.mark.parametrize("q,kind", [
    ("What is a share, and what do I own when I buy one?", "what"),
    ("What is the stock market, and how does a share price move?", "what"),
    ("What is risk, and why does a higher return come with more risk?", "what"),
    ("How do I buy my first share: demat, trading account and broker?", "how"),
    ("Why should I diversify?", "why"),
    ("What is the repo rate, and how does it reach my loan and FD rates?", "what"),
    ("How do banks react when the RBI changes rates?", "how"),
    ("How does an ETF keep its price close to its NAV (creation and redemption)?", "how"),
    ("How do I file a complaint against a broker or company through SCORES?", "how"),
    ("How do stocks, bonds and gold usually behave in a slowdown?", "how"),
    ("How does a leveraged buyout create returns (debt, growth, multiple expansion)?", "how"),
    ("How do banks make money?", "how"),
    ("What do I own when I buy a share?", "what"),
    ("How are IPO shares priced?", "how"),
    ("How is the repo rate set?", "how"),
])
def test_a_general_question_in_any_plain_shape_is_taken(q, kind):
    assert G.kind_of(q) == kind


@pytest.mark.parametrize("q", [
    "How does Reliance make money?", "How did my SIP do?", "Why should I buy HDFC Bank?", "How do I sell my shares today?",
    "How is the market today?", "How are IT stocks doing?", "Why is TCS falling?", "How much tax do I owe on my shares?",
    "How do banks look this quarter?", "Should I diversify into gold now?", "Why is Infosys rising today?", "How is HDFC Bank doing this quarter?",
    "How are my mutual funds performing?", "How does Tata Motors earn money?", "Why are bank stocks falling?", "How do I exit my SIP?",
    "Why should we hold cash now?", "How is Nifty looking?", "How are FIIs positioned this week?", "How did the market close today?",
    "How does the Sensex look right now?", "How do Gulf economies' sovereign wealth funds invest in India and abroad?",
    "Why is this ETF trading at a 5% premium to its NAV?", "How is the People's Bank of China easing policy, and what tools does it use?",
    "How do I calculate tax on selling shares I bought in 2015 (grandfathering)?",
    "Reliance paise kaise kamata hai?", "Mera SIP kaisa chal raha hai?", "HDFC Bank kyun khareedna chahiye?", "Aaj market kaisa hai?",
    "IT stocks kaise chal rahe hain abhi?", "TCS kyun gir raha hai?", "Mujhe kitna tax dena hoga mere shares par?",
    "Kya abhi gold mein diversify karna chahiye?",
])
def test_a_company_a_holding_a_decision_or_a_day_s_move_is_never_general(q):
    assert G.kind_of(q) is None


def test_an_entry_s_own_short_form_comes_before_a_joint_entry_s_part():
    a, b = G.side_meanings(("FII", "DII"))
    assert a["term"].startswith("Foreign institutional investors") and b["term"].startswith("Domestic institutional investors")
    assert G.side_meanings(("CPI", "WPI"))[0]["term"].startswith("CPI and WPI")          # no own entry: the joint one, as before


# ------------------------------------------------------------------------------------------------ explainer pages' figures (the coordinator, 27 Dec 2026)
def _kp(text, doc_id="K196", as_of="2026-12-20", heading="Gains on listed shares", section="Capital gains"):
    return {"doc_id": doc_id, "doc": "Taxing your investments", "section": section, "heading": heading, "as_of": as_of, "text": text,
            "cite": "FinLit Learn: Taxing your investments › Capital gains › Gains on listed shares · 20 Dec 2026", "link": "/learn/knowledge/x"}


TAX = "Gains on listed shares held over a year are taxed at 12.5% on the part above ₹1.25 lakh in a year. Shorter holdings are taxed at 20%."


def test_an_explainer_page_keeps_a_dated_part_that_carries_a_rate_and_drops_one_that_opens_with_it():
    assert G._usable([_kp(TAX)]) == [_kp(TAX)]                                                    # K, dated: kept
    assert G._usable([_kp(TAX, doc_id="B90")]) == [_kp(TAX, doc_id="B90")]                       # a concept doc: kept too
    assert G._usable([_kp(TAX, as_of=None)]) == []                                                # undated: its figure cannot be shown
    assert G._usable([_kp("12.5% is the rate on long-term gains from listed shares.")]) == []      # opens with the figure
    assert G._usable([_kp("In 2024 the rate on long-term gains rose.")]) != []                  # a dated lead-in, not a figure as its first word
    assert G._usable([_kp(TAX, doc_id="A12")]) == []                                              # any other page: as before
    assert G._usable([_kp(TAX, doc_id="B24")]) == []                                              # an economy data page (B01-B41) too


def test_a_kept_explainer_part_is_shown_beside_its_source_and_as_of_date():
    p = G._usable([_kp(TAX)])[0]
    assert G._cite(p).endswith("· 20 Dec 2026, finlitventures.com/learn/knowledge/x)")


def test_the_on_topic_check_reads_a_part_s_faq_question_and_shows_it_with_the_part():
    q = "How are capital gains on shares taxed?"
    bare = _kp("Holdings sold after a year pay a lower rate than those sold sooner, on the part above a yearly exemption.",
               heading="How are capital gains on shares taxed?")
    got = G.on_topic(q, [bare])
    assert got and got[0]["_head"] == "How are capital gains on shares taxed?"
    assert G._shown(got[0], 20).startswith("How are capital gains on shares taxed: Holdings sold after a year")
    off = _kp("Holdings sold after a year pay a lower rate than those sold sooner.", heading="Stamp duty on transfers")
    assert G.on_topic(q, [off]) == []                                                            # a heading off the question lets nothing in
    assert G.on_topic(q, [dict(bare, doc_id="B24")]) == []                                       # a data page's heading counts for nothing


async def test_answer_never_replaces_with_a_reply_whose_shown_text_is_off_the_question(monkeypatch):
    """CUR-18 on the 623 bank (27 Dec 2026): a part let in by its FAQ question was shown without it by the house shape and read as off the
    question; the reply as shown is judged once more, and today's reply stays when it fails."""
    monkeypatch.setattr(G, "learn_pages", lambda: PAGES)
    q = "How does an iron condor work, and what is its maximum loss?"
    assert await G.answer(_GW([PIECE]), q, (), time.monotonic() + 5) is not None
    monkeypatch.setattr(G, "shaped", lambda *a, **k: {"text": "- Taiwan's export orders rose in November. (FinLit Learn: Taiwan › Orders)"})
    assert await G.answer(_GW([PIECE]), q, (), time.monotonic() + 5) is None


# KC-PLAN's first sentences from the written Knowledge Centre documents (workspace task #796, 27 Dec 2026): figures later in the sentence
KC_FIRST = [
    "SEBI's 2026 Regulations define a unit as one undivided share in a scheme's assets, require a mutual fund to be",
    "The Russell 2000, a US small cap index, takes companies ranked 1,001 to 3,000 by market value, while India's c",
    "In November 2026 the ten largest schemes averaged 32.0 days and the five largest 42.0.",
    "A size rule controls how a fund is labelled, not how far it can fall: from their 2024 highs the median drop was 18.5% in flexi cap funds",
    "SEBI's February 2024 email named moderating inflows as one way to protect investors already in a scheme.",
]


@pytest.mark.parametrize("sentence", KC_FIRST)
def test_a_knowledge_centre_sentence_whose_figure_comes_later_is_kept_dated(sentence):
    assert not G._opens_with_figure(sentence)
    assert G._usable([_kp(sentence)]) == [_kp(sentence)]
    assert G._usable([_kp(sentence, doc_id="A12")]) == [] or not G._FIGURE.search(G._first_sentence(sentence))


@pytest.mark.parametrize("sentence", ["12.5% is the rate on gains from listed shares held over a year.", "₹1.25 lakh of gains a year is exempt.",
                                      "2024 changed the rates on capital gains."])
def test_a_sentence_whose_first_word_is_a_figure_opens_with_it(sentence):
    assert G._opens_with_figure(sentence) and G._usable([_kp(sentence)]) == []


@pytest.mark.parametrize("q", [
    "How is gold trading?", "How is the rupee against the dollar?", "How is the monsoon this season?", "How is inflation in India?",
    "How are PSU banks valued?", "How are midcaps placed?", "How are defence orders growing?", "How is wipro margin so low?",
    "How are NBFCs funded, and what happens when funding markets tighten?",
    "How are PE funds exiting Indian investments: IPOs, block deals or sales to strategics?",
])
def test_how_is_or_are_takes_only_the_closing_verb_list_never_today_s_state(q):
    assert G.kind_of(q) is None


@pytest.mark.parametrize("q", ["how can i upgrade to platinum", "Why should I trust FinLit?", "What does a Platinum plan include?",
                               "How do I cancel my subscription?"])
def test_finlit_s_own_service_is_never_a_general_subject(q):
    assert G.kind_of(q) is None


async def test_the_last_guard_reads_hyphens_as_spaces_on_both_sides(monkeypatch):
    """The coordinator (27 Dec 2026): the last guard compares the question and the reply with hyphens between words as spaces, so "price-return"
    meets "Price return" (the grader itself is untouched). MKT-27 still scores 0 there: the grader counts price, return and total as generic
    words (ontopic._GENERIC), so its question keeps no topic word; that is the grader's, not the hyphen's."""
    seen = []
    import finlit.ask.ontopic as O
    monkeypatch.setattr(O, "on_topic", lambda q, t, *a, **k: seen.append((q, t)) or 1.0)
    monkeypatch.setattr(G, "learn_pages", lambda: [])
    got = await G.answer(_GW([]), "What is the difference between price-return and total-return indices?", (), time.monotonic() + 5)
    assert got and seen and "price return and total return" in seen[-1][0] and "-return" not in seen[-1][0]
    assert G._unhyphen("price-return and total-return") == "price return and total return" and G._unhyphen("a - b") == "a - b"


def test_kc_plan_s_688_first_sentences_open_with_a_figure_exactly_where_flagged():
    """KC-PLAN's every section lead and FAQ answer in the 29 written Knowledge Centre documents (workspace #796, updates 7312-7318, 27 Dec
    2026), flagged O (opens with a figure), F (a figure later) or - (none): the rule drops exactly the O rows and keeps the rest, dated."""
    from pathlib import Path
    rows = [x.split("\t") for x in (Path(__file__).parent / "fixtures" / "kc_first_sentences_796.tsv").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 688
    assert [r[:2] for r in rows if G._opens_with_figure(r[3])] == [r[:2] for r in rows if r[2] == "O"]
    kept = [r for r in rows if G._usable([_kp(r[3], doc_id=r[0])])]
    assert len(kept) == 685


@pytest.mark.parametrize("fn", ["kind_of", "sides_of", "terms_in", "exact_entry"])
def test_each_entrance_collapses_whitespace_and_reads_a_run_of_tabs_fast_and_the_same(fn):
    """CodeQL (27 Dec 2026) on sides_of: "define\\t" then many "\\t\\t". The patterns read single spaces and bounded subjects, and each entrance
    collapses the text once: a long run of tabs is read fast and the same as a space."""
    f = getattr(G, fn)
    for q in ["define\t" + "\t\t" * 5000, "what is the difference between\t" + "\t\t" * 5000 + "x", "how does " + "\t\t" * 5000 + "work?"]:
        t = time.monotonic()
        f(q)
        assert time.monotonic() - t < 1.0
    tabbed, plain = "What is the difference between\t\tan FD\t\tand a\t\tdebt fund?", "What is the difference between an FD and a debt fund?"
    norm = (lambda r: [x["term"] for x in r]) if fn == "terms_in" else (lambda r: r and r["term"]) if fn == "exact_entry" else (lambda r: r)
    if fn == "exact_entry":
        tabbed, plain = "fixed\t\t\tdeposit", "fixed deposit"
    assert norm(f(tabbed)) == norm(f(plain))


async def test_answer_reads_a_run_of_tabs_fast(monkeypatch):
    monkeypatch.setattr(G, "learn_pages", lambda: [])
    t = time.monotonic()
    await G.answer(_GW([]), "define\t" + "\t\t" * 5000, (), time.monotonic() + 5)
    assert time.monotonic() - t < 2.0


async def test_a_difference_the_grader_cannot_judge_stands_when_both_sides_names_stand_in_it(monkeypatch):
    """MKT-27 (the coordinator, 27 Dec 2026): price, return and total are generic to the grader, so it keeps no word of its own and its 0 judges
    nothing; the last guard then asks that both sides' Glossary names stand in the reply, and the correct table returns."""
    monkeypatch.setattr(G, "learn_pages", lambda: [])
    q = "What is the difference between price-return and total-return indices?"
    assert G._grader_blind(q, G.sides_of(q))
    got = await G.answer(_GW([]), q, (), time.monotonic() + 5)
    assert got and got["text"].startswith("Price return: ") and "| Price return | Total return |" in got["text"]


def test_the_grader_is_blind_only_when_its_own_words_are_the_difference_and_the_two_sides():
    assert G._grader_blind("What is the difference between price return and total return?", ("price return", "total return"))
    assert not G._grader_blind("What is the difference between price return and total return for gold mining stocks in Peru?",
                               ("price return", "total return"))


def test_a_reply_without_both_sides_names_is_not_kept_by_the_blind_rule():
    q = "What is the difference between price return and total return?"
    sides = ({"term": "Price return"}, {"term": "Total return"})
    assert G._both_sides_stand(q, "diff", ("price return", "total return"), sides, "Price return: x. Total return: y.")
    assert not G._both_sides_stand(q, "diff", ("price return", "total return"), sides, "Price return: x. Something else.")
    assert not G._both_sides_stand(q, "what", ("price return", "total return"), sides, "Price return: x. Total return: y.")


def _subject_terms(q):
    return [t["term"] for t in G.terms_in(" ; ".join(G.subjects_of(q, G.kind_of(q))), asked=q)]


@pytest.mark.parametrize("q,first", [
    # the coordinator, 27 Dec 2026: "What is X in Y?" asks about X, whatever Y is
    ("What is diversification in a mutual fund?", "Diversification"), ("What is volatility in small caps?", "Volatility"),
    ("What is liquidity in an ETF?", "Liquidity"), ("What is rebalancing in a mutual fund?", "Rebalancing"),
    ("What is leverage in futures and options?", "Leverage"), ("what is dilution in an IPO", "Dilution"),
    ("Why is diversification important in a mutual fund?", "Diversification"),
])
def test_what_is_x_in_y_keeps_x_first(q, first):
    assert _subject_terms(q)[:1] == [first]


def test_an_everyday_activity_word_hanging_on_another_head_gives_no_meaning():
    # pure, so it holds whichever Glossary is in the checkout
    risks = "What are the risks of investing in small caps?"
    found = [(0, {"term": "Investing"}), (13, {"term": "Large cap, mid cap, small cap and micro cap"})]
    assert G._support_word("investing in small caps", 0, found[0][1], found, question=risks)
    assert G._support_word("make profit from deposits", 5, {"term": "Profit"}, [(5, {"term": "Profit"}), (17, {"term": "Deposit"})],
                           question="How do banks make profit from deposits?")
    # asked about, it stays: after the asking words, as the meaning asked, as one of two sides, beside a purpose, or not an activity word
    for q in ("What is investing in small caps?", "What is the meaning of investing in small caps?"):
        assert not G._support_word("investing in small caps", 0, found[0][1], found, question=q)
    assert not G._support_word("saving and investing", 0, {"term": "Saving"}, [(0, {"term": "Saving"}), (11, {"term": "Investing"})])
    assert not G._support_word("hedging in commodities", 0, {"term": "Hedging"}, [(0, {"term": "Hedging"}), (11, {"term": "Commodities"})],
                               question="What are the risks of hedging in commodities?")
    assert _subject_terms("What are the risks of investing in small caps?") == ["Large cap, mid cap, small cap and micro cap"]
    assert _subject_terms("What is hedging?") == ["Hedging"]
