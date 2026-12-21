"""Task #862 (A3-auto), the upgrade layers (UPGRADE-PLAN.md L3 with L1a and L4): the pipeline's reports take the Industry KPI registry and the
figures' sources.

1. A fact file with the registry's table (task #887, kpireg/report.fact_block) gives the bank report the registry's per-company tables (every
   bank, the newest quarter; each required KPI over five quarters), each figure linked to its filing on the exchange, each blank a dash with
   its reason, never 0.00; and the KPI aspect its own block with its own writer slot.
2. Each KPI is a handle (k.<SYMBOL>.<kpi>) whose figure is written as the filing prints it and wrapped with its source (learn/sources.py, task
   #890): a link to the document's page.
3. The server's checks treat a KPI as the company's own figure: in a sentence about another company it is held.
4. A fact file without the registry's table keeps the older list (nothing changes for the 85 fact files on main).
"""
import json
import re
from pathlib import Path

from finlit.kpireg import report as REP
from finlit.learn.autowrite import brief, handles, sections
from finlit.world.offload import deep_writer
from test_kpi_registry_887_reports import _body

ROOT = Path(__file__).resolve().parents[2]
BANKS = "A-I-financial-services--banks"
LINK = "https://nsearchives.nseindia.com/corporate/ABC_Q2.pdf"


def _facts(with_table=True):
    f = json.loads((ROOT / "docs" / "learn-deep" / "facts" / f"{BANKS}.json").read_text(encoding="utf-8"))
    if with_table:
        body = json.loads(json.dumps(_body()).replace("ABCBANK", "HDFCBANK").replace("XYZBANK", "ICICIBANK"))
        f["kpis"] = REP.fact_block(body, "https://finlitventures.com/api/kpi-registry/industry/banks")
    else:       # an older fact file, from before the registry (main's Banks file carries its kpis block since A13's refresh, #1961)
        f.pop("kpis", None)
    return f


def _bs(doc):
    return next(s["body_html"] for s in doc["sections"] if s["key"] == "bs")


def test_the_registry_table_gives_every_bank_its_kpis_linked_to_the_filing_with_each_blank_saying_why():
    f = _facts()
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=BANKS)
    doc, _held = sections.assemble(rep, reg, {})
    bs = _bs(doc)
    assert "Each company&#x27;s own KPIs" in bs or "Each company's own KPIs" in bs
    required = [k for k in f["kpis"]["registry"] if k["requiredByFormat"]]
    assert required and bs.count("by company, last five quarters") == min(len(required), sections.TREND_KPIS)
    assert f'href="{LINK}"' in bs                                                   # a figure links to its filing on the exchange
    kpi_tables = [t for t in re.findall(r"<table[\s\S]*?</table>", bs) if "KPIs" in t or "last five quarters" in t]
    assert len(kpi_tables) == 1 + min(len(required), sections.TREND_KPIS)
    assert not [t for t in kpi_tables if "0.00" in re.sub(r"<[^>]+>", " ", t)]      # a blank is never zero
    assert 'title="' in bs and "–" in bs                                            # ICICIBANK has no filing kept: dashes that say why
    assert rep.aspects["kpis"]["status"] == "covered" and rep.aspects["kpis"]["evidence"].startswith("Each company's own KPIs")
    from finlit.learn.autowrite import store
    assert not [e for e in store.build(BANKS, f, {})["errors"] if "kpis" in e]      # the audit finds the evidence in the section
    assert any(s.id == "bs.kpis" and "kpis" in s.aspects for s in rep.slots())


