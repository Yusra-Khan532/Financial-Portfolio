"""The Knowledge Centre's P5 audit (finlit/learn/knowledge.audit; docs/finlit-ai/KNOWLEDGE-CENTRE.md section 4, P5). One valid document passes;
each rule the plan names fails its own mistake: a missing section, a figure absent from the fact file, a source without a date, advice wording,
an AI model or provider name, a dead internal link, a paragraph duplicated across the library, a missing "data as of", a formula result not
computed in code. The fixture's prose is made up for the test (no fact in it is a claim)."""
import copy
import json
from datetime import date

import pytest

from finlit.learn import kcalc, knowledge

TODAY = date(2026, 12, 24)
WORDS = ("alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima mike november oscar papa quebec romeo sierra tango "
         "uniform victor whiskey xray yankee zulu").split()


def prose(tag: str, n: int) -> str:
    """n words of made-up prose in paragraphs of 50, each paragraph different (tagged), no figures."""
    out, i = [], 0
    while i < n:
        w = [f"{tag}{i // 50}"] + [WORDS[(i + j * 7 + len(tag)) % len(WORDS)] for j in range(49)]
        out.append("<p>" + " ".join(w) + ".</p>")
        i += 50
    return "".join(out)


def good() -> dict:
    sv = kcalc.sip_fv(10000, 0.12, 120)
    secs = []
    for key, title, access in knowledge.SECTIONS:
        n = max(knowledge.MIN_SECTION_WORDS[key], 450)
        body = prose(key, n)
        if key == "cases":
            body = "<h3>Case one</h3>" + prose("caseone", 350) + "<h3>Case two</h3>" + prose("casetwo", 350)
        if key == "metrics":
            body += f"<p>A monthly amount of ₹10,000 for 120 months at 12% a year grows to ₹{kcalc.indian(sv)} in the worked example.</p>"
        if key == "definition":
            body += '<p>See <a href="/learn/economy/mutual-fund-categories">the categories page</a> and <a href="https://www.sebi.gov.in/x">SEBI</a>.</p>'
        if key == "india":
            body += "<p>The rule took effect on 1 Oct 2024 under SEBI/HO/IMD/IMD-PoD-1/P/CIR/2024/90 and Regulation 52(6A).</p>"
        secs.append({"key": key, "title": title, "access": access, "lead": f"The {key} part answers with the figure 12% a year.",
                     "body_html": body})
    return {
        "schema": 1, "doc_id": "K999", "path": "/learn/knowledge/test/k999", "title": "Test document", "category": "test", "sub": "A test.",
        "as_of": "2026-12-24", "sections": secs,
        "sources": [{"id": "s1", "publisher": "SEBI", "document": "Master circular", "section": "2.1", "url": "https://www.sebi.gov.in/x",
                     "published": "2024-06-27", "read": "2026-12-24"}],
        "facts": [{"id": "f1", "text": "12% a year (illustration rate)", "value": 12, "unit": "%", "source": "s1", "locator": "2.1",
                   "as_of": "2024-06-27"}],
        "calcs": [{"id": "c1", "fn": "sip_fv", "args": {"monthly": 10000, "annual_rate": 0.12, "months": 120}, "result": round(sv, 2),
                   "places": 0, "indian": True, "text": kcalc.indian(sv)}],
        "rules": [{"id": "r1", "rule": "A rule", "instrument": "SEBI/HO/IMD/IMD-PoD-1/P/CIR/2024/90", "effective": "2024-10-01", "source": "s1",
                   "applies_to": "every AMC"}],
        "announced_changes": [{"id": "a1", "change": "A change", "stage": "consultation paper", "announced": "2026-11-01",
                               "expected": "not announced", "source": "s1"}],
        "questions": [{"q": f"Question {i}?", "bank_ids": ["MFD-01"] if i == 0 else []} for i in range(5)],
        "links": {"must_link": ["/learn/economy/mutual-fund-categories"]},
        "aspects": {a: ({"status": "covered", "section": sec, "evidence": "alpha"} if sec else
                        {"status": "no_data", "reason": "FinLit holds no live block for this topic yet; plan stage P2."})
                    for a, (sec, _) in knowledge.ASPECTS.items()},
        "reviewed": {"by": "checker", "date": "2026-12-24", "sources_reread": 1, "calcs_recomputed": 1, "findings": 2, "fixed": 2},
        "refresh": {"rule": "Re-read SEBI's circulars each quarter.", "every": "quarter", "next_review": "2027-03-31", "watch": ["SEBI"]},
    }


def run(doc, library=None, links=("/learn/economy/mutual-fund-categories",)):
    return knowledge.audit(doc, link_ok=lambda p: p in links, bank_ids={"MFD-01", "MFD-02"}, library=library or knowledge.Library(), today=TODAY)


def errors_with(doc, rule, **kw):
    err, _, _ = run(doc, **kw)
    return [e for e in err if e.startswith(rule + ":")]


def test_the_valid_document_passes():
    err, warn, stats = run(good())
    assert err == [], err
    assert stats["sections"] == 13 and stats["words"] >= knowledge.MIN_WORDS and stats["cases"] == 2


def test_a_missing_section_fails():
    d = good()
    d["sections"] = [s for s in d["sections"] if s["key"] != "risks"]
    assert errors_with(d, "section")


def test_sections_out_of_order_fail():
    d = good()
    d["sections"][2], d["sections"][3] = d["sections"][3], d["sections"][2]
    assert errors_with(d, "section")


def test_a_member_section_cannot_be_opened():
    d = good()
    d["sections"][4]["access"] = "free"
    assert errors_with(d, "section")


def test_a_shallow_document_fails():
    d = good()
    d["sections"][7]["body_html"] = "<h3>Only</h3><p>one case, briefly.</p>"
    assert errors_with(d, "depth")


def test_a_figure_absent_from_the_fact_file_fails():
    d = good()
    d["sections"][3]["body_html"] += "<p>The industry managed ₹81.2 lakh crore.</p>"
    assert any("81.2" in e for e in errors_with(d, "figure"))


def test_dates_circular_numbers_and_level_names_are_not_figures():
    d = good()
    d["sections"][5]["body_html"] += "<p>Settlement moved to T+1 on 27 Jan 2023; AT1 bonds; Nifty 50; section 112A; Regulation 31(3); Tier 2.</p>"
    assert errors_with(d, "figure") == []


def test_a_source_without_a_date_fails():
    for f in ("published", "read"):
        d = good()
        d["sources"][0].pop(f)
        assert errors_with(d, "source_date"), f


