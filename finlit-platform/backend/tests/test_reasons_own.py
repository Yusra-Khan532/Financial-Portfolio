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
               "Vikram Iyer: Yes. EBITDA margin fell 110 basis points in the quarter due to higher steel prices, which were only partly passed on.\n"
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
    assert spoken.get("EBITDA margin fell 110 basis points in the quarter due to higher steel prices, which were only partly passed on.") == "Vikram Iyer"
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
    assert pool.conn.args[1:3] == (date(2026, 9, 30), date(2027, 1, 8)) and pool.conn.args[4] == R.ROWS and "LIMIT $5" in R.SQL

    class Broken:
        def acquire(self):
            raise RuntimeError("down")

    assert asyncio.run(R.reasons(Broken(), "KESTREL", "2026-09-30", ["sales"])) == []
    assert asyncio.run(R.reasons(None, "KESTREL", "2026-09-30", ["sales"])) == []


# ---------------------------------------------------------------- the coordinator's review of 27 Dec 2026: fail closed, a pair for each rule
# Layouts copied from public transcripts' first pages and notes to results, every name changed (Kestrel Forge, KESTREL).

ONE_LINE_FIRST = ("Kestrel Forge Limited\nQ2 FY27 Earnings Conference Call\nNovember 08, 2026\n"
                  "MANAGEMENT: MR. ASHOK RAO – CHIEF FINANCIAL OFFICER – KESTREL FORGE LIMITED\n"
                  "MS. MEERA NAIR – HEAD, INVESTOR RELATIONS – KESTREL FORGE LIMITED\n"
                  "MODERATOR: MR. KUNAL DESAI – UBC SECURITIES")
TABLE_FIRST = ("Kestrel Forge Limited Q2 FY27 Earnings Conference Call\nManagement Participants:\nMr. Ashok Rao, Chief Financial Officer\n"
               "Ms. Meera Nair, Head - Investor Relations\nAnalysts:\nMr. Rohit Mehta, Alpha Securities\nMs. Neha Shah, Beta Capital")


def _call(page_text, first=ONE_LINE_FIRST, company="Kestrel Forge Ltd", topics=("sales", "costs", "operating profit", "bad loans")):
    rows = [{"link": CALL, "kind": "Call transcript", "filed": "2026-11-08", "page": 6, "text": page_text}]
    return R.pick(rows, QE, list(topics), {CALL: first}, company)


def _res(sentence, company="Kestrel Forge Ltd", topics=("sales", "costs", "operating profit", "other income", "bad loans")):
    rows = [{"link": RES, "kind": "Results filing", "filed": "2026-11-05", "page": 4, "text": sentence}]
    return [g["text"] for g in R.pick(rows, QE, list(topics), {}, company)]


REASON = "Revenue rose 12% year on year in the quarter, driven by higher axle volumes from the railways."


def test_1_the_one_line_management_heading_keeps_its_first_name_and_titles_are_stripped_on_both_sides():
    assert R.management(ONE_LINE_FIRST) == ["ashok rao", "meera nair"]
    assert R.people(ONE_LINE_FIRST)[1] == ["kunal desai"]
    assert R.people(TABLE_FIRST) == (["ashok rao", "meera nair"], ["rohit mehta", "neha shah"])
    got = _call("Mr. Ashok Rao: " + REASON)                   # "Mr. A B:" as a label
    assert [g["text"] for g in got] == [REASON] and got[0]["speaker"] == "Ashok Rao"
    assert [g["text"] for g in _call("ASHOK RAO: " + REASON)] == [REASON]
    assert [g["text"] for g in _call("Ashok Rao: " + REASON, first=TABLE_FIRST)] == [REASON]


def test_2_a_designation_counts_only_without_a_list_and_without_another_firm():
    assert _call("Kunal Desai - Director, UBC Securities: " + REASON) == []          # listed as moderator
    assert _call("Rohit Mehta - Director, UBC Securities: " + REASON) == []          # not on the management list
    assert _call("Rohit Mehta: " + REASON, first=TABLE_FIRST) == []                   # listed under Analysts
    nolist = "Kestrel Forge Limited Q2 FY27 Earnings Conference Call"
    assert _call("Rohit Mehta - Director, UBC Securities: " + REASON, first=nolist) == []
    assert [g["text"] for g in _call("Ashok Rao - Chief Financial Officer: " + REASON, first=nolist)] == [REASON]
    assert [g["text"] for g in _call("Ashok Rao - Chief Financial Officer, Kestrel Forge: " + REASON, first=nolist)] == [REASON]
    assert _call("Ashok: " + REASON) != [] and _call("Kunal: " + REASON) == []       # a first name alone: only one listed manager's


