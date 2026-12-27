"""The twelve sample documents for the coordinator (COM-02, 37, 41 x a large company, a bank, a mid cap; three hard cases; one more for the
group whose own split isn't read). Figures are MADE UP for the layout, like the repo's tests; dates of filings likewise, except HDFC Bank's
16 Jan 2027 board meeting (the survey's read of 27 Dec)."""
import json
import sys
from datetime import date

sys.path.insert(0, "tests")
from finlit.ask import answerfacts as AF, answerdoc as D  # noqa: E402

TODAY = date(2026, 12, 27)
OUT = sys.argv[1]


def cell(v, p, basis="consolidated", page=12, doc="results filing", filed="2026-10-17", link="https://example.invalid/f.pdf"):
    return {"period": p, "revenueCr": v, "basis": basis, "document": {"kind": "Results filing", "filed": filed, "page": page, "link": link},
            "src": {"doc": f"{doc}, {p}", "url": link}}


def mixbody(name, segs, years=("FY26", "FY25"), basis="consolidated", geo=None, filed="2026-05-10"):
    out = {"mix": {"business": {"quarters": [], "years": list(years), "segments": [
        {"segment": n, "quarters": [], "years": [cell(v, y, basis, doc=f"{name}, annual results", filed=filed) for v, y in zip(vals, years)]} for n, vals in segs]}},
        "missing": {}}
    if geo:
        out["mix"]["geography"] = {"quarters": [], "years": [years[0]], "segments": [{"segment": n, "quarters": [], "years": [cell(v, years[0], basis, page=214, doc=f"{name}, annual report")]}
                                                                                    for n, v in geo]}
    else:
        out["missing"]["geography"] = {"reason": "not_printed"}
    return out


def pages_and_risks(items):
    """A made-up risks page and the article points that stand on it."""
    page = "Risk management. " + " ".join(q for q, _ in items)
    return ["Cover", page], [{"point": pt, "page": 2, "quote": q} for q, pt in items]


def annual(items, filed="2026-08-05"):
    pages, pts = pages_and_risks(items)
    return {"kind": "Annual report", "filed": filed, "link": "https://example.invalid/ar.pdf", "pages": pages, "article": {"sections": {"risks": pts}}}


REL = {"symbol": "RELIANCE", "name": "Reliance Industries", "short": "Reliance", "subsidiaries": True}
HDFC = {"symbol": "HDFCBANK", "name": "HDFC Bank", "short": "HDFC Bank", "subsidiaries": True}
DIX = {"symbol": "DIXON", "name": "Dixon Technologies", "short": "Dixon", "subsidiaries": True}
Q02, Q37, Q41 = "What are {c}'s business segments and how much does each contribute?", "When are {c}'s next results, and its record date?", "What are the main risks to {c}'s business?"

docs = {}
docs["1 COM-02 large (Reliance, group)"] = AF.mix({**REL, "mix": mixbody("Reliance Industries", [("Oil to Chemicals (O2C)", (560000.0, 590000.0)), ("Retail", (330000.0, 300000.0)),
                                                  ("Digital Services", (150000.0, 132000.0)), ("Oil and Gas", (22000.0, 25000.0)), ("Others", (40.0, 35.0))],
                                                  geo=[("India", 700000.0), ("Outside India", 340000.0)])}, Q02.format(c="Reliance") + " And by geography?")
docs["2 COM-02 bank (HDFC Bank, group)"] = AF.mix({**HDFC, "mix": mixbody("HDFC Bank", [("Retail Banking", (260000.0, 220000.0)), ("Wholesale Banking", (120000.0, 110000.0)),
                                                  ("Treasury", (90000.0, 85000.0)), ("Insurance services", (100000.0, 80000.0)), ("Other Banking Operations", (40000.0, 36000.0))])}, Q02.format(c="HDFC Bank"))
docs["3 COM-02 mid cap (Dixon, group)"] = AF.mix({**DIX, "mix": mixbody("Dixon Technologies", [("Mobile and EMS", (36000.0, 15000.0)), ("Consumer Electronics", (3500.0, 3800.0)),
                                                  ("Home Appliances", (1300.0, 1200.0)), ("Lighting Products", (800.0, 850.0))])}, Q02.format(c="Dixon"))

NOTICE = {"item_date": date(2026, 12, 22), "category": "Board Meeting Intimation", "link": "https://example.invalid/n.pdf", "title": "Board Meeting Intimation for Financial Results",
          "lead": "HDFC Bank Limited has informed the Exchange about Board Meeting to be held on 16-Jan-2027 to inter-alia consider and approve the Unaudited Financial results for the quarter ended December 31, 2026."}
def ev(*divs):
    return {"actions": [{"date": d, "type": "Final dividend" if i == 0 else "Interim dividend", "amount": a} for i, (d, a) in enumerate(divs)]}
REC = lambda d, on: {"item_date": d, "category": "Record Date", "title": "Record date for dividend", "lead": f"The Company has fixed {on} as the record date for the purpose of final dividend.", "link": "https://example.invalid/rd.pdf"}
docs["4 COM-37 large (Reliance: calendar, last dividend)"] = AF.dates({**REL, "calendar": [date(2026, 10, 17), date(2027, 1, 19)], "filings": [], "events": ev(("2026-08-14", 5.5))}, Q37.format(c="Reliance"), TODAY)
docs["5 COM-37 bank (HDFC Bank: own notice, record date)"] = AF.dates({**HDFC, "calendar": [date(2026, 10, 18)], "filings": [NOTICE, REC(date(2026, 6, 20), "27-Jun-2026")],
                                                                     "events": ev(("2026-06-27", 22.0))}, Q37.format(c="HDFC Bank") + " for the dividend?", TODAY)
