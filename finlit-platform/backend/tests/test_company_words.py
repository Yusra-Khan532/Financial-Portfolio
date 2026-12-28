"""What FinLit's own industry reports say of one company (ask/companywords.py): whole sentences, about that company, dated, at the member's level."""
import re

import pytest
from test_answer_about import first, who
from test_answer_compare import FIVE
from test_answer_fill import block

from finlit.ask import answerabout as A
from finlit.ask import answerdoc as D
from finlit.ask import answerfill as F
from finlit.ask import companywords as W

ALL = ("free", "paid")
SEEN = ("ITC", "DIXON", "TITAN", "MARUTI", "HDFCBANK", "RELIANCE", "TMPV", "ETERNAL", "INFY", "SBIN", "TATASTEEL", "SUNPHARMA")


@pytest.mark.parametrize("sym", SEEN)
def test_every_sentence_is_whole_dated_and_linked_and_holds_no_live_mark(sym):
    got = W.company_words(sym, ALL)
    assert got["said"]
    for w in got["said"] + ([got["does"]] if got["does"] else []):
        assert w["text"][0].isupper() or w["text"][0].isdigit()
        assert w["text"].endswith((".", "!", "?")) and "\u27e6" not in w["text"] and "<" not in w["text"]
        assert D.day(w["date"]) and w["link"].startswith("/learn/") and w["report"]


def test_paid_sections_stay_closed_to_a_free_member_and_to_no_plan():
    free = W.company_words("HDFCBANK")
    assert free == W.company_words("HDFCBANK", ("free",)) and (free["does"], free["said"], free["beside"]) == (None, [], [])
    assert {w["section"] for w in free["facts"]} <= {"key", "overview", "faq"} and W.company_words("HDFCBANK", ()) == {"does": None, "said": [], "beside": [], "facts": []}
    assert W.company_words("NOSUCHCO", ALL) == {"does": None, "said": [], "beside": [], "facts": []}


def test_what_a_company_does_is_said_in_words_with_no_figure_in_it():
    does = {s: (W.company_words(s, ALL)["does"] or {}).get("text", "") for s in ("DIXON", "MARUTI", "TITAN", "ITC", "HDFCBANK")}
    assert "smartphones" in does["DIXON"] and "cars" in does["MARUTI"] and "jewellery" in does["TITAN"] and "cigarettes" in does["ITC"] and "bank" in does["HDFCBANK"]
    assert not any(re.search(r"\d", t) for t in does.values())


def test_a_reason_is_only_ever_of_the_quarter_asked():
    itc = W.company_words("ITC", ALL)
    now = W.behind(itc, "2026-09-30")
    assert "excise" in now[0]["text"] and len(now) <= 2
    assert W.behind(itc, "2025-09-30") == [] == W.behind(itc, "") == W.behind(None, "2026-09-30")


def test_a_carried_sentence_has_every_figure_as_a_cell_with_the_report_as_its_source():
    d = F._Doc("DIXON")
    w = W.behind(W.company_words("DIXON", ALL), "2026-09-30")[0]
    line = W.carried(d, w, "b.")
    assert not D.typed_figure(line) and D.said(line, d.cells) == w["text"].replace(" Cr", " crore")         # answers say crore everywhere (asked for on 27 Dec 2026)
    assert {c["period"] for c in d.cells.values()} == {"Jul\u2013Sep 2026"} and {c["source"] for c in d.cells.values()} == {d.sources[0]["id"]}


def test_the_results_carry_the_reason_the_report_holds():
    doc = F.results("ITC", "ITC", FIVE["ITC"], words=W.company_words("ITC", ALL))
    told = next(b for b in doc["blocks"] if b.get("title") == "What lies behind the quarter")          # told in the answer's words, not quoted (27 Dec 2026)
    assert D.validate(doc) == [] and "excise" in str(told) and block(doc, "quote") is None and "\u201c" not in D.to_text(doc)
    assert "is below" not in D.to_text(doc) and F.UNKNOWN not in D.to_text(doc)
    assert block(F.results("ITC", "ITC", FIVE["ITC"], words=W.company_words("ITC")), "quote") is None
    assert "excise" not in D.to_text(F.results("ITC", "ITC", FIVE["ITC"], words=W.company_words("ITC")))


