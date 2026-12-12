"""Task #656 (FinLit MF, ETF and SIP Pulse change list, "Filter layout: move filters to the top"): the /etfs list's filter bar asks the list API for
a fund house, traded a day (rupees crore) and price vs NAV, and shows each fund house with its number of ETFs. The expense ratio range is tested with
the expense ratios themselves, in test_etf.py. The fixtures are the 17 real ETFs of test_etf.py."""
from finlit import etf
from test_etf import api, store                                                     # noqa: F401  (fixtures)


async def test_every_list_answer_names_the_fund_houses_with_their_counts(api):
    for qs in ("", "?asset=gold", "?sort=name&order=asc"):                         # the ready-made default page and a worked-out one
        b = (await api.get("/api/etf" + qs)).json()
        fh = b["fundHouses"]
        assert fh and all(set(h) == {"name", "count"} and h["count"] > 0 for h in fh)
        assert [h["count"] for h in fh] == sorted((h["count"] for h in fh), reverse=True)
    every = (await api.get("/api/etf?limit=100")).json()["items"]
    want = {}
    for i in every:
        if i["fundHouse"]:
            want[i["fundHouse"]] = want.get(i["fundHouse"], 0) + 1
    assert {h["name"]: h["count"] for h in (await api.get("/api/etf")).json()["fundHouses"]} == want     # counted over every listed ETF


async def test_one_fund_house_keeps_only_its_etfs(api):
    top = (await api.get("/api/etf")).json()["fundHouses"][0]
    b = (await api.get("/api/etf", params={"house": top["name"]})).json()
    assert b["total"] == top["count"] and {i["fundHouse"] for i in b["items"]} == {top["name"]} and b["universe"] == 17
    assert (await api.get("/api/etf", params={"house": "No Such AMC"})).json()["total"] == 0               # an unknown name matches nothing
    both = (await api.get("/api/etf", params={"house": top["name"], "asset": "gold"})).json()                # with another filter, both apply
    assert all(i["assetClass"] == "gold" and i["fundHouse"] == top["name"] for i in both["items"])


async def test_traded_a_day_in_rupees_crore_and_price_vs_nav(api):
    every = (await api.get("/api/etf?limit=100")).json()["items"]
    have = sorted(i["avgTurnover"] for i in every if i["avgTurnover"] is not None)
    cut = have[len(have) // 2] / 1e7                                                 # the middle ETF's figure, in crore
    b = (await api.get(f"/api/etf?turnoverMin={cut}")).json()
    assert b["total"] == sum(1 for v in have if v / 1e7 >= cut) and all(i["avgTurnover"] / 1e7 >= cut for i in b["items"])
    assert b["excluded"] == sum(1 for i in every if i["avgTurnover"] is None)        # no figure: left out and counted
    lo = (await api.get(f"/api/etf?turnoverMax={cut}")).json()
    assert all(i["avgTurnover"] / 1e7 <= cut for i in lo["items"]) and lo["total"] + b["total"] >= len(have)
    p = (await api.get("/api/etf?premiumMin=0")).json()
    assert p["total"] == sum(1 for i in every if i["premium"] is not None and i["premium"] >= 0) and all(i["premium"] >= 0 for i in p["items"])
    assert (await api.get("/api/etf?turnoverMin=abc")).json()["total"] == 17                                 # an unusable bound is ignored
    assert "ter" in etf.EXTRA_FILTERS and "turnover" in etf.EXTRA_FILTERS