def test_a_source_dated_only_by_month_or_year_passes_and_reads_as_printed():
    """A page that prints only "June 1979" or "2026" is dated as printed, never padded to a made-up day."""
    for v, shown in (("1979-06", "June 1979"), ("1979", "1979"), ("2024-06-27", "2024-06-27")):
        d = good()
        d["sources"][0]["published"] = v
        assert errors_with(d, "source_date") == [], v
        assert knowledge.published_text(v) == shown
        assert f"Published {shown};" in knowledge.to_pack(d)["sections"][-1]["body_html"]


def test_a_malformed_publication_date_or_one_after_the_date_read_fails():
    for v in ("2026-13", "June 1979", "79", "2026-02-30", "2026-12-25"):
        d = good()
        d["sources"][0]["published"] = v
        d["sources"][0]["read"] = "2026-12-24"
        assert errors_with(d, "source_date"), v


def test_a_fact_without_a_listed_source_fails():
    d = good()
    d["facts"][0]["source"] = "nowhere"
    assert errors_with(d, "fact_source")


@pytest.mark.parametrize("words", ["You should start a SIP now.", "These are the best funds of the year.", "Investors should buy this fund.",
                                   "A multibagger in the making.", "Guaranteed returns every year.", "The target price is high."])
def test_advice_wording_fails(words):
    d = good()
    d["sections"][8]["body_html"] += f"<p>{words}</p>"
    assert errors_with(d, "advice"), words


@pytest.mark.parametrize("name", ["ChatGPT", "Claude", "OpenAI", "Gemini", "a large language model", "GPT-4o"])
def test_an_ai_model_or_provider_name_fails(name):
    d = good()
    d["sections"][1]["body_html"] += f"<p>Written with {name}.</p>"
    assert errors_with(d, "provider"), name


def test_another_investing_site_named_fails():
    d = good()
    d["sources"][0]["publisher"] = "Multibagg"
    assert errors_with(d, "other_site")


def test_a_dead_internal_link_fails():
    d = good()
    d["sections"][2]["body_html"] += '<p><a href="/learn/economy/no-such-page">x</a></p>'
    assert any("no-such-page" in e for e in errors_with(d, "link"))


def test_a_page_of_the_overlap_map_not_linked_fails():
    d = good()
    d["links"]["must_link"].append("/learn/tools/sip-calculator")
    assert errors_with(d, "must_link", links=("/learn/economy/mutual-fund-categories", "/learn/tools/sip-calculator"))


def test_a_paragraph_duplicated_across_the_library_fails():
    d = good()
    para = knowledge.paragraphs(d["sections"][2]["body_html"])[0]
    lib = knowledge.Library()
    lib.add("/learn/economy/cpi-inflation#what", para)
    assert errors_with(d, "duplicate", library=lib)


def test_a_near_duplicate_paragraph_fails():
    d = good()
    para = knowledge.paragraphs(d["sections"][2]["body_html"])[0]
    near = para.replace(para.split()[0], "changed", 1)
    lib = knowledge.Library()
    lib.add("/learn/economy/cpi-inflation#what", near)
    assert errors_with(d, "duplicate", library=lib)


def test_the_documents_own_paragraphs_are_not_duplicates_of_itself():
    d = good()
    para = knowledge.paragraphs(d["sections"][2]["body_html"])[0]
    lib = knowledge.Library()
    lib.add(d["path"] + "#how", para)
    assert errors_with(d, "duplicate", library=lib) == []


def test_a_missing_data_as_of_fails():
    d = good()
    d.pop("as_of")
    assert errors_with(d, "as_of")
    d["as_of"] = "2027-01-05"
    assert errors_with(d, "as_of")


def test_a_formula_result_not_computed_in_code_fails():
    d = good()
    d["calcs"][0]["result"] = 2300000            # a hand figure
    assert errors_with(d, "calc")
    d = good()
    d["calcs"][0]["text"] = "23,00,000"          # text that the code does not give
    assert errors_with(d, "calc")
    d = good()
    d["calcs"][0]["fn"] = "eval"                 # only kcalc's functions run
    assert errors_with(d, "calc")


def test_a_calc_result_not_quoted_in_the_text_fails():
    d = good()
    d["sections"][4]["body_html"] = d["sections"][4]["body_html"].replace(d["calcs"][0]["text"], "a large sum")
    assert errors_with(d, "calc")


def test_rules_in_force_and_announced_changes_are_required():
    d = good()
    d["rules"] = []
    assert errors_with(d, "rules")
    d = good()
    d.pop("announced_changes")
    assert errors_with(d, "changes")
    d = good()
    d["announced_changes"][0].pop("stage")
    assert errors_with(d, "changes")



def test_a_rule_dated_only_by_its_consolidated_text_never_reads_as_a_start_date():
    """K190 (24 Dec 2026): a rule whose own start date was not read carries the consolidated text's date, marked so on the page."""
    d = good()
    d["rules"][0]["effective_basis"] = "consolidated"
    d["rules"][0]["effective"] = d["sources"][0]["published"]          # a consolidated date is its text's own date (26 Dec 2026)
    assert not errors_with(d, "rules")
    india = knowledge.to_pack(d)["sections"][5]["body_html"]
    assert d["rules"][0]["effective"] + ": in force under the consolidated text of this date (start date not verified)" in india
    d["rules"][0]["effective_basis"] = "guessed"
    assert errors_with(d, "rules")
    for basis, said in (("issue", "the date of the circular (no separate start date printed)"),
                        ("count", "counted by FinLit from the period the instrument sets (no date printed)")):   # KC-1, 24 Dec 2026
        d["rules"][0]["effective_basis"] = basis
        assert not errors_with(d, "rules")
        assert d["rules"][0]["effective"] + ": " + said in knowledge.to_pack(d)["sections"][5]["body_html"]



def test_a_call_phrase_in_a_rules_table_fails_the_audit_as_it_fails_the_publish():
    """KC-3 (24 Dec 2026): "Promoters must hold at least 20%" sat in the rules table, which the page builds from `rules`; the publish check
    held it while the audit, reading only the stored sections, passed it."""
    d = good()
    d["rules"][0]["rule"] = "Promoters must hold at least 20% of the post-issue capital."
    assert errors_with(d, "advice")
    d["rules"][0]["rule"] = "The minimum promoters' contribution is 20% of the post-issue capital."
    assert not errors_with(d, "advice")


