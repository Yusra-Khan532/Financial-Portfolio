"""Task #469 (30 Nov 2026), no database: lead-3, the cover-letter furniture still in the model's 128 tokens after #1136.

Live on 30 Nov 2026 (06:25 UTC): news-sentiment scored 1,065 filings from their PDF leads, and documents still read 99% at exactly 0.00. 75 of the newest
NSE letters of 16 large companies were read offline with lead_of, the gate and the exported model. Most 0.00s are letters that state no direction (a
director re-appointed, a rating assigned, a call recording, a record date), and the "document" kind is meet schedules, recordings and transcripts by
nature. But in about one letter in four the first words the model read were still furniture, and the news came after it, or never inside 128 tokens:
  - the second line of a regulation reference a PDF wrapped ("REQUIREMENTS) REGULATIONS, 2015 (“SEBI LISTING REGULATIONS”)", every Axis Bank letter),
    or what _REGULATION left after a comma ("Regulations, 2015 (‘SEBI Listing Regulations’)", Bharti Airtel);
  - the letterhead of a letter with neither a salutation nor a "Sub:" label (Sun Pharma: "SUN HOUSE, Plot No. 201 B/1, ... Reaching People. Touching Lives");
  - "Madam/ Sir," and a reference code with its date ("CC/S&B/SD/2026-27/521 16.11.2026", SBI);
  - "Sincerely yours" or "With warm regards" and the signatory's name after them;
  - "We are sending herewith copy of the Press Release titled ..." (TCS), "This is for information of the Exchanges and the Members" (Tata Motors),
    "We further state and declare that ... true, correct and complete" (Bharti Airtel).
The letters below keep the real letters' line breaks (shortened)."""
import pytest

from finlit import filing_text as F
from finlit import sentiment as S

AXIS = """AXIS/CO/CS/478/2026-27
October 17, 2026
National Stock Exchange of India Limited
Exchange Plaza,
Plot No. C/1, “G” Block
Bandra-Kurla Complex
Bandra (E), Mumbai – 400 051
NSE Symbol: AXISBANK
BSE Limited
P. J. Towers,
Dalal Street
Fort, Mumbai – 400 001
BSE Scrip Code: 532215

Dear Sir/Madam,

REF.: DISCLOSURE UNDER REGULATION 30 OF THE SEBI (LISTING OBLIGATIONS AND DISCLOSURE
 REQUIREMENTS) REGULATIONS, 2015 (“SEBI LISTING REGULATIONS”)

SUB: APPOINTMENT OF SENIOR MANAGEMENT PERSONNEL

We wish to inform you that based on the recommendations of the Nomination and Remuneration
Committee and after due consideration, the Board of Directors of the Bank at its meeting held today,
has appointed Rahul Shukla as Group Head, Commercial and Bharat Banking of the Bank with effect
from October 19, 2026.

This is for your information and records.

Thanking you,

With warm regards,

For Axis Bank Limited

Sandeep Poddar
Company Secretary"""

BHARTI = """Bharti Airtel Limited
(a Bharti Enterprise)
Regd. Office: Airtel Center, Plot No. 16, Udyog Vihar, Phase-IV, Gurugram - 122015, India
T.: +91-124-4222222, F.: +91-124-4248063, Email: compliance.officer@bharti.in, Website: www.airtel.in
November 27, 2026
National Stock Exchange of India Limited
Symbol: BHARTIARTL/ AIRTELPP

Sub:  Disclosure under Regulation 30 of SEBI (Listing Obligations and Disclosure
Requirements), Regulations, 2015 (‘SEBI Listing Regulations’)

Dear Sir/ Ma’am,

Pursuant to Regulation 30 read with Clause 20 of Para A of Part A of Schedule III of SEBI
Listing Regulations read with relevant circular(s) and standard(s), we hereby submit the details
of Notice received by the Company from the Department of Telecommunications, imposing a penalty
of Rs. 2,20,000 for alleged violation of subscriber verification norms.

We further state and declare that the information and details in Annexure A in compliance with
the Regulation 30(13) of SEBI Listing Regulations, are true, correct and complete to the best
of our knowledge and belief.

Kindly take the same on record.

Thanking you,
Sincerely yours,

For Bharti Airtel Limited

Rohit Krishan Puri"""

