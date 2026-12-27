import json
from pathlib import Path

from finlit.analytics.scoring import PILLARS
from finlit.normalize import ratios, statements
from finlit.normalize.glossary import METRICS, TERMS, describe
from finlit.screener.catalog import CATALOG

ROOT = Path(__file__).resolve().parents[2]


def _ratio_keys():
    keys = {v[0] for fam in ratios.FAMILY_MAP.values() for v in fam.values()} | set(ratios.GROWTH_MAP.values())
    return keys | {"opm", "npm", "cfo_to_pat", "fcf_to_pat", "sales_growth_latest", "profit_growth_latest", "market_cap", "dividend_yield", "pe", "pb", "ps", "pfcf",
                   "ev_ebitda", "exceptional_share", "sales_cagr", "profit_cagr", "liabilities_to_assets", "dividend_payout", "rsi14"}


def test_every_shown_key_has_a_complete_entry():
    keys = _ratio_keys() | {m.key for m in CATALOG} | {i[0] for p in PILLARS.values() for i in p["inputs"]}
    keys |= set(statements.PL_FIELDS) | set(statements.BS_FIELDS) | set(statements.CF_FIELDS) | {"net_profit_continuing", "discontinued_profit"}
    missing = sorted(k for k in keys if k not in METRICS)
    assert not missing, missing
    for k, e in METRICS.items():
        for f in ("label", "unit", "group", "what", "read", "why", "formula", "term"):
            assert e.get(f) is not None and (e[f] != "" or f == "unit"), (k, f)
        assert e["term"] in TERMS, k
        assert e["better"] in ("higher", "lower", None)


def test_terms_complete_and_unique():
    assert len(TERMS) == 1296         # 448 + the 812 new terms of the team's 1,000-term glossary (task #381) + Short selling (reported), 27 Nov 2026 + 12 the question bank asks for (task #843) + 2 and 20 (FinLit AI, 22 Dec 2026) + Target price (EST-11, 24 Dec 2026) + 8 for beginners' "difference between" pairs (Saving, Return, Cash flow, Equity fund, NPS, PPF, Spot price, Futures price; OWN-AI, 26 Dec 2026) + Profit, Investing, Debenture (the coordinator, 26 Dec 2026); 27 Dec 2026: 11 names and acronyms added and the two Loan-to-value entries merged into one, then Sovereign Gold Bond taken out (its source was a PIB page read after PIB refused FinLit)
    for t in TERMS.values():
        assert t["meaning"] and t["why"] and t["how"] and t["topic"], t["term"]


def test_no_advice_wording():
    text = " ".join(t["meaning"] + t["why"] + t["how"] for t in TERMS.values()).lower()
    for bad in ("run a red-flag check on every stock before buying", "more attractive", "before buying small"):
        assert bad not in text


def test_website_copy_in_sync():
    f = ROOT / "frontend/src/content/glossary.json"
    if f.exists():
        assert json.loads(f.read_text(encoding="utf-8"))["terms"] == list(TERMS.values())


def test_describe_unknown_key():
    assert describe("zzz") == {"key": "zzz", "label": "zzz"}


def test_the_glossary_does_not_spell_out_how_scores_are_made():
    """9 Nov 2026 pages update: the model stays on the server. No score weights, label cut-offs, point values or look-back lengths in the public text."""
    import re
    bad = re.compile(r"0\.40 / 0\.30|capped at \+|top 30%|bottom 30%|\b(score|pillar|prism|coverage) weights?\b|look-back of|study (shows|found)", re.I)
    for t in TERMS.values():
        for f in ("meaning", "why", "how", "formula", "finlit"):
            assert not bad.search(t.get(f, "")), (t["term"], f)


def test_the_renamed_terms_keep_their_old_names_as_search_words():
    # task #262 renamed the two size terms again (four sizes); each keeps every name it had before as a search word
    old = {"Company size (Large, Mid, Small, Micro)": ["Company size (Large, Mid, Small)", "Company size bands (mega cap to nano cap)"],
           "Large cap, mid cap, small cap and micro cap": ["Large cap, mid cap and small cap"],
           "Standout (strong and early)": ["Leader flag"]}
    for new, olds in old.items():
        t = TERMS[new] if new in TERMS else next(x for x in TERMS.values() if x["term"] == new)
        for was in olds:
            assert was in t["aliases"], (new, was)


def test_the_company_reports_ratio_i_texts_never_name_a_provider():
    """Task #660 (13 Dec v2 pack, rows 13-d4 and 13-if1): readers do not know who "the provider" is; the i's of P/E, P/B, EV/EBITDA, ROE, ROCE and
    Debt/equity on the company report say where the figure comes from in plain words instead."""
    for key in ("pe", "pb", "ev_ebitda", "roe", "roce", "debt_to_equity"):
        d = describe(key)
        text = f"{d.get('what', '')} {d.get('read', '')} {d.get('formula', '')} {d.get('note', '')}".lower()
        assert "provider" not in text, key
        assert "company's filings" in d.get("formula", ""), key
