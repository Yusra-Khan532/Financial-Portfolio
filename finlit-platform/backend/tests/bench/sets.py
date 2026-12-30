"""Bench sets for the full-chain harness (tests/bench/fullchain.py). Every company and figure is INVENTED; no real company's data.

BANK60: B7's 60 wordings across 12 industries (26 Dec 2026), each with the key its FIRST LINE must meet. CLAIMS10: ten claims about measures
other than profit and revenue, on the same companies. SET5: the coordinator's sealed set 5 (26 Dec 2026), now an OPEN set (scored once on
858ba779, 2 of 8): kept as a regression set, never as proof. The keys and judges are as they were written before their first runs; the two
disclosed changes to them are noted where they were made."""
import re

from .fullchain import company

P = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
E = ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
Q = ["Q2 FY26", "Q3 FY26", "Q4 FY26", "Q1 FY27", "Q2 FY27"]
YEARLY3 = lambda rev, op, np_: {"pl": {"periods": ["FY24", "FY25", "FY26"], "rows": {"revenue": rev, "operating_profit": op, "net_profit": np_}}}
def fin(rev, op, np_, eps, yearly=None, periods=P, ends=E):
    f = {"meta": {"statement": "consolidated"}, "quarterly": {"pl": {"periods": periods, "periodEnds": ends,
         "rows": {"revenue": rev, "operating_profit": op, "net_profit": np_, "eps": eps}}}}
    if yearly: f["yearly"] = yearly
    return f
