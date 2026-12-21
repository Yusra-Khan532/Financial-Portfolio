"""Task #766 (the team's comparison of the deep reports, 18 Dec 2026): what each figure of a deep report measures, and which listed companies are
inside another's consolidated results. One place, read by the fact builder (scripts/deep_report_facts.py), the nightly figures
(learn/figures.py) and the audit (scripts/deep_report_audit.py), so a report, its fact file and the night's figures can never disagree on a basis.

1. MEASURES: the words for FinLit's results lines, per industry. The site's definitions are in normalize/statements.py; a bank's "revenue" there
   is its interest earned (fees, commissions and treasury income are in other income), so a bank report never calls it "interest plus other
   income" (point 1: HDFC Bank's ₹95,132 Cr was labelled so; its total income was ₹1,29,359 Cr). Net profit is the profit attributable to the
   company's shareholders, after minority interests, the basis EPS is quoted on (point 5). A deep report's P/E is the market value divided by the
   last four quarters' profit attributable to shareholders (point 4): one basis for every company and the median, worked out the same way in the
   fact file and every night.
2. OVERLAP: a listed company whose consolidated results (and market value) already include another listed company of the same group of companies.
   A group's sums (market value, the top-5 and top-10 shares, each company's share, the quarter's revenue and profit) leave the company named
   `leave_out` out, so nothing is counted twice (point 6: Grasim Industries, the holding company of UltraTech Cement, made UltraTech count twice).
   Counts and medians keep every company: they count companies, not money. Add an entry only with its source (a filing, or FinLit's own text).
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List

# ---------------------------------------------------------------------------------------------------------------------------- 1. the measures
BASIS_NET_PROFIT = "attributable to shareholders"
BASIS_PE = "the last four quarters' profit attributable to shareholders"
# task #770: a quarter whose discontinued-operations profit is material counts its continuing profit (the site's rule for the ratios that judge
# the business, normalize/statements.with_continuing)
BASIS_PE_NOTE = "from continuing operations where a quarter had a material gain or loss from discontinued operations"

DEFAULT = {
    "revenue": "revenue from operations (sales); other income is not in it",
    "other_income": "income outside the main business (interest on cash, dividends, gains)",
    "total_income": "revenue plus other income",
    "operating_profit": "revenue less operating costs, before interest, depreciation, other income and tax (EBITDA)",
    "op_margin": "operating profit as a share of revenue",
    "net_profit": f"consolidated net profit {BASIS_NET_PROFIT} (after minority interests; the basis EPS is quoted on)",
    "pe": f"market value divided by {BASIS_PE} ({BASIS_PE_NOTE})",
}
LENDER = dict(DEFAULT, **{
    "revenue": "interest earned (a bank's results list it first); fees, commissions and treasury income are in other income, not in it",
    "other_income": "fees, commissions, treasury gains and the income of insurance, asset-management and other arms",
    "total_income": "interest earned plus other income",
    "operating_profit": "total income less interest paid and operating costs, before provisions and tax (pre-provision operating profit)",
    "op_margin": "operating profit as a share of total income",
})
# NSE industries whose companies report as lenders (normalize/statements.is_bank)
LENDER_INDUSTRIES = ("Banks",)

# Words that describe total income: never the label of a lender's "revenue" figure (the audit refuses them there)
TOTAL_INCOME_WORDS = ("interest plus other income", "interest + other income", "interest and other income", "interest income plus other income",
                      "interest income and other income", "total income")


def is_lender(industry: str) -> bool:
    return (industry or "") in LENDER_INDUSTRIES


def of(industry: str) -> Dict[str, str]:
    """The measures of one industry: what each results line and ratio of its fact file means."""
    return dict(LENDER if is_lender(industry) else DEFAULT)


def of_group(industries: Iterable[str]) -> Dict[str, Any]:
    """Task #776: the measures of a group of companies from many industries (a macro sector, a sector). All lenders: a lender's words; none: the
    default; both (Financial Services: banks beside lenders that report sales-style revenue, brokers and insurers): the default words, each
    line's lender wording beside it under `lender`, and the rule that a sum adds each company's own first line."""
    inds = {i or "" for i in industries}
    lenders = {i for i in inds if is_lender(i)}
    if not lenders:
        return dict(DEFAULT)
    if lenders == inds:
        return dict(LENDER)
    out: Dict[str, Any] = dict(DEFAULT)
    out["revenue"] = ("each company's first results line: revenue from operations, and for a bank its interest earned (a bank's fees, "
                      "commissions and treasury income are in its other income); a sum adds each company's own first line")
    out["op_margin"] = "operating profit as a share of revenue (a bank's: of its total income)"
    out["lender"] = {k: LENDER[k] for k in ("revenue", "other_income", "total_income", "operating_profit", "op_margin")}
    out["lender_industries"] = sorted(lenders)
    return out


# ---------------------------------------------------------------------------------------------------------------------------- 2. the overlap
OVERLAP: List[Dict[str, str]] = [
    {"leave_out": "GRASIM", "inside": "ULTRACEMCO",
     "why": "Grasim Industries is the holding company of UltraTech Cement: its consolidated results and its market value include UltraTech's.",
     "source": "FinLit pack v44, cement ('Holding company of UltraTech'); Grasim Industries' consolidated results"},
    {"leave_out": "INDIACEM", "inside": "ULTRACEMCO",
     "why": "The India Cements is a subsidiary of UltraTech Cement (promoters 75.0%, Sep 2026): UltraTech's consolidated results include it.",
     "source": "FinLit pack v44, cement ('UltraTech subsidiary'); FinLit shareholding data"},
    {"leave_out": "ACC", "inside": "AMBUJACEM",
     "why": "ACC is a subsidiary of Ambuja Cements, being merged into it: Ambuja's consolidated results include ACC's.",
     "source": "FinLit pack v44, cement ('being merged into Ambuja'); Ambuja Cements' consolidated results"},
    {"leave_out": "BAJAJFINSV", "inside": "BAJFINANCE",
     "why": "Bajaj Finserv is the holding company of Bajaj Finance (and of the Bajaj insurance companies): its consolidated results and its market "
            "value include Bajaj Finance's.",
     "source": "FinLit pack v44, financial services ('Holding company for Bajaj Finance and Bajaj insurance'); Bajaj Finserv's consolidated results"},
    {"leave_out": "WAAREERTL", "inside": "WAAREEENER",
     "why": "Waaree Renewable Technologies is a subsidiary of Waaree Energies: Waaree Energies' consolidated results and market value include it.",
     "source": "Waaree Renewable Technologies' own results filing, page 1 ('(A subsidiary of Waaree Energies Limited)'), on its own site: "
               "https://waareertl.com/upload/media/outcome_1792560934.pdf"},
    {"leave_out": "WAAREEINDO", "inside": "WAAREEENER",
     "why": "Indosolar is a subsidiary of Waaree Energies: Waaree Energies' consolidated results and market value include it.",
     "source": "Indosolar's own Annual Report 2025-26, page 2 ('A Subsidiary of Waaree Energies Limited') and page 61, on its own site: "
               "https://www.indosolar.co.in/upload/media/17th_annual_report_1786440999.pdf"},
    {"leave_out": "BAJAJHFL", "inside": "BAJFINANCE",
     "why": "Bajaj Housing Finance is a subsidiary of Bajaj Finance (86.70% at 31 Mar 2026): Bajaj Finance's consolidated results include it.",
     "source": "Bajaj Finance, consolidated financial statements FY26 (annual report 2025-26), page 22, note on the basis of consolidation: "
               "'Bajaj Housing Finance Limited (BHFL) India 86.70% Subsidiary': "
               "https://www.bajajfinserv.in/finance-digital-annual-report-fy26/bajaj-finance-ltd-ar-2025-26-assets/pdf/consolidated-financial-statements.pdf"},
    {"leave_out": "CHOLAHLDNG", "inside": "CHOLAFIN",
     "why": "Cholamandalam Financial Holdings is the holding company of Cholamandalam Investment and Finance Company: its consolidated results and "
            "its market value include Cholamandalam Investment's (and Cholamandalam MS General Insurance's).",
     "source": "Cholamandalam Financial Holdings, audited results for the quarter and year ended 31 Mar 2026, page 7, note 2: 'Cholamandalam "
               "Investment and Finance Company Limited (CIFCL) Subsidiary': https://files.cholamandalam.com/cholafhl/SE_Results_1_3970b422b9.pdf"},
    {"leave_out": "SADBHAV", "inside": "SADBHIN",
     "why": "Sadbhav Engineering holds 69.68% of Sadbhav Infrastructure Project, its road-assets subsidiary: Sadbhav Engineering's consolidated "
            "results and its market value include it, so in a group holding both the holding company is left out.",
     "source": "Sadbhav Infrastructure Project's shareholding pattern, 30 Sep 2026 (sadbhavinfra.co.in, Table II: Sadbhav Engineering Ltd 69.68%); "
               "found by A3 batch 4 (task #817)"},
    {"leave_out": "DRAGARWQ", "inside": "AGARWALEYE",
     "why": "Dr Agarwal's Eye Hospital is a subsidiary of Dr Agarwal's Health Care (72.67%): the parent's consolidated results and its market value "
            "include it.",
     "source": "Dr Agarwal's Eye Hospital's shareholding pattern, 30 Jun 2026 (dragarwals.co.in: Dr. Agarwal's Health Care Limited 35,11,925 of "
               "48,32,827 shares); found by A3 batch 4 (task #817)"},
    {"leave_out": "BBTC", "inside": "BRITANNIA",
     "why": "The Bombay Burmah Trading Corporation is the holding company that controls Britannia Industries: its consolidated results and its "
            "market value include Britannia's.",
     "source": "FinLit pack v44, food products ('Holding company that controls Britannia'); Bombay Burmah's consolidated results; found by A3 batch 4 "
               "(task #817)"},
    {"leave_out": "BHARATCOAL", "inside": "COALINDIA",
     "why": "Bharat Coking Coal is a subsidiary of Coal India: Coal India's consolidated results and its market value include Bharat Coking Coal's.",
     "source": "Ministry of Coal, coal statistics (coal.gov.in): Bharat Coking Coal listed under Coal India; found by A3 batch 1 (task #778)"},
    {"leave_out": "BHARTIHEXA", "inside": "BHARTIARTL",
     "why": "Bharti Hexacom is Bharti Airtel's mobile business in Rajasthan and the North East, a subsidiary: Airtel's consolidated results and its market value include Bharti Hexacom's.",
     "source": "FinLit pack v44, telecom ('Airtel's mobile business in Rajasthan and the North East'); Bharti Airtel's consolidated results; found by A3 batch 2 (task #803)"},
    {"leave_out": "NTPCGREEN", "inside": "NTPC",
     "why": "NTPC Green Energy is NTPC's renewable arm, a subsidiary (NTPC's promoter group holds 89.01%): NTPC's consolidated results and its market "
            "value include NTPC Green Energy's.",
     "source": "FinLit shareholding data (promoter 89.01%, Sep 2026); NTPC's consolidated results; found by A3 batch 3 (task #810)"},
    {"leave_out": "SNOWMAN", "inside": "GATEWAY",
     "why": "Snowman Logistics is a subsidiary of Gateway Distriparks: Gateway's consolidated results and its market value include it.",
     "source": "Gateway Distriparks' unaudited consolidated results for Jul-Sep 2026, pages 6 and 12 (Snowman Logistics Limited, Subsidiary "
               "Company): https://www.gatewaydistriparks.com/Uploads/prospectus/2291pdctfile_Q2_FY_2026-27_FinancialResults.pdf; found by A3 "
               "batch 5 (task #824)"},
    {"leave_out": "RECLTD", "inside": "PFC",
     "why": "REC is a subsidiary of Power Finance Corporation (its promoter, PFC, holds 52.63%): PFC's consolidated results and its market value "
            "include REC's.",
     "source": "FinLit shareholding data (REC's promoter holding 52.63%, Sep 2026) and the team's pack (PFC's group loan book and consolidated "
               "profit); PFC's consolidated results; found by A3 batch 5 (task #824)"},
    {"leave_out": "BUTTERFLY", "inside": "CROMPTON",
     "why": "Butterfly Gandhimathi Appliances is a subsidiary of Crompton Greaves Consumer Electricals (75.00%): Crompton's consolidated results "
            "and its market value include it.",
     "source": "Butterfly Gandhimathi Appliances' Annual Report 2025-26, notes 3.12.3-3.12.4 ('Crompton Greaves Consumer Electricals Limited "
               "(Holding Company) 1,34,09,663 ... 75.00%'): https://butterflyindia.com/wp-content/uploads/2026/07/Annual-Report-2025-26.pdf; "
               "found by A3 batch 6 (task #846)"},
    {"leave_out": "VARDHACRLC", "inside": "VTL",
     "why": "Vardhman Acrylics is a subsidiary of Vardhman Textiles (70.74%): Vardhman Textiles' consolidated results and its market value "
            "include it.",
     "source": "Vardhman Acrylics' shareholding pattern at 30 Jun 2026, page 5 ('VARDHMAN TEXTILES LIMITED ... 56851144 ... 70.74'): "
               "https://vardhman.com/Document/Report/Compliances/Shareholding/Vardhman%20Acrylics%20Ltd/SHP_30.06.2026.pdf; found by A3 batch 6 "
               "(task #846)"},
    {"leave_out": "HINDZINC", "inside": "VEDL",
     "why": "Hindustan Zinc is a subsidiary of Vedanta (Vedanta Limited, its promoter, holds 60.71%): Vedanta's consolidated results and its "
            "market value include Hindustan Zinc's.",
     "source": "FinLit shareholding data (promoter 60.71%, Sep 2026); Hindustan Zinc's shareholding pattern at 30 Sep 2025 names VEDANTA "
               "LIMITED as its promoter (2,61,28,48,419 shares): https://www.hzlindia.com/uploads/Shareholding_Pattern_september_2025_7694b280c2.pdf "
               "(read 20 Dec 2026); asked for by the A3 even session (A12b), checked by the odd session"},
    {"leave_out": "HINDPETRO", "inside": "ONGC",
     "why": "Hindustan Petroleum is a subsidiary of ONGC (54.90%): ONGC's consolidated results and its market value include HPCL's.",
     "source": "ICRA's rationale on ONGC of 19 Mar 2026 ('a 54.90% stake in Hindustan Petroleum Corporation Limited (HPCL)'): "
               "https://www.icra.in/Rating/GetRationalReportFilePdf?id=141699 (read 20 Dec 2026); FinLit shareholding data (promoter 54.90%, Sep 2026)"},
    {"leave_out": "MRPL", "inside": "ONGC",
     "why": "Mangalore Refinery and Petrochemicals is a subsidiary of ONGC (80.94%): ONGC's consolidated results and its market value include "
            "MRPL's.",
     "source": "ICRA's rationale on ONGC of 19 Mar 2026 ('an 80.94% equity stake in Mangalore Refinery and Petrochemicals Limited (MRPL)'): "
               "https://www.icra.in/Rating/GetRationalReportFilePdf?id=141699 (read 20 Dec 2026); FinLit shareholding data (promoter group 88.58%, Sep 2026)"},
    {"leave_out": "CHENNPETRO", "inside": "IOC",
     "why": "Chennai Petroleum is a subsidiary of Indian Oil (51.89%): Indian Oil's consolidated results and its market value include CPCL's.",
     "source": "Indian Oil's Integrated Annual Report 2025-26, 'Our group business portfolio' ('CHENNAI PETROLEUM CORPORATION LTD. (CPCL) "
               "Subsidiary (51.89% Holding)'): https://iocl.com/uploads/Integrated-Annual-Report-2025-26/corporate-overview/our-group-business-portfolio.html "
               "(read 20 Dec 2026)"},
    {"leave_out": "AEGISVOPAK", "inside": "AEGISLOG",
     "why": "Aegis Vopak Terminals is controlled and consolidated by Aegis Logistics (44.71% after its June 2025 listing, management "
            "control kept): Aegis Logistics' consolidated results and its market value include Aegis Vopak's.",
     "source": "Aegis Logistics' Annual Report 2024-25, Directors' Report ('the shareholding of the Company in Aegis Vopak Terminals Limited "
               "has been diluted from 50.10% to 44.71% ... The Company will continue to have management control over AVTL and further the "
               "accounts of the AVTL will continue to be consolidated with the Company'): "
               "https://aegisindia.com/wp-content/uploads/2025/07/Aegis-AR-2024-25_C2C_Final.pdf (read 21 Dec 2026)"},
    {"leave_out": "NACLIND", "inside": "COROMANDEL",
     "why": "NACL Industries is a subsidiary of Coromandel International (Coromandel bought 53.08% on 8 Aug 2025): Coromandel's consolidated results and "
            "its market value include NACL's.",
     "source": "Crisil Ratings' rationale on NACL Industries of 7 Nov 2025 ('NACL became subsidary of Coromandel International Limited (CIL) "
               "post CIL acquiring 53.08% stake in NACL On August 8, 2025'): https://www.crisil.com/mnt/winshare/Ratings/RatingList/RatingDocs/"
               "NACLIndustriesLimited_November%2007_%202025_RR_382593.html (read 21 Dec 2026); found by A3-odd-2"},
    {"leave_out": "INDUSTOWER", "inside": "BHARTIARTL",
     "why": "Indus Towers is a subsidiary of Bharti Airtel (its promoter holds 51.26%): Airtel's consolidated results and its market value "
            "include Indus Towers'.",
     "source": "Bharti Airtel's Board's Report 2025-26 ('Indus Towers Limited (Subsidiary)'): "
               "https://www.airtel.in/airtel-annual-report-2025-26/files/pdfs/Boards-Report.pdf (read 20 Dec 2026); FinLit shareholding data "
               "(promoter 51.26%, Sep 2026)"},
    {"leave_out": "HMVL", "inside": "HTMEDIA",
     "why": "Hindustan Media Ventures is a subsidiary of HT Media (74.40%, fully consolidated): HT Media's consolidated results and its "
            "market value include HMVL's.",
     "source": "ICRA's rationale on Hindustan Media Ventures of 27 Oct 2026 ('HMVL is a 74.4% subsidiary of HTML'; Annexure II: 'Hindustan "
               "Media Ventures Limited (HMVL) 74.40% Full consolidation'): https://www.icra.in/Rating/GetRationalReportFilePdf?id=146551 "
               "(read 20 Dec 2026); found by A3 batch 7 (task #855)"},
    {"leave_out": "NEXTMEDIA", "inside": "HTMEDIA",
     "why": "Next Mediaworks is a subsidiary of HT Media (51.00%, fully consolidated): HT Media's consolidated results and its market value "
            "include Next Mediaworks'.",
     "source": "ICRA's rationale on Hindustan Media Ventures of 27 Oct 2026, Annexure II ('Next Mediaworks Limited (NMW) 51.00% Full "
               "consolidation'): https://www.icra.in/Rating/GetRationalReportFilePdf?id=146551 (read 20 Dec 2026); found by A3 batch 7 (task #855)"},
    {"leave_out": "RADIOCITY", "inside": "JAGRAN",
     "why": "Music Broadcast (Radio City) is a subsidiary of Jagran Prakashan (its promoter holds 74.05%): Jagran's consolidated results and "
            "its market value include Music Broadcast's.",
     "source": "CRISIL's rationale on Music Broadcast of 3 Jul 2025 ('linkages with the parent, Jagran Prakashan Ltd'): "
               "https://www.crisil.com/mnt/winshare/Ratings/RatingList/RatingDocs/MusicBroadcastLimited_July%2003_%202025_RR_371462.html "
               "(read 20 Dec 2026); FinLit shareholding data (promoter 74.05%, Sep 2026); found by A3 batch 7 (task #855)"},
]
# Not yet listed (their filings to be read first): Orient Cement (promoters 37.4% to 72.7% in 2025), Sanghi Industries, J.B. Chemicals.


# ------------------------------------------------------------------------------------------------------ 3. listings that no longer trade
# A3 batch 1 (18 Dec 2026): a symbol FinLit still lists although the company was merged into another and delisted: its market value and P/E are
# a stale copy of the last day it traded, its results stop there. It is not a listed company of the group: left out of the group altogether
# (counts, medians, sums), and the fact file names it (`no_longer_listed`) so the method says why. Add an entry only with its source.
GONE: List[Dict[str, str]] = [
    {"symbol": "IWEL", "into": "INOXWIND",
     "why": "Inox Wind Energy was merged into Inox Wind (effective 13 Jun 2025); its results stop at Jan-Mar 2025.",
     "source": "Inox Wind's Annual Report 2025-26, page 108 ('the Scheme became effective from 13th June 2025'), on its own site: "
               "https://inoxwind.com/uploads/2026/9/639238782788619842_Inox-Wind-Limited_Annual-Report0109.pdf"},
    {"symbol": "ISEC", "into": "ICICIBANK",
     "why": "ICICI Securities was delisted on 24 Mar 2025 under its scheme of arrangement with ICICI Bank and became a wholly-owned subsidiary of "
            "the bank; its results stop at Jan-Mar 2025.",
     "source": "ICICI Bank, Annual Report 2025-26, consolidated notes, page 340 of the PDF ('ICICI Securities Limited has been delisted from stock "
               "exchanges on March 24, 2025 and became a wholly-owned subsidiary of the Bank'): "
               "https://www.icici.bank.in/content/dam/icicibank/managed-assets/docs/investor/annual-reports/2026/ICICI-BankAR2025-2026.pdf"},
    {"symbol": "ACLGATI", "into": "ALLCARGO",
     "why": "Allcargo Gati merged into Allcargo Logistics (effective 1 Nov 2025); Allcargo Logistics' results include its business since.",
     "source": "Allcargo Logistics' outcome of the board meeting of 3 Nov 2026 (results for Jul-Sep 2026), page 8, note 8: 'AGL merged into the "
               "Company with effect from November 01, 2025': "
               "https://www.allcargologistics.com/cms/quarterly-earning-reports/November2026/gbu01AvhwxonYncMEaG5.pdf; found by A3 batch 5 (task #824)"},
    {"symbol": "PEL", "into": "PIRAMALFIN",
     "why": "Piramal Enterprises has not traded since 22 Sep 2025, its last close in FinLit's prices; the filings on its merger with Piramal Finance "
            "sit on sites that refuse automated reads, so the merger itself is not quoted here.",
     "source": "FinLit's own price store: /api/stocks/PEL, dataQuality.priceAsOf 2025-09-22 (read 18 Dec 2026): "
               "https://finlitventures.com/api/stocks/PEL"},
    {"symbol": "GSPL", "into": "GUJGASLTD",
     "why": "Gujarat State Petronet was amalgamated into Gujarat Gas (now Gujarat Energy) under the composite scheme, effective 1 May 2026; its "
            "shares were suspended from trading from 12 May 2026.",
     "source": "GSPL's letter to its shareholders of 30 Apr 2026, filed with BSE, page 3 ('trading in the equity shares of the GSPL shall be "
               "suspended with effect from May 12, 2026'): https://www.bseindia.com/xml-data/corpfiling/AttachHis/6e123e66-6b6a-4a97-bd27-ddcfa9b1cd7f.pdf; "
               "effective date: Gujarat Gas' letter of 1 May 2026: https://www.bseindia.com/xml-data/corpfiling/AttachHis/897e38a9-2666-498b-8ba7-cb70badbfea8.pdf"},
    {"symbol": "JBCHEPHARM", "into": "TORNTPHARM",
     "why": "J.B. Chemicals & Pharmaceuticals was amalgamated into Torrent Pharmaceuticals and dissolved (effective 8 Jul 2026; record date for the "
            "share swap 17 Jul 2026); its results stop at Jan-Mar 2026 and Torrent's carry the business.",
     "source": "J.B. Chemicals' disclosure to BSE and NSE, 8 Jul 2026, page 2 ('the Scheme has become effective today i.e., 8th July, 2026 ... JB "
               "Chemicals stands amalgamated into and with Torrent Pharma and dissolved without being wound up'): "
               "https://jbpharma.com/download/disclosure-of-material-event-effective-date-of-amalgamation-08-07-2026/"},
    {"symbol": "MANGCHEFER", "into": "PARADEEP",
     "why": "Mangalore Chemicals & Fertilizers has not traded since 30 Oct 2025, its last close in FinLit's prices (its stored results end "
            "Apr-Jun 2025); the filings on its amalgamation with Paradeep Phosphates sit on the exchange archive, which breaks off automated "
            "reads, so the amalgamation itself is not quoted here.",
     "source": "FinLit's own price store: /api/stocks/MANGCHEFER, dataQuality.priceAsOf 2025-10-30 (read 20 Dec 2026): "
               "https://finlitventures.com/api/stocks/MANGCHEFER; found by A3 batch 7 (task #855)"},
    {"symbol": "CIGNITITEC", "into": "",
     "why": "Cigniti Technologies has not traded since 14 May 2026, its last close (₹1,258.9) in FinLit's prices; its stored results stop at "
            "Oct-Dec 2025. The cause is not quoted here (the exchange archive refuses automated reads), so no merger is named.",
     "source": "FinLit's own price store: /api/stocks/CIGNITITEC/price-1Y, priceAsOf 2026-05-14 (read 21 Dec 2026): "
               "https://finlitventures.com/api/stocks/CIGNITITEC; found by A3-odd-2"},
    {"symbol": "WIMPLAST", "into": "",
     "why": "Wim Plast has not traded since 8 Jun 2026, its last close (₹334.15) in FinLit's prices; FinLit's stored history ends that day and "
            "its stored results stop at Oct-Dec 2025. The cause is not known here (the exchange archive refuses automated reads), so no "
            "merger or delisting is named; the provider's list still carries it, so FinLit's not-trading rule (#789) does not yet catch it.",
     "source": "FinLit's own price store: /api/stocks/WIMPLAST (last close 2026-06-08, quote asOf empty) and /api/stocks/WIMPLAST/price-1Y "
               "(read 21 Dec 2026): https://finlitventures.com/api/stocks/WIMPLAST; found by A3-odd-2"},
    {"symbol": "IEL", "into": "IBULLSLTD",
     "why": "Indiabulls Enterprises has not traded since 27 Oct 2025, its last close in FinLit's prices (no stored results); the exchange's notice "
            "of its amalgamation (record date 28 Oct 2025) sits on the exchange archive, which refuses automated reads, so the amalgamation "
            "itself is not quoted here.",
     "source": "FinLit's own price store: /api/stocks/IEL, dataQuality.priceAsOf 2025-10-27 (read 20 Dec 2026): "
               "https://finlitventures.com/api/stocks/IEL; found by A3 batch 8 (task #865)"},
]


def gone(symbols: Iterable[str]) -> List[Dict[str, str]]:
    """The GONE entries among these symbols."""
    have = set(symbols)
    return [dict(e) for e in GONE if e["symbol"] in have]


def left_out(symbols: Iterable[str]) -> List[Dict[str, str]]:
    """The overlap entries that apply to a group of companies: both the company to leave out and the one it is inside are in the group."""
    have = set(symbols)
    return [dict(e) for e in OVERLAP if e["leave_out"] in have and e["inside"] in have]


def listed_twice(rows: Iterable[Dict[str, Any]]) -> Dict[str, str]:
    """Task #776 (found by the A3 batch 1 writers, 18 Dec 2026: Bondada Engineering as 543971 and BONDADA): one company listed under two
    symbols (its BSE code and its NSE symbol), the same ISIN. Returns {symbol left out: symbol kept}: the NSE symbol is kept (a symbol that is not
    all digits), else the larger market value, else the first by name. A group counts the company once, in its counts, medians and sums."""
    by: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        isin = (r.get("isin") or "").strip()
        if isin:
            by.setdefault(isin, []).append(r)
    out: Dict[str, str] = {}
    for same in by.values():
        if len(same) < 2:
            continue
        keep = sorted(same, key=lambda r: (str(r.get("symbol") or "").isdigit(), -(float(r.get("market_cap") or 0)), str(r.get("symbol"))))[0]
        for r in same:
            if r is not keep:
                out[r["symbol"]] = keep["symbol"]
    return out


def once(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The rows with each company once (listed_twice's left-out symbols dropped), and no listing that no longer trades (GONE)."""
    drop = set(listed_twice(rows)) | {e["symbol"] for e in GONE}
    return [r for r in rows if r.get("symbol") not in drop]


def counted(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The rows a group's sums count: every row but the companies an overlap leaves out."""
    out = {e["leave_out"] for e in left_out(r.get("symbol") for r in rows)}
    return [r for r in rows if r.get("symbol") not in out]
