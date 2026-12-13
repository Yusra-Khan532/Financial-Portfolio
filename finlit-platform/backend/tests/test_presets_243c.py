"""Task #243 round 3a (screeners pack v4: R5 and version 4): the thirteen new screens' rules, their order and own columns, the score-history and results fields
they read, the "F&O stocks only" and "Liquid only" filters with their counts, the promoter cap (D3), and the i notes and NEW tag the API sends."""
import json
from datetime import date
from types import SimpleNamespace

from starlette.datastructures import QueryParams

from finlit.presets import api, engine
from finlit.presets import service as svc
from finlit.presets.registry import ALL, BANNED_WORDS, BY_ID, NEW_ADV
from finlit.screener.data import Table
from finlit.screener.ready import READY

AS_OF = date(2026, 11, 19)


def row(sym, mcap=5000, **m):
    m.setdefault("market_cap", mcap)
    return {"symbol": sym, "name": sym.title(), "sector": "S", "industry": "I", "band": "mixed", "metrics": json.dumps(m)}


def pz(final=70, label="HEALTHY", st=10, lt=10, status="RATED", **extra):
    return {"prism_final": final, "prism_status": status, "prism_label": label, "prism_fundamental": 60, "prism_valuation": 60, "prism_quality": 60, "prism_risk": 60,
            "prism_st_score": st, "prism_lt_score": lt, "prism_st": "Positive", "prism_lt": "Positive", **extra}


def run(pid, rows, prism=None, fno=None):
    t = Table(rows, {}, {}, fno)
    return engine.run(engine.Frame(t, prism or {}, AS_OF), BY_ID[pid])


def syms(body):
    return [r["symbol"] for r in body["rows"]]


# ---------------------------------------------------------------------------------------------------------------- the registry
def test_the_new_screens_in_their_groups_with_words_and_i_notes():
    adv = {p.id: p.group for p in NEW_ADV}
    assert adv == {"strong-results": "growth", "dividend-payers": "value-income", "turnarounds": "value-income", "rating-downgrades": "safety", "institutions-buying": "ownership",
                   "promoter-buying": "ownership", "fresh-results": "growth", "weak-results": "safety"}
    assert not [p.id for p in ALL if p.id.startswith("basic-") or p.tab != "advanced"]       # task #283: the Basic tab's screens (on the retired FinLit IQ) are gone
    for p in NEW_ADV:
        assert p.tab == "advanced" and p.added == "2026-11-19" and p.status == "live"
        assert p.card_text and p.how_it_works and len(p.about) == 2 and len(p.about[1]) == 3, p.id          # "What it shows", then three "How to use it" points
        text = " ".join([p.name, p.card_text, p.about[0], *p.about[1], *p.how_it_works, *p.notes]).lower()
        for w in BANNED_WORDS + ("hold", "avoid", "reduce", "accumulate", "target"):
            assert f" {w} " not in f" {text} ", (p.id, w)
        assert "finlit iq" not in text, p.id
    # task #659: the Result (the Results page's verdict) first, then sales and profit growth (RULE-CHANGES, own columns)
    assert [c.label for c in BY_ID["fresh-results"].columns if c.key.startswith("res_") or c.key == "verdict"] == ["Result", "Sales growth", "Profit growth", "Declared"]
    assert [c.label for c in BY_ID["rating-downgrades"].columns if c.key.startswith(("prism_before", "prism_change"))] == ["Prism before", "Rating before", "Scored on", "Change"]