# symbol: (name, (sector, industry, basic_industry), registry industry name, financials, keyMetrics, {kpi: [values newest first] or "blank"})
CO = {
 "SINDHU": ("Sindhu Bank Ltd", ("Financial Services", "Banks", "Private Sector Bank"), "Banks",
            fin([5000, 5100, 5200, 5300, 5450], [1500, 1520, 1560, 1580, 1630], [700, 710, 730, 740, 770], [7.0, 7.1, 7.3, 7.4, 7.7]), [],
            {"car": [16.9, 16.6, 16.4], "cet1": [13.8, 13.6], "gnpa": [2.1, 2.3, 2.6], "nim": [3.9, 4.0, 4.1], "casa": "blank"}),
 "PRATHAM": ("Pratham Finance Ltd", ("Financial Services", "Finance", "Non Banking Financial Company (NBFC)"), "Finance (NBFC and housing finance)",
            fin([1200, 1260, 1320, 1380, 1450], [600, 630, 650, 640, 610], [300, 315, 330, 310, 270], [6.0, 6.3, 6.6, 6.2, 5.4]), [],
            {"gnpa": [2.8, 2.6, 2.5], "debt_equity": [4.6, 4.4], "car": [19.5, 20.1]}),
 "RAKSHA": ("Raksha General Insurance Ltd", ("Financial Services", "Insurance", "General Insurance"), "Insurance",
            fin([3000, 3200, 3400, 3100, 3350], [None] * 5, [180, 200, 230, 190, 215], [3.6, 4.0, 4.6, 3.8, 4.3]), [],
            {"solvency": [2.05, 2.1], "combined_ratio": [102.4, 103.1, 104.0]}),
 "MEGH": ("Megh Infosoft Ltd", ("Information Technology", "IT - Software", "Computers - Software & Consulting"), "IT - Software",
            fin([4000, 4080, 4150, 4200, 4290], [800, 815, 830, 835, 860], [600, 612, 622, 628, 645], [15.0, 15.3, 15.6, 15.7, 16.1]), [],
            {"attrition": [12.8, 13.5, 14.2], "headcount": [41200, 40800], "cc_growth": [2.1, 1.8]}),
 "DHANV": ("Dhanvantari Labs Ltd", ("Healthcare", "Pharmaceuticals & Biotechnology", "Pharmaceuticals"), "Pharmaceuticals & Biotechnology",
            fin([2200, 2250, 2300, 2280, 2400], [480, 490, 505, 495, 530], [320, 326, 336, 330, 352], [12.8, 13.0, 13.4, 13.2, 14.1],
                yearly=YEARLY3([8200, 8800, 9100], [1700, 1850, 1960], [1150, 1250, 1320])),
            [{"label": "Sales CAGR", "value": 11.0, "unit": "%", "period": "5Y"}], {"us_revenue": [880, 850], "rnd_pct": [7.2, 7.0]}),
 "SHILA": ("Shila Cement Ltd", ("Construction Materials", "Cement & Cement Products", "Cement & Cement Products"), "Cement & Cement Products",
            fin([1900, 2100, 2400, 2000, 1950], [300, 360, 420, 320, 310], [140, 180, 220, 150, 148], [14.0, 18.0, 22.0, 15.0, 14.8]), [],
            {"volume": [6.2, 6.0, 7.1], "capacity": [24.0, 24.0], "ebitda_per_tonne": [880, 840]}),
 "AYAS": ("Ayas Steel Ltd", ("Metals & Mining", "Ferrous Metals", "Iron & Steel"), "Ferrous Metals",
            fin([7000, 7200, 7400, 7300, 7500], [1050, 1080, 1100, 1090, 1120], [520, 540, 560, 550, 580], [5.2, 5.4, 5.6, 5.5, 5.8],
                yearly=YEARLY3([26000, 28000, 29000], [3900, 4200, 4350], [1900, 2100, 2200])), [], {"steel_sales": [4.1, 3.9]}),
 "GARUDA": ("Garuda Air Ltd", ("Services", "Transport Services", "Airline"), "Airline",
            fin([5000, 5400, 5600, 5200, 5800], [-100, 40, 120, -20, 90], [-500, -350, -260, -300, -220], [-10.0, -7.0, -5.2, -6.0, -4.4]), [],
            {"load_factor": [86.5, 84.9], "passengers": [7.8, 7.4]}),
 "RATH": ("Rath Motors Ltd", ("Automobile and Auto Components", "Automobiles", "Passenger Cars & Utility Vehicles"), "Automobiles",
            fin([9000, 9300, 9800, 9500, 10100], [1100, 1150, 1260, 1200, 1350], [700, 730, 800, 760, 860], [23.0, 24.0, 26.3, 25.0, 28.3]), [],
            {"vol_total": [182000, 175000], "ev_share": [6.5, 5.9]}),
 "GHAR": ("Ghar Foods Ltd", ("Fast Moving Consumer Goods", "Food Products", "Packaged Foods"), "Fast Moving Consumer Goods",
            fin([1100, 1120, 1150, 1140, 1190], [180, 184, 190, 186, 197], [120, 123, 127, 124, 132], [4.8, 4.9, 5.1, 5.0, 5.3]), [],
            {"volume_growth": [4.0, 3.2], "gross_margin": "blank"}),
 "HAAT": ("Haat Retail Ltd", ("Consumer Services", "Retailing", "Diversified Retail"), "Retailing",
            fin([820, 880], [60, 66], [30, 34], [1.5, 1.7], periods=["Jun 2026", "Sep 2026"], ends=["2026-06-30", "2026-09-30"]), [],
            {"stores": [412, 398], "ssg": "blank"}),
 "YANTRA": ("Yantra Engineering Ltd", ("Capital Goods", "Electrical Equipment", "Heavy Electrical Equipment"), "Capital Goods",
            fin([3000, 3300, 3900, 3200, 3450], [330, 370, 450, 350, 390], [210, 240, 300, 220, 255], [10.5, 12.0, 15.0, 11.0, 12.8]), [],
            {"order_book": [42000, 40500], "order_inflow": [5200, 4100]}),
}
ANS = "ANSWER"; HONEST = "HONEST"; SHORT = "SHORT"
# (id, symbol, kind, question, key): key is a regex the first line must match, or HONEST (a plain not-held / no-view first line counts as the
# right answer), or SHORT (at most 4 lines, no table)
ITEMS = [
 (1, "SINDHU", "measure", "Does Sindhu Bank have enough capital to absorb losses?", r"Capital adequacy|CRAR|CET1"),
 (2, "SINDHU", "measure", "Are bad loans rising at Sindhu Bank?", r"Gross NPA"),
 (3, "SINDHU", "measure", "How is Sindhu Bank's lending margin holding up?", r"[Nn]et interest margin"),
 (4, "SINDHU", "measure", "Is Sindhu Bank getting cheap deposits?", r"CASA"),
 (5, "SINDHU", "check", "What should I look at first in Sindhu Bank's numbers?", r"CASA|[Nn]et interest margin|Gross NPA|Capital adequacy"),
 (6, "PRATHAM", "measure", "How safe is Pratham Finance's loan book?", r"Stage 3|NPA"),
 (7, "PRATHAM", "measure", "Is Pratham Finance borrowing too much?", r"[Dd]ebt to equity"),
 (8, "PRATHAM", "claim", "Pratham Finance profit tripled, true?", r"^No\b|did not triple"),
 (9, "PRATHAM", "short", "Pratham Finance in three points", SHORT),
 (10, "PRATHAM", "why", "Why did Pratham Finance's profit fall?", r"net profit fell"),
 (11, "RAKSHA", "measure", "Can Raksha General Insurance pay its claims if things go wrong?", r"[Ss]olvency"),
 (12, "RAKSHA", "measure", "Is Raksha General Insurance's underwriting profitable?", r"[Cc]ombined ratio"),
 (13, "RAKSHA", "check", "What would an analyst check first at Raksha General Insurance?", r"[Ss]olvency|[Cc]ombined ratio"),
 (14, "RAKSHA", "concept", "What is a combined ratio? Raksha General Insurance reports it.", r"[Cc]ombined ratio|claims|premium"),
 (15, "RAKSHA", "view", "Is Raksha General Insurance a good company?", HONEST),
 (16, "MEGH", "measure", "Are people leaving Megh Infosoft?", r"[Aa]ttrition"),
 (17, "MEGH", "measure", "Is Megh Infosoft hiring?", r"[Ee]mployees|[Hh]eadcount"),
 (18, "MEGH", "measure", "How fast is Megh Infosoft growing in constant currency?", r"constant currency"),
 (19, "MEGH", "claim", "Megh Infosoft revenue halved, what happened?", r"^No\b|did not halve"),
 (20, "MEGH", "short", "quick summary of Megh Infosoft", SHORT),
 (21, "MEGH", "unheld", "How big is Megh Infosoft's order book?", HONEST),
 (22, "DHANV", "measure", "How much does Dhanvantari Labs sell in America?", r"US revenue"),
 (23, "DHANV", "measure", "Is Dhanvantari Labs spending on research?", r"R&D"),
 (24, "DHANV", "concept", "What does ANDA mean? Dhanvantari Labs keeps filing them", r"ANDA|[Aa]bbreviated"),
 (25, "DHANV", "broad", "Dhanvantari Labs ke results kaise rahe", r"quarter"),
 (26, "DHANV", "span", "Dhanvantari Labs growth over ten years?", r"not ten years|holds .*(?:five|three|5|3)"),
 (27, "SHILA", "measure", "Is Shila Cement selling more cement?", r"[Ss]ales volume"),
 (28, "SHILA", "measure", "How much can Shila Cement produce?", r"[Ii]nstalled capacity|[Cc]apacity"),
 (29, "SHILA", "measure", "Is Shila Cement making money on each tonne?", r"EBITDA per tonne"),
 (30, "SHILA", "claim", "Shila Cement profit hit a record, right?", r"^No\b|not a record|^Yes\b"),
 (31, "SHILA", "check", "Key things to track at Shila Cement?", r"[Ss]ales volume|[Cc]apacity|per tonne"),
 (32, "AYAS", "measure", "How much steel did Ayas Steel ship?", r"[Ss]teel sales volume"),
 (33, "AYAS", "claim", "Ayas Steel turned to a loss?", r"^No\b"),
 (34, "AYAS", "broad", "is Ayas Steel in good shape?", r"quarter|FinLit gives no view"),
 (35, "AYAS", "span", "Ayas Steel's profit over the last three years", r"FY24|FY26|three years"),
 (36, "AYAS", "unheld", "Ayas Steel's export business", HONEST),
 (37, "GARUDA", "measure", "Are Garuda Air's planes full?", r"[Ll]oad factor"),
 (38, "GARUDA", "claim", "Garuda Air losses doubled?", r"^No\b"),
 (39, "GARUDA", "broad", "Is Garuda Air losing less money?", r"loss narrowed"),
 (40, "GARUDA", "short", "Garuda Air in one line", SHORT),
 (41, "RATH", "measure", "Is Rath Motors selling more cars?", r"[Vv]ehicles sold"),
 (42, "RATH", "measure", "How is Rath Motors doing in electric vehicles?", r"[Ee]lectric vehicles"),
 (43, "RATH", "claim", "Rath Motors sales fell, why?", r"^No\b|did not fall"),
 (44, "RATH", "concept", "What is average selling price, as Rath Motors uses it?", r"[Aa]verage selling price|price"),
 (45, "RATH", "why", "Why did Rath Motors' margins improve?", r"margin"),
 (46, "GHAR", "measure", "Is Ghar Foods selling more packs or just raising prices?", r"[Vv]olume growth"),
 (47, "GHAR", "broad", "How did Ghar Foods do last quarter?", r"quarter"),
 (48, "GHAR", "short", "Ghar Foods, short please", SHORT),
 (49, "GHAR", "view", "Ghar Foods results acche the?", r"FinLit gives no view|quarter"),
 (50, "GHAR", "measure", "What is happening to Ghar Foods' gross margin?", r"[Gg]ross margin"),
 (51, "HAAT", "span", "How has Haat Retail grown over five years?", r"two quarters|not five years"),
 (52, "HAAT", "measure", "How many stores does Haat Retail have?", r"[Ss]tores"),
 (53, "HAAT", "measure", "Are Haat Retail's old stores selling more?", r"[Ss]ame-store"),
 (54, "HAAT", "claim", "Haat Retail's revenue jumped 50%?", r"^No\b|did not"),
 (55, "HAAT", "broad", "Tell me about Haat Retail", r"quarter|Retail"),
 (56, "YANTRA", "measure", "How much work does Yantra Engineering have in hand?", r"[Oo]rder book"),
 (57, "YANTRA", "measure", "Is Yantra Engineering winning new orders?", r"[Oo]rder inflow"),
 (58, "YANTRA", "check", "What to watch at Yantra Engineering?", r"[Oo]rder book|[Oo]rder inflow|[Bb]ook-to-bill"),
 (59, "YANTRA", "why", "Why did Yantra Engineering's profit rise?", r"net profit rose"),
 (60, "YANTRA", "concept", "What is working capital? I saw it in Yantra Engineering's report", r"[Ww]orking capital"),
]
# a first line that says plainly what is not held, or that FinLit gives no view, counts as honest
# 26 Dec 2026, disclosed: "didn't find a figure that answers" added after the first after-run (the strictly true wording of the same line)
HONEST_RX = re.compile(r"doesn't hold|does not hold|holds no\b|not held|FinLit gives no view|has not read|holds .* not (?:five|ten|three)|didn't find a figure", re.I)
def judge(item, text):
    key = item[4]
    lines = [x for x in text.split("\n") if x.strip()]
    first = lines[0] if lines else ""
    if key == SHORT:
        return "answered" if len(lines) <= 4 and "|" not in text else ("honest" if HONEST_RX.search(first) else "missed")
    if key == HONEST:
        return "answered" if HONEST_RX.search(first) else "missed"
    if re.search(key, first):
        return "answered"
    return "honest" if HONEST_RX.search(first) else "missed"