@pytest.mark.parametrize("make", [A.overview, A.change])
@pytest.mark.parametrize("sym", ("ITC", "DIXON", "TITAN", "MARUTI", "HDFCBANK", "RELIANCE", "TMPV", "ETERNAL", "IDEA", "BAJFINANCE"))
def test_an_answer_with_the_reports_words_is_sound(sym, make):
    doc = make(who(sym, words=W.company_words(sym, ALL)))
    assert D.validate(doc) == []
    told = D.to_text(doc)
    assert "it keeps" not in first(doc).lower() and not re.search(r"\b\d{2,}\.\d times the FY", told) and "+800" not in told


def test_the_overview_opens_with_what_it_does_and_closes_line_one_with_the_quarter_and_its_largest_part():
    doc = A.overview(who("DIXON", words=W.company_words("DIXON", ALL)))
    assert first(doc).startswith("Dixon makes smartphones") and first(doc).endswith("fell 48.7% on a year earlier, after a smaller fair-value gain on its Aditya Infotech stake than a year earlier.")
    assert "hold the largest part" not in D.to_text(doc)
    risks = " ".join(D.said(p, doc["cells"]) for p in block(doc, "twosides")["right"]["points"])
    assert "Dixon's operating margin was 2.7%" in risks and "other income" not in risks


def test_a_change_shows_every_year_and_concludes_nothing_from_a_jeweller_s_borrowings():
    doc = A.change(who("TITAN", words=W.company_words("TITAN", ALL)))
    assert [r["cells"]["year"]["text"] for r in block(doc, "table")["rows"]] == ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"]
    told = D.to_text(doc)
    assert "borrowings" not in first(doc).lower() and "owes" not in told and "69.3" not in told and "| \u20b9164 crore |" in told


@pytest.mark.parametrize("make", [A.overview, A.change])
def test_a_merger_inside_the_years_is_said_and_no_rise_across_it_is_called_growth(make):
    doc = make(who("HDFCBANK", words=W.company_words("HDFCBANK", ALL)))
    told = D.to_text(doc)
    assert "HDFC Ltd merged into the bank in July 2023" in told and "5.4 times" not in told and "+138.8%" not in told and "grew every year" not in told
    assert any("merger" in s["name"] for s in block(doc, "sources")["items"])


def test_a_low_first_year_is_said_only_when_sales_had_fallen_and_have_risen_since():
    assert "FY21 was itself a low year" in D.to_text(A.change(who("MARUTI"))) and "low year" not in D.to_text(A.change(who("TITAN")))


async def test_no_paid_sentence_reaches_a_free_answer_even_after_a_paid_one(monkeypatch):
    """The same process serves a paying member first and a Free one next: the reports are read from one shared cache, the answers are not."""
    from test_answer_about import HELD

    from finlit.ask import answersend as S

    class About:
        async def json(self, path, params=None, **k):
            part = path.rsplit("/", 1)[1]
            return HELD["DIXON"]["fin" if part == "financials" else part] if part in ("financials", "ratios", "ownership", "events") else None if "price" in path or "registry" in path else \
                {"industry": "Consumer Durables"} if "taxonomy" in path else {"profile": {"name": "Dixon Technologies (India) Limited"}}

    async def named(gw, q, limit=2):
        return ["DIXON"]
    monkeypatch.setattr(S.companies, "named_in", named)
    held = {(d, s["key"]): s["access"] for d in W.reports_of("DIXON") for s in W.pack.doc(d, "full")["sections"]}
    assert "paid" in held.values()
    words = W.company_words("DIXON", ALL)
    free = {w["text"] for w in [*W.company_words("DIXON")["said"], *W.company_words("DIXON")["beside"]]}
    paid = {w["text"] for w in [*words["said"], *words["beside"], words["does"]]} - free
    paid |= {re.sub(r"\bCr\b", "crore", t) for t in paid}          # a report's sentence told in an answer writes its amounts out
    paid |= {m[0] for t in paid for m in re.finditer(r"\bafter an? (?:[^.;,]|[.,](?=\d)){20,}", t)}          # the reason alone, as line one carries it, is paid too
    paid |= {m[0] for t in paid for m in re.finditer(r"\ba few [^.;,]{10,}", t)}          # and so is what such work leaves, as the margin's line one carries it
    for q in ("Tell me about Dixon", "How were Dixon's latest results?", "How has Dixon changed over five years?", "Why has Dixon's margin been so low?", "Should I buy Dixon?"):
        full = D.to_text(await S.build(About(), q, levels=ALL))
        for levels in ({}, {"levels": ("free",)}):
            told = D.to_text(await S.build(About(), q, **levels))
            assert not [t for t in paid if t in told], q
            assert "company snapshots" not in told and "plan" not in told.lower().replace("plant", "")
        assert q == "Should I buy Dixon?" or any(t in full for t in paid), q