# ---------------------------------------------------------------------------------------------------------------- each rule on a small universe
def test_strong_results_dividend_payers_and_institutions_buying():
    good = dict(verdict="Good", verdict_rank=4)
    rows = [row("A", q_sales_yoy=15, q_profit_yoy=40, dividend_yield=3, div_years=6, own_fii_chg_1q=0.6, own_dii_chg_1q=0.7, own_promoters_chg_1y=0),
            row("B", q_sales_yoy=25, q_profit_yoy=60, dividend_yield=2.5, div_years=5, own_fii_chg_1q=0.4, own_dii_chg_1q=0.6, own_promoters_chg_1y=0),
            row("C", q_sales_yoy=14.9, q_profit_yoy=90, dividend_yield=4, div_years=4, own_fii_chg_1q=1, own_dii_chg_1q=1, own_promoters_chg_1y=-2),
            row("D", q_sales_yoy=50, q_profit_yoy=50, dividend_yield=5, div_years=6, own_fii_chg_1q=1, own_dii_chg_1q=1, own_promoters_chg_1y=0),
            row("E", mcap=800, q_sales_yoy=50, q_profit_yoy=50, dividend_yield=5, div_years=6, own_fii_chg_1q=1, own_dii_chg_1q=1, own_promoters_chg_1y=0),
            row("F", q_sales_yoy=50, q_profit_yoy=70, dividend_yield=1, div_years=6, own_fii_chg_1q=0.5, own_dii_chg_1q=0.4, own_promoters_chg_1y=0)]
    prism = {"A": pz(70, **good), "B": pz(82, "STRONG", verdict="Strong", verdict_rank=5), "C": pz(70, **good), "D": pz(54.9, "WEAK", **good), "E": pz(80, **good),
             "F": pz(55, "AVERAGE", verdict="In line", verdict_rank=3)}
    # task #659 (RULE-CHANGES 1): sales 15%+, profit 20%+, Prism 55+ and a Strong or Good result; D under 55, F only In line, C misses the sales bar
    assert syms(run("strong-results", rows, prism)) == ["B", "A"]                       # largest profit growth first
    assert syms(run("dividend-payers", rows, prism)) == ["A", "B"]                      # yield first; C paid in only 4 of 6 years
    # task #659 (RULE-CHANGES 13): foreign + domestic together 1 point or more, Prism 55+, ordered by the combined figure; F has 0.9; the promoters are not read
    body = run("institutions-buying", rows, prism)
    assert syms(body) == ["C", "A", "B"] and [r["inst"] for r in body["rows"]] == [2.0, 1.3, 1.0] and body["rows"][0]["inst_chg_both"] == 2.0
    assert [c["label"] for c in body["columns"] if c["band"] == "This screen"][:3] == ["Institutions", "Foreign inst.", "Domestic inst."]


def test_turnarounds_start_from_a_weak_rating_a_month_ago():
    # task #659 (RULE-CHANGES 11): profit up 50%+, Prism a month ago under 55, higher now and 40 or more; ordered as before by the short-term view
    rows = [row(s, q_profit_yoy=60) for s in "ABCD"] + [row("E", q_profit_yoy=49.9), row("F", q_profit_yoy=80)]
    prism = {"A": pz(55, st=45, prism_before=43), "B": pz(41, st=25, prism_before=40), "C": pz(70, st=45, prism_before=55), "D": pz(43, st=45, prism_before=43),
             "E": pz(60, prism_before=40), "F": pz(60, st=50)}
    body = run("turnarounds", rows, prism)
    assert syms(body) == ["A", "B"]          # C was not weak a month ago; D has not risen; E's profit misses; F has no score a month ago (never guessed)
    assert body["rows"][0]["prism_month_ago"] == 43 and [c["label"] for c in body["columns"] if c["band"] == "This screen"][:3] == ["Profit growth", "Prism change", "Sales growth"]


def test_promoter_buying_keeps_rises_of_half_a_point_to_ten_points():
    rows = [row("A", own_promoters_chg_1q=2.0, own_promoters=55), row("B", own_promoters_chg_1q=0.5, own_promoters=40),
            row("VENKEYS", own_promoters_chg_1q=56.11, own_promoters=80), row("D", own_promoters_chg_1q=0.4, own_promoters=60)]
    prism = {s: pz(70) for s in ("A", "B", "VENKEYS", "D")}
    body = run("promoter-buying", rows, prism)
    assert syms(body) == ["A", "B"] and body["rows"][0]["own_promoters_chg_1q"] == 2.0      # D3: the 56-point jump is a reclassification, not buying


def test_a_sound_rating_is_prism_only_the_retired_score_is_never_read():
    rows = [row("A", overall=90, q_sales_yoy=30, q_profit_yoy=30), row("B", overall=90, q_sales_yoy=30, q_profit_yoy=30)]
    assert syms(run("strong-results", rows, {"A": pz(70, verdict="Strong", verdict_rank=5), "B": {"verdict": "Strong", "verdict_rank": 5}})) == ["A"]   # B: no Prism rating


