"""Writes docs/finlit-ai/answer-doc/: the contract's JSON schema and the example documents the page is drawn against, from the figures in
tests/fixtures/answer_doc and tests/test_writer_company_block.py. Run from backend/: python scripts/answer_doc_examples.py"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_writer_company_block import BANK_REG, FIN  # noqa: E402

from finlit.ask import (  # noqa: E402
    answerabout,
    answeradvice,
    answercalc,
    answercompare,
    answerconcept,
    answerdoc,
    answerfill,
    answergate,
    answerheld,
    answerholders,
    answermove,
    answerpeers,
    answermeasure,
    answerrank,
    answerreport,
    answersector,
    answersplit,
    answerseries,
    answertopic,
    answervalue,
    answerwords,
    companywords,
)

PAID, FREE = ("free", "paid"), ("free",)            # what a paying member may read of the reports, and a Free one
OUT = ROOT.parent / "docs" / "finlit-ai" / "answer-doc"
NAMES = (("HDFCBANK", "HDFC Bank", "bank"), ("IDEA", "Vodafone Idea", False), ("ITC", "ITC", False), ("RELIANCE", "Reliance Industries", False),
         ("BAJFINANCE", "Bajaj Finance", "nbfc"),
         ("MARUTI", "Maruti Suzuki", False), ("TMPV", "Tata Motors Passenger Vehicles", False))

INDUSTRY = {"HDFCBANK": "Banks", "IDEA": "Telecom - Services", "ITC": "Diversified FMCG", "RELIANCE": "Petroleum Products", "BAJFINANCE": "Finance",
            "MARUTI": "Automobiles", "TMPV": "Automobiles"}


def files() -> dict:
    held = json.loads((ROOT / "tests" / "fixtures" / "answer_doc" / "quarterly.json").read_text())
    docs = {f"results-{s.lower()}": answerfill.results(s, n, held[s], lender=ln, words=companywords.company_words(s, PAID)) for s, n, ln in NAMES}
    about = json.loads((Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "answer_doc" / "about.json").read_text(encoding="utf-8"))
    for s, n in (("TITAN", "Titan Company"), ("DIXON", "Dixon Technologies"), ("ETERNAL", "Eternal")):          # companies the filler was not built on
        docs[f"results-{s.lower()}"] = answerfill.results(s, n, about[s]["fin"], words=companywords.company_words(s, PAID))
    docs["results-itc-free"] = answerfill.results("ITC", "ITC", held["ITC"], words=companywords.company_words("ITC", FREE))
    docs["results-made-up-bank-with-ratios"] = answerfill.results("SAHYBANK", "Sahyadri Bank", FIN, BANK_REG, lender="bank")
    short = copy.deepcopy(held["RELIANCE"])
    q = short["quarterly"]["pl"]
    q["periods"], q["periodEnds"], q["rows"] = q["periods"][-3:], q["periodEnds"][-3:], {k: v[-3:] for k, v in q["rows"].items()}
    docs["results-no-year-earlier-quarter"] = answerfill.results("RELIANCE", "Reliance Industries", short)
    ratios = json.loads((ROOT / "tests" / "fixtures" / "answer_doc" / "ratios.json").read_text())      # the seven companies' own, 24 Dec 2026
    who = {s: {"symbol": s, "name": n, "lender": ln, "fin": held[s], "industry": INDUSTRY[s], "ratios": ratios[s], "words": companywords.company_words(s, PAID),
               "short": n.replace("Passenger Vehicles", "PV")} for s, n, ln in NAMES}
    # Vodafone Idea's balance sheet as served on 27 Dec 2026: it owes more than it owns
    who["IDEA"]["fin"] = {**held["IDEA"], "yearly": {"bs": {"rows": {"total_equity": [-70320.2, -35758.0]}}}}
    for pair in (("MARUTI", "TMPV"), ("HDFCBANK", "BAJFINANCE"), ("RELIANCE", "ITC", "IDEA"), ("HDFCBANK", "ITC")):
        docs["comparison-" + "-".join(s.lower() for s in pair)] = answercompare.compare([who[s] for s in pair])
    about = json.loads((ROOT / "tests" / "fixtures" / "answer_doc" / "about.json").read_text())        # as served on 27 Dec 2026
    for s, n, ln in (("TITAN", "Titan Company", False), ("DIXON", "Dixon Technologies", False), ("ETERNAL", "Eternal", False), ("RELIANCE", "Reliance Industries", False), ("HDFCBANK", "HDFC Bank", "bank")):
        w = {"symbol": s, "name": n, "lender": ln, **about[s], "words": companywords.company_words(s, PAID)}
        docs[f"overview-{s.lower()}"], docs[f"change-{s.lower()}"], docs[f"lately-{s.lower()}"] = answerabout.overview(w), answerabout.change(w), answerabout.lately(w, "2026-12-27")
        docs[f"advice-{s.lower()}"] = answeradvice.advice(w, "Should I buy it now?")
    docs["change-dixon-free"] = answerabout.change({"symbol": "DIXON", "name": "Dixon Technologies", "lender": False, **about["DIXON"], "words": companywords.company_words("DIXON", FREE)})
    dixon = {"symbol": "DIXON", "name": "Dixon Technologies", "lender": False, **about["DIXON"]}
    paid, free = ({**dixon, "words": companywords.company_words("DIXON", k)} for k in (PAID, FREE))
    docs["overview-dixon-free"], docs["advice-dixon-free"] = answerabout.overview(free), answeradvice.advice(free, "Should I buy it now?")
    docs["measure-dixon-margin"] = answermeasure.measure([paid], "Why has its profit margin been so low?")
    for sym, name, q in (("SUNPHARMA", "Sun Pharmaceutical Industries", "How did Sun Pharma's US business do in the latest year, and why does it matter?"),
                         ("LT", "Larsen & Toubro", "Summarise Larsen & Toubro's order book and what it says about the next two years.")):
        docs[f"report-{sym.lower()}"] = answerreport.company({"symbol": sym, "name": name, "words": companywords.company_words(sym, PAID)}, q)
    docs["report-bajfinance-asset-quality"] = answerreport.company({"symbol": "BAJFINANCE", "name": "Bajaj Finance", "lender": "nbfc", "fin": held["BAJFINANCE"], "words": companywords.company_words("BAJFINANCE", PAID)},
                                                                   "Explain Bajaj Finance's asset quality over the last five quarters in plain language.")
    who["TMCV"] = {"symbol": "TMCV", "name": "Tata Motors Commercial Vehicles", "short": "Tata Motors CV", "lender": False, "fin": held["TMCV"], "ratios": ratios["TMCV"], "industry": "Commercial Vehicles"}
    docs["comparison-maruti-tata-motors-four-things"] = answercompare.compare(
        [who["MARUTI"], who["TMPV"]], "Compare Maruti Suzuki and Tata Motors: business, growth, profitability and debt.",
        note="Tata Motors split in two: cars and Jaguar Land Rover (Tata Motors PV) and trucks (Tata Motors CV).", aside=who["TMCV"])
    demo = ROOT.parent / "frontend" / "public" / "demo" / "RELIANCE"            # the site's own demo company, as saved on 29 Sep 2026
    docs["move-reliance"] = answermove.move("RELIANCE", "Reliance Industries", json.loads((demo / "price-1Y.json").read_text()), None,
                                            json.loads((demo / "events.json").read_text()), "Why did Reliance fall last month?")
    docs["concept-pe"] = answerconcept.about("What is a P/E ratio, and how should I read it for an Indian bank versus an IT company?", {"TITAN": about["TITAN"]["ratios"], "HDFCBANK": about["HDFCBANK"]["ratios"], "INFY": ratios["INFY"]})
    docs["concept-roe-roce"] = answerconcept.about("What is the difference between ROE and ROCE?", {"TITAN": about["TITAN"]["ratios"], "INFY": ratios["INFY"]})
    docs["concept-cement-earns"] = answerconcept.earns("cement", {}, companywords.company_words("ULTRACEMCO", PAID))
    brent = json.loads((ROOT / "tests" / "stress_launch" / "macro_live_2026-11-13.json").read_text())["series"]["brent_d"]["points"]          # as served on 13 Nov 2026
    for name, q in (("report-crude-oil", "What is happening with crude oil prices, and which Indian sectors does it affect?"), ("report-crude-oil-companies", "Which listed companies are most exposed to crude oil prices?"),
                    ("report-crude-oil-simply", "Explain crude oil prices to me as a beginner."), ("report-small-caps", "What are the biggest risks for Indian small-cap investors right now?"),
                    ("report-gst-vehicles", "What GST changes in the last year affected car and two-wheeler makers, and how?"), ("report-bank-owners", "How are mutual funds and foreign investors positioned in Indian banks this year?"),
                    ("report-it-shares", "Why have Indian IT stocks moved the way they have over the last three months?"),
                    ("report-reit", "What is a REIT in India, and how have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?")):
        docs[name] = answertopic.topic(q, PAID, {"brent": brent, "banks": json.loads((ROOT / "tests" / "fixtures" / "answer_doc" / "bank_owners.json").read_text())})
    held = json.loads((ROOT / "tests" / "fixtures" / "answer_doc" / "holders.json").read_text())                    # the same demo company
    demo_who = {"symbol": "RELIANCE", "name": "Reliance Industries", **held}
    docs["measure-reliance-dividends"], docs["measure-reliance-owners"] = answerholders.dividends(demo_who), answerholders.holders(demo_who, "How much of it is pledged?")
    made = {"ALPHA": ("Alpha (made up)", 52.0, 11.0, 24.0), "BETA": ("Beta (made up)", 41.0, 12.0, 18.0), "GAMMA": ("Gamma (made up)", 25.0, 9.5, 9.0), "DELTA": ("Delta (made up)", 33.0, 8.0, 15.0)}          # made-up companies: the shape only
    alpha = {"symbol": "ALPHA", "name": "Alpha (made up)", "names": {k: v[0] for k, v in made.items()}, "ratios": {"latest": {"pe": {"value": 52.0, "period": "TTM"}}}, "shut": True,          # as a Free member gets it
        "peers": {"figures": {k: {"pe": v[1], "sales_cagr": v[2], "roe": v[3], "as_of": "2026-12-26"} for k, v in made.items()}}}
    docs["valuation-made-up"] = answervalue.value(alpha)
    docs["ranking-made-up"] = answerrank.rank({"level": "basic_industry", "nse": "Private Sector Bank", "label": "private sector banks", "n": 4, "by": "marketCap"}, [
        {"symbol": k, "name": v[0], "marketCap": 1000 * v[1], "netProfit": None if k == "DELTA" else 100 * v[2], "profitYoY": None if k == "DELTA" else v[3], "periodEnd": "2026-09-30"} for k, v in made.items()], "2026-09-30")
    docs["sector-defence"] = answersector.sector("Explain India's defence and aerospace sector: the listed companies, what drives their orders, and the main risks.", PAID)
    for name, q in (("calc-sip", "How much will a \u20b910,000 monthly SIP grow to in 15 years at 12% a year?"), ("calc-emi", "What is the EMI on a \u20b950 lakh loan at 8.5% for 20 years?"),
                    ("calc-prepay-or-invest", "Should I prepay my home loan or invest the money?"), ("calc-bull-call-spread", "Calculate the payoff of a bull call spread at expiry.")):
        docs[name] = answercalc.document(q)
    import test_answer_peers as beside          # the made-up paint makers of its tests: the shape only
    docs["howto-growth-in-the-price-made-up"], docs["measure-sales-beside-peers-made-up"] = answerpeers.priced(beside.firm()), answerpeers.gaining(beside.who())
    docs["valuation-ratios-named-made-up"] = answervalue.value(beside.named(), beside.BANK["COM-20"])
    docs["measure-margin-beside-peers-made-up"] = beside.margin()
    docs["report-reits-and-invits"] = answertopic.topic("What are REITs and InvITs, and how do they pay investors?", PAID, {})
    import test_answer_series as series          # made-up readings in the routes' own shape (only September 2026's inflation and the RBI's decisions are real)
    for name, q in (("inflation", "ECO-07"), ("inflation-and-repo", "ECO-22"), ("repo-rate", "CBK-01"), ("rupee", "CUR-01"), ("indices", "MKT-01"), ("nifty-returns", "MKT-02")):
        ask = answerseries.asked(series.BANK[q])
        docs[f"series-{name}-made-up"] = answerseries.document(ask, {n: series.ANSWERS.get(path) for n, path, _ in answerseries.reads(ask, series.TODAY)}, series.TODAY)
    real = json.loads((ROOT / "tests" / "fixtures" / "answer_doc" / "held.json").read_text())
    for s, n, key in (("HINDUNILVR", "Hindustan Unilever", "roe"), ("DMART", "Avenue Supermarts", "days")):
        docs[f"held-{key}-{s.lower()}"] = answerheld.make(key, {"symbol": s, "name": n, "lender": False, "words": None, **real[s]}, PAID, "")
    # what answersend adds to every answer: a split company's one line, and what a Free member's plan leaves out
    for k in ("results-tmpv",):
        docs[k] = answersplit.told(docs[k], "TMPV")
    who_free = {**free, "short": "Dixon", "more": True, "shut": True}
    for k, kind, w in (("results-itc-free", "results", {"name": "ITC", "more": True}), ("change-dixon-free", "change", who_free), ("overview-dixon-free", "overview", who_free), ("advice-dixon-free", "advice", who_free)):
        docs[k] = answergate.closed(docs[k], answergate.parts(kind, [w]))
    docs["valuation-made-up"] = answergate.closed(docs["valuation-made-up"], answergate.parts("valuation", [alpha]))
    docs = {k: {n: v for n, v in answerdoc.with_sources(d).items() if n != "reason"} for k, d in docs.items()}          # as the page gets it
    return {"schema": answerdoc.schema(), **docs, "word-requests-itc": answerwords.requests(docs["results-itc"])}


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, body in files().items():
        (OUT / f"{name}.json").write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