@pytest.mark.parametrize("sym", SEEN)
def test_every_sentence_given_to_a_free_member_stands_in_a_free_section(sym):
    got = W.company_words(sym)
    for w in [*got["said"], *got["beside"]] + ([got["does"]] if got["does"] else []):
        assert any(s["access"] == "free" and w["text"] in " ".join(W._split(W._flat(s["body_html"]))) for d in W.reports_of(sym) for s in W.pack.doc(d, "full")["sections"] if s["key"] == w["section"])


@pytest.mark.parametrize("sym, went, said", [
    ("DIXON", "down", "after a smaller fair-value gain on its Aditya Infotech stake than a year earlier"), ("DIXON", "up", ""), ("TMPV", "loss", "after {why.0} of exceptional charges at JLR"),
    ("SUNPHARMA", "down", "after a {why.0} one-time loss"), ("MARUTI", "down", "and the company named commodity costs linked to the West Asia conflict and losses on its investments"),          # stated by the company: told in line one (the coordinator, 27 Dec)
    ("ITC", "down", "as its cigarette segment profit fell {why.0} after the excise of 1 Feb 2026"), ("ITC", "up", ""), ("HDFCBANK", "up", "")])
def test_the_reason_a_report_gives_for_the_quarter_follows_the_result(sym, went, said):
    from finlit.ask import answerfill, companywords
    doc = answerfill._Doc(sym)
    assert companywords.cause(doc, companywords.company_words(sym, ("free", "paid")), "2026-09-30", went) == said
    assert companywords.cause(doc, companywords.company_words(sym, ("free", "paid")), "2026-06-30", went) == ""


@pytest.mark.parametrize("words, want", [
    ("Oct\u2013Dec 2026 results: margins after 22.0% in Jul\u2013Sep 2026; order books follow.", {"22.0%": "Jul\u2013Sep 2026"}),
    ("Union Budget 2027-28: defence capital spending sets orders for years.", {}),
    ("Revenue fell to \u20b91,559.9 Cr in FY26 from \u20b91,722.6 Cr.", {"\u20b91,559.9 crore": "FY26", "\u20b91,722.6 crore": "the earlier figure beside FY26"}),
    ("In Jul\u2013Sep 2026 its margin was 25.7%, against 27.3% a year earlier.", {"25.7%": "Jul\u2013Sep 2026", "27.3%": "a year before Jul\u2013Sep 2026"}),
    ("Growth ran between 0.6% and 2.8% among the four largest.", {"0.6%": "Q", "2.8%": "Q"})])
def test_a_figure_carried_from_a_report_keeps_its_own_period_and_a_year_is_never_a_figure(words, want):
    from finlit.ask import answerfill as F
    doc = F._Doc("X")
    said = W.as_cells(doc, words, "Q", doc.source("FinLit Learn"), "t.")
    assert said and {c["display"]: c["period"] for c in doc.cells.values()} == want


def test_the_reason_the_company_gave_stands_in_line_one_no_stronger_than_the_report_tells_it():
    import json
    from pathlib import Path
    root = Path(__file__).parents[2] / "docs" / "finlit-ai" / "answer-doc"
    line = lambda n: D.to_text(json.loads((root / f"{n}.json").read_text())).split("\n\n")[0]          # noqa: E731
    assert "in the Sep 2026 quarter, as its cigarette segment profit fell 27% after the excise of 1 Feb 2026" in line("results-itc")
    assert "and the company said its oil-to-chemicals earnings rose 68% on refining margins" in line("results-reliance") and "68% on refining margins" in line("lately-reliance")
    assert "and the company named commodity costs linked to the West Asia conflict and losses on its investments" in line("results-maruti")
    assert "excise" not in line("results-itc-free")                      # the sentence stands in a section that plan does not open


def test_a_stated_reason_is_used_only_for_its_own_quarter_and_the_way_profit_went():
    w = {"does": {"name": "Acme"}, "beside": [], "said": [{"text": "Acme said its paint earnings rose 12% on higher volumes.", "quarters": ["Jul\u2013Sep 2026"], "section": "cos", "title": "", "report": "R", "date": "2026-12-20", "link": "/learn/x"}]}
    assert W.cause(F._Doc(), w, "2026-09-30", "up") == "and the company said its paint earnings rose {why.0} on higher volumes"
    assert W.cause(F._Doc(), w, "2026-09-30", "down") == "" and W.cause(F._Doc(), w, "2026-06-30", "up") == ""


