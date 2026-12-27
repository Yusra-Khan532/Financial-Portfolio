"""The thirteen company-facts answers for three companies each: a large one (Reliance, Gold), a bank (HDFC Bank, a paid plan) and a small one
with little read (Stylam Industries, Free). Figures, quotes and filing dates are MADE UP for the layout, as in the tests; the holdings come from
the tests' demo-company fixture under each name. None = no document: the question goes on as today."""
import copy
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, "tests")
from finlit.ask import answerfacts as AF, answerdoc as D  # noqa: E402

TODAY, OUT = date(2026, 12, 27), sys.argv[1]
HELD = json.loads((Path("tests") / "fixtures" / "answer_doc" / "holders.json").read_text())
Q = {"COM-02": "What are {c}'s business segments and how much does each bring in?", "COM-05": "What is {c}'s market share, and how has it changed?",
     "COM-19": "What are {c}'s contingent liabilities, and are any of them material?", "COM-25": "Who runs {c}, and what is their track record?",
     "COM-26": "How much is {c}'s CEO paid compared with the median employee?", "COM-27": "Are there related-party transactions at {c} worth knowing about?",
     "COM-28": "Has {c}'s auditor resigned or qualified the accounts recently?", "COM-31": "Have FIIs or mutual funds been buying or selling {c}?",
     "COM-32": "Have {c}'s insiders bought or sold shares recently?", "COM-37": "When are {c}'s next results, and the record date for the dividend?",
     "COM-41": "What are the main risks to {c}'s business?", "COM-43": "How volatile is {c}'s stock (beta, 52-week range) compared with the market?",
     "COM-44": "Are there any accounting red flags in {c}'s latest annual report?"}


def annual(sections, filed="2026-08-05"):
    pages, out = ["Cover"], {}
    for sec, quotes in sections.items():
        pages.append(" ".join(quotes))
        out[sec] = [{"point": "x", "page": len(pages), "quote": q} for q in quotes]
    return {"kind": "Annual report", "filed": filed, "link": "https://example.invalid/ar.pdf", "pages": pages, "article": {"sections": out}}


def cell(v, p, basis="consolidated", page=12):
    return {"period": p, "revenueCr": v, "basis": basis, "document": {"kind": "Results filing", "filed": "2026-05-10", "page": page, "link": "https://example.invalid/f.pdf"},
            "src": {"doc": f"annual results, {p}", "url": "https://example.invalid/f.pdf"}}


def mixbody(segs, basis="consolidated"):
    return {"mix": {"business": {"quarters": [], "years": ["FY26", "FY25"], "segments": [{"segment": n, "quarters": [], "years": [cell(a, "FY26", basis), cell(b, "FY25", basis)]}
                                                                                         for n, (a, b) in segs]}}, "missing": {"geography": {"reason": "not_printed"}}}


OWN = {"RELIANCE": (50.10, 0.00, 19.60, 1.20, 19.20, -1.40, 11.00, 0.20, 0.10, 0.00), "HDFCBANK": (0.0, 0.0, 35.80, 4.10, 48.10, -3.90, 16.00, -0.20, 0.10, 0.00),
       "STYLAMIND": (54.60, 0.00, 9.80, 2.30, 4.20, -0.60, 31.40, -1.70, 0.00, 0.00)}          # made up, each company's own (HDFC Bank has no promoters)


def holders(sym, name):
    h = copy.deepcopy(HELD)
    p, pc, d, dc, f, fc, r, rc, g, gc = OWN[sym]
    h["insights"]["table"] = [{"key": "promoters", "label": "Promoters", "now": p, "change_1y": pc}, {"key": "dii", "label": "Domestic institutions", "now": d, "change_1y": dc},
                              {"key": "fii", "label": "Foreign institutions", "now": f, "change_1y": fc}, {"key": "public", "label": "Retail & others", "now": r, "change_1y": rc},
                              {"key": "government", "label": "Government", "now": g, "change_1y": gc}]
    return {"symbol": sym, "name": name, **h}


FIL = lambda d, line, title: {"item_date": d, "line": line, "title": title, "link": "https://example.invalid/x.pdf"}
REC = lambda d, on: {"item_date": d, "category": "Record Date", "title": "Record date for dividend", "lead": f"The Company has fixed {on} as the record date for the purpose of final dividend.", "link": "https://example.invalid/rd.pdf"}
NOTICE = {"item_date": date(2026, 12, 22), "category": "Board Meeting Intimation", "link": "https://example.invalid/n.pdf", "title": "Board Meeting Intimation for Financial Results",
          "lead": "HDFC Bank Limited has informed the Exchange about Board Meeting to be held on 16-Jan-2027 to inter-alia consider and approve the Unaudited Financial results for the quarter ended December 31, 2026."}