# ---------------------------------------------------------------------------------------------------------------- score history: before, change, same model
def test_move_fields_change_is_now_minus_before_and_band_moves():
    f = svc.move_fields("prism", 61.0, 72.0, date(2026, 11, 3), svc.band_of, svc.BAND_NAMES)
    assert f == {"prism_before": 72.0, "prism_before_rating": "Healthy", "prism_before_day": "2026-11-03", "prism_change": -11.0, "prism_band_up": 0.0, "prism_band_down": 1.0}
    assert svc.move_fields("prism", None, 55.0, date(2026, 10, 27), svc.band_of, svc.BAND_NAMES) == {}      # no score today: no row, never a guess
    assert not hasattr(svc, "iq_band_of") and not hasattr(svc, "IQ_NAMES")                                    # task #283: the retired score's moves are not worked out


def test_rating_downgrades_on_every_row_change_adds_up():
    rows = [row(s, overall=o) for s, o in (("A", 70), ("B", 60), ("C", 75), ("D", 50))]
    prism = {"A": pz(60, **svc.move_fields("prism", 60, 72, date(2026, 11, 3), svc.band_of, svc.BAND_NAMES)),      # Healthy -> Average: a band down
             "B": pz(55, **svc.move_fields("prism", 55, 62, date(2026, 11, 3), svc.band_of, svc.BAND_NAMES)),      # 7 points, same band: not listed
             "C": pz(66, **svc.move_fields("prism", 66, 78, date(2026, 11, 3), svc.band_of, svc.BAND_NAMES)),      # 12 points down, same band: listed
             "D": pz(50)}
    body = run("rating-downgrades", rows, prism)
    assert syms(body) == ["A", "C"] or syms(body) == ["C", "A"]
    for r in body["rows"]:
        assert round(r["prism_final"] - r["prism_before"], 1) == r["prism_change"]       # pack R5: score now - score before = Change, on every row
    assert syms(body)[0] == "A" or body["rows"][0]["prism_change"] <= body["rows"][1]["prism_change"]


class _Conn:
    def __init__(self, prism_rows):
        self.p, self.sql = prism_rows, []

    async def fetch(self, sql, *args):
        assert "model_version IS NOT DISTINCT FROM" in sql        # the same scoring model as the newest row only
        self.sql.append(sql)
        return self.p

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


async def test_score_moves_read_the_histories_into_the_frame_fields():
    conn = _Conn([{"symbol": "A", "day": date(2026, 11, 3), "final": 72.0}])
    store = SimpleNamespace(pool=SimpleNamespace(acquire=lambda: conn))
    prism = {"A": pz(60)}
    await svc._score_moves(store, prism, AS_OF)
    assert prism["A"]["prism_change"] == -12.0 and prism["A"]["prism_before_day"] == "2026-11-03"
    assert not any(k.startswith("iq_") for k in prism["A"]) and "B" not in prism          # task #283: the retired score's history is not read
    assert all("score_history" not in s for s in conn.sql)