def test_a_kpi_handle_writes_the_filings_figure_and_links_it_to_the_page():
    f = _facts()
    reg = handles.Registry(f)
    h = reg.handles["k.HDFCBANK.gnpa"]
    assert h.text == "1.24%" and h.src["url"] == LINK and h.src["page"] == 1 and h.src["kind"] == "results"
    out = reg.render("HDFC Bank reported gross NPA of {{k.HDFCBANK.gnpa}} in its results.")
    assert f'<a class="fsrc" href="{LINK}#page=1"' in out and ">1.24%</a>" in out
    assert "page 1" in out and "18 Oct 2026" in out                                  # the source in words, as the page lists it
    assert "k.ICICIBANK.gnpa" not in reg.handles                                     # a KPI not filed has no handle
    assert reg.check("HDFC Bank reported gross NPA of {{k.HDFCBANK.gnpa}}.") == []


def test_a_kpi_source_that_would_mislead_leaves_the_figure_unmarked():
    f = _facts()
    v = f["kpis"]["companies"][0]["values"]["gnpa"]
    v["document"]["link"] = "http://insecure.example/x.pdf"                         # not https: refused by sources.check
    reg = handles.Registry(f)
    out = reg.render("Gross NPA was {{k.HDFCBANK.gnpa}}.")
    assert "fsrc" not in out and "1.24%" in out


def test_the_kpi_slot_is_offered_the_kpis_with_their_companies_and_its_checks_keep_each_figure_with_its_company():
    f = _facts()
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=BANKS)
    b = {x["id"]: x for x in brief.doc_brief(rep, reg, f)["slots"]}["bs.kpis"]
    ids = {h["id"] for h in b["handles"]}
    assert "k.HDFCBANK.gnpa" in ids and "c.HDFCBANK.name" in ids
    check = brief.server_check({"bs.kpis": b})
    assert check("bs.kpis", "{{c.HDFCBANK.name}} printed a gross NPA of {{k.HDFCBANK.gnpa}} for the quarter.") == []
    bad = check("bs.kpis", "{{c.ICICIBANK.name}} printed a gross NPA of {{k.HDFCBANK.gnpa}} for the quarter.")
    assert bad and "HDFC" in bad[0]
    assert deep_writer._subject("k.HDFCBANK.gnpa") == "HDFCBANK"


def test_a_fact_file_without_the_registry_table_keeps_the_older_list():
    f = _facts(with_table=False)
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=BANKS)
    doc, _held = sections.assemble(rep, reg, {})
    assert "last five quarters" not in _bs(doc) and not any(s.id == "bs.kpis" for s in rep.slots())
    assert not [h for h in reg.handles if h.startswith("k.")]


def test_a_name_inside_a_handles_id_never_counts_as_the_sentence_naming_that_company():
    """{{c.HDFCBANK.pe}} carries "HDFC" in its id; before, that alone made the sentence "about" HDFC Bank, so another bank's sentence could
    carry HDFC Bank's figure unheld."""
    f = _facts()
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=BANKS)
    b = {x["id"]: x for x in brief.doc_brief(rep, reg, f)["slots"]}["peer.read"]
    bad = deep_writer.attribution("{{c.ICICIBANK.name}} trades at a P/E of {{c.HDFCBANK.pe}}.", b)
    assert bad and "HDFC Bank's figure" in bad[0]
    assert deep_writer.attribution("{{c.HDFCBANK.name}} trades at a P/E of {{c.HDFCBANK.pe}}.", b) == []


