"""Task #862 (FinLit AI plan A3-auto), step a: the code-filled section templates, tested on the 5 pilot reports' fact files.

The pipeline that writes the deep reports itself (docs/finlit-ai/A3-AUTO.md) fills every table, list and figure by code from the fact file;
its writer only writes connecting prose around handles it cannot change. These tests hold the code-filled half to the standard the hand-written
reports are audited against (scripts/deep_report_audit.py): every figure traced to the fact file, every live mark readable and filled exactly as
written, one P/E basis, the split adding up, the overlap left out, the site's own checks. And they hold the handle rule: a writer's prose with a
digit of its own, an unknown handle, an advice or judgement word, or markup is held, never shown.
"""

import html
import importlib.util
import json
import re
from pathlib import Path

import pytest

from finlit.learn import aspects, figures, measures
from finlit.learn.autowrite import handles, sections

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "docs" / "learn-deep" / "facts"
PILOT = ("A-I-financial-services--banks", "A-I-construction-materials--cement-cement-products", "A-I-information-technology--it-software",
         "A-I-healthcare--pharmaceuticals-biotechnology", "A-I-automobile-and-auto-components--automobiles")


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "backend" / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


AUDIT = _load("deep_report_audit")


def _facts(doc_id):
    return json.loads((FACTS / f"{doc_id}.json").read_text(encoding="utf-8"))


def _build(doc_id, prose=None):
    f = _facts(doc_id)
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=doc_id)
    doc, held = sections.assemble(rep, reg, prose or {})
    return f, reg, rep, doc, held