def test_a_gain_inside_other_income_is_named_beside_its_quarter_and_on_the_bars():
    d = F.results("DIXON", "Dixon Technologies", who("DIXON")["fin"], words=W.company_words("DIXON", ("free", "paid")))
    assert "Not like for like: a large one-off gain is inside Mar 2025; a fair-value gain is inside Sep 2025. Other income was also far above its usual size in Jun 2026; FinLit doesn't hold what it was." == block(d, "chart")["note"]
    assert "How much other income is left without fair-value gains." in D.to_text(d) and "recovers. It made" not in D.to_text(d)
    plain = F.results("DIXON", "Dixon Technologies", who("DIXON")["fin"])
    assert "How much of the profit comes from other income." in D.to_text(plain) and "Whether other income recovers" not in D.to_text(plain)


def test_what_the_company_said_of_its_own_growth_lies_behind_the_sales():
    w = W.company_words("ETERNAL", ALL)
    d = F.results("ETERNAL", "Eternal", who("ETERNAL")["fin"], words=w)
    assert D.validate(d) == [] and "Blinkit's net order value rose 79% to \u20b920,940 crore in Jul\u2013Sep 2026 and it added 308 dark stores to reach 2,751, Eternal said on 21 Oct 2026" in D.to_text(d)
    assert "Blinkit" not in D.to_text(F.results("ETERNAL", "Eternal", who("ETERNAL")["fin"], words=W.company_words("ETERNAL", ("free",))))


def test_line_one_carries_what_the_reports_set_beside_the_quarter():
    def line(s, name, words=None):
        d = F.results(s, name, who(s)["fin"], words=words if words is not None else W.company_words(s, ALL))
        assert D.validate(d) == [], D.validate(d)
        return D.said(d["blocks"][0]["text"], d["cells"])
    assert "on revenue up 77.6%: Blinkit's net order value rose 79%" in line("ETERNAL", "Eternal")
    # a fall is no companion of a rise: what added and what took come first, and only then what points the other way
    bank = F.results("HDFCBANK", "HDFC Bank", who("HDFCBANK")["fin"], lender="bank", words=W.company_words("HDFCBANK", ALL))
    said = D.said(bank["blocks"][0]["text"], bank["cells"])
    assert said.index("added \u20b94,211 crore") < said.index("took \u20b94,868 crore") < said.index("Other income rose, though treasury income fell.") and "while" not in said          # the coordinator's ruling of 27 Dec 2026
    # another quarter's profit in the sentence, or a fall: nothing is carried
    w = {"facts": [{"text": "HDFC Bank's net profit was \u20b99,999 Cr; the bank reported lower treasury income.", "section": "faq", "title": "", "quarters": [], "report": "Banks", "date": "2026-12-18", "link": "/learn/x"}], "does": {"text": "x", "name": "HDFC Bank"}}
    assert W.lies(F._Doc("X"), w, "2026-09-30", "up", "20,700") == ("", "") and W.lies(F._Doc("X"), w, "2026-09-30", "down", "9,999") == ("", "")
    assert W.lies(F._Doc("X"), w, "2026-09-30", "up", "9,999") == ("against", "it also reported lower treasury income")


@pytest.mark.parametrize("text, went, no", [("after lower treasury income", "up", True), ("on refining margins", "up", False), ("after lower costs", "up", False), ("after higher sales", "down", True),
                                            ("after a smaller fair-value gain on its stake than a year earlier", "down", False), ("after higher interest cost", "loss", False),
                                            ("after higher sales and lower margins", "down", False)])
def test_a_reason_that_points_against_the_move_never_stands_as_its_reason(text, went, no):
    assert W.against(text, went) is no
    said = {"up": "rose", "down": "fell", "loss": "fell"}[went]
    w = {"said": [{"text": f"Its net profit {said} 5.0% in Jul\u2013Sep 2026 {text}.", "section": "quarter", "title": "", "quarters": ["Jul\u2013Sep 2026"], "report": "Banks", "date": "2026-12-18", "link": "/learn/x"}], "does": None}
    if no:
        assert W.cause(F._Doc("X"), w, "2026-09-30", went) == ""


def test_thousand_tonnes_are_told_in_millions():
    said = " ".join(w["text"] for w in W.company_words("RELIANCE", ALL)["said"])
    assert "33 and 35.2 million tonnes a year" in said and "47.43 million tonnes of crude" in said and "thousand tonnes" not in said
