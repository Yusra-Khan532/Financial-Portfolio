"""Task #469 (29 Nov 2026), no database: why the PDF leads read 0.00 and why NSE files were refused.

Live after #1134 (29 Nov 2026, 14:02 UTC): the filing-text job read 161 PDF leads and was refused 40 times by nsearchives.nseindia.com (403, also
through the relay); every Not-scored filing of the 15 re-measure companies links to that host, and documents still read 99.7% neutral with a PDF lead.
1. NSE serves its archive at nsearchives.nseindia.com and nsearchives.nseindia.in (the same files, task #221). The shared fetcher only ever asked .com,
   so a file .com refused counted as refused. Now it is asked once at .in (its robots.txt obeyed, the same agent, relay and budget) first.
2. The lead was the cover letter's procedural sentences when the PDF gives no blank line after the subject ("Sub: ... Credit Rating" ran into
   "Pursuant to Regulation 30 ..., we inform that ICRA has downgraded ..."), or when "please find enclosed" came after a regulation lead-in, plus the
   office address and "also available on the website" lines. The model reads only the first 128 tokens, so it read the furniture: exactly 0.00."""
import asyncio

import httpx
import pytest

from finlit import filing_text as F
from finlit import sentiment as S
from finlit.earnings import transcripts as T
from tests.test_filing_text_365 import LETTER

COM = "https://nsearchives.nseindia.com/corporate/AXISBANK1_27112026192512_SE_Intimation_Credit_rating_signed.pdf"
IN = COM.replace(".com/", ".in/")
PDF = b"%PDF-1.4 the file"
RELAY = ("https://relay.example.workers.dev", "k")


async def nosleep(_):
    return None


def fetcher(handler, relay=None):
    f = T.Fetcher(budget=20, transport=httpx.MockTransport(handler), sleep=nosleep, pause=0, relay=relay)
    if relay is None:
        f.relay = None
    return f


def run(coro):
    return asyncio.run(coro)


# ------------------------------------------------------------------ 1. NSE's other archive address
def test_a_file_the_com_archive_refuses_is_read_at_the_in_archive_before_it_counts_as_refused():
    seen = []

    def handler(req):
        seen.append((req.url.host, req.url.path, req.headers.get("user-agent")))
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(403, text="Access Denied") if req.url.host == "nsearchives.nseindia.com" else httpx.Response(200, content=PDF)

    f = fetcher(handler)
    assert run(f.pdf(COM)) == PDF and f.from_mirror == 1
    assert [(h, p) for h, p, _ in seen] == [("nsearchives.nseindia.com", "/robots.txt"), ("nsearchives.nseindia.com", "/corporate/" + COM.rsplit("/", 1)[1]),
                                            ("nsearchives.nseindia.in", "/robots.txt"), ("nsearchives.nseindia.in", "/corporate/" + COM.rsplit("/", 1)[1])]
    assert all(ua == T.NSE_BROWSER_UA for _, _, ua in seen)        # task #221's rule: NSE files with the browser agent, at both addresses
    assert run(f.pdf(IN)) == PDF                                    # a .in link: .com first (Fetcher.canonical), then .in
    run(f.aclose())


def test_the_in_archive_is_asked_through_the_relay_as_com_is():
    hosts = []

    def handler(req):
        if req.url.host == "relay.example.workers.dev":
            target = httpx.URL(req.url.params["u"])
            hosts.append(("relay", target.host))
            if target.path == "/robots.txt":
                return httpx.Response(404, headers={"x-relay": "1"})
            ok = target.host == "nsearchives.nseindia.in"
            return httpx.Response(200 if ok else 403, content=PDF if ok else b"denied", headers={"x-relay": "1"})
        hosts.append(("direct", req.url.host))
        return httpx.Response(403)                                  # AWS is refused directly at both addresses

    f = fetcher(handler, relay=RELAY)
    assert run(f.pdf(COM)) == PDF
    assert ("relay", "nsearchives.nseindia.in") in hosts and ("relay", "nsearchives.nseindia.com") in hosts
    run(f.aclose())


