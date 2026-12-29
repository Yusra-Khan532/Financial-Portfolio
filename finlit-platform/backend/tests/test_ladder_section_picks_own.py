"""OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's B2): two answers A12b's classes marked likely off topic picked the wrong
section. BNK-03 ("Why is deposit growth lagging loan growth, and what does it do to bank margins?") read the Banks doc's margins lead alone,
while its demand lead states both growth rates. M6-27 ("What GST rates apply to cement, cars and two-wheelers today ...?") read the 2/3
Wheelers doc's policy line alone, while the GST doc's "Rates on everyday items" lead names all three."""
from __future__ import annotations

from finlit.ask import ladder

BNK_03 = "Why is deposit growth lagging loan growth, and what does it do to bank margins?"
M6_27 = "What GST rates apply to cement, cars and two-wheelers today, and what changed in the last year?"
GST = "/learn/economy/gst-rates-and-council"


def doc(name, secs, found=True):
    return {"found": found, "doc": name, "as_of": "2026-12-20T00:00:00Z",
            "sections": [{"key": k, "section": t, "answer_line": a, "link": f"/x#{k}"} for k, t, a in secs]}


BANKS = doc("Banks", [("glance", "At a glance", "Banks has 0 listed companies in FinLit's records."),
                      ("demand", "Demand and market size", "Bank credit grew 19.3% to ₹231.12 lakh Cr in the year to 15 Nov 2026, while deposits grew 16.4%."),
                      ("profit", "Profitability and margins", "The combined operating margin of the 24 largest banks was 23.1% in Jul–Sep 2026.")])
GST_DOC = doc("GST rates and the GST Council", [
    ("glance", "At a glance", "GST has two main rates, 5% and 18%, with 40% on sin and luxury goods, since 22 Sep 2025."),
    ("changed", "What changed", "4 dated changes recorded; the latest is from 8 Oct 2026."),
    ("rates", "Rates on everyday items", "Soaps, shampoo and dairy spreads fell to 5%; ACs, TVs, small cars and cement fell to 18%; colas and big cars rose to 40%.")])
WHEELERS = doc("2/3 Wheelers", [("glance", "At a glance", "2/3 Wheelers has 0 listed companies in FinLit's records."),
                                ("policy", "Policy and regulation", "GST on motorcycles up to 350cc was cut from 22 Sep 2025.")])


def test_deposit_and_loan_growth_name_the_demand_section_and_gst_its_own_doc():
    assert "demand" in ladder.section_topics(BNK_03) and "profit" in ladder.section_topics(BNK_03)
    assert ladder.economy_docs(M6_27) == [(GST, ("rates", "glance", "changed"))]
    assert ladder.economy_docs("What is the repo rate?") == [] and ladder.economy_docs("Who chairs the GST Council?") == []
    eco_17 = "What do high-frequency indicators (GST, e-way bills, power, fuel) say about demand?"     # collections, never the rates
    assert ladder.economy_docs(eco_17) == []          # B7's dry run: "how to read it" does not answer what the indicators say about demand
    assert ladder.economy_docs("What were GST collections in November 2026?") == [(GST, ("read",))]


class GW:
    def __init__(self, docs):
        self.docs, self.asked = docs, []

    async def json(self, path, params=None, **k):
        if path == "/api/learn/ai":
            self.asked.append(params["id"])
            return self.docs.get(params["id"], {"found": False})
        return {"pieces": []}


async def test_bnk_03_reads_both_growth_rates_with_the_margin():
    gw = GW({"/learn/sectors/financial-services/banks": BANKS})
    got = await ladder.no_model(gw, BNK_03, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and "while deposits grew 16.4%" in got["text"] and "23.1%" in got["text"], got["text"]
    assert "0 listed companies" not in got["text"]


async def test_m6_27_reads_the_gst_docs_rates_first_and_never_an_industry_docs_count():
    wheelers = next(d for d in ladder.sub_docs(M6_27, ladder.industry_doc(M6_27)) if "wheeler" in d) if ladder.industry_doc(M6_27) else "/w"
    gw = GW({GST: GST_DOC, wheelers: WHEELERS})
    got = await ladder.no_model(gw, M6_27, intro=ladder.DATA_INTRO_NO_MODEL)
    t = got["text"]
    assert got["rung"] == "data" and gw.asked[0] == GST, (gw.asked, t)
    assert t.index("small cars and cement fell to 18%") < t.index("GST has two main rates")
    assert "the latest is from 8 Oct 2026" in t and "0 listed companies" not in t
