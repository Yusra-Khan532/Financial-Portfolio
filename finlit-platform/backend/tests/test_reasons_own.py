"""ask/reasons (ANSWER-FORMAT's request, 27 Dec 2026; OWN-AI): the company's own stated reasons for a quarter's change, whole sentences word for
word, management's only, with document, filed date, page, link and speaker. An invented company, Kestrel Forge (KESTREL). No database."""

from __future__ import annotations

import asyncio
from datetime import date

from finlit.ask import reasons as R

QE = date(2026, 9, 30)
RES = "https://www.bseindia.com/kestrel/results-q2fy27.pdf"
CALL = "https://www.bseindia.com/kestrel/call-q2fy27.pdf"

RESULTS_PAGE = ("Kestrel Forge Ltd\nNotes to the results\n"
                "Revenue from operations rose 14% in the quarter, driven by higher axle volumes from the railways and better realisations.\n"
                "Other expenses rose 9%, mainly due to higher freight and power and fuel costs during the quarter. "
                "We expect margins to improve in the coming quarters as new capacity comes on stream.\n"
                "EBITDA margin fell to 12.4% in FY24 due to a one-time provision for the closure of the Pune plant.\n"
                "Buy the stock now, target 900, as revenue grew due to strong orders from the railways this quarter.")
CALL_PAGE_1 = "Kestrel Forge Ltd Q2 FY27 earnings call\nManagement\nAsha Rao - Managing Director\nVikram Iyer - Chief Financial Officer\nModerator: Ladies and gentlemen"
CALL_PAGE_5 = ("Rohit Mehta - Alpha Securities: Your margins fell this quarter, was that due to higher steel costs in the September quarter?\n"
               "Vikram Iyer: Yes. EBITDA margin fell 110 basis points in the quarter due to higher steel prices that we could not pass on in full.\n"
               "Moderator: The next question is from Neha Shah of Beta Capital.\n"
               "Neha Shah: Your revenue grew strongly due to export orders this quarter, which I think is because of the new European customer.\n"
               "Asha Rao - Managing Director: Export revenue doubled this quarter on the back of the first shipments to our European customer.")


def rows():
    return [{"link": RES, "kind": "Results filing", "filed": "2026-11-05", "page": 3, "text": RESULTS_PAGE},
            {"link": CALL, "kind": "Call transcript", "filed": "2026-11-08", "page": 1, "text": CALL_PAGE_1},
            {"link": CALL, "kind": "Call transcript", "filed": "2026-11-08", "page": 5, "text": CALL_PAGE_5}]


FIRSTS = {CALL: CALL_PAGE_1}


def test_the_reasons_are_whole_sentences_word_for_word_with_their_source_best_first():
    got = R.pick(rows(), QE, ["sales", "costs", "operating profit"], FIRSTS)
    assert len(got) <= R.MOST
    texts = [g["text"] for g in got]
    assert "Revenue from operations rose 14% in the quarter, driven by higher axle volumes from the railways and better realisations." in texts
    assert "Other expenses rose 9%, mainly due to higher freight and power and fuel costs during the quarter." in texts
    first = got[0]
    assert first["kind"] == "Results filing" and first["filed"] == "2026-11-05" and first["page"] == 3 and first["link"] == RES
    for g in got:
        assert g["text"] in " ".join((RESULTS_PAGE + "\n" + CALL_PAGE_5).split())       # word for word as on the page
        assert R.MIN_WORDS <= len(g["text"].split()) <= R.MAX_WORDS and g["link"].startswith("https://")


def test_management_is_quoted_with_its_speaker_and_an_analyst_or_the_moderator_never():
    got = R.pick(rows(), QE, ["operating profit", "sales"], FIRSTS)
    spoken = {g["text"]: g.get("speaker") for g in got if g["kind"] == "Call transcript"}
    assert spoken.get("EBITDA margin fell 110 basis points in the quarter due to higher steel prices that we could not pass on in full.") == "Vikram Iyer"
    assert spoken.get("Export revenue doubled this quarter on the back of the first shipments to our European customer.") == "Asha Rao, Managing Director"
    alltext = " ".join(g["text"] for g in R.pick(rows(), QE, list(R.TOPICS), FIRSTS))
    assert "European customer, which I think" not in alltext and "Your revenue grew strongly" not in alltext and "steel costs in the September" not in alltext