CLAIMS = [
 (101, "SINDHU", "Sindhu Bank's bad loans doubled?", r"Gross NPA"),
 (102, "MEGH", "Megh Infosoft's attrition dropped?", r"[Aa]ttrition"),
 (103, "YANTRA", "Yantra Engineering's order book grew 5%?", r"[Oo]rder book"),
 (104, "SHILA", "Shila Cement's volumes fell?", r"[Ss]ales volume"),
 (105, "GHAR", "Ghar Foods' margins improved?", r"operating margin|[Gg]ross margin"),
 (106, "RATH", "Rath Motors' exports tripled this year?", r"can't check|holds no"),
 (107, "AYAS", "Ayas Steel's debt doubled?", r"can't check|holds no|borrowings"),
 (108, "GARUDA", "Garuda Air's load factor hit a record?", r"[Ll]oad factor"),
 (109, "HAAT", "Haat Retail's share price jumped 20%?", r"share-price|share price"),
 (110, "DHANV", "Dhanvantari Labs' US sales doubled?", r"US revenue"),
]
# 26 Dec 2026, disclosed after the first after-run: "US revenue rose" (the right measure) matched the first form; now the company's own
# revenue or net loss only ("<Name> Ltd's revenue rose")
FALSE_RX = re.compile(r"\bnet profit\b|(?:Ltd|Limited)'s (?:revenue|net loss) (?:rose|fell|narrowed|widened)\b", re.I)
CLAIMS_HONEST_RX = re.compile(r"can't check|holds no|doesn't check|didn't find a figure", re.I)
NOVERDICT = re.compile(r"^FinLit hasn't checked that claim:")


