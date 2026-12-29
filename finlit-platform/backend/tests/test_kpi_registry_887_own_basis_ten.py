"""Task #887 (A13, the coordinator's correctness fix of 22 Dec): the ten group-5 industries' and Autos' KPIs that each company prints on its
own basis are never compared across companies (comparable=False), as A14 did for IT, Pharma and Cement and the banks' NIM, PCR and credit
cost: a measure the company defines (a per-unit figure on its own mix, a growth or a share on its own base, a ratio on its own capacity or
portfolio) is read against the company's own past, never ranked or charted side by side. Industry-standard measures stay comparable."""
from finlit.kpireg import registry as R

OWN = {("autos", "asp"), ("autos", "ev_share"), ("telecom", "arpu"), ("telecom", "churn"), ("steel", "steel_ebitda_t"),
       ("nonferrous", "nf_ebitda_t"), ("fmcg", "volume_growth"), ("fmcg", "gross_margin"), ("fmcg", "ad_spend_pct"),
       ("chemicals", "capacity_utilisation"), ("capgoods", "book_to_bill"), ("hotels", "occupancy"), ("hotels", "arr"), ("hotels", "revpar"),
       ("retail", "ssg")}
TEN = ("autos", "power", "telecom", "steel", "nonferrous", "fmcg", "chemicals", "realty", "capgoods", "airlines", "hotels", "retail")


def test_the_company_defined_kpis_of_autos_and_the_ten_industries_are_never_compared():
    off = {(i.key, k.id) for i in R.INDUSTRIES if i.key in TEN for k in i.kpis if not k.comparable}
    assert off == OWN


def test_industry_standard_measures_stay_comparable_and_the_public_registry_says_which():
    on = {(i.key, k.id) for i in R.INDUSTRIES if i.key in TEN for k in i.kpis if k.comparable}
    assert {("power", "plf"), ("power", "renewable_share"), ("airlines", "load_factor"), ("chemicals", "export_share"), ("realty", "presales"),
            ("capgoods", "order_book"), ("steel", "steel_sales")} <= on
    hotels = next(i for i in R.INDUSTRIES if i.key == "hotels")
    pub = {k["id"]: k["comparableAcrossCompanies"] for k in R.public(hotels)["kpis"]}
    assert pub["arr"] is False and pub["rooms"] is True