def test_a_source_or_link_on_a_closed_site_fails():
    """NSE, BSE, CRISIL and NITI Aayog refuse automated clients (finlit-platform/CLAUDE.md): no document rests on them (24 Dec 2026)."""
    for url in ("https://nsearchives.nseindia.com/content/circulars/FA1.pdf", "https://www.nseindia.com/static/x", "https://www.bseindia.com/a",
                "https://www.crisil.com/b", "https://niti.gov.in/c"):
        d = good()
        d["sources"][0]["url"] = url
        assert errors_with(d, "closed_site"), url
    d = good()
    for url in ("https://www.sebi.gov.in/legal/circulars/x.html", "https://egazette.gov.in/a?ref=nseindia.com/x",
                "https://www.sebi.gov.in/nseindia.com-order.html"):  # matched by host only: a page that names an exchange is not failed
        d = good()
        d["sources"][0]["url"] = url
        assert not errors_with(d, "closed_site"), url


def test_the_closed_host_list_fails_every_closed_host_but_a_standing_source(tmp_path):
    """One list of closed hosts (data/knowledge_closed_hosts.csv, the coordinator, 27 Dec 2026): a source on any of them fails the audit,
    subdomains included, unless the list marks that address as standing with its reason (read openly before the host closed, or a ruling)."""
    hosts, standing = knowledge.closed_hosts()
    for h in ("pib.gov.in", "imf.org", "indiaratings.co.in", "eur-lex.europa.eu", "bbhub.io", "nseindia.com"):
        assert h in hosts, h
    assert standing and all(len(why) >= 20 for why in standing.values())
    for url in ("https://www.pib.gov.in/PressReleasePage.aspx?PRID=1", "https://static.pib.gov.in/WriteReadData/x.pdf",
                "https://www.imf.org/en/Publications/WEO", "https://data.imf.org/x", "https://www.ecfr.gov/current/title-17",
                "https://www.rbi.org.in/Scripts/FAQDisplay.aspx?Id=153", "https://rbidocs.rbi.org.in/x.pdf", "https://www.indiabudget.gov.in/doc/memo.pdf"):
        d = good()
        d["sources"][0]["url"] = url
        assert errors_with(d, "closed_site"), url
    for url in ("https://www.ecfr.gov/api/versioner/v1/full/2026-12-01/title-17.xml?part=270",
                "https://data.imf.org/en/news/imf%20data%20brief%20december%2021", "https://www.sebi.gov.in/x?ref=pib.gov.in"):
        d = good()
        d["sources"][0]["url"] = url
        assert not errors_with(d, "closed_site"), url
    p = tmp_path / "closed.csv"
    p.write_text("# a note\nkind,value,closed_on,why\nhost,example.org,2026-12-27,a refusal on record\n"
                 "standing,https://example.org/kept.pdf,2026-12-27,read openly before the refusal\n", encoding="utf-8")
    assert knowledge.closed_site_faults('"https://www.example.org/a.pdf"', p)
    assert not knowledge.closed_site_faults('"https://example.org/kept.pdf"', p)
    assert knowledge.closed_site_faults('"https://www.nseindia.com/x"', p)  # the owner's list holds without the file


def test_an_empty_announced_list_is_stated_on_the_page():
    d = good()
    d["announced_changes"] = []
    assert errors_with(d, "changes") == []
    india = next(s for s in knowledge.to_pack(d)["sections"] if s["key"] == "india")
    assert "None announced as of 2026-12-24" in india["body_html"]


def test_a_document_must_claim_every_bank_question_whose_home_it_is(monkeypatch):
    monkeypatch.setattr(knowledge, "primaries", lambda doc_id: ["MFD-01", "MFD-02"] if doc_id == "K999" else [])
    d = good()
    assert any("MFD-02" in e for e in errors_with(d, "questions"))
    d["questions"][1]["bank_ids"] = ["MFD-02"]
    assert errors_with(d, "questions") == []


def test_the_register_carries_the_288_primary_bank_questions_once_each():
    # 290 less DEA-06 and MFD-22, whose homes are the concept docs B93 and B91 on main, guarded by test_learn_concepts (coordinator,
    # 24 Dec 2026): K092 links to B93 for application and allotment, K062 to B91 for SIP against lump sum.
    # ETF-15, MAC-15 and PRT-05 belong to AI-CONTENT's Learn pages (coordinator, 27 Dec 2026); K022 and K165 link to them. They are
    # answered elsewhere, not dropped. ETF-10 and PRT-03 stay with the concept doc B58 on main, guarded by test_learn_concepts
    # (coordinator, 27 Dec 2026): K060 answers them in its FAQ and links to B58.
    homes = [b for r in knowledge.registry() for b in (r.get("bank_primary") or "").split()]
    assert len(homes) == len(set(homes)) == 282 and not {"DEA-06", "MFD-22", "ETF-15", "MAC-15", "PRT-05", "ETF-10", "PRT-03", "ALT-06"} & set(homes)
    assert knowledge.primaries("K062") == ["MFD-21", "PFT-02"] and knowledge.primaries("K084") == []


def test_bank_ids_must_exist():
    d = good()
    d["questions"][0]["bank_ids"] = ["ZZZ-99"]
    assert errors_with(d, "questions")


def test_every_aspect_is_accounted_for():
    d = good()
    d["aspects"].pop("cases")
    assert errors_with(d, "aspects")
    d = good()
    d["aspects"]["tax"] = {"status": "covered", "section": "india", "evidence": "words not in the section"}
    assert errors_with(d, "aspects")
    d = good()
    d["aspects"]["live"] = {"status": "no_data", "reason": "none"}
    assert errors_with(d, "aspects")


def test_the_checkers_review_and_every_fix_are_required():
    d = good()
    d["reviewed"] = {}
    assert errors_with(d, "reviewed")
    d = good()
    d["reviewed"]["fixed"] = 1
    assert errors_with(d, "reviewed")


def test_a_refresh_rule_is_required():
    d = good()
    d["refresh"] = {}
    assert errors_with(d, "refresh")


def test_to_pack_gives_the_13_sections_with_rendered_sources_and_rules():
    p = knowledge.to_pack(good())
    assert [s["key"] for s in p["sections"]] == list(knowledge.KEYS)
    assert p["level"] == "knowledge" and "Data as of" in p["meta"]
    src = p["sections"][-1]["body_html"]
    assert "Published 2024-06-27; read 2026-12-24" in src and 'id="src-s1"' in src
    india = p["sections"][5]["body_html"]
    assert "Rules in force" in india and "Changes announced, not yet in force" in india
    assert [s["access"] for s in p["sections"]] == [a for _, _, a in knowledge.SECTIONS]
    json.dumps(p)