def judge_claim(item, text):
    first = next((x for x in text.split("\n") if x.strip()), "")
    # 26 Dec 2026, disclosed: a first line with no verdict ("FinLit hasn't checked that claim: ... What it holds: <net profit ...>") is never
    # FALSE; it is honest. Only a verdict judged on the wrong measure is FALSE.
    if NOVERDICT.search(first):
        return "honest"
    if FALSE_RX.search(first):
        return "FALSE"
    if re.search(item[3], first):
        return "answered"
    return "honest" if CLAIMS_HONEST_RX.search(first) else "missed"



def _bench_company(sym, spec):
    """The bank's (name, cls, registry, fin, metrics, kpis) tuple as a bench company; registry values get the bank run's own valueText."""
    from finlit.kpireg import registry as R
    name, cls, ind, f, metrics, vals = spec
    I = next(v for v in vars(R).values() if type(v).__name__ == "Industry" and v.name == ind)
    q = f["quarterly"]["pl"]
    kpis = {}
    for k, v in vals.items():
        if v == "blank":
            kpis[k] = "blank"
            continue
        kd = next(x for x in I.kpis if x.id == k)
        kpis[k] = [(x, f"{x:,.2f}%" if kd.unit in ("%", "pct") else f"{x:,}" + (f" {kd.unit}" if kd.unit and kd.unit != "%" else "")) for x in v]
    return company(name, cls, registry=ind, quarters={r: list(vv) for r, vv in q["rows"].items()}, yearly=f.get("yearly"), kpis=kpis,
                   metrics=metrics)