def test_when_both_archives_refuse_the_first_refusal_stands_and_neither_is_asked_again_in_the_run():
    asked = []

    def handler(req):
        asked.append(str(req.url))
        return httpx.Response(404) if req.url.path == "/robots.txt" else httpx.Response(403)

    f = fetcher(handler)
    with pytest.raises(T.Blocked) as e:
        run(f.pdf(COM))
    msg = str(e.value)
    assert msg.startswith("nsearchives.nseindia.com refused the request (403)") and "nsearchives.nseindia.in refused it too" in msg
    assert "robots.txt" not in msg                                  # the job reads "robots.txt" as "leave the host": a refusal must not say it
    n = len(asked)
    with pytest.raises(T.Blocked):
        run(f.pdf(COM.replace("signed", "other")))
    assert len(asked) == n and f.from_mirror == 0                    # polite: both addresses left alone for the run once they refused
    run(f.aclose())


def test_robots_txt_is_never_worked_around_and_other_hosts_have_no_mirror():
    asked = []

    def disallow(req):
        asked.append(req.url.host)
        return httpx.Response(200, text="User-agent: *\nDisallow: /corporate/\n") if req.url.path == "/robots.txt" else httpx.Response(200, content=PDF)

    f = fetcher(disallow)
    with pytest.raises(T.Blocked, match="robots.txt disallows"):
        run(f.pdf(COM))
    assert asked == ["nsearchives.nseindia.com"]                     # .com's own rules forbid it: .in is not asked
    run(f.aclose())

    asked.clear()

    def bse(req):
        asked.append(req.url.host)
        return httpx.Response(404) if req.url.path == "/robots.txt" else httpx.Response(403)

    g = fetcher(bse)
    with pytest.raises(T.Blocked):
        run(g.pdf("https://www.bseindia.com/xml-data/corpfiling/AttachLive/a.pdf"))
    assert set(asked) == {"www.bseindia.com"}
    run(g.aclose())
    assert T.Fetcher.mirror("https://nsearchives.nseindia.com/a.pdf") == "https://nsearchives.nseindia.in/a.pdf"
    assert T.Fetcher.mirror("https://www.nseindia.com/a.pdf") is None and T.Fetcher.mirror("http://nsearchives.nseindia.com/a.pdf") is None
    assert T.Fetcher.host_ok("https://nsearchives.nseindia.in/a.pdf") and not T.Fetcher.host_ok("https://www.nseindia.in.evil.example/a.pdf")


# ------------------------------------------------------------------ 2. the lead is the announcement, not the cover letter
ADDRESSEE = ["AXIS/CO/CS/592/2026-27", "27th November 2026", "The Senior Vice President", "Listing Department", "National Stock Exchange of India Limited",
             "Exchange Plaza, 5th Floor,", "Bandra-Kurla Complex, Bandra (East)", "Mumbai – 400 051", "NSE Symbol: AXISBANK", "BSE Scrip Code: 532215",
             "Dear Sir(s),"]
SIGNATURE = ["Request you to take the above on record.", "Thanking You.", "Yours faithfully,", "For Axis Bank Limited", "Sandeep Poddar",
             "Company Secretary", "Encl.: As above",
             "Axis Bank Limited, 'Axis House', C-2, Wadia International Centre, Pandurang Budhkar Marg, Worli, Mumbai – 400 025.",
             "Registered Office: 'Trishul', 3rd Floor, Opp. Samartheswar Temple, Law Garden, Ellisbridge, Ahmedabad – 380 006. CIN: L65110GJ1993PLC020769"]
# No blank lines anywhere, as many letters' text layers come out of pypdf.
DOWNGRADE = "\n".join(ADDRESSEE + [
    "Sub: Intimation under Regulation 30 of the SEBI (Listing Obligations and Disclosure Requirements) Regulations, 2015 - Credit Rating",
    "Pursuant to Regulation 30 of the SEBI (Listing Obligations and Disclosure Requirements) Regulations, 2015, we would like to inform",
    "that ICRA Limited, vide its letter dated November 26, 2026, has downgraded the long-term rating of the Company's bank facilities",
    "to [ICRA]A- (Negative) from [ICRA]A (Stable), citing weaker than expected operating performance and a rise in debt."] + SIGNATURE)