def test_3_this_quarter_means_this_quarter():
    for wrong in ("In Q1, revenue rose 8% driven by higher axle volumes from the railways.",
                  "Last quarter revenue rose 8%, driven by higher axle volumes from the railways.",
                  "In the previous year revenue rose 8%, driven by higher axle volumes from the railways.",
                  "For the half year ended September 30, 2026, revenue rose 8% driven by higher axle volumes.",
                  "In H1 FY27 revenue rose 8%, driven by higher axle volumes from the railways and exports.",
                  "For the nine months, revenue rose 8%, driven by higher axle volumes from the railways.",
                  "For the full year FY26 revenue rose 8%, driven by higher axle volumes from the railways.",
                  "EBITDA margin was under pressure in the second half due to higher steel prices and freight.",
                  "In Q2 revenue rose 12%, driven by higher axle volumes from the railways and exports."):   # Q2 with no year: not named
        assert _res(wrong) == [], wrong
    for right in (REASON,
                  "Revenue rose 12% over Q2 FY26, driven by higher axle volumes from the railways.",
                  "Revenue rose 3% sequentially, driven by higher axle volumes from the railways this quarter."):
        assert _res(right) == [right], right


def test_4_the_industry_the_market_peers_or_another_firm_are_never_the_company_s_reason():
    for wrong in ("The passenger vehicle industry's sales grew 9% in the quarter, driven by festive demand and new launches.",
                  "Market demand for axles rose sharply in the quarter, driven by the overall market recovering from the monsoon.",
                  "Peers saw margins fall in the quarter due to higher steel prices and weak export demand in Europe.",
                  "Bharat Axles Ltd reported margin compression in the quarter due to higher steel prices and weak demand.",
                  "Our subsidiary's revenue rose 20% in the quarter, driven by new export orders from Europe and the US."):
        assert _res(wrong) == [], wrong
    rows = [{"link": RES, "kind": "Results filing", "filed": "2026-11-05", "page": 4,
             "text": "Revenue of the Rail Components segment rose 18% in the quarter, driven by higher wagon orders from the railways."}]
    got = R.pick(rows, QE, ["sales"], {}, "Kestrel Forge Ltd")
    assert len(got) == 1 and got[0]["scope"] == "Rail Components segment"
    assert R.pick([dict(rows[0], text=REASON)], QE, ["sales"], {}, "Kestrel Forge Ltd")[0]["scope"] == "company"
    assert _res("Kestrel Forge's revenue rose 12% in the quarter, driven by higher axle volumes from the railways.") != []


def test_5_policy_lines_negated_causes_and_conditions_are_not_reasons():
    for wrong in ("Revenue from operations is recognised net of discounts due to the change in the contract terms with the railways.",
                  "Figures of the previous quarter have been regrouped due to the merger of the Pune unit with the company.",
                  "The rise in other expenses was not due to freight, but to a one-time repair at the Pune plant this quarter.",
                  "If steel prices stay high, margins could fall due to the lag in passing on costs to customers.",
                  "Margins may have fallen in the quarter due to higher steel prices that were only partly passed on.",
                  "EBITDA margin was under pressure in the second half due to higher steel prices and freight costs."):
        assert _res(wrong) == [], wrong
    assert _res("Other expenses rose 9% in the quarter, mainly due to higher freight and power and fuel costs.") != []


def test_6_the_direction_and_the_comparison_are_returned():
    def one(s):
        got = R.pick([{"link": RES, "kind": "Results filing", "filed": "2026-11-05", "page": 4, "text": s}], QE,
                     ["sales", "operating profit", "costs"], {}, "Kestrel Forge Ltd")
        return (got[0].get("direction", "not told"), got[0].get("against", "not told")) if got else None
    assert one(REASON) == ("up", "year")
    assert one("EBITDA margin fell 110 basis points sequentially due to higher steel prices that were only partly passed on.") == ("down", "quarter")
    assert one("EBITDA margin was 12.4% in the quarter, due to higher steel prices that were only partly passed on.") is None   # no direction
    plain = R.pick([{"link": RES, "kind": "Results filing", "filed": "2026-11-05", "page": 4,
                     "text": "Other expenses rose 9% in the quarter, mainly due to higher freight costs and lower plant utilisation."}], QE,
                   ["costs"], {}, "Kestrel Forge Ltd")[0]
    assert plain["direction"] == "up" and "against" not in plain and plain["scope"] == "company"
    assert one("Other expenses rose 9% in the quarter, mainly due to higher freight costs and lower plant utilisation.") == ("up", "not told")
    assert one("Revenue fell 4% over Q2 FY26 due to lower export volumes to Europe after the plant shutdown.") == ("down", "year")


def test_the_measure_named_first_is_the_topic_annual_as_a_word_is_no_period_and_a_named_quarter_is_compared_rightly():
    def one(s):
        got = R.pick([{"link": RES, "kind": "Results filing", "filed": "2026-11-05", "page": 4, "text": s}], QE, list(R.TOPICS), {},
                     "Kestrel Forge Ltd")
        return (got[0]["topic"], got[0].get("direction", "not told"), got[0].get("against", "not told")) if got else None
    assert one("Raw material costs fell as a share of sales due to softer steel prices during the quarter.") == ("costs", "down", "not told")
    assert one("Employee benefit expenses rose 11% in the quarter due to annual wage increments effective July.") == ("costs", "up", "not told")
    assert one("Provisions fell 20% from Q1 FY27 due to lower slippages in the agricultural book.") == ("bad loans", "down", "quarter")
    assert one("Provisions fell 20% from Q2 FY26 due to lower slippages in the agricultural book.") == ("bad loans", "down", "year")


