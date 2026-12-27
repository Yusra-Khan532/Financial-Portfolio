"""B43 and B58: two concept docs checked against their primary sources. B58 (investing outside India) cites the overseas limits where they stand now, and says what SEBI told AMFI in March 2024 (the coordinator,
27 Dec 2026, from KC-1's check). Sources read: SEBI Master Circular for Mutual Funds of 20 Mar 2026, para 13.11.2 (page 211 of 748: US$1 billion
per fund and US$7 billion in all for overseas securities; US$300 million and US$1 billion for overseas ETFs); "Policy related letters/email
issued by SEBI as on March 20, 2026", item 140 (SEBI email to AMFI of 19 Mar 2024: US$951 million of the US$1 billion used on 29 Feb 2024; stop
subscriptions intending to invest in overseas ETFs from 1 Apr 2024)."""
import json
from pathlib import Path

DOC = Path(__file__).resolve().parents[1] / "finlit/learn/data/concepts/B58.json"


def text() -> str:
    return json.dumps(json.loads(DOC.read_text(encoding="utf-8")), ensure_ascii=False)


def test_b58_cites_the_master_circular_of_march_2026_not_the_2024_one():
    t = text()
    assert "SEBI Master Circular for Mutual Funds, 20 Mar 2026, para 13.11.2" in t
    assert "para 12.19" not in t and "27 Jun 2024" not in t
    assert "attachdocs/mar-2026/1774024028162.pdf" in t                     # the Master Circular itself, not a scheme document quoting it


def test_b58_keeps_the_amounts():
    t = text()
    for words in ("US$7 billion", "US$1 billion", "US$300 million"):
        assert words in t


def test_b58_says_sebi_paused_overseas_etf_subscriptions_and_that_finlit_has_not_read_a_lifting():
    t = text()
    assert "On 19 Mar 2024 SEBI told AMFI to have fund houses stop subscriptions meant for overseas ETFs from 1 Apr 2024" in t
    assert "US$951 million of the US$1 billion was in use" in t
    assert "still lists this, and FinLit found nothing on whether it has been lifted" in t
    assert "can stop taking new money when its limit is used" not in t
    assert "item 140" in t


# B43 (state development loans and RBI Retail Direct): the portal's products include Floating Rate Savings Bonds, 2020 (Taxable) (the coordinator,
# 27 Dec 2026). Source: the portal's own FRSB FAQ, read 27 Dec 2026 (issuer, ₹1,000 with no maximum, residents only, 7 years, interest on 1 Jan
# and 1 Jul, the NSC rate plus 0.35%, named as a link, never as today's figure). Taken out, by the coordinator's rulings of 27 Dec 2026: the
# Ministry of Finance's features of 26 Jun 2020 (read on PIB after PIB had refused FinLit's requests) and the RBI press release 2023-2024/1164 of
# 23 Oct 2023 with its "announced on 23 October 2023" (read on www.rbi.org.in after that host refused FinLit on 23 Dec 2026).
B43 = DOC.parent / "B43.json"


def test_b43_names_the_floating_rate_savings_bonds_on_retail_direct_from_the_portals_own_faq():
    t = json.dumps(json.loads(B43.read_text(encoding="utf-8")), ensure_ascii=False)
    assert "The portal also offers Sovereign Gold Bonds and the Floating Rate Savings Bonds, 2020 (Taxable)" in t
    assert "linked to the National Savings Certificate rate plus 0.35%" in t
    assert "added on 23" not in t and "announced" not in t and "23 Oct 2023" not in t and "23 October 2023" not in t
    assert "prid=56614" not in t and "rbiretaildirect.org.in/#/FaqFrsb" in t
    assert "pib.gov.in" not in t and "₹100 a bond" not in t and "HUF" not in t and "26 Jun 2020" not in t
    assert "from ₹1,000 with no maximum" in t and "persons resident in India (not NRIs)" in t and "Interest is paid on 1 Jan and 1 Jul" in t