def _cells(h):
    return [[html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[hd][^>]*>([\s\S]*?)</t[hd]>", tr)]
            for tr in re.findall(r"<tr[\s\S]*?</tr>", h)]


def _table(doc, key, caption_start):
    body = next(s["body_html"] for s in doc["sections"] if s["key"] == key)
    for t in re.findall(r"<table[\s\S]*?</table>", body):
        cap = re.search(r"<caption>([\s\S]*?)</caption>", t)
        if cap and html.unescape(cap.group(1)).startswith(caption_start):
            return t
    raise AssertionError(f"no table starting {caption_start!r} in {key}")


# ------------------------------------------------------------------------------------------------------------------------------ the shape
@pytest.mark.parametrize("doc_id", PILOT)
def test_the_skeleton_has_the_17_sections_in_order_with_their_access_and_readers(doc_id):
    _f, _reg, rep, doc, _held = _build(doc_id)
    assert [s["key"] for s in doc["sections"]] == list(AUDIT.REQUIRED)
    lenses = _load("deep_report_lenses").LENSES
    assert all(s["lenses"] == lenses[s["key"]] for s in doc["sections"])
    assert [(s["key"], s["access"]) for s in doc["sections"]] == [(k, a) for k, _t, _s, a, _w in sections.SECTIONS]
    assert doc["sections"][1]["title"] == "The industry today" and doc["eb"] == "Industry · Deep report"
    mine = {s.key: s.min_words for s in rep.sections}
    assert all(mine[k] == v for k, v in AUDIT.MIN_SECTION_WORDS.items())     # the audit's minimums (STANDARD.md adds peer, 150)


@pytest.mark.parametrize("doc_id", PILOT)
def test_every_table_has_a_caption_and_at_least_eight_are_filled_by_code(doc_id):
    _f, _reg, _rep, doc, _held = _build(doc_id)
    tables = [t for s in doc["sections"] for t in re.findall(r"<table[\s\S]*?</table>", s["body_html"])]
    assert len(tables) >= AUDIT.MIN_TABLES and all("<caption>" in t for t in tables)
    for t in tables:          # a median or total row starts with its word (the page's study aids never take it for a company, task #795)
        for row in _cells(t)[1:]:
            if row and re.match(r"(?i)median|all |total", row[0]):
                assert re.match(r"^(Median|All|Total)", row[0])


# ------------------------------------------------------------------------------------------------------------------------------ figures
@pytest.mark.parametrize("doc_id", PILOT)
def test_every_figure_code_writes_is_in_the_fact_file(doc_id):
    f, _reg, _rep, doc, _held = _build(doc_id)
    assert AUDIT.audit_numbers(doc, f) == []


@pytest.mark.parametrize("doc_id", PILOT)
def test_every_live_mark_is_readable_and_filled_exactly_as_written(doc_id):
    f, _reg, _rep, doc, _held = _build(doc_id)
    errors, n = AUDIT.live_marks(doc, f)
    assert errors == [] and n > 150
    assert AUDIT.nested(doc) == [] and AUDIT.frozen_dates(doc) == []


@pytest.mark.parametrize("doc_id", PILOT)
def test_one_pe_basis_the_split_adds_up_and_the_overlap_is_left_out(doc_id):
    f, _reg, _rep, doc, _held = _build(doc_id)
    assert AUDIT.bases(doc, f) == [] and AUDIT.bases_rest(doc, f) == []


@pytest.mark.parametrize("doc_id", PILOT)
def test_the_peer_table_is_the_fact_file_cell_by_cell(doc_id):
    f, _reg, _rep, doc, _held = _build(doc_id)
    rows = _cells(_table(doc, "peer", "The "))
    head, body = rows[0], rows[1:-1]
    by_name = {handles.short_name(c["name"]): c for c in f["companies"]}
    assert len(body) == min(sections.PEERS, len(sections.leaders(f)))
    order = [c["symbol"] for c in sections.leaders(f)][:len(body)]
    assert [by_name[r[0]]["symbol"] for r in body] == order              # largest first, each company once
    for r in body:
        c = by_name[r[0]]
        cell = dict(zip(head, r))
        assert cell["Value ₹ Cr"] == c["market_cap_text"]
        assert cell["P/E"] == (f"{c['pe_ttm']:.1f}×" if c.get("pe_ttm") else "–")
        assert cell["ROE"] == (f"{c['roe']:.1f}%".replace("-", "−") if c.get("roe") is not None else "–")     # a loss: the typographic minus
        assert cell["P/B"] == (f"{c['pb']:.2f}×" if c.get("pb") is not None else "–")
        ret = c.get("return_1y")
        assert cell["1 year"] == ("–" if ret is None else figures.written(ret, "1s") + "%")
    assert rows[-1][0].startswith("Median") and f"{f['aggregate']['median_pe_ttm']:.1f}×" in rows[-1]


@pytest.mark.parametrize("doc_id", PILOT)
def test_the_quarter_sums_are_the_fact_files_and_leave_out_the_overlap(doc_id):
    f, _reg, _rep, doc, _held = _build(doc_id)
    qs = f["aggregate"]["quarter_sums"]
    rows = _cells(_table(doc, "quarter", f"The {qs['companies']} companies with five quarters"))
    assert [r[0] for r in rows[1:]] == [handles.quarter_label(q) for q in qs["quarters"]]
    assert [r[1] for r in rows[1:]] == qs["revenue_text"]
    np_col = rows[0].index("Net profit ₹ Cr")
    assert [r[np_col] for r in rows[1:]] == qs["net_profit_text"]
    assert [r[-1] for r in rows[1:]] == [f"{v:.1f}%" for v in qs["op_margin_pct"]]
    if qs.get("left_out"):                                               # cement: Grasim, The India Cements and ACC are inside others' results
        cap = re.search(r"<caption>([\s\S]*?)</caption>", _table(doc, "quarter", f"The {qs['companies']} companies")).group(1)
        names = {c["symbol"]: handles.short_name(c["name"]) for c in f["companies"]}
        assert all(names[s] in html.unescape(cap) for s in qs["left_out"])
        text = " ".join(s["body_html"] + s["lead"] for s in doc["sections"])
        assert not any(t in text for t in qs["with_overlap"]["revenue_text"] + qs["with_overlap"]["net_profit_text"])


@pytest.mark.parametrize("doc_id", PILOT)
def test_the_split_and_the_margin_tables_are_the_fact_files(doc_id):
    f, _reg, _rep, doc, _held = _build(doc_id)
    sp = f["aggregate"].get("split")
    if sp:
        rows = _cells(_table(doc, "overview", "The industry by"))
        assert [(r[0], int(r[1])) for r in rows[1:-1]] == [(x["label"], x["companies"]) for x in sp["rows"]]
        assert sum(int(r[1]) for r in rows[1:-1]) == sp["total"] == int(rows[-1][1])
        assert [r[2] for r in rows[1:-1]] == [x["value_text"] for x in sp["rows"]]
    full = sections.full_results(f)[:12]
    rows = _cells(_table(doc, "profit", "Operating margin"))
    for r in rows[1:]:
        item = next(x for x in full if handles.short_name(x["name"]) == r[0])
        assert r[1:] == [f"{v:.1f}%" for v in item["op_margin_pct"]]


def test_a_bank_report_names_interest_earned_and_the_margin_over_total_income():
    _f, _reg, _rep, doc, _held = _build("A-I-financial-services--banks")
    money = _cells(_table(doc, "money", "Worked example"))
    assert money[1][0] == "Interest earned" and "Total income" in [r[0] for r in money]
    assert "operating profit as a share of total income" in _table(doc, "profit", "Operating margin")
    meth = next(s["body_html"] for s in doc["sections"] if s["key"] == "meth")
    assert "interest earned" in meth.lower() and measures.BASIS_NET_PROFIT in meth and "last four quarters" in meth
    assert "ROCE" not in _cells(_table(doc, "peer", "The "))[0]


@pytest.mark.parametrize("doc_id", PILOT)
def test_the_aspects_code_covers_hold_their_evidence_and_the_rest_are_slotted_or_say_why(doc_id):
    f, _reg, rep, doc, _held = _build(doc_id)
    errors, cov = aspects.check(doc, "industry", f["industry"])
    assert [e for e in errors if "not accounted" not in e] == []         # every evidence phrase is in its section, its sentence has a figure
    want = set(aspects.applicable("industry", f["industry"]))
    slotted = {a for s in rep.slots() for a in s.aspects}
    accounted = set(doc["aspects"]) | slotted
    assert want <= accounted, sorted(want - accounted)                   # never silently missing: code, a slot, or no data with its reason
    assert cov["covered"] >= 11


@pytest.mark.parametrize("doc_id", PILOT)
def test_the_site_checks_fail_only_the_sections_still_waiting_for_their_prose(doc_id):
    _f, _reg, _rep, doc, held = _build(doc_id)
    errs = [x for x in AUDIT.site_checks(doc) if x.startswith("error")]
    waiting = {"demand", "policy", "risk", "watch"}                      # all prose: held until the writer's text passes
    assert all("empty section" in e and any(f"›{k}:" in e for k in waiting) for e in errs), errs
    assert set(held) == {s.id for s in _rep.slots()}


# ------------------------------------------------------------------------------------------------------------------------------ the handle rule
def test_a_handle_fills_the_fact_files_figure_with_its_live_mark_and_its_words():
    f = _facts("A-I-automobile-and-auto-components--automobiles")
    reg = handles.Registry(f)
    out = reg.render("{{c.M&M.name}} is worth {{c.M&M.value}} on {{g.date}}; its shares {{c.M&M.ret_1y|rose}} {{c.M&M.ret_1y}} over the year.")
    assert 'data-lv="c:M&amp;M:market_cap:0g">4,31,287</span> Cr' in out and 'data-lv="d">17 Dec 2026' in out
    assert 'data-lv="w:c:M&amp;M:return_1y:rose/fell">fell</span>' in out and 'data-lv="c:M&amp;M:return_1y:1">3.3</span>%' in out
    assert reg.render("Combined revenue was {{q.revenue_yoy|signed}}.") == "<p>Combined revenue was +30.5%.</p>"


def test_a_ranking_sentence_keeps_its_figures_as_written_and_says_their_day():
    reg = handles.Registry(_facts("A-I-automobile-and-auto-components--automobiles"))
    out = reg.render("{{c.M&M.name}} is the largest at {{c.M&M.value}}.")
    assert 'class="lv"' not in out and out.endswith("(prices of 17 Dec 2026).</p>")
    assert set(handles.FREEZE.pattern for _ in [0]) == {_load("deep_report_live").FREEZE.pattern}
    assert handles.COMPARE.pattern == _load("deep_report_live").COMPARE.pattern


@pytest.mark.parametrize("prose, why", [
    ("Revenue rose 12% in the quarter.", "a figure typed by the writer"),
    ("Revenue rose {{q.revenue_yoy}} in FY27.", "a figure typed by the writer"),
    ("Revenue is {{q.made_up}}.", "unknown handle"),
    ("Investors should buy these shares now.", "call"),
    ("The shares look cheap beside {{g.median_pe}}.", "judgement word"),
    ("<b>Revenue</b> rose {{q.revenue_yoy}}.", "markup"),
    ("Margins were {{q.op_margin|signed}}.", "not a change"),
    ("Revenue rose {{q.revenue_yoy}.", "broken handle"),
])
def test_prose_with_its_own_figure_an_unknown_handle_or_advice_is_held(prose, why):
    reg = handles.Registry(_facts("A-I-financial-services--banks"))
    assert any(why in e for e in reg.check(prose)), reg.check(prose)
    f, _reg, _rep, doc, held = _build("A-I-financial-services--banks", {"peer.read": prose})
    peer = next(s for s in doc["sections"] if s["key"] == "peer")
    assert "peer.read" in held and html.escape(prose, quote=False) not in peer["body_html"]


def test_written_prose_rows_sub_headings_and_questions_are_rendered_and_still_traced():
    doc_id = "A-I-automobile-and-auto-components--automobiles"
    reg = handles.Registry(_facts(doc_id))
    pack = [h for h, _t, _m in reg.catalogue(["p.full."])][:3]
    prose = {
        "peer.read": "The {{g.word}}'s leaders differ widely. {{c.BAJAJ-AUTO.name}} earns a return on equity of {{c.BAJAJ-AUTO.roe}}, "
                     "against a median of {{g.median_roe}}.",
        "drivers.1": "Exports\nShipments abroad grew: the pack records {{%s}} for the year." % pack[0],
        "policy.rows": "A rule on prices | {{%s}} | every maker | the pack\nnot a row" % pack[1],
        "faq.more": "Who earns the most on equity?\n{{c.BAJAJ-AUTO.name}}, at {{c.BAJAJ-AUTO.roe}}.",
    }
    f, _reg, _rep, doc, held = _build(doc_id, prose)
    assert not set(prose) & set(held)
    by = {s["key"]: s for s in doc["sections"]}
    assert "earns a return on equity of 35.7%" in by["peer"]["body_html"]
    assert by["drivers"]["body_html"].count("<h3>Exports</h3>") == 1
    assert "<caption>The rules that matter</caption>" in by["policy"]["body_html"] and "not a row" not in by["policy"]["body_html"]
    assert "<summary>Bajaj Auto, at 35.7%.</summary>" not in by["faq"]["body_html"] and "Who earns the most on equity?" in by["faq"]["body_html"]
    assert AUDIT.audit_numbers(doc, f) == [] and AUDIT.live_marks(doc, f)[0] == []


def test_every_handle_a_slot_offers_is_traced_to_the_fact_file():
    for doc_id in PILOT:
        f = _facts(doc_id)
        reg = handles.Registry(f)
        known = AUDIT.fact_numbers(f)
        for h in reg.handles.values():
            for m in AUDIT.NUM.finditer(h.text):
                if AUDIT.is_label(m.group(0)):
                    continue
                n, _u = AUDIT.norm(m.group(0))
                assert n in known or n.rstrip("0").rstrip(".") in known, (doc_id, h.id, h.text)


def test_the_skeleton_script_writes_the_writers_brief_and_the_facts_only_report(tmp_path):
    import subprocess
    import sys
    doc_id = "A-I-information-technology--it-software"
    r = subprocess.run([sys.executable, str(ROOT / "backend" / "scripts" / "deep_report_skeleton.py"), str(FACTS / f"{doc_id}.json"),
                        "--out", str(tmp_path)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    stats = json.loads(r.stdout.strip().splitlines()[-1])
    assert stats["tables"] >= 8 and stats["slots"] == stats["held"] > 40
    b = json.loads((tmp_path / f"{doc_id}.brief.json").read_text(encoding="utf-8"))
    slot = next(s for s in b["slots"] if s["id"] == "peer.read")
    assert slot["handles"] and all(not h["id"].startswith(("p.", "s.")) for h in slot["handles"])
    assert "Never type a digit" in b["rules"]
    doc = json.loads((tmp_path / f"{doc_id}.facts-only.json").read_text(encoding="utf-8"))
    assert doc["writer"] == {"by": "a3-auto", "held": sorted(s["id"] for s in b["slots"])}


def test_a_long_paragraph_is_split_at_its_sentence_breaks_and_a_handles_dots_never_split_it():
    from finlit.learn.autowrite.handles import split_long
    long = " ".join(f"Sentence {{{{g.pe}}}} number {i} with several more words in it to make it long." for i in range(12))
    parts = split_long(long, 40)
    assert len(parts) > 1 and all(len(p.split()) <= 40 for p in parts)
    assert " ".join(parts) == long                                     # nothing lost, nothing changed
    assert all(p.count("{{") == p.count("}}") for p in parts)          # a handle is never cut
    assert split_long("Short one. Another.", 40) == ["Short one. Another."]
    one = "word " * 90 + "end."
    assert split_long(one, 40) == [one]                                 # a single longer sentence stays whole


@pytest.mark.parametrize("doc_id", PILOT)
def test_every_linked_source_in_the_method_carries_the_day_its_page_was_read(doc_id):
    """Task #872's audit check (#1945): a linked method source with no date fails the report. The pipeline's sources are read by the fact
    builder on the fact file's day, so each says "page read <that day>"."""
    f, reg, _rep, doc, _held = _build(doc_id)
    meth = next(s["body_html"] for s in doc["sections"] if s["key"] == "meth")
    items = [li for li in re.findall(r"<li>([\s\S]*?)</li>", meth) if 'href="http' in li]
    assert items and all(f"(page read {reg.day})" in li for li in items)
    assert reg.day == figures.day(f["as_of"])


NEW_871 = ("highlights", "kpi_table", "named_midsize", "product_split", "entry_barriers", "esg_metrics", "reg_transition", "rate_linked")


@pytest.mark.parametrize("doc_id", PILOT)
def test_the_pipeline_writes_to_standard_2_and_accounts_for_every_new_aspect(doc_id):
    # task #871 (standard 2, UPGRADE-PLAN L2): the eight aspects of the 20 Dec member run; each covered by a code block or owed with its reason
    f, reg, rep, doc, held = _build(doc_id)
    assert doc["standard"] == 2
    errs, cov = aspects.of_doc(doc)
    assert cov["standard"] == 2 and cov["owes_standard_2"] == []
    assert not [e for e in errs if any(a in e for a in NEW_871) or e.startswith("meth")]     # covered with evidence, or owed and said why
    want = aspects.applicable("industry", (f.get("group") or {}).get("industry") or f.get("industry"), 2)
    for aid in (a for a in NEW_871 if a in want):
        a = doc["aspects"][aid]
        assert a["status"] in ("covered", "no_data")
        if a["status"] == "no_data":
            assert len(a["reason"]) >= 20 and a["reason"] in aspects._text(next(s["body_html"] for s in doc["sections"] if s["key"] == "meth"))
    assert doc["aspects"]["highlights"] == {"status": "covered", "section": "key", "evidence": "listed companies worth"}


def test_the_kpi_table_is_covered_only_when_a_company_filed_and_the_next_companies_are_named_when_there_are_more():
    f, reg, rep, doc, held = _build("A-I-financial-services--banks")
    k = f.get("kpis") or {}
    assert doc["aspects"]["kpi_table"]["status"] == ("covered" if (k.get("coverage") or {}).get("filled") else "no_data")
    if doc["aspects"]["kpi_table"]["status"] == "covered":
        assert doc["aspects"]["kpi_table"]["evidence"] == doc["aspects"]["kpis"]["evidence"]
    f.pop("kpis", None)                                     # no registry table: owed, with the reason
    reg2 = handles.Registry(f)
    rep2 = sections.skeleton(f, reg2, doc_id="A-I-financial-services--banks")
    assert rep2.aspects["kpi_table"]["status"] == "no_data" and "operating figures" in rep2.aspects["kpi_table"]["reason"]
    many = [d for d in PILOT if len(sections.leaders(_facts(d))) > sections.SNAPSHOTS]
    for d in many:
        a = _build(d)[3]["aspects"]["named_midsize"]
        assert a["status"] == "covered" and a["section"] == "cos" and a["evidence"].startswith("The next largest companies")


TXT = "The {{g.word}} counts {{g.companies}} listed companies worth {{g.total_value}} on {{g.date}}."


@pytest.mark.parametrize("doc_id", PILOT)
def test_every_writer_slot_is_the_place_for_one_aspect_at_most(doc_id):
    # UPGRADE-PLAN L3 (#862 step c/f): one handle per aspect, so an aspect is written, checked, held and recorded on its own
    f, reg, rep, doc, held = _build(doc_id)
    slots = rep.slots()
    assert all(len(s.aspects) <= 1 for s in slots)
    carried = [a for s in slots for a in s.aspects]
    assert len(carried) == len(set(carried))                                      # each aspect in one slot only
    d = {s.id: s.aspects for s in slots}
    assert d["drivers.1"] == ("cycles",) and d["drivers.4"] == ("technology",) and d["risk.3"] == ("esg",)
    assert d["demand.read"] == ("end_markets",) and d["demand.trade"] == ("trade",) and d["demand.read"] != d["demand.capacity"]
    w = {s.id: s.words for s in slots}
    # 5,000 words is a floor, never a cap (the owner, 21 Dec 2026): a split slot keeps the old slot's most, so splitting never lowers a ceiling
    assert w["demand.read"][1] == w["demand.trade"][1] == w["demand.capacity"][1] == 450 and w["demand.trade"][0] < 300


@pytest.mark.parametrize("doc_id", PILOT)
def test_a_written_slot_covers_its_aspect_with_its_own_evidence_and_a_held_one_is_owed_in_the_method(doc_id):
    f = _facts(doc_id)
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=doc_id)
    prose = {s.id: TXT for s in rep.slots()}
    prose["demand.trade"] = "Exports rose sharply."                                # no handle and no figure: held by the checks
    doc, held = sections.assemble(rep, reg, prose)
    errs, cov = aspects.of_doc(doc)
    assert errs == []                                                              # every aspect accounted for, evidence found
    end = doc["aspects"]["end_markets"]
    assert end["status"] == "covered" and end["section"] == "demand" and "listed companies worth" in end["evidence"]
    trade = doc["aspects"]["trade"]
    meth = aspects._text(next(s["body_html"] for s in doc["sections"] if s["key"] == "meth"))
    assert trade["status"] == "no_data" and "held by the checks" in trade["reason"] and aspects._text(trade["reason"]) in meth


def test_with_nothing_written_every_writer_aspect_is_owed_with_its_reason_and_the_audit_accounts_for_all():
    f, reg, rep, doc, held = _build(PILOT[0])
    errs, cov = aspects.of_doc(doc)
    assert errs == [] and cov["covered"] >= 1
    assert doc["aspects"]["end_markets"] == {"status": "no_data", "reason": "the writer's text for this part is not written yet; the section's "
                                                                           "code-filled tables and figures stand."}