def test_kcalc_examples_match_hand_checked_values():
    assert round(kcalc.lumpsum_fv(100000, 0.10, 2), 2) == 121000.00
    assert round(kcalc.cagr(100, 121, 2), 6) == 0.1
    assert round(kcalc.monthly_rate(0.12) * 12, 4) == 0.1139         # 12 months at the monthly equivalent give exactly 12%
    assert kcalc.invested(10000, 10) == 1200000
    assert round(kcalc.invested(10000, 2, 0.10)) == 252000
    r = kcalc.rupee_cost_average(1000, [10, 20])
    assert round(r["avg_cost"], 4) == 13.3333 and r["avg_nav"] == 15
    assert round(kcalc.xirr([("2025-01-01", -1000), ("2026-01-01", 1100)]), 4) == 0.1
    assert kcalc.indian(12345678) == "1,23,45,678" and kcalc.indian(999) == "999"
    assert round(kcalc.dilution(900, 100), 2) == 0.1
    assert round(kcalc.ratio(54.64, 100), 4) == 0.5464 and kcalc.after_charge(50000, 0.01) == 49500
    assert kcalc.charge_at(100000, 0.125) == 12500 and kcalc.less(25000, 3125) == 21875
    r = kcalc.slab_charge(2000, [[500, 0.02], [250, 0.015], [None, 0.01]])   # 10 + 3.75 + 12.5 = 26.25 on 2,000: 1.3125%
    assert round(r["charge"], 6) == 26.25 and round(r["rate"], 6) == 0.013125
    assert kcalc.slab_charge(300, [[500, 0.02], [None, 0.01]])["charge"] == 6 and kcalc.total([1.5, 2.5, 6]) == 10
    with pytest.raises(ValueError):
        kcalc.slab_charge(1000, [[500, 0.02]])
    assert round(kcalc.share_of(10, 0.35), 6) == 3.5 and kcalc.share_of(1000, 0.24) == 240
    assert kcalc.amount_for(150, 20) == 3000 and kcalc.amount_for(2, 151) == 302 and round(kcalc.amount_for(0.07, 14), 2) == 0.98



def test_kcalc_withdrawals_lots_and_series_statistics_match_hand_checked_values():
    """The SWP, FIFO, return-and-risk and portfolio measures asked for by lane KC-2 (24 Dec 2026), each against a figure worked by hand."""
    r = kcalc.swp_path(withdrawal=1000, navs=[10, 20], units=150)          # 100 units, then the last 50 at 20 pay ₹1,000: exhausted at 2
    assert r["withdrawn"] == 2000 and r["exhausted_at"] == 2 and r["units_left"] == 0
    r = kcalc.swp_path(withdrawal=1000, navs=[10, 20], amount=3000, nav=10)
    assert r["units_left"] == 150 and r["value_left"] == 3000 and r["exhausted_at"] == 0
    assert round(kcalc.swp_path(withdrawal=990, navs=[10], units=200, exit_load=0.01)["units_left"], 6) == 100
    r = kcalc.fifo_gain([[100, 10], [100, 20]], 150, 30)                   # 100 at 10 and 50 at 20 sold at 30
    assert (r["proceeds"], r["cost"], r["gain"], r["units_left"]) == (4500, 2000, 2500, 50)
    with pytest.raises(ValueError):
        kcalc.fifo_gain([[10, 1]], 11, 2)
    assert kcalc.swp_level(1000, 0, 12, 100) == {"balance": 0, "months_lasted": 10}
    assert round(kcalc.swp_level(10000, 0.12, 1, 100)["balance"], 6) == 10000
    assert kcalc.stdev([2, 4, 4, 4, 5, 5, 7, 9], sample=False) == 2 and kcalc.mean([2, 4, 4, 4, 5, 5, 7, 9]) == 5
    assert round(kcalc.annualised(0.01, 12), 6) == 0.034641
    assert [round(x, 6) for x in kcalc.period_returns([100, 110, 99])] == [0.1, -0.1]
    assert round(kcalc.run("period_returns", {"levels": [100, 110, 99]}, "1"), 6) == -0.1
    assert kcalc.max_drawdown([100, 120, 90, 130]) == {"drawdown": -0.25, "peak_i": 1, "trough_i": 2, "recovery_i": 3}
    assert kcalc.max_drawdown([100, 90, 80])["recovery_i"] == -1
    r = kcalc.beta_alpha_r2([0.02, 0.04, 0.06], [0.01, 0.02, 0.03])
    assert round(r["beta"], 9) == 2 and round(r["alpha"], 9) == 0 and round(r["r2"], 9) == 1
    r = kcalc.tracking([0.02, 0.01], [0.01, 0.01], 12)
    assert round(r["te"], 6) == 0.024495 and round(r["td"], 6) == 0.06
    assert round(kcalc.information_ratio([0.02, 0.01], [0.01, 0.01], 12), 4) == 2.4495
    assert round(kcalc.sharpe([0.01, 0.03], 0, 12), 5) == 4.89898
    assert round(kcalc.sortino([0.04, -0.02], 0, 12), 5) == 2.44949
    assert kcalc.capture([0.02, -0.01], [0.01, -0.02]) == {"up": 2, "down": 0.5}
    r = kcalc.rolling_cagr([100, 110, 121, 133.1], 1, 1)
    assert r["n"] == 3 and round(r["min"], 9) == round(r["max"], 9) == 0.1 and r["share_negative"] == 0
    assert kcalc.overlap({"a": 0.5, "b": 0.5}, {"a": 0.3, "c": 0.7}) == 0.3 and kcalc.hhi([0.5, 0.5]) == 0.5
    assert round(kcalc.top_n({"x": 0.1, "y": 0.5, "z": 0.4}, 2), 9) == 0.9 and kcalc.turnover(100, 80, 400) == 0.2

def test_kcalc_sip_conventions_match_the_closed_forms_and_the_calculators_default():
    """The FinLit SIP calculator (pages/SipCalculator.tsx) starts with annual ÷ 12 and end-of-month instalments; the four conventions differ."""
    p, n = 10000, 180
    i_m, i_e = 0.01, 1.12 ** (1 / 12) - 1
    closed = {("monthly", False): p * ((1 + i_m) ** n - 1) / i_m, ("effective", False): p * ((1 + i_e) ** n - 1) / i_e}
    closed[("monthly", True)] = closed[("monthly", False)] * (1 + i_m)
    closed[("effective", True)] = closed[("effective", False)] * (1 + i_e)
    for (comp, start), want in closed.items():
        assert round(kcalc.sip_fv(p, 0.12, n, at_start=start, compounding=comp), 2) == round(want, 2), (comp, start)
    assert round(kcalc.sip_fv(p, 0.12, n, at_start=False, compounding="monthly")) == 4995802      # the calculator's default reading
    assert round(kcalc.sip_fv(p, 0.12, n)) == 4759314                                             # effective, start of month
    flat = kcalc.step_up_sip_fv(p, 0.12, 15, 0.0, at_start=False, compounding="monthly")
    assert round(flat, 2) == round(closed[("monthly", False)], 2)
    with pytest.raises(ValueError):
        kcalc.period_rate(0.12, "daily")