SUNPHARMA = """Sun Pharmaceutical Industries Limited
SUN HOUSE, Plot No. 201 B/1,
Western Express Highway, Goregaon (E),
Mumbai 400063, India
Website: www.sunpharma.com
Reaching People. Touching Lives

23 November 2026

National Stock Exchange of India Limited   BSE Limited
Scrip Symbol: SUNPHARMA    Scrip Code: 524715

Intimation under Regulation 30 of SEBI (Listing Obligations and Disclosure Requirements)
Regulations, 2015 – International Credit Ratings

Pursuant to Regulation 30 read with Schedule III of the SEBI (Listing Obligations and Disclosure
Requirements) Regulations, 2015, we wish to inform you that S&P Global Ratings, vide its press release
dated 23 November 2026, has upgraded the long-term issuer credit rating of the Company to A- from BBB+,
with a stable outlook, on its stronger cash flows."""

SBI = """CC/S&B/SD/2026-27/521                                                   16.11.2026

Madam/ Sir,

Disclosure under Regulation 30 of the SEBI (LODR) Regulations, 2015
Update on acquisition of stake in CareEdge Global IFSC Limited (CGIL)

In continuation of our letter no. CC/S&B/SD/2025-26/602 dated 12.11.2025 regarding
acquisition of stake in CareEdge Global IFSC Limited (CGIL), we inform that State Bank of India
has completed acquisition of 29,70,000 equity shares in CGIL representing 9.90% stake in the
company.

Yours faithfully,

(Shima Devi)
AGM (Company Secretary)"""

TCS = """TCS/PR/SE/36/2026-27

November 4, 2026

Dear Sirs,

Sub: Press Release

We are sending herewith copy of the Press Release titled “TCS launches Industrial Intelligence Foundry to accelerate AI-led autonomy and engineering” which
will be disseminated shortly.

The Press release is self-explanatory.

Thanking you,

Yours faithfully,
For Tata Consultancy Services Limited

Yashaswin Sheth"""
TCS_PAGE_2 = ("TCS launches Industrial Intelligence Foundry to accelerate AI-led autonomy and engineering\nMUMBAI, November 4, 2026: Tata Consultancy "
              "Services (TCS) today launched its Industrial Intelligence Foundry, which will help manufacturers cut engineering cycle times and raise "
              "plant productivity with AI.")

TMPV = """November 24, 2026

Dear Sir/Madam,

Sub: Press Release – “Tata Motors Passenger Vehicles Limited to increase prices of its Cars & SUVs from December 2026”

Pursuant to Regulation 30 of the SEBI (Listing Obligations and Disclosure Requirements)
Regulations, 2015, we are enclosing herewith a Press Release issued by the Company on the captioned subject, the
content of which is self-explanatory.

This is for information of the Exchanges and the Members.

Yours faithfully,
Tata Motors Passenger Vehicles Limited

Maloy Kumar Gupta
Company Secretary & Chief Legal Officer"""

FURNITURE = ("REQUIREMENTS)", "Regulations, 2015", "Listing Regulations", "With warm regards", "Sincerely", "Sandeep Poddar", "Rohit Krishan Puri",
             "SUN HOUSE", "Plot No", "Reaching People", "Madam", "2026-27/521", "16.11.2026", "sending herewith", "self-explanatory",
             "information of the Exchanges", "state and declare", "true, correct and complete", "T.:", "Shima Devi", "Yashaswin")


def clean(lead):
    for gone in FURNITURE:
        assert gone.lower() not in lead.lower(), gone
    return lead


def test_the_wrapped_line_of_a_regulation_reference_and_the_closing_are_left_out():
    lead = clean(F.lead_of([AXIS]))
    assert lead.startswith("APPOINTMENT OF SENIOR MANAGEMENT PERSONNEL. Based on the recommendations of the Nomination and Remuneration Committee")