def test_a_call_with_initials_and_a_shri_title_reads_its_managers_and_no_one_else():
    first = ("KESTREL FORGE LIMITED\nMANAGEMENT: SHRI V. K. MENON – MANAGING DIRECTOR AND CEO – KESTREL FORGE LIMITED\n"
             "MR. ASHOK RAO – GROUP CFO\nMODERATOR: MS. PRIYA DAS – ZETA CAPITAL MARKETS")
    assert R.people(first) == (["v k menon", "ashok rao"], ["priya das"])
    line = "Volumes grew 14% in the quarter, led by strong demand from the railways and metro projects."
    assert [g.get("speaker") for g in _call("V. K. Menon: " + line, first=first)] == ["V. K. Menon"]
    for other in ("Priya Das: ", "Moderator: ", "Sanjay Gupta: ", "Participant: ", "Ashok Rao: Sure.\nSanjay Gupta - Theta Research: "):
        assert _call(other + line, first=first) == [], other


# ---------------------------------------------------------------- the coordinator's second review (27 Dec 2026): the positive rule

def test_a_a_sentence_comes_out_only_naming_this_quarter_or_its_comparison_and_a_direction():
    for wrong in ("Revenue rose 14% on a trailing twelve months basis, driven by higher axle volumes from the railways.",
                  "Revenue rose 40% over the last three years, driven by higher axle volumes from the railways.",
                  "Revenue has risen steadily since April, driven by higher axle volumes from the railways.",
                  "On a pro forma basis revenue rose 14% in the quarter, driven by the merger with the Pune unit.",
                  "The provision for warranty is estimated based on past claims and rose due to higher volumes this quarter.",
                  "We draw attention to the note on provisions, which rose in the quarter due to a tax demand.",
                  "Other expenses include ₹14 crore of one-time costs due to the closure of the Pune plant.",
                  "Domestic passenger vehicle demand in the country rose 8% in the quarter, driven by festive buying.",
                  "Tractor demand rose 12% in the quarter, driven by a good monsoon and higher crop prices."):
        assert _res(wrong) == [], wrong
    for right in ("Revenue rose 14% in the quarter ended September 30, 2026, driven by higher axle volumes from the railways.",
                  "Revenue for Q2 FY27 rose 14%, driven by higher axle volumes from the railways and exports.",
                  "Volumes grew 14% during the quarter, led by strong demand from the railways and metro projects."):
        assert _res(right) == [right], right


def test_as_against_an_amount_in_a_period_is_a_comparison():
    s = "Revenue from operations increased to ₹1,240 crore as against ₹860 crore in Q2 FY26 mainly due to higher export volumes."
    got = R.pick([{"link": RES, "kind": "Results filing", "filed": "2026-11-05", "page": 4, "text": s}], QE, ["sales"], {}, "Kestrel Forge Ltd")
    assert [g["text"] for g in got] == [s] and got[0]["direction"] == "up" and got[0]["against"] == "year"


def test_c_scope_is_the_segment_s_own_name_or_nothing_comes_out():
    def scope(s):
        got = R.pick([{"link": RES, "kind": "Results filing", "filed": "2026-11-05", "page": 4, "text": s}], QE, ["sales"], {}, "Kestrel Forge Ltd")
        return got[0]["scope"] if got else None
    assert scope("Revenue Pipes segment sales rose 11% in the quarter, driven by higher water infrastructure orders.") == "Pipes segment"
    assert scope("Sales of the Consumer Care business rose 9% in the quarter, driven by higher rural volumes.") == "Consumer Care business"
    assert scope("Revenue grew 22% in the quarter, led by the acquired business and higher volumes from the railways.") is None
    assert scope("Revenue grew 9% in the quarter, driven by our overall business and higher volumes from the railways.") == "company"


def test_a_participants_page_with_a_person_in_two_lines():
    first = ("Kestrel Forge Limited\nQ2 FY27 Earnings Conference Call\nCORPORATE PARTICIPANTS\nAsha Rao\nManaging Director\nVikram Iyer\n"
             "Chief Financial Officer\nCONFERENCE CALL PARTICIPANTS\nRohit Mehta\nAlpha Securities\nNeha Shah\nBeta Capital")
    assert R.people(first) == (["asha rao", "vikram iyer"], ["rohit mehta", "neha shah"])
    assert [g.get("speaker") for g in _call("Vikram Iyer: " + REASON, first=first)] == ["Vikram Iyer"]
    assert _call("Rohit Mehta: " + REASON, first=first) == []


def test_b_a_budget_or_an_unnamed_acquisition_is_not_a_reason_for_the_quarter():
    assert _res("Revenue rose 9% versus the budget for the quarter, driven by higher volumes from the railways.") == []
    assert _res("Revenue rose 12% in the quarter, driven by the acquired entity's volumes from the railways.") == []
    assert _res("Revenue rose 9% in the quarter, driven by higher volumes from the railways and exports.") != []
