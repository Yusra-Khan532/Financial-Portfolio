"""The coordinator's must-pass fixtures (A12b's analysis of ai-h2h-check run 6, #873): the nine M6 industry prompts whose answer FinLit's Learn
docs hold. With no model, each reads the doc and section that answer it, and that section's lead (FinLit's own text, as the docs held it on
22 Dec 2026) reaches the answer with its citation. A monthly figure given for a question about a quarter says it is monthly."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from finlit.ask import ladder

BANK = {r["id"]: r.get("question") or r.get("prompt") for r in (lambda d: d if isinstance(d, list) else d.get("prompts") or d.get("rows")
        or list(d.values())[0])(json.loads((Path(ladder.__file__).parent / "iris_h2h.json").read_text()))}
L = "/learn/sectors/"
DOCS = {
    L + "construction-materials/cement-cement-products": ("Cement & Cement Products", {
        "profit": "The operating margin of 19 cement companies was 14.4% in Jul–Sep 2026, against 16.8% a year earlier; four of the 16 largest "
                  "widened it, and ACC's slid every quarter from 14.3% to 7.0%.",
        "risk": "ACC's kiln fuel cost rose to ₹1.81 per 1,000 kcal from ₹1.57 and its operating margin fell to 7.0%; fuel, new capacity, slower "
                "building, debt and weak prices are the risks."}),
    L + "financial-services/banks": ("Banks", {
        "policy": "The RBI raised the repo rate by 0.5 points to 6.00% on 4 Dec 2026; expected-credit-loss provisioning starts on 1 Apr 2027.",
        "watch": "Oct–Dec 2026 results due by 14 Feb 2027 will show margins after the 4 Dec rate rise; the loss rules start on 1 Apr 2027."}),
    L + "information-technology/it-software": ("IT - Software", {
        "profit": "The 23 largest reporters' operating margin was 22.0% in Jul–Sep 2026 against 22.5% a year earlier."}),
    L + "information-technology/it-software/computers-software-consulting": ("Computers - Software & Consulting", {
        "profit": "Over five years Tata Elxsi's yearly operating margin fell from 31.0% in FY22 to 22.5% in FY26 and HCL Technologies' from 24.0% "
                  "to 20.6%, while Coforge's moved from 17.1% to 17.9%."}),
    L + "automobile-and-auto-components/automobiles/2-3-wheelers": ("2/3 Wheelers", {
        "demand": "33.85 lakh two-wheelers were registered in November 2026, up 28% and an all-time monthly record; electric models were 6.6% "
                  "of them and three-wheeler registrations fell 6.8% to 1.28 lakh."}),
    L + "automobile-and-auto-components/automobiles/passenger-cars-utility-vehicles": ("Passenger Cars & Utility Vehicles", {
        "quarter": "The 8 listed makers' Jul–Sep 2026 revenue rose 28.2% to ₹2,32,167 Cr.",
        "demand": "4,73,673 cars and utility vehicles were registered in November 2026, up 10.74%."}),
    L + "metals-mining/ferrous-metals": ("Ferrous Metals", {
        "risk": "Imports (+65.8% in October 2026), a price fall while plants are built, the EU carbon charge, slower steel output and "
                "loss-making state plants are the main risks in the data."}),
    L + "chemicals/chemicals-petrochemicals/specialty-chemicals": ("Specialty Chemicals", {
        "demand": "Industrial output of intermediate goods rose 15.4% in October 2026 (MoSPI); India made 372 thousand tonnes of dyes and "
                  "pigments in FY25 and exported ₹20,895 Cr of them (DCPC)."}),
    L + "consumer-durables/consumer-durables/paints": ("Paints", {
        "peer": "Asian Paints is worth ₹2,43,253 Cr on 18 Dec 2026, 73.6% of the sub-industry; among the 10 listed makers ROE runs from "
                "−44.0% at Shalimar Paints to 24.8% at Siddhika Coatings."}),
}
NINE = [("M6-03", "16.8% a year earlier"), ("M6-03", "₹1.81 per 1,000 kcal"), ("M6-08", "expected-credit-loss provisioning starts on 1 Apr 2027"),
        ("M6-09", "31.0% in FY22 to 22.5% in FY26"), ("M6-16", "33.85 lakh two-wheelers"), ("M6-16", "Jul–Sep 2026 revenue rose 28.2%"),
        ("M6-17", "electric models were 6.6%"), ("M6-22", "the main risks in the data"), ("M6-23", "exported ₹20,895 Cr"),
        ("M6-28", "73.6% of the sub-industry"), ("M6-29", "results due by 14 Feb 2027")]


class GW:
    def __init__(self):
        self.ai = []

    async def json(self, path, params=None, **k):
        if path == "/api/learn/ai":
            self.ai.append(params["id"])
            name, secs = DOCS.get(params["id"], (None, {}))
            return {"found": bool(name), "doc": name, "as_of": "2026-12-22", "link": params["id"], "sections": [
                {"key": key, "section": key.title(), "answer_line": lead, "link": f"{params['id']}#{key}"} for key, lead in secs.items()]}
        return {"pieces": []}


@pytest.mark.parametrize("qid, figure", NINE)
async def test_each_of_the_nine_answers_from_the_section_that_holds_it(qid, figure):
    gw = GW()
    got = await ladder.no_model(gw, BANK[qid], intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and figure in got["text"], (qid, got["text"][:900])
    line = next(x for x in got["text"].splitlines() if figure in x)
    assert "(FinLit Learn: " in line and "finlitventures.com/learn/" in line            # cited, with the section's link


async def test_a_monthly_figure_for_a_question_about_the_latest_quarter_says_it_is_monthly():
    got = await ladder.no_model(GW(), BANK["M6-16"], intro=ladder.DATA_INTRO_NO_MODEL)
    month = next(x for x in got["text"].splitlines() if "33.85 lakh two-wheelers" in x)
    quarter = next(x for x in got["text"].splitlines() if "Jul–Sep 2026 revenue rose 28.2%" in x)
    assert ladder.MONTHLY_NOTE in month and ladder.MONTHLY_NOTE not in quarter
    plain = await ladder.no_model(GW(), BANK["M6-17"], intro=ladder.DATA_INTRO_NO_MODEL)      # no quarter asked: no note
    assert ladder.MONTHLY_NOTE not in plain["text"]