READER = {"files": {"none": 125, "failed": 5, "not_form": 729, "no_text": 32, "ok": 51}}

companies = {
    "large": ({"symbol": "RELIANCE", "name": "Reliance Industries", "short": "Reliance", "subsidiaries": True, "filings_since": date(2025, 1, 2),
               "mix": mixbody([("Oil to Chemicals (O2C)", (560000.0, 590000.0)), ("Retail", (330000.0, 300000.0)), ("Digital Services", (150000.0, 132000.0)), ("Oil and Gas", (22000.0, 25000.0))]),
               "group": {"industry": "Refineries & Marketing", "rows": [{"symbol": s, "name": n, "revenue_cr": v, "period": "FY26", "basis": "consolidated", "main_share": m} for s, n, v, m in (
                   ("RELIANCE", "Reliance Industries", 1040000.0, 52.0), ("IOC", "Indian Oil", 860000.0, 90.0), ("BPCL", "Bharat Petroleum", 500000.0, 95.0), ("HINDPETRO", "Hindustan Petroleum", 450000.0, 96.0))]},
               "annual": annual({"contingent": ["Claims against the company not acknowledged as debts relate mainly to income tax and customs matters under appeal."],
                                 "related_parties": ["Transactions with related parties were entered into in the ordinary course of business and on an arm's length basis."],
                                 "auditor": ["We have issued an unmodified opinion on the consolidated financial statements."],
                                 "governance": ["The Board comprises fourteen directors, of whom seven are independent directors."],
                                 "risks": ["Volatility in crude oil prices could affect the margins of the oil to chemicals business.",
                                           "Changes in government policy on fuel pricing may affect realisations in the domestic market.",
                                           "Competition in the telecom market could put pressure on average revenue per user.",
                                           "Cyber attacks on the digital platforms could disrupt services and harm customer trust."]}),
               "filings": [FIL(date(2026, 9, 1), "Management change", "Appointment of Mr A Kumar as Chief Financial Officer under Regulation 30 of SEBI LODR"),
                           FIL(date(2026, 4, 2), "Management change", "Re-appointment of the Managing Director"),
                           FIL(date(2026, 7, 10), "Related party", "Approval of material related party transactions with a subsidiary")],
               "insider": {"rows": [], "reader": READER}, "insider_since": date(2026, 11, 28),
               "calendar": [date(2026, 10, 17), date(2027, 1, 19)], "events": {"actions": [{"date": "2026-08-14", "type": "Final dividend", "amount": 5.5}]},
               "stock": {"quote": {"high52": 1608.8, "low52": 1114.85, "price": 1405.2, "asOf": "2026-12-26T15:30:00+05:30"}},
               "stats": {"available": True, "from": "2021-12-27", "to": "2026-12-26", "volatility": {"current": 22.4}, "drawdown": {"max": {"pct": -31.0}}},
               "prism": {"observations": {"beta": 0.94, "benchmark": "Nifty 50"}, "technical": {"asOf": "2026-12-24"}},
               "checks": {"fy": "FY26", "basis": "consolidated", "f": {"score": 6}, "m": {"score": -2.6}, "z": {"score": 2.9}}}, "gold"),
    "bank": ({"symbol": "HDFCBANK", "name": "HDFC Bank", "short": "HDFC Bank", "subsidiaries": True, "filings_since": date(2025, 1, 2),
              "mix": mixbody([("Retail Banking", (260000.0, 220000.0)), ("Wholesale Banking", (120000.0, 110000.0)), ("Treasury", (90000.0, 85000.0)), ("Insurance services", (100000.0, 80000.0))]),
              "annual": annual({"contingent": ["Contingent liabilities include guarantees given on behalf of constituents and bills for collection."],
                                "auditor": ["In our opinion, the financial statements give a true and fair view; we have issued an unmodified opinion."],
                                "risks": ["Deterioration in the credit quality of borrowers could increase loan losses and provisions.",
                                          "Changes in interest rates may compress the net interest margin.",
                                          "Failure of technology systems could disrupt banking services to customers."]}),
              "filings": [FIL(date(2026, 10, 5), "Management change", "Appointment of Mr S Iyer as Group Head, Retail Assets")],
              "insider": {"rows": [{"person": "Rahul Sharma", "category": "designated person", "direction": "disposed", "shares": 12000, "afterPct": 0.01, "tradeTo": "2026-12-19",
                                    "filed": "2026-12-22", "formName": "Insider trade (Form C)", "link": "https://example.invalid/c1.pdf"},
                                   {"person": "Asha Rao", "category": "director", "direction": "acquired", "shares": 2000, "tradeTo": "2026-12-02", "filed": "2026-12-04",
                                    "formName": "Insider trade (Form C)", "link": "https://example.invalid/c2.pdf"}], "reader": READER}, "insider_since": date(2026, 11, 28),
              "calendar": [date(2026, 10, 18)], "filings_dates": [NOTICE, REC(date(2026, 6, 20), "27-Jun-2026")],
              "events": {"actions": [{"date": "2026-06-27", "type": "Final dividend", "amount": 22.0}]},
              "risk_figures": [{"match": "credit quality", "label": "Gross bad loans as a share of loans", "value": 1.42, "unit": "pct2", "period": "Sep 2026",
                                "source": {"name": "HDFC Bank, results filing, asset quality", "link": "https://example.invalid/r.pdf", "date": "2026-10-18"}}],
              "stock": {"quote": {"high52": 1020.5, "low52": 760.0, "price": 980.3, "asOf": "2026-12-26T15:30:00+05:30"}},
              "stats": {"available": True, "from": "2021-12-27", "to": "2026-12-26", "volatility": {"current": 18.9}, "drawdown": {"max": {"pct": -25.4}}},
              "prism": {"observations": {"beta": 0.88, "benchmark": "Nifty 50"}, "technical": {"asOf": "2026-12-24"}}, "checks": None}, "silver"),
    "small": ({"symbol": "STYLAMIND", "name": "Stylam Industries", "short": "Stylam", "filings": [], "calendar": [date(2026, 11, 10)], "insider": {"rows": [], "reader": READER},
               "insider_since": date(2026, 11, 28), "stock": {"quote": {"high52": 2650.0, "low52": 1720.0, "price": 2210.0, "asOf": "2026-12-26T15:30:00+05:30"}},
               "stats": {"available": True, "from": "2021-12-27", "to": "2026-12-26", "volatility": {"current": 36.0}, "drawdown": {"max": {"pct": -48.0}}},
               "prism": {"observations": {"beta": 1.21, "benchmark": "Nifty Smallcap 100"}, "technical": {"asOf": "2026-12-24"}}, "checks": None}, "basic"),
}