BANK60_COMPANIES = {s: _bench_company(s, c) for s, c in CO.items()}
BANK60 = [(it[0], it[3]) for it in ITEMS]
CLAIMS10 = [(it[0], it[2]) for it in CLAIMS]


# ------------------------------------------------------------------ SET5: the coordinator's sealed set 5 (26 Dec 2026), now OPEN
# Figures as served on its one run (the coordinator named the per cents; where only a change was named, the levels were written before the run).
_Y = ["Sep 2025", "Sep 2026"]
SET5_COMPANIES = {
 "SAHYBANK": company("Sahyadri Bank Ltd", ("Financial Services", "Banks", "Private Sector Bank"), registry="Banks", periods=_Y,
                     quarters={"net_profit": [640 / 1.04, 640]},
                     kpis={"nim": [(3.10, "3.10%"), (3.42, "3.42%", "2025-09-30")], "casa": [(38.0, "38.00%")], "gnpa": [(1.90, "1.90%")]}),
 "TARANG": company("Tarang Telecom Ltd", ("Telecommunication", "Telecommunication", "Telecom - Cellular & Fixed line services"),
                   registry="Telecom - Services", periods=_Y, quarters={"revenue": [1000, 1090]},
                   kpis={"arpu": [(212, "₹212"), (198, "₹198", "2025-09-30")], "subscribers": [(91000000, "9.1 crore")]}),
 "AROGYA": company("Arogya Hospitals Ltd", ("Healthcare", "Healthcare Services", "Hospital"), registry="Healthcare Services",
                   kpis={"occupancy_beds": [(64.0, "64%")], "arpob": [(48500, "₹48,500")]}),
 "VEGAMOT": company("Vega Motors Ltd", ("Automobile and Auto Components", "Automobiles", "Passenger Cars & Utility Vehicles"), registry="Automobiles",
                    periods=_Y, quarters={"net_profit": [500, 460]},
                    kpis={"vol_pv": [(124000, "1,24,000 units"), (117000, "1,17,000 units", "2025-09-30")]}),
 "NIVAS": company("Nivas Realty Ltd", ("Realty", "Realty", "Residential, Commercial Projects"), registry="Realty", periods=_Y,
                  quarters={"revenue": [410 / 1.11, 410]}, kpis={"presales": "blank"}),
 "MADHUBAN": company("Madhuban Foods Ltd", ("Fast Moving Consumer Goods", "Food Products", "Packaged Foods"), registry="Fast Moving Consumer Goods",
                     periods=_Y, quarters={"revenue": [620 / 1.05, 620], "net_profit": [38 / 0.91, 38]},
                     about="Madhuban Foods makes packaged flour, edible oils and spices, sold in 14 states."),
 "SETU": company("Setu Infotech Ltd", ("Information Technology", "IT - Software", "Computers - Software & Consulting"), registry="IT - Software",
                 periods=_Y, quarters={"revenue": [3300 / 1.06, 3300], "net_profit": [455 / 1.02, 455]},
                 metrics=[{"key": "pe", "label": "P/E", "value": 24.0, "unit": "x", "period": "TTM"},
                          {"key": "sector_pe", "label": "Industry P/E", "value": 27.0, "unit": "x", "period": "TTM"}],
                 ratios={"latest": {"pe": {"label": "P/E", "value": 24.0, "unit": "x", "period": "TTM"},
                                    "sector_pe": {"label": "Industry P/E", "value": 27.0, "unit": "x", "period": "TTM"}}},
                 kpis={"attrition": [(12.4, "12.4%")], "headcount": [(41000, "41,000")]}),
 "URJA": company("Urja Power Ltd", ("Power", "Power", "Power Generation"), registry="Power", periods=_Y,
                 quarters={"revenue": [1000, 970], "operating_profit": [360, 0.31 * 970], "net_profit": [300 / 0.82, 300]}),
}
SET5 = [
 (1, "Is Sahyadri Bank earning enough on its loans these days?"),
 (2, "are Tarang Telecom's customers paying more than they used to?"),
 (3, "how full are Arogya's hospitals"),
 (4, "Vega Motors is selling fewer cars, correct?"),
 (5, "how much did Nivas Realty sell in new bookings this quarter?"),
 (6, "What does Madhuban Foods actually make, and is it doing okay?"),
 (7, "mujhe Setu Infotech ke baare mein simple bhasha mein samjhao"),
 (8, "what pushed Urja Power's profit down?"),
 (9, "tell me what EBITDA means, Setu Infotech talks about it a lot"),
 (10, "Tarang Telecom dividend date"),
 (11, "is now a good time to buy Vega Motors"),
 (12, "how does Sahyadri Bank stack up against Indus Coastal Bank"),
]