docs["6 COM-37 mid cap (Dixon: nothing announced)"] = AF.dates({**DIX, "calendar": [date(2026, 11, 7)], "filings": [], "events": ev(("2026-09-19", 8.0))}, Q37.format(c="Dixon").replace(", and its record date", ""), TODAY)

docs["7 COM-41 large (Reliance: five risks)"] = AF.words({**REL, "annual": annual([
    ("Volatility in crude oil prices could affect the margins of the oil to chemicals business.", "Crude price volatility"),
    ("Changes in government policy on fuel pricing may affect realisations in the domestic market.", "Fuel pricing policy"),
    ("Competition in the telecom market could put pressure on average revenue per user.", "Telecom competition"),
    ("Delays in commissioning the new energy giga factories may defer the expected returns.", "New energy execution"),
    ("Cyber attacks on the digital platforms could disrupt services and harm customer trust.", "Cyber security")])}, "risks", Q41.format(c="Reliance"))
docs["8 COM-41 bank (HDFC Bank: a held figure)"] = AF.words({**HDFC, "annual": annual([
    ("Deterioration in the credit quality of borrowers could increase loan losses and provisions.", "Credit risk"),
    ("Changes in interest rates may compress the net interest margin.", "Interest rate risk"),
    ("Failure of technology systems could disrupt banking services to customers.", "Technology risk")]),
    "risk_figures": [{"match": "credit quality", "label": "Gross bad loans as a share of loans", "value": 1.42, "unit": "pct2", "period": "Sep 2026",
                      "source": {"name": "HDFC Bank, results filing, asset quality", "link": "https://example.invalid/r.pdf", "date": "2026-10-18"}}]}, "risks", Q41.format(c="HDFC Bank"))
IND = {"name": "Electronics manufacturing services", "link": "/learn/industries/ems", "date": "2026-11-30",
       "risks": [{"risk": "Thin margins on assembly work", "says": "Most of the value sits with the brand and the chip maker."},
                 {"risk": "Dependence on government incentives", "says": "Production-linked incentives end on fixed dates."}]}
docs["9 COM-41 mid cap (Dixon: figure and industry)"] = AF.words({**DIX, "industry": IND, "annual": annual([
    ("Dependence on a few large customers may affect revenue if any of them moves its orders.", "Customer concentration"),
    ("Shortage of semiconductor chips could disrupt production and delay deliveries.", "Component supply"),
    ("Competition from new entrants could put pressure on our margins in consumer electronics.", "Competition")]),
    "risk_figures": [{"match": "customers", "label": "Share of revenue from its five largest customers", "value": 78.0, "unit": "pct", "period": "FY26",
                      "source": {"name": "Dixon Technologies, annual report, customer concentration", "link": "https://example.invalid/ar.pdf", "date": "2026-08-05"}}]}, "risks", Q41.format(c="Dixon"))

docs["10 hard: no annual report read (COM-41, Dixon)"] = AF.words({**DIX, "industry": IND}, "risks", Q41.format(c="Dixon"))
STOCK = {"quote": {"high52": 19100.0, "low52": 12800.0, "price": 15450.0, "asOf": "2026-12-26T15:30:00+05:30"}}
STATS = {"available": True, "from": "2021-12-27", "to": "2026-12-26", "volatility": {"current": 38.4}, "drawdown": {"max": {"pct": -44.0}}}
PRISM = {"observations": {"beta": 1.31, "benchmark": "Nifty Midcap 100"}, "technical": {"asOf": "2026-12-24"}}
docs["11 hard: Free plan (COM-43, Dixon)"] = AF.volatility({**DIX, "stock": STOCK, "stats": STATS, "prism": PRISM}, "How volatile is Dixon's stock, and what is its beta?", "basic")
docs["12 hard: record date past (COM-37, HDFC Bank, no notice)"] = AF.dates({**HDFC, "calendar": [date(2026, 10, 18)], "filings": [REC(date(2026, 6, 20), "27-Jun-2026")], "events": ev(("2026-06-27", 22.0))},
                                                                           "What is HDFC Bank's record date for the dividend?", TODAY)
docs["13 extra: a group whose own split isn't read (Reliance, company alone only)"] = AF.mix({**REL, "mix": mixbody("Reliance Industries", [("Oil to Chemicals (O2C)", (505114.0, 512829.0)),
                                                  ("Oil and Gas", (23765.0, 20000.0)), ("Others", (16880.0, 15000.0)), ("Digital Services", (1362.0, 1200.0)), ("Retail", (6.0, 5.0))], basis="standalone")}, Q02.format(c="Reliance"))

bad = {k: D.validate(v) for k, v in docs.items() if v is None or D.validate(v)}
assert not bad, bad
json.dump(docs, open(f"{OUT}/samples.json", "w"), indent=1, ensure_ascii=False, default=str)
with open(f"{OUT}/samples.txt", "w") as fh:
    for k, v in docs.items():
        fh.write(f"=== {k}\n{D.to_text(v)}\n\n")
print({k: len(json.dumps(v, default=str)) for k, v in docs.items()})