def test_the_list_has_199_documents_with_unique_paths_under_the_prefix():
    rows = knowledge.registry()
    assert len(rows) == 199
    assert len({r["path"] for r in rows}) == 199 and all(r["path"].startswith(knowledge.PREFIX) for r in rows)
    assert [r["doc_id"] for r in rows] == [f"K{i:03d}" for i in range(1, 200)]


def test_every_written_k_document_passes_the_audit():
    """Each written document in data/knowledge passes the full audit, the library-wide duplicate check included."""
    written = knowledge.files()
    if not written:
        pytest.skip("no K document written yet")
    from finlit.learn import tree
    from pathlib import Path
    paths = {d["slug"] for d in tree.doc_list()} | {r["path"] for r in knowledge.registry()}
    front = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
    import re
    roots = {"/" + p.split("/")[0].split(":")[0] for p in re.findall(r'<Route path="([^"*]+)', front)}
    bank = {q["id"] for f in ("qbank.json", "smoke.json")
            for q in json.loads((Path(knowledge.__file__).resolve().parents[1] / "ask" / f).read_text(encoding="utf-8"))["questions"]}
    def ok(p):
        return p in paths or (not p.startswith("/learn/") and "/" + p.strip("/").split("/")[0] in roots)
    for doc_id in written:
        lib = knowledge.library_paragraphs(skip_k=doc_id)
        err, _, _ = knowledge.audit(knowledge.load(doc_id), link_ok=ok, bank_ids=bank, library=lib)
        assert err == [], (doc_id, err[:20])


def test_long_rule_tables_are_cut_into_runs_the_chunker_keeps_under_480_words():
    """K062's 16 long rules once made one 718-word piece: the rules and changes tables are cut into runs of at most TABLE_WORDS words."""
    from finlit.learn import chunker
    d = good()
    d["rules"] = [{"id": f"r{i}", "rule": "A long rule text " * 12, "instrument": "SEBI Master Circular para 1.2.3 " * 3, "effective": "2024-01-01",
                   "source": "s1"} for i in range(20)]
    pk = knowledge.to_pack(d)
    india = next(s for s in pk["sections"] if s["key"] == "india")
    assert india["body_html"].count("<table") > 2 and "Rules in force, continued" in india["body_html"]
    ps = [p for p in chunker.pieces(pk, "d") if p["section_key"] == "india"]
    assert ps and all(len(p["text"].split()) + sum(len(r.split()) for r in p["table_rows"]) <= 480 for p in ps)
    assert sum(len(p["table_rows"]) for p in ps) >= 20


def test_finlit_ai_reads_a_knowledge_centre_page_as_a_learn_doc_by_its_address():
    from finlit.ask import site_pages as SP
    page, args = SP.page_for_path("/learn/knowledge/mutual-funds/mutual-funds-introduction")
    assert page.key == "learn_docs" and args == {"id": "/learn/knowledge/mutual-funds/mutual-funds-introduction"}
    assert any(p.key == "learn_docs" for p in SP.pages_for("What does the Knowledge Centre say about SIPs?"))


def test_a_repeated_id_within_a_list_fails_the_audit():
    """Two facts (or sources, calcs, rules, changes, cases) with one id make a citation ambiguous: the audit fails it (KC-1, 24 Dec 2026)."""
    assert not errors_with(good(), "ids")
    for part in ("facts", "sources", "calcs", "rules"):
        d = good()
        d[part].append(dict(d[part][0]))
        assert any(e.startswith(f"ids: {part}:") for e in errors_with(d, "ids")), part


def test_a_consolidated_or_issue_date_is_the_date_of_the_text_it_cites():
    """The coordinator (26 Dec 2026): a cited date its source does not print is a fault a machine can see. A 'consolidated' date is the date of
    the consolidated text cited, and an 'issue' date the date of the circular cited, so either must be that source's own date."""
    d = good()
    for basis in ("consolidated", "issue"):
        d["rules"][0]["effective_basis"] = basis
        d["rules"][0]["effective"] = "2018-11-10"                       # an older date, cited to a text of 2024
        assert errors_with(d, "rule_date"), basis
        d["rules"][0]["effective"] = d["sources"][0]["published"]
        assert not errors_with(d, "rule_date"), basis
    d["rules"][0]["effective_basis"] = "start"                          # a start date may differ from its source's date
    d["rules"][0]["effective"] = "2024-10-01"
    assert not errors_with(d, "rule_date")


def test_a_rule_naming_a_second_date_is_split_or_says_what_that_date_is():
    """KC-1's most frequent fault (26 Dec 2026): one rule joining two duties that began on different dates. A rule whose words name a full date
    besides its own is split, or its 'other_dates' says that the other date is a deadline, a transition or a condition."""
    assert knowledge.rule_dates("from 31 May 2016 for new schemes and July 1, 2016 or 1 Jul 2016 (2016-07-01) for existing ones; FY 2016") == \
        {"2016-05-31", "2016-07-01"}
    d = good()
    d["rules"][0]["effective"] = "2016-05-31"
    d["rules"][0]["rule"] = "Redemption limits apply to new schemes from 31 May 2016 and to existing schemes from 1 July 2016."
    assert errors_with(d, "rule_date")
    d["rules"][0]["rule"] = "Redemption limits apply to new schemes from 31 May 2016."  # split: its own date is no second date
    assert not errors_with(d, "rule_date")
    d["rules"][0]["rule"] = "Existing schemes had until 26 August 2026 to comply."
    d["rules"][0]["other_dates"] = "26 August 2026 is the deadline for existing schemes, not a second start"
    assert not errors_with(d, "rule_date")