PRESS = "\n".join(ADDRESSEE + [
    "Sub: Press Release",
    "Pursuant to Regulation 30 of SEBI (Listing Obligations and Disclosure Requirements) Regulations, 2015, please find enclosed herewith a copy of the",
    "press release titled \"Acme wins Rs. 2,400 crore highway order from NHAI\" being issued by the Company today.",
    "The same is also being made available on the website of the Company at www.acme.com."] + SIGNATURE)
PRESS_PAGE_2 = ("Acme wins Rs. 2,400 crore highway order from NHAI\nMumbai, November 26, 2026: Acme Limited has won an order worth Rs. 2,400 crore\n"
                "from the National Highways Authority of India to build a 6-lane expressway, its largest order so far.")
RATING_TABLE = "\n".join(ADDRESSEE + [
    "SUB.: INTIMATION OF CREDIT RATING", "REF.: REGULATION 30 OF SEBI (LISTING OBLIGATIONS AND DISCLOSURE REQUIREMENTS) REGULATIONS, 2015",
    "Pursuant to Regulation 30 read with Para A of Part A of Schedule III of the SEBI Listing Regulations, please find below details of the credit rating",
    "assigned to the Bank:", "Sr. No. Name of the Credit Rating Agency Instrument Rating Rating Action",
    "1 S&P Global Ratings Proposed USD 600 million senior unsecured notes of the Bank BBB- (Stable) Assigned"] + SIGNATURE)
# The letter shape that reproduces the live 0.00 offline: a three-line subject naming the SEBI master circular, a body that opens with the regulation
# and the circular, points at an annexure and at the website, and only then says what happened. On main the model read the circular and the
# pointers in its first 128 tokens: an order of Rs 3,100 crore and a downgrade both scored 0.00 with the exported model; now +0.98 and -1.00.
def long_cover(subject_end, news):
    return "\n".join(ADDRESSEE + [
        "Sub: Disclosure under Regulation 30 of the SEBI (Listing Obligations and Disclosure Requirements) Regulations, 2015 read with",
        f"SEBI Master Circular No. SEBI/HO/CFD/PoD2/CIR/P/0155 dated November 11, 2024 – Intimation regarding {subject_end[0]}", subject_end[1],
        "In compliance with Regulation 30 read with Para B of Part A of Schedule III of the SEBI (Listing Obligations and Disclosure Requirements) "
        "Regulations, 2015 and the SEBI Master Circular No. SEBI/HO/CFD/PoD2/CIR/P/0155 dated November 11, 2024, the details of the event, as "
        "required under the said circular, are enclosed as Annexure A.",
        "This intimation is also being made available on the website of the Company at www.acmepower.com, and the same may be accessed at the link below.",
        news] + SIGNATURE)


ORDER_LONG = long_cover(("receipt of", "order"), "The Company has received a letter of award worth Rs. 3,100 crore from NTPC Limited for the main plant package "
                        "of the 2 x 800 MW Lara thermal power project, the largest single order in its history.")
DOWN_LONG = long_cover(("credit", "rating"), "ICRA Limited has downgraded the long-term rating of the Company's bank facilities to [ICRA]BBB+ (Negative) "
                       "from [ICRA]A- (Stable), on weaker cash flows and delays in receivables from state utilities.")
FURNITURE = ("Pursuant", "Regulation 30", "please find", "enclosed", "website", "take the above", "Wadia", "400 025", "Registered Office", "Sandeep",
             "Sr. No.", "Scrip Code", "Dear Sir")


def test_a_subject_line_with_no_blank_line_after_it_no_longer_swallows_the_letters_body():
    lead = F.lead_of([DOWNGRADE])
    assert lead.startswith("ICRA Limited, vide its letter dated November 26, 2026, has downgraded the long-term rating")
    for gone in FURNITURE + ("Credit Rating Pursuant", "would like to inform"):
        assert gone.lower() not in lead.lower(), gone


