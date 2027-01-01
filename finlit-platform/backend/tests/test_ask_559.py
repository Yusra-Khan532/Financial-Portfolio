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


# ------------------------------------------------------------------------------------------------------------------ "not disclosed" is checked
import json  # noqa: E402

from finlit.ask import api as ask_api, disclosed  # noqa: E402
from test_ask import FakeClient, ask, enable, pg  # noqa: E402,F401
from test_auth import anon, app, signed_in  # noqa: E402,F401
from test_integration import ingested, make_settings, store  # noqa: E402,F401

NOT_GIVEN = "Bajaj Finance's Q2 FY27 results filing does not give Stage 1, Stage 2 and Stage 3 assets or ECL provisions."
RIGHT = "From the Q2 FY27 investor presentation (p.56): Stage 1 assets Rs 3,82,410 crore, ECL Rs 2,141 crore, coverage 0.56%; Stage 3 coverage 53.0%."
PAGE56 = DECK[55]


def fake_documents(monkeypatch, seen, terms=True):
    real = ask_api.tools.run

    async def run(gw, name, args):
        if name != "read_company_document":
            return await real(gw, name, args)
        seen.append(args)
        pres = args.get("document") == "investor_presentation" and terms
        data = {"symbol": args["symbol"], "document": args.get("document"), "title": "Investor presentation Q2 FY27", "filed": "2026-10-28",
                "link": "https://nsearchives.nseindia.com/bajfinance_ip.pdf", "pages": 60,
                "text": [{"page": 56, "text": PAGE56}] if pres else [], "termsOnPages": {"stage 1": [56], "ecl": [56]} if pres else {}}
        return {"text": json.dumps({"tool": name, "data": data}), "error": False}
    monkeypatch.setattr(ask_api.tools, "run", run)


def turns(*texts):
    return [{"tools": [("read_company_document", {"symbol": "BAJFINANCE", "document": "results_filing", "question": S10})]},
            *({"text": [t]} for t in texts)]


def test_answers_that_say_a_figure_is_not_given_are_found_and_figures_are_not():
    for t in (NOT_GIVEN, "The stage-wise ECL is not disclosed.", "I could not find the staging table.", "No breakdown is given for Stage 2."):
        assert disclosed.says_not_given(t), t
    for t in (RIGHT, "Revenue grew 12%, not including other income.", "GNPA was 1.24% in Q2 FY27."):
        assert not disclosed.says_not_given(t), t


@pg
async def test_a_not_disclosed_answer_is_checked_against_the_three_documents_and_rewritten_from_page_56(app, monkeypatch):
    seen = []
    fake_documents(monkeypatch, seen)
    client = FakeClient(turns(NOT_GIVEN, RIGHT))
    enable(app, client)
    m = await signed_in(app, "d559a@example.com", plan="gold")
    _, ev = await ask(m, S10)
    assert sorted(a["document"] for a in seen if a.get("max_chars") == disclosed.CHECK_CHARS) == sorted(disclosed.DOCS)      # every page of all three searched
    retry = client.calls[2]["messages"]
    assert retry[-2] == {"role": "assistant", "content": NOT_GIVEN}
    assert "\"stage 1\" on page 56" in retry[-1]["content"] and "Stage 3 assets Rs 4,915 crore" in retry[-1]["content"]
    assert ("status", {"text": "Searching every page of the company's documents"}) in ev and ("replace", {"text": RIGHT}) in ev and ev[-1][0] == "done"
    assert (await m.get("/api/ask/quota")).json()["used"] == 1


@pg
async def test_when_no_document_names_the_terms_the_answer_says_it_could_not_find_them(app, monkeypatch):
    fake_documents(monkeypatch, [], terms=False)
    client = FakeClient(turns(NOT_GIVEN))
    enable(app, client)
    m = await signed_in(app, "d559b@example.com", plan="gold")
    _, ev = await ask(m, S10)
    # task #961, fix 2: no answer says a document lacks a figure; the exact line and the documents read take its place, with no further model call
    shown = [d["text"] for e, d in ev if e == "replace"][-1]
    assert len(client.calls) == 2 and ev[-1][0] == "done" and "does not give" not in shown
    assert shown.startswith("Stage 1, Stage 2 and Stage 3 assets or ECL provisions: I could not find this in the documents I read.")
    assert "Documents read:\n- " in shown and "filed 28 Oct 2026" in shown


@pg
async def test_with_no_time_for_a_rewrite_the_pages_that_name_the_terms_go_under_the_answer(app, monkeypatch):
    monkeypatch.setattr(ask_api, "REWRITE_BY", 30.0)            # time to read the three documents, not to write the answer again
    fake_documents(monkeypatch, [])
    client = FakeClient(turns(NOT_GIVEN))
    enable(app, client)
    m = await signed_in(app, "d559c@example.com", plan="gold")
    _, ev = await ask(m, S10)
    shown = [d["text"] for e, d in ev if e == "replace"][-1]
    assert len(client.calls) == 2 and "does not give" not in shown and "I could not find this in the documents I read." in shown and "Also see the investor presentation" in shown and "\"ecl\" on page 56" in shown


@pg
async def test_an_answer_with_the_figures_reads_nothing_more(app, monkeypatch):
    seen = []
    fake_documents(monkeypatch, seen)
    client = FakeClient(turns(RIGHT))
    enable(app, client)
    m = await signed_in(app, "d559d@example.com", plan="gold")
    await ask(m, S10)
    assert len(client.calls) == 2 and disclosed.CHECK_CHARS not in [a.get("max_chars") for a in seen]      # no check reads
