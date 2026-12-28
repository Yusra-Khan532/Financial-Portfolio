"""OWN-AI (the coordinator's C2, 27 Dec 2026, from B7's reach list): "How are equity and debt mutual funds taxed now?" (MFD-23) read fund flows
and fund categories, while FinLit Learn's income-tax doc says it: its "What it covers" (equity funds at flat rates by holding period, debt funds
bought on or after 1 April 2023 at slab rates) and its "Tax on investment gains" (the rates). The doc is read for its own sections, as the GST doc
is, and only for tax on what it covers. Texts below are the doc's shape, shortened."""
from finlit.ask import ladder
from test_ladder_section_picks_own import GW, doc

TAX = "/learn/economy/income-tax-and-capital-gains"
MFD_23 = "How are equity and debt mutual funds taxed now?"
TAX_DOC = doc("Income tax and capital gains", [
    ("glance", "At a glance", "Income tax slabs are unchanged for 2026-27: no tax up to ₹12 lakh of taxable income under the new regime."),
    ("slabs", "Slab rates, 2026-27", "Under the new regime the rate rises by 5 points every ₹4 lakh, from nil up to ₹4 lakh to 30% above ₹24 lakh."),
    ("what", "What it covers", "Gains on listed shares and equity mutual funds are taxed at flat rates set by how long they were held; gains on debt "
                               "funds bought on or after 1 April 2023 are added to income and taxed at slab rates."),
    ("cg", "Tax on investment gains", "Equity gains are taxed at 20% within 12 months and 12.5% after, with the first ₹1.25 lakh of long-term gains "
                                      "each year free of tax.")])


def test_tax_on_what_the_doc_covers_reads_its_own_sections(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    assert ladder.economy_docs(MFD_23) == [(TAX, ("what", "cg"))]
    assert ladder.economy_docs("What tax do I pay on selling shares held for two years?") == [(TAX, ("what", "cg"))]
    assert ladder.economy_docs("What is LTCG on equity?") == [(TAX, ("what", "cg"))]
    assert ladder.economy_docs("What are the income tax slabs this year?") == [(TAX, ("glance", "slabs"))]


def test_never_for_tax_the_doc_does_not_cover():
    for q in ("How are REIT distributions taxed?", "How is a bond fund taxed for an NRI?", "What is the tax on gold ETFs?",
              "Did Reliance pay more tax this year?", "What is the corporate tax rate?", "What is the repo rate?",
              # the 623: shares held abroad are taxed otherwise; grandfathering and PMS comparisons the doc does not cover
              "How are US stocks held by an Indian resident reported in the tax return (Schedule FA)?", "How are shares taxed in the U.S.?",
              "How can someone in India invest in US stocks, and what are the costs and taxes?",
              "How do I calculate tax on selling shares I bought in 2015 (grandfathering)?",
              "Compare PMS and mutual funds on cost, tax, transparency and minimums."):
        assert ladder.economy_docs(q) == [], q
    assert ladder.economy_docs("What GST rates apply to cement?") == [("/learn/economy/gst-rates-and-council", ("rates", "glance", "changed"))]


async def test_mfd_23_is_answered_from_the_income_tax_doc(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    gw = GW({TAX: TAX_DOC})
    got = await ladder.no_model(gw, MFD_23, intro=ladder.DATA_INTRO_NO_MODEL)
    t = got["text"]
    assert got["rung"] == "data" and gw.asked[0] == TAX, (gw.asked, t)
    assert "debt funds bought on or after 1 April 2023" in t and "12.5% after" in t     # both parts: the explained shape leads with the rates
    assert "Income tax slabs are unchanged" not in t                       # the slabs answer another question


def test_the_ask_patterns_are_linear():
    import time
    for rx in [ladder.ECONOMY_DOCS[-1][0]] + [a for a, _ in ladder.ECONOMY_DOCS[-1][2]]:   # below the depth the module-wide check walks
        for u in ("tax ", "equity funds taxed ", "bonds? ", "a" * 3 + " "):
            t = time.perf_counter()
            list(rx.finditer(u * 4000))
            assert time.perf_counter() - t < 0.5, (rx.pattern[:40], u)