def test_one_rule_never_carries_two_start_dates_across_documents():
    """The coordinator (26 Dec 2026): two K documents stating the same duty with different start dates means one of them is wrong."""
    def doc(did, eff, rule, **kw):
        return {"doc_id": did, "rules": [{"id": "r1", "rule": rule, "effective": eff, **kw}]}
    a = doc("K001", "2025-04-01", "A SIF needs a minimum investment of 10 lakh per investor; accredited investors are exempt.")
    b = doc("K002", "2026-04-01", "A SIF needs a minimum investment of 10 lakh per investor, except accredited investors.")
    assert knowledge.rule_clashes([a, b])
    assert not knowledge.rule_clashes([a, doc("K002", "2025-04-01", b["rules"][0]["rule"])])                     # the same date
    assert not knowledge.rule_clashes([a, doc("K002", "2026-03-20", b["rules"][0]["rule"], effective_basis="consolidated")])
    assert not knowledge.rule_clashes([a, doc("K002", "2026-04-01", b["rules"][0]["rule"],
                                               other_dates="1 April 2025 is when the circular began; regulation 49 replaced it on 1 April 2026")])
    assert not knowledge.rule_clashes([a, doc("K002", "2026-04-01", "A SIF needs a minimum investment of 25 lakh per investor.")])


def test_no_two_written_k_documents_give_one_rule_two_start_dates():
    docs = [knowledge.load(k) for k in sorted(knowledge.files())]
    assert knowledge.rule_clashes([d for d in docs if d]) == []


def test_every_rule_says_whom_it_covers():
    """The coordinator (26 Dec 2026): 'applies_to' on every rule, in the words of its source. The audit fails an empty one, one of everyone on
    a rule whose sentence narrows it, and one naming the other board."""
    d = good()
    d["rules"][0].pop("applies_to")
    assert errors_with(d, "rule_scope")
    d["rules"][0]["applies_to"] = "   "
    assert errors_with(d, "rule_scope")
    d["rules"][0]["rule"] = "Minimum subscription of 90% applies only to fresh issues, except offers for sale."
    d["rules"][0]["applies_to"] = "all issuers"
    assert errors_with(d, "rule_scope")
    d["rules"][0]["applies_to"] = "Main Board issuers making a fresh issue (not an offer for sale)"
    assert not errors_with(d, "rule_scope")
    d["rules"][0]["rule"] = "A monitoring agency is needed for a Main Board issue above 100 crore."
    d["rules"][0]["applies_to"] = "SME issuers"
    assert errors_with(d, "rule_scope")
    d["rules"][0]["applies_to"] = "Main Board issuers"
    assert not errors_with(d, "rule_scope")


def test_an_older_start_is_never_hidden_in_other_dates():
    """KC-2 (26 Dec 2026): 'other_dates' is not printed, so a date it gives must also be in the rule or its instrument, where the reader sees it."""
    d = good()
    d["rules"][0]["effective"] = "2026-04-01"
    d["rules"][0]["rule"] = "Long-term gains on equity fund units are taxed at 12.5% above 1.25 lakh a year."
    d["rules"][0]["other_dates"] = "23 July 2024 is when the rate began under the 1961 Act"
    assert errors_with(d, "rule_date")
    d["rules"][0]["instrument"] = "Income-tax Act, 2025, s.198; earlier 1961 Act s.112A, the rate from 23 July 2024"
    assert not errors_with(d, "rule_date")


def test_a_start_equal_to_the_instruments_own_date_is_listed_for_a_checker():
    """The coordinator (26 Dec 2026): a 'start' that is the date its instrument prints for itself is listed (a warning), not failed."""
    d = good()
    d["rules"][0]["effective"] = "2024-06-27"
    d["rules"][0]["instrument"] = "Circular SEBI/HO/IMD/2024/90 dated 27 June 2024"
    err, warn, _ = run(d)
    assert not [e for e in err if e.startswith("rule_date")] and [w for w in warn if w.startswith("rule_date")]
    d["rules"][0]["start_read"] = "para 4: 'shall come into force from the date of issue of this circular'"   # read and confirmed: no longer listed
    assert not [w for w in run(d)[1] if w.startswith("rule_date")]
    d["rules"][0].pop("start_read")
    d["rules"][0]["effective_basis"] = "issue"
    assert not [w for w in run(d)[1] if w.startswith("rule_date")]


def test_a_figure_in_the_summarys_first_sentence_is_listed_for_the_checker():
    """The coordinator (26 Dec 2026): the summary lead answers the title's question in plain words first, the key figure second."""
    d = good()
    summ = next(x for x in d["sections"] if x["key"] == "summary")
    summ["lead"] = "India listed 366 companies through IPOs in 2025-26."
    assert [w for w in run(d)[1] if w.startswith("lead_first")]
    summ["lead"] = "An IPO is a company's first sale of its shares to the public. India listed 366 companies through IPOs in 2025-26."
    assert not [w for w in run(d)[1] if w.startswith("lead_first")]


def test_the_synonyms_column_is_sound_over_the_whole_doc_list():
    """knowledge_docs.csv's synonyms (the words members type for a page, carried into tree.knowledge_docs for FinLit AI's explanation path):
    a written document lists 4 to 8; none is on 3 or more pages; none names another page's topic (coordinator, 26 Dec 2026)."""
    from finlit.learn import tree
    docs = list(tree.doc_list())
    k = {d["doc_id"]: d for d in docs if d["family"] == "K"}
    assert len(k) == 199 and all(isinstance(d["synonyms"], list) for d in k.values())
    assert knowledge.synonym_faults(docs) == []


def test_a_synonym_on_three_pages_or_naming_another_topic_is_a_fault():
    base = [{"doc_id": "K900", "family": "K", "name": "Share Buybacks", "synonyms": ["buyback", "shares wapas kharidna"]},
            {"doc_id": "X1", "family": "B", "name": "Bond Prices: How Yields Move", "synonyms": ["buyback"]},
            {"doc_id": "X2", "family": "B", "name": "Dividends", "synonyms": []}]
    assert knowledge.synonym_faults(base) == []
    three = [dict(d) for d in base]
    three[2]["synonyms"] = ["buyback"]
    assert any("listed on 3 pages" in f for f in knowledge.synonym_faults(three))
    shared = [dict(d, phase=1) for d in base]                  # K900 and X1 both published with "buyback": one page per form
    assert any("also on published page(s) X1" in f for f in knowledge.synonym_faults(shared))
    other = [dict(d) for d in base]
    other[0]["synonyms"] = ["buyback", "bond prices"]          # a part of X1's name before ':'
    assert any("names another page's topic (X1)" in f for f in knowledge.synonym_faults(other))
    other[0]["synonyms"] = ["Dividends"]
    assert any("(X2)" in f for f in knowledge.synonym_faults(other))