def test_please_find_enclosed_after_a_regulation_lead_in_is_left_out_and_the_enclosure_speaks():
    lead = F.lead_of([PRESS, PRESS_PAGE_2])
    assert lead.startswith("Acme wins Rs. 2,400 crore highway order from NHAI. ") and "has won an order worth Rs. 2,400 crore" in lead
    assert lead.count("Acme wins") == 1
    for gone in FURNITURE:
        assert gone.lower() not in lead.lower(), gone
    alone = F.lead_of([PRESS])                 # the letter alone carries only its enclosure's title: that title, never the "please find enclosed"
    assert alone == "Acme wins Rs. 2,400 crore highway order from NHAI."
    assert S.gate(True, "Press Release", "Acme Limited has informed the Exchange about Press Release", None, alone, "pdf")["text"] == ""   # under 80: Not scored


def test_a_long_cover_letter_gives_way_to_what_happened():
    order, down = F.lead_of([ORDER_LONG]), F.lead_of([DOWN_LONG])
    assert order == ("Receipt of order. The Company has received a letter of award worth Rs. 3,100 crore from NTPC Limited for the main plant package "
                     "of the 2 x 800 MW Lara thermal power project, the largest single order in its history.")
    assert down.startswith("ICRA Limited has downgraded the long-term rating")             # "Credit rating" alone is too short a subject to keep
    for lead in (order, down):
        for gone in FURNITURE + ("Circular", "SEBI/HO", "Annexure", "Read with", "Schedule III", "may be accessed"):
            assert gone.lower() not in lead.lower(), gone


def test_a_rating_table_keeps_its_row_and_loses_its_header_and_the_pointer_to_it():
    lead = F.lead_of([RATING_TABLE])
    assert lead.startswith("1 S&P Global Ratings Proposed USD 600 million senior unsecured notes") and "BBB- (Stable) Assigned" in lead
    for gone in FURNITURE + ("Name of the Credit Rating Agency", "details of the credit rating"):
        assert gone.lower() not in lead.lower(), gone


def test_the_letters_that_already_read_well_are_unchanged():
    lead = F.lead_of(["\n".join(LETTER)])
    assert lead.startswith("CRISIL Ratings Limited (CRISIL), on September 3, 2026 has assigned/reaffirmed") and "CRISIL A1+" in lead
    assert F.lead_of(["\n".join(x for x in LETTER if x)]) == lead     # with or without blank lines
    assert F._sentences("Rs. 2,400 crore. No. 5 is here. Acme Ltd. won it. B. Kumar signed.") == ["Rs. 2,400 crore.", "No. 5 is here.", "Acme Ltd. won it.", "B. Kumar signed."]


def test_the_model_reads_the_news_first():
    """MAX_TOKENS is 128 (about 500 characters): the words that carry the direction now open the text the model reads."""
    down = S.gate(True, "Credit Rating", "Acme Limited has informed the Exchange about Credit Rating", None, F.lead_of([DOWNGRADE]), "pdf")
    up = S.gate(True, "Press Release", "Acme Limited has informed the Exchange about Press Release", None, F.lead_of([PRESS, PRESS_PAGE_2]), "pdf")
    assert down["source"] == up["source"] == "pdf"
    assert "downgraded" in down["text"][:200] and "Pursuant" not in down["text"]
    assert "has won an order" in up["text"][:300] and "please find" not in up["text"]


def test_the_lead_rules_version_is_recorded():
    assert F.LEAD_RULES == "lead-2"


@pytest.mark.skipif(not (S.MODEL_DIR / "model.onnx").exists(), reason="the exported sentiment model is not here (scripts/export_sentiment_model.py)")
def test_with_the_real_model_an_order_win_reads_positive_and_a_downgrade_negative():
    m = S.Model(S.MODEL_DIR)

    def score(cat, lead):
        return m.score([S.gate(True, cat, "Acme Power Limited has informed the Exchange about " + cat, None, lead, "pdf")["text"]])[0].score

    assert score("Bagging/Receiving of orders/contracts", F.lead_of([ORDER_LONG])) > 0.5
    assert score("Credit Rating", F.lead_of([DOWN_LONG])) < -0.5
    assert score("Credit Rating", F.lead_of([DOWNGRADE])) < -0.5
    assert score("Press Release", F.lead_of([PRESS, PRESS_PAGE_2])) > 0.5
