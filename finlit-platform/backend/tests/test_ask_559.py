"""Task #559 (the 6 Dec FinLit vs Multibagg head-to-head, prompt S10 turn 1): asked "Give Bajaj Finance's Q2 FY27 Stage 1, Stage 2 and Stage 3
assets and ECL provisions, with coverage ratios", FinLit AI said the filing does not give them; one turn later it found the full table on the Q2 FY27
investor presentation, p.56. "Keyword page selection dropped the page the first time."

What should happen: "before saying a figure is not disclosed, search every page of the presentation, results filing and transcript for the key
terms (e.g. "Stage 1", "ECL", "coverage") and read the matching pages." (ask/pages.py: key_terms, term_pages, key_pages; read_company_document;
service.SYSTEM.)"""
from finlit.ask import pages as P, service
from test_ask_pages import Gw, load, run, tiny_pdf

S10 = "Give Bajaj Finance's Q2 FY27 Stage 1, Stage 2 and Stage 3 assets and ECL provisions, with coverage ratios"
# A 60-page deck like Bajaj Finance's: the name and the quarter on every page, the bank measures on a few, the staging table on page 56.
DECK = [f"Bajaj Finance Limited | Q2 FY27 investor presentation | page {i + 1}. AUM, customer franchise, disbursements and deposits grew." for i in range(60)]
DECK[9] = "Bajaj Finance Limited Q2 FY27 Asset quality: GNPA 1.24% NNPA 0.60% provision coverage 52%; credit cost 2.1%; Bajaj Finance Bajaj Finance"
DECK[20] = "Bajaj Finance Limited Q2 FY27 Profit and loss: NIM 9.8%, net interest income, opex, cost to income, PAT; Bajaj Finance Q2 FY27 Q2 FY27"
DECK[55] = ("Bajaj Finance Limited Q2 FY27 Expected credit loss (ECL) and staging\n"
            "Stage 1 assets Rs 3,82,410 crore; ECL Rs 2,141 crore; coverage 0.56%\n"
            "Stage 2 assets Rs 9,812 crore; ECL Rs 1,207 crore; coverage 12.3%\n"
            "Stage 3 assets Rs 4,915 crore; ECL Rs 2,604 crore; coverage 53.0%")


def test_the_key_terms_are_the_ones_few_pages_name_not_the_company_or_the_quarter():
    keys = P.key_terms(DECK, S10 + " " + P.BANK_TERMS)                 # a bank-like company: the pre-fetch adds its measures to the question
    said = [s for s, _ in keys]
    assert {"stage 1", "ecl", "coverage"} <= set(said)
    assert not {"bajaj", "finance", "q2", "fy27", "deposits", "advances"} & set(said)
    where = P.term_pages(DECK, keys)
    assert where["stage 1"] == [56] and where["ecl"] == [56] and where["coverage"] == [10, 56]      # every page searched
    assert P.key_pages(DECK, keys)[0] == 55                                                     # the staging table's page comes first


def test_a_question_with_no_rare_word_has_no_key_terms():
    assert P.key_terms(DECK, "What does Bajaj Finance's Q2 FY27 presentation say?") == []


async def test_the_presentation_read_for_s10_has_page_56_and_says_where_each_term_is(monkeypatch):
    P._texts.clear()

    class FakeFetcher:
        def __init__(self, **kw):
            pass

        async def pdf(self, url, cap=None):
            return tiny_pdf(DECK)

        async def aclose(self):
            pass
    monkeypatch.setattr("finlit.earnings.transcripts.Fetcher", FakeFetcher)
    gw = Gw({"/api/feed": load("feed_reliance_documents.json")})
    r, out = await run(gw, "read_company_document", {"symbol": "RELIANCE", "document": "investor_presentation",
                                                     "question": S10 + " " + P.BANK_TERMS})        # the bank lens, as for an NBFC
    assert not r["error"]
    d = out["data"]
    page56 = next(p["text"] for p in d["text"] if p["page"] == 56)
    assert "Stage 3 assets Rs 4,915 crore; ECL Rs 2,604 crore; coverage 53.0%" in page56 and "Stage 1 assets Rs 3,82,410 crore" in page56
    assert d["termsOnPages"]["ecl"] == [56] and d["termsOnPages"]["stage 1"] == [56]
    assert sum(len(p["text"]) for p in d["text"]) <= 9000 + 50
    assert any("Never say the document does not give a figure while a page listed there names it" in n for n in out["notes"])


def test_the_instructions_say_read_the_three_documents_before_not_disclosed():
    assert "Before saying a company's document does not give a figure, read the investor presentation, the results filing and the call transcript" in service.SYSTEM
    assert "termsOnPages" in service.SYSTEM