docs = {}
for kind, (who, tier) in companies.items():
    short = who["short"]
    d37 = {**who, "filings": who.get("filings_dates", who.get("filings", []))}
    run = {"COM-02": lambda q: AF.mix(who, q), "COM-05": lambda q: AF.market_share({**who, "main": AF.main_part(who.get("mix"))}, q), "COM-19": lambda q: AF.words(who, "contingent", q),
           "COM-25": lambda q: AF.words(who, "management", q), "COM-26": lambda q: AF.pay(who, q), "COM-27": lambda q: AF.words(who, "related_parties", q),
           "COM-28": lambda q: AF.words(who, "auditor", q), "COM-31": lambda q: AF.institutions(holders(who["symbol"], who["name"]), q),
           "COM-32": lambda q: AF.insiders(who, q), "COM-37": lambda q: AF.dates(d37, q, TODAY), "COM-41": lambda q: AF.words(who, "risks", q),
           "COM-43": lambda q: AF.volatility(who, q, tier), "COM-44": lambda q: AF.redflags(who, q, tier)}
    for qid, f in run.items():
        q = Q[qid].format(c=short)
        assert AF.asked(q) is not None or qid == "COM-31", (qid, q)
        doc = f(q)
        if doc is not None:
            assert D.validate(doc) == [], (kind, qid, D.validate(doc))
        docs[f"{qid} · {kind} ({who['name']}, plan {tier})"] = {"question": q, "doc": doc}
json.dump(docs, open(f"{OUT}/thirteen.json", "w"), indent=1, ensure_ascii=False, default=str)
with open(f"{OUT}/thirteen.txt", "w") as fh:
    for k, v in sorted(docs.items()):
        fh.write(f"=== {k}\nQ: {v['question']}\n" + (D.to_text(v["doc"]) if v["doc"] else "(no document: the question goes on as today)") + "\n\n")
print(len(docs), sum(1 for v in docs.values() if v["doc"] is None))