def test_the_bank_reports_quick_view_still_reads_in_eight_to_twelve_minutes_with_the_kpi_block():
    from finlit.learn.autowrite import store
    f = _facts()
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=BANKS)
    prose = {s.id: " ".join(("word " * 14 + "end.").capitalize() for _ in range(max(s.words) // 15)) for s in rep.slots()}
    doc, _held = sections.assemble(rep, reg, prose, check=lambda *a: [])
    assert 8 <= store.quick_minutes(BANKS, doc) <= 12


def test_with_nothing_filed_yet_one_table_says_why_and_the_aspect_is_no_data_not_covered():
    """A13's refreshed fact files (21 Dec 2026): Banks 10 of 2,050 cells filed, private banks and insurance none yet, because the registry's
    rules job has not run on the server. Six tables of dashes would say nothing; one table keeps each blank's reason."""
    f = _facts()
    for t in f["kpis"]["table"]:
        for kid, lst in t["kpis"].items():
            t["kpis"][kid] = [{"quarter": x["quarter"], "value": None, "reason": "not_read"} for x in lst]
    f["kpis"]["companies"] = []
    f["kpis"]["coverage"]["filled"] = 0
    f["kpis"]["status"] = "no values read yet"
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=BANKS)
    doc, _held = sections.assemble(rep, reg, {})
    bs = _bs(doc)
    assert bs.count("own KPIs") == 1 and "last five quarters" not in bs and "filing kept, not read yet" in bs
    assert not any(s.id == "bs.kpis" for s in rep.slots()) and not [h for h in reg.handles if h.startswith("k.")]
    assert rep.aspects["kpis"]["status"] == "no_data" and "no values read yet" in rep.aspects["kpis"]["reason"]


def _own_basis_facts():
    """The registry marks a KPI comparableAcrossCompanies false (#1962: NIM, PCR, credit cost); here gross NPA stands in for one, since the
    fixture's bank files the results' ratios, and a second bank files it too."""
    f = _facts()
    for k in f["kpis"]["registry"]:
        k["comparableAcrossCompanies"] = k["id"] != "gnpa"
    hdfc = f["kpis"]["companies"][0]
    f["kpis"]["companies"].append({"symbol": "ICICIBANK", "values": {"gnpa": dict(hdfc["values"]["gnpa"], value=1.5, asPrinted="1.5%")}})
    return f


def test_a_kpi_on_each_companys_own_basis_is_never_ranked_or_compared_across_companies():
    f = _own_basis_facts()
    reg = handles.Registry(f)
    assert reg.handles["k.HDFCBANK.gnpa"].alone and not reg.handles["k.HDFCBANK.car"].alone
    assert "never against another company" in reg.handles["k.HDFCBANK.gnpa"].meaning
    rep = sections.skeleton(f, reg, doc_id=BANKS)
    b = {x["id"]: x for x in brief.doc_brief(rep, reg, f)["slots"]}["bs.kpis"]
    assert next(h for h in b["handles"] if h["id"] == "k.HDFCBANK.gnpa")["alone"] is True
    check = brief.server_check({"bs.kpis": b})
    ok = "{{c.HDFCBANK.name}} printed a gross NPA of {{k.HDFCBANK.gnpa}} for the quarter, on its own basis."
    assert check("bs.kpis", ok) == [] and deep_writer.own_basis(ok, b) == []
    for bad in ("{{c.HDFCBANK.name}} has the lowest gross NPA among the banks, at {{k.HDFCBANK.gnpa}}.",
                "{{c.HDFCBANK.name}} printed {{k.HDFCBANK.gnpa}} against {{k.ICICIBANK.gnpa}} at {{c.ICICIBANK.name}}.",
                "Gross NPA was {{k.HDFCBANK.gnpa}} at {{c.HDFCBANK.name}} and {{c.ICICIBANK.name}} in the quarter.",
                "{{c.HDFCBANK.name}} printed {{k.HDFCBANK.gnpa}}, ahead of its peers."):
        got = check("bs.kpis", bad)
        assert any("own basis" in g for g in got), bad
    # a KPI the registry marks comparable may still be compared (the other checks still apply)
    assert deep_writer.own_basis("{{c.HDFCBANK.name}} has the highest capital adequacy among the banks, at {{k.HDFCBANK.car}}.", b) == []
    # the runner's own check holds it too
    assert any("own basis" in x for x in deep_writer.check("{{c.HDFCBANK.name}} leads the banks on gross NPA at {{k.HDFCBANK.gnpa}}.",
                                                            dict(b, words=[0, 500])))


def test_without_the_registry_flag_every_kpi_reads_as_comparable():
    reg = handles.Registry(_facts())                        # main's registry before #1962: no comparableAcrossCompanies
    assert not [h for h in reg.handles.values() if h.alone]