# ---------------------------------------------------------------------------------------------------------------- the results screens
def test_results_window_takes_the_last_week_with_numbers_and_the_page_verdict():
    rr = [{"symbol": "A", "date": "2026-11-18", "hasNumbers": True, "verdict": "Strong", "revenueYoY": 30.0, "profitYoY": 45.0, "npmChange": 2.1},
          {"symbol": "B", "date": "2026-11-12", "hasNumbers": True, "verdict": "Loss", "revenueYoY": -5.0, "profitYoY": -120.0, "npmChange": -6.0},
          {"symbol": "C", "date": "2026-11-11", "hasNumbers": True, "verdict": "Strong", "revenueYoY": 30.0, "profitYoY": 45.0, "npmChange": 1.0},   # 8 days back: outside
          {"symbol": "D", "date": "2026-11-17", "hasNumbers": False, "verdict": None},
          {"symbol": "E", "date": "2026-11-16", "hasNumbers": True, "verdict": None, "revenueYoY": 1.0, "profitYoY": 1.0, "npmChange": 0.0}]
    f = svc.results_fields(rr, AS_OF)
    assert sorted(f) == ["A", "B", "E"]
    assert f["A"]["res_rank"] == 5 and f["B"]["res_rank"] == 0 and f["E"]["res_rank"] is None and f["A"]["res_declared"] == "2026-11-18"
    # task #659 (RULE-CHANGES 2): Fresh results = declared in the last 2 sessions (on or after the session before the list's day, 18 Nov)
    assert (f["A"]["res_fresh2"], f["B"]["res_fresh2"], f["E"]["res_fresh2"]) == (1.0, 0.0, 0.0)
    v = svc.verdict_fields([rr], AS_OF)
    rows = [row(s, overall=70, q_profit_yoy=x) for s, x in (("A", 45.0), ("B", -120.0), ("E", 1.0))]
    prism = {s: pz(70, **f[s], **v[s]) for s in "ABE"}
    fresh, weak = run("fresh-results", rows, prism), run("weak-results", rows, prism)
    assert syms(fresh) == ["A"] and syms(weak) == []          # E was not judged; B lost money: a Loss is not a Weak or Poor result (RULE-CHANGES 4)
    r = fresh["rows"][0]
    assert (r["res_declared"], r["verdict"], r["res_sales_yoy"], r["res_profit_yoy"]) == ("2026-11-18", "Strong", 30.0, 45.0)
    assert syms(run("fresh-results", [row(s, overall=90) for s in "ABE"], {s: dict(f[s]) for s in "ABE"})) == []   # no Prism rating: not sound, whatever the retired score


# ---------------------------------------------------------------------------------------------------------------- filters, D3 on the Stock screener, the API's i and NEW
def test_fno_and_liquid_filters_with_their_counts():
    rows = [{"symbol": "A", "market_cap": 60000, "fno": 1.0, "turnover20_cr": 55.0}, {"symbol": "B", "market_cap": 20000, "fno": 0.0, "turnover20_cr": 12.5},
            {"symbol": "C", "market_cap": 5000, "fno": None, "turnover20_cr": 3.0}, {"symbol": "D", "market_cap": 5000, "fno": 1.0, "turnover20_cr": None}]
    req = lambda qs: SimpleNamespace(query_params=QueryParams(qs))      # noqa: E731
    pick = lambda qs: [r["symbol"] for r in api._filtered(req(qs), rows)]   # noqa: E731
    assert pick("fno=1") == ["A", "D"] and pick("liquid=1") == ["A", "B"] and pick("fno=1&liquid=1") == ["A"]
    f = api._facets(rows, api._tests(api._bar(req("liquid=1")), None))
    assert (f["fno"], f["liquid"]) == (1, 2)                             # F&O given Liquid on; Liquid ignores itself
    body = run("strong-results", [row("A", q_sales_yoy=30, q_profit_yoy=30, turnover20_cr=55)], {"A": pz(70, verdict="Good", verdict_rank=4)}, fno={"A": True})
    assert body["rows"][0]["fno"] == 1.0 and body["rows"][0]["turnover20_cr"] == 55.0     # every row carries what the two filters read


def test_promoters_and_funds_buying_is_capped_at_ten_points():
    buying = next(r for r in READY if r.id == "buying")
    assert buying.rules["own_promoters_chg_1y"] == {"min": 0.25, "max": 10}


def test_api_sends_the_i_and_the_new_tag_for_two_weeks():
    p = BY_ID["promoter-buying"]
    assert api._about(p)["use"] and len(api._about(p)["use"]) == 3 and api._about(BY_ID["momentum-leaders"]) is None
    assert api._is_new(p, date(2026, 11, 19)) and api._is_new(p, date(2026, 12, 3)) and not api._is_new(p, date(2026, 12, 4))
    assert not api._is_new(BY_ID["momentum-leaders"], date(2026, 11, 19))
    body = api._with_meta({"notes": ["Other"]}, p)
    assert body["isNew"] in (True, False) and body["about"]["shows"].startswith("Companies where the promoters") and body["notes"][0].startswith("Holdings come from") and body["notes"][-1] == "Other"