def test_what_the_regulation_leaves_after_a_comma_and_the_declaration_are_left_out():
    lead = clean(F.lead_of([BHARTI]))
    assert lead.startswith("The details of Notice received by the Company from the Department of Telecommunications, imposing a penalty of Rs. 2,20,000")


def test_a_letter_with_no_salutation_and_no_subject_label_starts_after_its_letterhead():
    lead = clean(F.lead_of([SUNPHARMA]))
    assert lead.startswith("International Credit Ratings S&P Global Ratings, vide its press release dated 23 November 2026, has upgraded")


def test_madam_sir_and_a_reference_code_with_its_date_are_left_out():
    lead = clean(F.lead_of([SBI]))
    assert lead.startswith("Update on acquisition of stake in CareEdge Global IFSC Limited (CGIL)") and lead.endswith("representing 9.90% stake in the company.")
    assert "our letter no. CC/S&B/SD/2025-26/602" in lead          # a reference inside a sentence is the letter's own words: kept


def test_sending_herewith_keeps_only_the_title_it_quotes_and_the_release_speaks():
    lead = clean(F.lead_of([TCS, TCS_PAGE_2]))
    assert lead.startswith("TCS launches Industrial Intelligence Foundry to accelerate AI-led autonomy and engineering. ")
    assert "cut engineering cycle times" in lead and lead.count("TCS launches") == 1


def test_for_information_of_the_exchanges_is_left_out():
    lead = clean(F.lead_of([TMPV]))
    assert lead == "Press Release – “Tata Motors Passenger Vehicles Limited to increase prices of its Cars & SUVs from December 2026”."


def test_a_letter_that_is_only_furniture_after_the_new_rules_has_no_lead():
    """Bharti's "Link of Recording" letter: once "Sincerely yours" and the name are taken out, too little is left: Not scored, never 0.00."""
    letter = "Dear Sir/ Ma’am,\n\nAudio/ Video recording of the Earnings Call dt. November 6, 2026.\n\nSincerely yours,\n\nRohit Krishan Puri"
    lead = F.lead_of([letter])
    assert "Rohit" not in lead and "Sincerely" not in lead
    title = "Bharti Airtel Limited has informed the Exchange about Link of Recording"
    assert S.gate(True, "Link of Recording", title, None, lead or None, "pdf")["text"] == ""      # under 80 characters: Not scored


def test_the_reference_code_rule_keeps_ordinary_lines():
    for line in ("The Company has won an order worth Rs. 1,200 crore from NHAI.", "Larsen & Toubro Limited/ L&T", "and/or its subsidiaries",
                 "Revenue grew 12% year on year to Rs. 4,500 crore."):
        assert not F._boiler(line), line
    for line in ("CC/S&B/SD/2026-27/521  16.11.2026", "AXIS/CO/CS/559/2026-27", "TCS/PR/SE/36/2026-27", "Madam/ Sir,", "Sincerely yours,",
                 "With warm regards,", "T.: +91-124-4222222, F.: +91-124-4248063"):
        assert F._boiler(line), line


def test_the_lead_rules_version_moves_so_every_older_lead_is_read_again():
    assert F.LEAD_RULES == "lead-3"


@pytest.mark.skipif(not (S.MODEL_DIR / "model.onnx").exists(), reason="the exported sentiment model is not here (scripts/export_sentiment_model.py)")
def test_with_the_real_model_the_news_now_inside_the_window_gives_the_direction():
    m = S.Model(S.MODEL_DIR)

    def score(cat, lead):
        return m.score([S.gate(True, cat, "Acme Limited has informed the Exchange about " + cat, None, lead, "pdf")["text"]])[0].score

    assert score("Credit Rating", F.lead_of([SUNPHARMA])) > 0.5                 # an upgrade behind a letterhead
    assert score("Press Release", F.lead_of([TCS, TCS_PAGE_2])) > 0.5            # a launch behind "sending herewith"