def test_guidance_an_earlier_year_and_a_trading_call_are_left_out():
    alltext = " ".join(g["text"] for g in R.pick(rows(), QE, list(R.TOPICS), FIRSTS))
    assert "We expect margins" not in alltext and "FY24" not in alltext and "target 900" not in alltext


def test_a_document_outside_the_100_days_or_without_an_https_link_is_not_read():
    late = [dict(r, filed="2027-01-20") for r in rows()]
    assert R.pick(late, QE, ["sales"], FIRSTS) == []
    plain = [dict(r, link=r["link"].replace("https://", "http://")) for r in rows()]
    assert R.pick(plain, QE, ["sales"], FIRSTS) == []
    early = [dict(r, filed="2026-09-29") for r in rows()]
    assert R.pick(early, QE, ["sales"], FIRSTS) == []


def test_a_transcript_page_with_no_speaker_label_gives_nothing():
    page = [{"link": CALL, "kind": "Call transcript", "filed": "2026-11-08", "page": 6,
             "text": "Revenue rose 14% in the quarter, driven by higher axle volumes from the railways."}]
    assert R.pick(page, QE, ["sales"], FIRSTS) == []


def test_periods_and_management_lists_are_read():
    assert R.quarter_labels(QE) == (2, 2027, 2026) and R.quarter_labels(date(2027, 3, 31)) == (4, 2027, 2027)
    assert R.about_this_quarter("Sales rose in Q2FY27 due to volumes.", QE) and not R.about_this_quarter("Sales rose in FY24 due to volumes.", QE)
    assert R.about_this_quarter("Sales rose 9% over Q2 FY26 due to volumes in Q2 FY27.", QE)
    assert R.management(CALL_PAGE_1) == ["asha rao", "vikram iyer"]
    assert R.sentences("Rs. 500 crore came in. Mr. A. Rao said so.\nIt  rose.") == ["Rs. 500 crore came in.", "Mr. A. Rao said so.", "It rose."]


def test_reasons_reads_one_company_s_quarter_and_never_raises():
    class Conn:
        def __init__(self, out):
            self.out, self.args = out, None

        async def fetch(self, sql, *args):
            self.args = args
            return self.out

    class Pool:
        def __init__(self, out):
            self.conn = Conn(out)

        def acquire(self):
            pool = self

            class Ctx:
                async def __aenter__(self):
                    return pool.conn

                async def __aexit__(self, *a):
                    return False
            return Ctx()

    parts = [{"link": RES, "kind": "Results filing", "filed": date(2026, 11, 5), "page": 3, "part": 1, "text": RESULTS_PAGE.split("\n", 3)[3]},
             {"link": RES, "kind": "Results filing", "filed": date(2026, 11, 5), "page": 3, "part": 0, "text": RESULTS_PAGE.split("\n", 3)[2]}]
    pool = Pool(sorted(parts, key=lambda x: x["part"]))
    got = asyncio.run(R.reasons(pool, "kestrel", "2026-09-30", ["sales", "costs"]))
    assert got[0]["text"].startswith("Revenue from operations rose 14%") and pool.conn.args[0] == "KESTREL"
    assert pool.conn.args[1:3] == (date(2026, 9, 30), date(2027, 1, 8))

    class Broken:
        def acquire(self):
            raise RuntimeError("down")

    assert asyncio.run(R.reasons(Broken(), "KESTREL", "2026-09-30", ["sales"])) == []
    assert asyncio.run(R.reasons(None, "KESTREL", "2026-09-30", ["sales"])) == []
