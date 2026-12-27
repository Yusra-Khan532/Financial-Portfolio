"""Every phrase an outside writer may place by slot is right by construction (ask/answerslots.py; the coordinator, 27 Dec 2026, measure (a)):
over every example answer document, each offered phrase prints only its own cells' figures, its period and basis, the direction its figures
show, and a pair only of the same measure, period, basis and unit; the cells it adds pass the document check."""
import glob
import json
import os
import re

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answerslots as S

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = sorted(glob.glob(os.path.join(HERE, "..", "..", "docs", "finlit-ai", "answer-doc", "*.json")))
RANK = re.compile(r"\b(?:highest|lowest|largest|biggest|smallest|fastest|slowest|best|worst|first|only|record)\b", re.I)


def _docs():
    out = []
    for fn in EXAMPLES:
        with open(fn, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and "cells" in d and "blocks" in d:
            d["private"] = False
            out.append((os.path.basename(fn), d))
    return out


DOCS = _docs()


def test_there_are_example_documents_of_every_kind():
    assert len(DOCS) >= 50
    kinds = {o.kind for _, d in DOCS for o in S.offers(d)[1].values()}
    assert kinds == {"level", "vs", "change", "share", "times", "pair", "short", "pairshort"}


@pytest.mark.parametrize("name,doc", DOCS, ids=[n for n, _ in DOCS])
def test_every_phrase_of_an_example_document_is_right(name, doc):
    before = len(D.validate(doc))
    out, offers = S.offers(doc)
    cells = out["cells"]
    assert len(D.validate(out)) <= before, D.validate(out)[:3]          # the cells the phrases add are checked like any other
    for slot, o in offers.items():
        text = S.render(out, o)
        assert "{" not in text and "None" not in text, (slot, text)
        assert not RANK.search(text), (slot, text)
        assert o.cells and all(c in cells for c in o.cells), slot
        # no figure but its own cells' displays: take them and the periods out, and no digit is left
        rest = text
        for c in sorted(o.cells, key=lambda c: -len(cells[c]["display"])):
            rest = rest.replace(cells[c]["display"], " ")
        rest = re.sub(r"\b(?:in|on|from|over|as of|against)\b[^,]*$", " ", rest)
        for c in o.cells:
            for p in re.split(r" against | to ", str(cells[c]["period"])):
                rest = rest.replace(p, " ")
        assert not re.search(r"\d", re.sub(r"\b(?:FY\d{2}|(?:19|20)\d\d)\b", "", rest)), (slot, text, rest)
        main = cells[o.cells[0]]
        basis = main.get("basis") or next((cells[i].get("basis") for i in (main.get("derived") or {}).get("inputs") or [] if i in cells), None)
        if basis in D.BASES:                        # in the phrase, or once in the scope line when every figure has it
            scope = " ".join(b.get("text", "") for b in out["blocks"] if b["kind"] == "scope")
            assert basis in text or (basis in scope and {c.get("basis") for c in cells.values()} - {None} == {basis}), (slot, text)
        got = S.when(str(main["period"]).split(" against ")[0])
        if got and o.kind != "pair":
            short = S.fy_quarter(str(main["period"]).split(" against ")[0])
            assert got.split(" ", 1)[1].split(",")[0] in text or o.kind == "times" or (o.kind in ("short", "pairshort") and f"in {short}" in text), (slot, text)
        if o.kind in ("vs", "change"):
            base = slot[2:].rsplit(".", 1)[0]
            early = "prev" if slot.endswith("prev") else "then"
            a, b = cells[f"{base}.now"]["value"], cells[f"{base}.{early}"]["value"]
            if a > 0 and b > 0 or a < 0 and b < 0:
                verb = re.search(r"\b(rose|fell|narrowed|widened|unchanged)\b", text).group(1)
                assert verb == ("unchanged" if a == b else ("rose" if a > b else "fell") if a > 0 else "narrowed" if a > b else "widened"), (slot, text)
            else:
                assert ("turned to a loss" in text) == (a < 0), (slot, text)
        if o.kind == "pair":
            sides = [cells[c] for c in o.cells]
            src = [cells[(cells[c].get("derived") or {}).get("inputs", [c])[0]] if (cells[c].get("derived") or {}).get("op") == "size" else cells[c] for c in o.cells]
            assert len({(c.get("period"), c.get("basis"), c.get("unit")) for c in src}) == 1, (slot, text)
            assert o.measure not in S.ONE_OFF and len(sides) >= 2
            for c, s in zip(o.cells, src):
                if (cells[c].get("derived") or {}).get("op") == "size":
                    who = [k for k, v in S._Maker(out).who.items() if c.startswith(k + ".")][0]
                    word = "rose" if s["value"] > 0 else "fell"
                    assert f"{word} {cells[c]['display']} at {S._Maker(out).who[who]}" in text, (slot, text)
        if o.measure in S.ONE_OFF:
            assert not o.lead


def _loss_doc(now, then):
    cells = {"np.now": D.cell(now, "inr_cr", "Sep 2026", "s1", "standalone", loss=True),
             "np.then": D.cell(then, "inr_cr", "Sep 2025", "s1", "standalone", loss=True)}
    return {"v": 1, "type": "results", "subject": {"kind": "company", "id": "ABC", "name": "Abc"}, "private": False, "cells": cells,
            "blocks": [{"kind": "sources", "items": [{"id": "s1", "name": "FinLit company report", "link": "/stocks/ABC"}]}]}


@pytest.mark.parametrize("now,then,says", [
    (-50.0, -80.0, "standalone net loss narrowed to ₹50 crore in the quarter ended Sep 2026 from ₹80 crore in the quarter ended Sep 2025"),
    (-80.0, -50.0, "standalone net loss widened to ₹80 crore in the quarter ended Sep 2026 from ₹50 crore in the quarter ended Sep 2025"),
    (-50.0, 80.0, "standalone net profit turned to a loss of ₹50 crore in the quarter ended Sep 2026 from a profit of ₹80 crore in the quarter ended Sep 2025"),
    (50.0, -80.0, "standalone net profit turned to a profit of ₹50 crore in the quarter ended Sep 2026 from a loss of ₹80 crore in the quarter ended Sep 2025"),
    (120.0, 100.0, "standalone net profit rose 20.0% to ₹120 crore in the quarter ended Sep 2026 from ₹100 crore in the quarter ended Sep 2025"),
])
def test_a_loss_is_said_as_a_loss_and_a_profit_as_a_profit(now, then, says):
    out, offers = S.offers(_loss_doc(now, then))
    assert S.render(out, offers["f:np.vs"]) == says
    assert (now < 0) == ("loss" in S.render(out, offers["f:np.now"]))
    assert ("f:np.change" in offers) == (now > 0 and then > 0)


def test_a_pair_needs_the_same_basis_and_every_company():
    d = {"v": 1, "type": "comparison", "subject": {"kind": "companies", "id": "A,B"}, "private": False,
         "cells": {"a.rev.now": D.cell(100.0, "inr_cr", "Sep 2026", "s1", "consolidated"), "b.rev.now": D.cell(90.0, "inr_cr", "Sep 2026", "s1", "standalone"),
                   "a.np.now": D.cell(10.0, "inr_cr", "Sep 2026", "s1", "consolidated"), "b.np.now": D.cell(9.0, "inr_cr", "Sep 2026", "s1", "consolidated"),
                   "a.exc.now": D.cell(4.0, "inr_cr", "Sep 2026", "s1", "consolidated"), "b.exc.now": D.cell(2.0, "inr_cr", "Sep 2026", "s1", "consolidated"),
                   "a.op.now": D.cell(20.0, "inr_cr", "Sep 2026", "s1", "consolidated")},
         "blocks": [{"kind": "table", "columns": [{"key": "a", "label": "Alpha"}, {"key": "b", "label": "Beta"}], "rows": []},
                    {"kind": "sources", "items": [{"id": "s1", "name": "x", "link": "/stocks/A"}]}]}
    out, offers = S.offers(d)
    assert "f:pair.rev.now" not in offers and "f:pair.exc.now" not in offers and "f:pair.op.now" not in offers
    assert S.render(out, offers["f:pair.np.now"]) == "consolidated net profit was ₹10 crore at Alpha and ₹9 crore at Beta in the quarter ended Sep 2026"
    assert S.render(out, offers["f:a.rev.now"]) == "Alpha's consolidated revenue was ₹100 crore in the quarter ended Sep 2026"


def test_periods_are_said_only_where_they_are_known():
    assert S.when("Sep 2026") == "in the quarter ended Sep 2026" and S.when("FY26") == "in FY26" and S.when("last 12 months") == "over the last 12 months"
    assert S.when("Dec 2025 to Sep 2026") == "from Dec 2025 to Sep 2026" and S.when("a year before Jul\u2013Sep 2026") is None


def test_a_private_document_offers_nothing():
    d = _loss_doc(10.0, 5.0)
    d["private"] = True
    assert S.offers(d)[1] == {}


# ------------------------------------------------------------------------------------------------ the writer's own words
def _offered():
    # one company, two lines: net profit and revenue
    rev = {"rev.now": D.cell(900.0, "inr_cr", "Sep 2026", "s1", "standalone"), "rev.then": D.cell(800.0, "inr_cr", "Sep 2025", "s1", "standalone")}
    d = _loss_doc(120.0, 100.0)
    d["cells"].update(rev)
    return S.offers(d)[1]


EV = {"e1": {"text": "Net profit rose because the bank set aside less for bad loans.", "kind": "filing"},
      "e2": {"text": "Deposit costs rose faster than loan yields this quarter.", "kind": "filing"}}


@pytest.mark.parametrize("line", [
    "{f:np.vs}, while {f:rev.vs}.",
    "Meanwhile, {f:rev.change}.",
    "In short, {f:np.now}.",
    "{f:np.vs}, because {e:1}",
    "What changed",
    "## What management said",
    "{e:2}",
])
def test_joining_words_around_slots_stand(line):
    assert S.own_words(line, _offered(), EV) == []


@pytest.mark.parametrize("line,why", [
    ("{f:np.vs}, the best in 12 quarters.", "number"),
    ("{f:np.vs}, ahead of Kotak Bank.", "joining word"),
    ("{f:np.vs}, as margins improved.", "joining word"),
    ("{f:np.vs}, because {e:2}", "cause"),                      # the coordinator: a pressure, not the cause of the profit move
    ("{f:np.vs}, because of lower provisions.", "cause"),
    ("{f:np.vs}, a strong showing.", "weighing"),
    ("Two things stand out: {f:np.vs}.", "counting"),
    ("{f:np.vs}, despite {f:rev.vs}.", "weighing"),
    ("{f:np.vs} in Maharashtra.", "joining word"),
    ("{f:np.vs} last year.", "joining word"),
    ("{f:np.huge}.", "no such figure"),
    ("{e:9}", "no such sentence"),
])
def test_a_fact_hidden_in_the_writer_s_own_words_is_cut(line, why):
    got = S.own_words(line, _offered(), EV)
    assert any(why in f for f in got), got


def test_while_joins_one_company_or_one_measure_only():
    off = {"f:a.np.now": S.Offer("f:a.np.now", "level", "x", ["a"], "np", "Alpha"), "f:b.rev.now": S.Offer("f:b.rev.now", "level", "y", ["b"], "rev", "Beta"),
           "f:b.np.now": S.Offer("f:b.np.now", "level", "z", ["c"], "np", "Beta")}
    assert any("joins figures" in f for f in S.own_words("{f:a.np.now}, while {f:b.rev.now}.", off))
    assert S.own_words("{f:a.np.now}, while {f:b.np.now}.", off) == []


def _units(text, out, offer):
    """Words as a reader takes them: a figure as shown is one, a period ("Q2 FY27") is one, a company's name is one."""
    if offer.company:
        text = text.replace(offer.company, "NAME")
    for c in offer.cells:
        text = text.replace(out["cells"][c]["display"], "FIG")
    return len(re.sub(r"\bQ[1-4] FY\d{2}\b", "PERIOD", text).split())


def test_the_short_phrase_for_line_one_names_measure_move_amount_and_period_in_at_most_twelve():
    seen = 0
    for _, doc in DOCS:
        out, offers = S.offers(doc)
        for slot, o in offers.items():
            if o.kind != "short":
                continue
            seen += 1
            text = S.render(out, o)
            assert _units(text, out, o) <= 12, (slot, text)
            assert re.search(r"\bin (?:Q[1-4] )?FY\d{2}$", text), (slot, text)
            if slot.endswith(("short", "shortprev")) and " on the " in text:
                verbs = re.compile(r"\b(rose|fell|narrowed|widened|turned)\b")
                assert verbs.search(S.render(out, offers[slot.replace("short", "vs")])).group(1) == verbs.search(text).group(1), (slot, text)
    assert seen > 100


def test_quarters_are_named_the_indian_way():
    assert S.fy_quarter("Sep 2026") == "Q2 FY27" and S.fy_quarter("Mar 2026") == "Q4 FY26" and S.fy_quarter("Jul\u2013Sep 2026") == "Q2 FY27"
    assert S.fy_quarter("Dec 2025") == "Q3 FY26" and S.fy_quarter("FY26") == "FY26" and S.fy_quarter("Aug 2026") is None
    out, offers = S.offers(_loss_doc(-50.0, -80.0))
    assert S.render(out, offers["f:np.short"]) == "standalone net loss narrowed on the year to \u20b950 crore in Q2 FY27"


# ------------------------------------------------------------------------------------------------ the answer: line one, why, one thing, the rest
def _titan(reason=True):
    with open(os.path.join(HERE, "..", "..", "docs", "finlit-ai", "answer-doc", "results-titan.json"), encoding="utf-8") as f:
        d = json.load(f)
    d["private"] = False
    if reason:
        d["reason"] = {"text": "after a larger gain on an investment than a year earlier", "measure": "np"}
    return d


def _verdict(doc):
    return D.said(doc["blocks"][0]["text"], doc["cells"])


def test_line_one_is_the_short_figure_with_its_held_reason_then_why_then_the_one_thing_then_the_rest():
    got, info = S.compose(_titan(), "{f:np.short}\n{b:bridge}\n{b:table}")
    assert got is not None, info
    assert re.fullmatch(r"Net profit (rose|fell) [\d.]+% on the year to ₹[\d,]+ crore in Q2 FY27, after a larger gain on an investment than a "
                        r"year earlier\.", _verdict(got)), _verdict(got)
    kinds = [b["kind"] for b in got["blocks"]]
    assert kinds[:5] == ["verdict", "scope", "howtoread", "bridge", "table"] and kinds[-2:] == ["sources", "followups"]
    assert got["blocks"][2]["title"].startswith("What lies behind") and D.validate(got) == [] and "reason" not in got


def test_no_held_reason_is_said_so():
    bare = _titan(reason=False)
    bare["blocks"] = [b for b in bare["blocks"] if b["kind"] != "bridge"]
    got, _ = S.compose(bare, "{f:np.short}\n{b:table}", question="Why did Titan's profit rise?")
    assert _verdict(got).endswith("in Q2 FY27. FinLit holds no stated reason.")
    for q in ("What was Titan's net profit?", "Compare Titan and Kalyan"):         # only where why, or how the quarter went, is asked
        got, _ = S.compose(_titan(reason=False), "{f:np.short}\n{b:table}", question=q)
        assert "reason" not in _verdict(got), q


@pytest.mark.parametrize("written,asked,why", [
    ("{f:np.short}\n{b:radar}", (), "unknown slot"),
    ("{f:np.huge}\n{b:table}", (), "unknown slot"),
    ("{b:table}", (), "no figure for line one"),
    ("{f:np.short}\n{b:table}", ("rev",), "not of what was asked"),
    ("{f:np.short}\n{b:howtoread}", ("np", "debt"), "nothing that answers"),
])
def test_an_answer_that_cannot_be_built_falls_back_to_the_composed_one(written, asked, why):
    got, info = S.compose(_titan(), written, asked)
    assert got is None and why in info["why"], info


def test_fewer_than_two_slots_fall_back():
    d = _titan()
    d["blocks"] = [b for b in d["blocks"] if not str(b.get("title") or "").startswith("What lies behind") and b["kind"] != "quote"]
    got, info = S.compose(d, "{f:np.short}")
    assert got is None and "fewer than two" in info["why"]


def test_a_fact_line_one_told_is_not_told_again():
    got, info = S.compose(_titan(), "{f:np.short}\n{b:keyfigures}\n{b:table}")
    assert got is not None, info
    told = D._own_figures([c for c in D.refs(got["blocks"][0]["text"])], got["cells"])
    for b in got["blocks"][1:]:
        if b["kind"] == "keyfigures":
            for x in b["items"]:
                assert not (D._own_figures([x["cell"]], got["cells"]) <= told), x


def test_the_writer_is_shown_each_figure_that_may_lead_and_each_block_with_what_it_prints():
    from finlit.ask import service
    figs, blocks = S.listing(_titan())
    assert "{f:np.short}  net profit rose 113.7% on the year to ₹2,393 crore in Q2 FY27" in figs
    assert all("{f:" in f and ".short" in f for f in figs) and any(b.startswith("{b:table}") for b in blocks) and any(b.startswith("{b:why}") for b in blocks)
    note = service.slot_note(figs, blocks)
    assert note.startswith("[How to answer this question") and "{b:bridge}" in note
    assert service.slot_note([], blocks) == ""
    d = _titan()
    d["private"] = True
    assert S.listing(d) == ([], [])


def test_a_private_document_is_never_composed_by_a_writer():
    d = _titan()
    d["private"] = True
    assert S.compose(d, "{f:np.short}\n{b:table}") == (None, {"why": "a private document"})


def _load(name):
    with open(os.path.join(HERE, "..", "..", "docs", "finlit-ai", "answer-doc", name), encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("path", [p for p in EXAMPLES if os.path.basename(p).startswith("comparison")], ids=os.path.basename)
def test_a_comparison_s_line_one_says_the_period_once_for_both_companies(path):
    doc = _load(os.path.basename(path))
    doc["private"] = False
    full, offered = S.offers(doc)
    shorts = [o for o in offered.values() if o.kind == "pairshort"]
    names = [c["label"] for c in next(b for b in doc["blocks"] if b["kind"] == "table")["columns"] if c.get("key") in ("a", "b", "c")]
    for o in shorts:
        text = S.render(full, o)
        if " made a " in text:                                   # a side made a loss: each one's size, no percentage between them
            assert text.count(" FY") == 1 and "%" not in text and text.count(" made a ") == len(names), text
            continue
        assert text.count(" FY") == 1 and text.count(" on the ") == 1 and re.search(r" on the (year|quarter) in Q[1-4] FY\d\d$", text), text
        assert D.words_in(text, full["cells"]) <= 30, text
        verb = None
        for n, cid in zip(names, o.cells):                       # each company's move as its figure has it; a verb left out is the one before
            g = full["cells"][full["cells"][cid]["derived"]["inputs"][0]]["value"]
            m = re.search(r"(?:(rose|fell) )?[\d.]+% at " + re.escape(n) + r"\b", text)
            assert m, (n, text)
            verb = m.group(1) or verb
            assert verb == ("rose" if g > 0 else "fell"), (n, g, text)


def test_a_comparison_answer_leads_with_both_companies_in_one_line():
    doc = _load("comparison-hdfcbank-itc.json")
    doc["private"] = False
    got, info = S.compose(doc, "{f:pair.rev.chg.short}\n{b:table}\n{b:chart}", S.asked_lines("Compare HDFC Bank and ITC revenue"))
    assert got is not None, info
    assert _verdict(got) == "Revenue rose 9.4% at HDFC Bank and 43.9% at ITC on the year in Q2 FY27."


def test_a_one_off_that_turns_the_story_is_said_in_line_one_from_the_document_s_own_cells():
    doc = _load("results-idea.json")
    doc["private"] = False
    q = "How did Vodafone Idea do last quarter?"
    got, info = S.compose(doc, "{f:np.short}\n{b:table}", S.asked_lines(q), question=q)
    assert got is not None, info
    assert _verdict(got) == ("Net loss widened on the year to ₹5,975 crore in Q2 FY27. Without one-off items, the loss before tax narrowed to "
                             "₹5,499 crore, from ₹5,565 crore. Higher interest cost took away the most: ₹567 crore.")
    assert {"pbx.sizenow", "pbx.sizethen"} <= set(D.refs(got["blocks"][0]["text"]))
    got, _ = S.compose(_titan(), "{f:np.short}\n{b:table}")          # no one-off cells held: nothing added
    assert "one-off" not in _verdict(got)


def test_nothing_the_writer_writes_around_its_slots_reaches_the_answer():
    prose = ("Great question! Titan is a strong buy at ₹3,400 with a 25% upside, and its margin of 19% beats Kalyan. {f:np.short} I'd add more "
             "on dips because jewellery demand will soar. {b:bridge} Analysts expect ₹10,000 crore next year. {b:table} Not advice, but buy.")
    got, info = S.compose(_titan(reason=False), prose, question="How did Titan do?")
    assert got is not None, info
    clean, _ = S.compose(_titan(reason=False), "{f:np.short}\n{b:bridge}\n{b:table}", question="How did Titan do?")
    assert got == clean
    shown = D.to_text(got).lower()
    for word in ("buy", "upside", "3,400", "25%", "19%", "kalyan", "dips", "soar", "analysts", "10,000", "advice", "great"):
        assert word not in shown, word


def test_without_a_held_reason_line_one_gives_the_bridge_s_largest_part_as_arithmetic():
    doc = _load("results-idea.json")
    doc["private"] = False
    q = "How did Vodafone Idea do last quarter?"
    got, _ = S.compose(doc, "{f:np.short}\n{b:table}", S.asked_lines(q), question=q)
    assert _verdict(got).endswith("Higher interest cost took away the most: ₹567 crore.")
    assert S.NO_REASON not in _verdict(got) and "because" not in _verdict(got)
    got, _ = S.compose(_titan(reason=False), "{f:np.short}\n{b:table}", question="Why did Titan's profit rise?")
    assert _verdict(got).endswith("Higher operating profit added the most: ₹1,109 crore.")
    d = _titan(reason=False)
    d["blocks"] = [b for b in d["blocks"] if b["kind"] != "bridge"]
    got, _ = S.compose(d, "{f:np.short}\n{b:table}", question="Why did Titan's profit rise?")
    assert _verdict(got).endswith(S.NO_REASON)                       # neither a reason nor a bridge: only then


def test_a_comparison_with_a_loss_gives_each_company_s_profit_or_loss_without_a_percentage_between_them():
    doc = _load("comparison-reliance-itc-idea.json")
    doc["private"] = False
    q = "Compare the profits of Reliance, ITC and Vodafone Idea"
    got, info = S.compose(doc, "{f:pair.np.now.short}\n{b:table}", S.asked_lines(q), question=q)
    assert got is not None, info
    assert _verdict(got) == ("Reliance Industries made a net profit of ₹25,548 crore; ITC made a net profit of ₹4,168 crore; Vodafone Idea made "
                             "a net loss of ₹5,975 crore in Q2 FY27.")


def test_the_company_s_own_figure_without_a_one_time_gain_stands_beside_line_one():
    d = _titan(reason=False)
    d["cells"]["apart.0"] = {**d["cells"]["less.0"]}
    d["reason"] = {"kind": "without", "text": "or {apart.0} without a one-time gain", "measure": "np", "source": "s2"}
    got, info = S.compose(d, "{f:np.short}\n{b:table}", question="How did Titan do?")
    assert got is not None, info
    assert _verdict(got) == "Net profit rose 113.7% on the year to ₹2,393 crore in Q2 FY27, or 54% without a one-time gain." and "reason" not in got