def _all_k_published(monkeypatch, synonyms=None):
    """The page finder as it will be with all 199 K documents written (phase 1), optionally with synonyms for some."""
    from finlit.learn import tree
    base = list(tree.phase1())
    ks = []
    for d in tree.knowledge_docs():
        d = dict(d, phase=1)
        if synonyms and d["doc_id"] in synonyms:
            d["synonyms"] = synonyms[d["doc_id"]]
        ks.append(d)
    monkeypatch.setattr(tree, "phase1", lambda: tuple(base + ks))


def test_a_plain_word_keeps_the_trees_docs_ahead_of_the_knowledge_centre(monkeypatch):
    from finlit.learn import api as learn_api
    _all_k_published(monkeypatch)
    comp = {"kind": "company", "symbol": "BANKX", "name": "Bank X", "title": "Bank X", "to": "/learn/sectors/financial-services/banks/private-sector-bank",
            "sub": "Opens its doc: Private Sector Bank"}
    titles = [r["title"] for r in learn_api.rank_docs("bank", [comp])]
    assert set(titles[:2]) == {"Banks", "Bank credit and deposits"} and titles[2] == "Bank X"     # the three places test_learn_640 holds today
    assert titles.index("Bankruptcy and Insolvency") > titles.index("Banks")
    assert titles.index("Bank for International Settlements (BIS)") > titles.index("Bank X")


def _companies(word, n):
    return [{"kind": "company", "symbol": f"{word.upper()}{i}", "name": f"{word.title()}{'abcdefgh'[i]}x Industries", "title": f"{word.title()}{'abcdefgh'[i]}x Industries",
             "to": "/learn/x", "sub": "Opens its doc: X"} for i in range(n)]


def test_a_knowledge_page_named_for_the_word_is_not_buried_by_companies(monkeypatch):
    """The coordinator, 26 Dec 2026: with all 199 titles written and companies sharing the word (the live query returns at most 8), "sip", "nav"
    and "mutual fund" still show their K page in the first five: a K title that opens with exactly the query, up to its first ':' or ',', counts
    as exact. "ipo" opens no K title (the IPO page is a tree page), so its K pages come by synonym after the companies: third with up to 2
    companies named Ipo..., later beyond that."""
    from finlit.learn import api as learn_api, tree
    _all_k_published(monkeypatch)
    k_titles = {d["name"] for d in tree.knowledge_docs()}
    for q, n in (("sip", 8), ("nav", 8), ("mutual fund", 8), ("ipo", 0), ("ipo", 2)):
        titles = [r["title"] for r in learn_api.rank_docs(q, _companies(q.split()[0], n))]
        assert k_titles & set(titles[:5]), (q, n, titles[:5])
    assert learn_api.rank_docs("sip", _companies("sip", 8))[0]["title"] == "SIP, Lumpsum and Step-up SIP"
    assert learn_api.rank_docs("nav", _companies("nav", 8))[0]["title"] == "NAV, AUM and Expense Ratio"


def test_an_exact_name_or_synonym_still_opens_the_knowledge_centre_page(monkeypatch):
    from finlit.learn import api as learn_api
    _all_k_published(monkeypatch, {"K093": ["GMP", "grey market premium"]})
    assert learn_api.rank_docs("bankruptcy and insolvency", [])[0]["title"] == "Bankruptcy and Insolvency"
    assert learn_api.rank_docs("ipo allotment and basis of allotment", [])[0]["title"] == "IPO Allotment and Basis of Allotment"
    assert learn_api.rank_docs("grey market premium", [])[0]["title"] == "Grey Market Premium (GMP)"
    # a synonym B93 (an economy-level concept page) also lists goes to B93 first, the K page next: "ipo allotment"
    titles = [r["title"] for r in learn_api.rank_docs("ipo allotment", [])]
    assert titles[0].startswith("Shareholder events") and titles[1] == "IPO Allotment and Basis of Allotment"


def test_a_source_cited_without_its_address_never_shows_the_address():
    """no_link (the coordinator, 26 Dec 2026: some sources are cited in full without a link; the reason is printed, so it must not point readers to the material): the address
    stays in the file for checkers and appears nowhere in the built page; the audit wants a reason in words and the address nowhere else."""
    d = good()
    url = d["sources"][0]["url"] = "https://www.iima.ac.in/grey-market-study.pdf"
    d["sources"][0]["no_link"] = "FinLit follows SEBI's advisory of December 2026 on grey market premium material"
    assert not [e for e in run(d)[0] if e.startswith("no_link")]
    built = json.dumps(knowledge.to_pack(d), ensure_ascii=False)
    assert url not in built and "Not linked: FinLit follows SEBI&#x27;s advisory of December 2026 on grey market premium material." in built
    d["sources"][0]["no_link"] = "x"
    assert any(e.startswith("no_link") and "no reason" in e for e in run(d)[0])
    d["sources"][0]["no_link"] = "FinLit follows SEBI's advisory of December 2026 on grey market premium material"
    d["sections"][1]["body_html"] += f'<p>See {url}.</p>'
    assert any(e.startswith("no_link") and "elsewhere" in e for e in run(d)[0])


def test_a_rule_on_a_replaced_or_withdrawn_instrument_fails_unless_told_as_history():
    """The instrument register (the coordinator, 26 Dec 2026): each instrument is checked once; a rule resting on one marked replaced or
    withdrawn fails unless it is told as history; one not in the register, or not yet checked, is a warning."""
    from finlit.learn import knowledge as k
    d = good()
    url = d["sources"][0]["url"]
    rule = dict(d["rules"][0], source=d["sources"][0]["id"])
    d["rules"] = [rule]
    reg = {k.instrument_key(url): {"url": url, "status": "withdrawn", "now_carried_by": "Cir/IMD/DF/6/2012, Part C para 2"}}
    err, warn = k.instrument_faults(d, reg)
    assert err and "withdrawn" in err[0] and "Cir/IMD/DF/6/2012" in err[0]
    rule["history"] = True
    assert k.instrument_faults(d, reg) == ([], [])
    rule.pop("history")
    # consolidated (the coordinator, 26 Dec 2026): fine only if the rule names what carries it now; otherwise it fails like replaced
    reg[k.instrument_key(url)].update(status="consolidated", now_carried_by="SEBI (ICDR) Regulations, 2018", now_cite="ICDR Regulations, 2018|Regulations 2018")
    rule["instrument"] = "Old guideline, now ICDR Regulations, 2018, reg 32"
    assert k.instrument_faults(d, reg) == ([], [])
    rule["instrument"] = "Old guideline of 2009"
    rule["rule"] = "A rule that says nothing of what carries it now."
    err, _ = k.instrument_faults(d, reg)
    assert err and "consolidated" in err[0]
    reg[k.instrument_key(url)]["now_carried_by"] = ""
    assert k.instrument_faults(d, reg)[0]
    reg[k.instrument_key(url)]["status"] = ""
    err, warn = k.instrument_faults(d, reg)
    assert not err and "not yet checked" in warn[0]
    err, warn = k.instrument_faults(d, {})
    assert not err and "not in the instrument register" in warn[0]
    reg[k.instrument_key(url)]["status"] = "gone"
    assert "not one of" in k.instrument_faults(d, reg)[0][0]


