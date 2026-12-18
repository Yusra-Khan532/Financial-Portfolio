"""Plan F3: the company brief filled from the documents' own sentences, no outside model. Every line must pass validate() and check() as the model's do."""
from finlit.company_brief import core as B
from finlit.company_brief import local as L

AR = ("Acme Industries Limited is engaged in the manufacture of specialty chemicals and packaging films at Dahej and Silvassa. "
      "We manufacture over 200 grades of chemicals for customers in 40 countries across the world.")
SEG = ("The Specialty Chemicals segment makes intermediates for the pharmaceutical and agrochemical industries in India. "
       "The Specialty Chemicals segment grew revenue by 12% to Rs 3,000 crore during the year under review.")
RES = "Acme Industries reported revenue of Rs 4,820 crore for the quarter ended 30 September 2026, up 9% from a year earlier."
DOCS = [{"key": "RES20261030", "kind": "results", "date": "2026-10-30", "title": "Results"},
        {"key": "AR", "kind": "annual_report", "date": None, "title": "Annual report"}]
PAGES = {"AR": [AR, SEG], "RES20261030": [RES]}


def test_brief_lines_come_from_the_documents_and_pass_the_checks():
    b = L.brief("Acme Industries", "ACME", DOCS, PAGES, "2026-12-18")
    assert b["template"] == B.TEMPLATE_VERSION
    assert b["about"] and b["about"][0]["text"].startswith("Acme Industries Limited is engaged")
    assert [s["name"] for s in b["segments"]] == ["Specialty Chemicals"]
    assert b["segments"][0]["points"] and "3,000" in b["segments"][0]["points"][0]["text"]
    assert b["recent"][0]["date"] == "2026-10-30" and "4,820" in b["recent"][0]["text"]
    assert not b["key_figures"] and b["gaps"]                    # never guessed: said plainly
    assert B.validate(b) == []
    chk = B.check(b, PAGES)
    assert not chk.get("failed"), chk


def test_advice_sentences_are_never_used_and_empty_documents_say_so():
    pages = {"AR": ["Acme Industries Limited is engaged in chemicals; analysts call it a strong buy for long term investors today."]}
    b = L.brief("Acme", "ACME", DOCS[1:], pages, "2026-12-18")
    assert b["about"] == []
    assert any("No sentence describing the business" in g for g in b["gaps"])


def test_parts_only_and_switch():
    b = L.brief("Acme Industries", "ACME", DOCS, PAGES, "2026-12-18", parts=["recent"])
    assert "recent" in b and "about" not in b
    assert L.mode({"BRIEF_MODE": "local"}) == "local" and L.mode({}) == "outside"
    assert L.LocalProvider().configured and L.LocalProvider.model == "local-brief-1"