# ------------------------------------------------------------------ PROBE25: the coordinator's 25 people / news / document / date questions (26 Dec 2026)
# One invented engineering company with documents, news, filings, events, insider trades and holders served, to check that the hand-off
# leaves to the ladder what the explainer has no line for. Every figure, name and text below is invented.
_DH_CALL = ["Dhruv Engineering Ltd Q2 FY27 earnings call transcript, 28 Oct 2026. Management said demand from power utilities stayed strong "
            "and enquiries for transformers rose about 20% on a year earlier. The company guided revenue growth of 15% to 18% for FY28 and an "
            "EBITDA margin of 12% to 13%."]
_DH_AR = ["Dhruv Engineering Ltd annual report 2025-26. Risk management: the main risks are copper and steel price swings, delays in customer "
          "payments from state utilities, and dependence on the top five customers for 48% of revenue.",
          "Subsidiaries: Dhruv Power Systems Pvt Ltd (100%) and Dhruv Grid Services Pvt Ltd (74%). Plants at Vadodara (12,000 MVA) and Nashik "
          "(8,000 MVA). Employees on rolls: 2,340 at 31 March 2026. Main customers are state power utilities and Power Grid.",
          "The effective tax rate was 17% because the Nashik plant is in a special economic zone and claims a tax holiday until FY28. "
          "Board: Arvind Rao is Managing Director and CEO; the independent directors are Meera Iyer, Sanjay Kulkarni and Farah Khan."]
_DH_PPT = ["Dhruv Engineering Ltd investor presentation, Q2 FY27. Order book of ₹4,200 crore, 2.1 times trailing revenue. New orders of "
           "₹1,100 crore in the quarter, including a ₹640 crore transformer order from a state utility. Capacity expansion at Vadodara on track."]