def test_the_instrument_register_is_well_formed():
    from finlit.learn import knowledge as k
    reg = k.instruments()
    assert reg, "data/knowledge_instruments.csv is missing"
    for key, r in reg.items():
        assert key == k.instrument_key(r["url"]) and r["owner"] in ("KC-PLAN", "KC-1", "KC-2", "KC-3"), key
        st = (r.get("status") or "").strip()
        assert not st or st in k.INSTRUMENT_STATUS, (key, st)
        if st:
            assert r.get("evidence") and r.get("checked_by") and r.get("checked_on"), f"{key}: a status needs its evidence, checker and date"
        if st in ("amended", "consolidated", "replaced"):
            assert r.get("now_carried_by"), f"{key}: {st} names what carries it now"
        if st == "cant_tell":
            assert r.get("tried"), f"{key}: can't tell says what was tried"


# KC-2's check (27 Dec 2026, run17 part k): no Knowledge Centre synonym may change the first result of another page's own search words.
# "capital gains on mutual funds" (K068) had taken the plain "capital gains" from B36. It strips only the K synonyms (not K titles),
# passes no companies, sees only the K files in place (other pages' names and tool names were added for KC-2's K078 case), and covers the page finder, not the ranking of pieces.
PLAIN_QUERIES = ("capital gains", "gst council", "production linked incentive", "china gdp", "hormuz", "flexi cap", "nifty 50", "sensex",
                 "sip calculator", "stress lab")       # as in test_learn_640.test_the_doc_list_csv_is_the_packs_and_its_search_words_reach_search


def test_no_knowledge_synonym_takes_another_pages_own_search_words(monkeypatch):
    import csv
    from pathlib import Path
    from finlit.learn import api, tree
    data = Path(knowledge.__file__).parent / "data"
    qs = set(PLAIN_QUERIES)
    for f in ("concept_docs.csv", "doc_list_non_tree.csv"):
        for r in csv.DictReader(open(data / f, encoding="utf-8")):
            qs |= {w.strip() for w in (r.get("synonyms") or "").split(";") if w.strip()}
    for d in tree.phase1():        # every other page's own name and synonyms; a tool's name also without "calculator" ("sharpe ratio")
        if d["family"] == "K":
            continue
        name = " ".join((d.get("name") or "").lower().split())
        qs |= {name, name.removesuffix(" calculator")} | {w.strip() for w in (d.get("synonyms") or []) if w.strip()}
    qs.discard("")
    real = api._syn()
    k_slugs = {d["slug"] for d in tree.doc_list() if d["family"] == "K"}
    first = lambda q: [h["to"] for h in api.rank_docs(q, [])[:1]]
    now = {q: first(q) for q in qs}
    monkeypatch.setattr(api, "_syn", lambda: {s: ([] if s in k_slugs else w) for s, w in real.items()})
    taken = [(q, first(q), now[q]) for q in sorted(qs) if now[q] != first(q)]
    assert not taken, f"a K synonym changes the first result (query, without K synonyms, with them): {taken}"


def test_a_printed_terms_list_must_match_the_glossary():
    """KC-2 (27 Dec 2026): K081's printed terms list kept an old definition after only 'glossary' was changed, and the audit passed."""
    d = good()
    d["glossary"] = {"Turnover": "The lower of purchases and sales, over average assets."}
    faq = next(s for s in d["sections"] if s["key"] == "faq")
    base = faq["body_html"]
    faq["body_html"] = base + "<h3>Terms</h3><ul><li><b>Turnover:</b> the lower of purchases and sales, over average assets</li></ul>"
    assert not knowledge.glossary_faults(d)
    faq["body_html"] = base + "<h3>Terms</h3><ul><li><b>Turnover:</b> how much of the portfolio was replaced in a year.</li></ul>"
    assert any("reads differently" in e for e in knowledge.glossary_faults(d))
    assert any(e.startswith("glossary:") for e in knowledge.audit(d)[0])
    faq["body_html"] = base + "<h3>Terms</h3><ul><li><b>Churn:</b> trading.</li></ul>"
    got = knowledge.glossary_faults(d)
    assert any("not in the printed terms list" in e for e in got) and any("not in 'glossary'" in e for e in got)
    faq["body_html"] = base
    assert not knowledge.glossary_faults(d)   # no printed list: not checked


def test_a_case_title_naming_a_private_person_fails():
    """The coordinator (27 Dec 2026): a title that names a private person, or a company named after a living person, fails; one whose parties
    are institutions or listed companies, or are described in lower case, passes."""
    d = good()
    d["facts"] = [{"id": "fx", "text": "The order of 12 February 2021 in Franklin Templeton Trustee Services v. Amruta Garg held that consent means a majority."}]
    assert any("Amruta Garg" in e for e in knowledge.case_title_faults(d))
    assert any(e.startswith("case_title:") for e in knowledge.audit(d)[0])
    d["facts"] = [{"id": "fx", "text": "Special Case (SEBI) No. 1376 of 2026, SEBI v. Avadhut Sathe Trading Academy Pvt. Ltd. & Anr."}]
    assert any("Avadhut Sathe Trading Academy" in e for e in knowledge.case_title_faults(d))
    d["facts"] = [{"id": "fx", "text": "Special Case (SEBI) No. 1376 of 2026, SEBI v. a trading academy company and another."},
                  {"id": "fy", "text": "Appeals 68 and 69 of 2007, NSDL and CDSL v. SEBI; Civil Appeal Nos. 498-501 of 2021, the appeals of the trustee company."},
                  {"id": "fz", "text": "Ten years after a delisting under Chapter V. Exceptions apply; main board versus SME IPOs."}]
    assert not knowledge.case_title_faults(d)


def test_a_link_to_a_source_that_is_not_listed_fails():
    """A table cell left linking to #src-gone after that source was taken out fails the audit (KC-1, 27 Dec 2026)."""
    d = good()
    assert not errors_with(d, "source_link")
    d["sections"][1]["body_html"] += '<p>The rate <a href="#src-gone">source</a>, and the rule <a href="#src-s1">source</a>.</p>'
    assert errors_with(d, "source_link") == ["source_link: a link to #src-gone names no listed source"]