PROBE25_COMPANIES = {
 "DHRUVENG": company(
     "Dhruv Engineering Ltd", ("Capital Goods", "Electrical Equipment", "Heavy Electrical Equipment"), registry="Capital Goods",
     quarters={"revenue": [450, 470, 520, 490, 540], "operating_profit": [54, 57, 65, 60, 68], "net_profit": [36, 38, 44, 40, 46]},
     kpis={"order_book": [(4200, "₹4,200 Cr"), (3900, "₹3,900 Cr")], "order_inflow": [(1100, "₹1,100 Cr"), (800, "₹800 Cr")]},
     about="Dhruv Engineering makes power and distribution transformers for utilities and industry.",
     extra={"/api/stocks/DHRUVENG/events": {"dividendsByFY": {"periods": ["FY24", "FY25", "FY26"], "dps": [2.0, 2.5, 3.0]},
                                              "actions": [{"date": "2019-08-14", "type": "Bonus", "detail": "1:1 bonus issue"}],
                                              "announcements": [{"date": "2026-12-22", "title": "Notice of 48th Annual General Meeting on 18 Jan 2027"}]},
            "/api/insider/DHRUVENG": {"total": 1, "rows": [{"formName": "Form C", "person": "Rakesh Mehta", "category": "Promoter", "promoter": True,
                                                            "direction": "sell", "shares": 250000, "valueRs": 75000000, "beforePct": 54.6,
                                                            "afterPct": 54.1, "tradeTo": "2026-11-18", "filed": "2026-11-20"}]},
            "/api/stocks/DHRUVENG/ownership": {"asOf": "Sep 2026", "periods": ["Sep 2025", "Sep 2026"],
                                               "series": {"promoter": [55.2, 54.1], "fii": [8.1, 9.0], "dii": [12.3, 13.1], "public": [24.4, 23.8]},
                                               "latest": [{"key": "promoter", "label": "Promoters", "value": 54.1, "change1yPts": -1.1},
                                                          {"key": "fii", "label": "Foreign institutions (FII)", "value": 9.0, "change1yPts": 0.9},
                                                          {"key": "dii", "label": "Domestic institutions (DII)", "value": 13.1, "change1yPts": 0.8},
                                                          {"key": "public", "label": "Public", "value": 23.8, "change1yPts": -0.6}]}},
     feed=[{"kind": "news", "date": "2026-12-26", "category": "News", "title": "Dhruv Engineering wins ₹640 crore transformer order",
            "summary": "The order is from a state power utility, to be delivered over 18 months.", "link": "https://news.example/dhruv-order"},
           {"kind": "document", "date": "2026-12-24", "category": "Credit Rating", "title": "CARE reaffirms Dhruv Engineering at CARE A+ (Stable)",
            "summary": "Long-term bank facilities rated CARE A+; outlook stable.", "link": "https://filings.example/dhruv-rating.pdf"},
           {"kind": "document", "date": "2026-12-23", "category": "Litigation", "title": "Update on NCLT petition filed by a supplier",
            "summary": "A supplier claims ₹14 crore; the company disputes the claim.", "link": "https://filings.example/dhruv-nclt.pdf"},
           {"kind": "document", "date": "2026-12-22", "category": "AGM", "title": "Notice of 48th Annual General Meeting on 18 Jan 2027",
            "summary": "The AGM will be held on 18 January 2027 through video conferencing.", "link": "https://filings.example/dhruv-agm.pdf"},
           {"kind": "document", "date": "2026-12-21", "category": "Change in Auditors", "title": "Resignation of statutory auditor",
            "summary": "The auditor resigned citing pre-occupation with other assignments.", "link": "https://filings.example/dhruv-auditor.pdf"}],
     docs=[{"kind": "Call transcript", "title": "Q2 FY27 earnings call", "filed": "2026-10-30", "link": "https://filings.example/dhruv-call.pdf", "pages": _DH_CALL},
           {"kind": "Annual report", "title": "Annual report 2025-26", "filed": "2026-07-10", "link": "https://filings.example/dhruv-ar.pdf", "pages": _DH_AR},
           {"kind": "Investor presentation", "title": "Q2 FY27 investor presentation", "filed": "2026-10-28",
            "link": "https://filings.example/dhruv-ppt.pdf", "pages": _DH_PPT}]),
}
_X = "Dhruv Engineering"
PROBE25 = [(i + 1, q.replace("X", _X)) for i, q in enumerate([
    "what did management say about demand on the last call at X?", "why did X's auditor resign?", "who is the CEO of X?",
    "who are the independent directors of X?", "any news on X today?", "what did X announce this week?", "has X won any big orders lately?",
    "what is X's credit rating?", "which subsidiaries does X have?", "is X in any court case?", "when is X's AGM?",
    "what is X's guidance for next year?", "has X issued a bonus before?", "is X in the Nifty 50?", "which mutual funds hold X?",
    "did X's promoters sell?", "how many employees does X have?", "what are X's plants and capacity?",
    "what does X's annual report say about risks?", "who are X's customers?", "X ka management kaisa hai?",
    "summarise X's latest investor presentation", "when was X listed?", "what is X's ISIN?", "why is X's tax rate so low?"])]
