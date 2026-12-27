"""Which FAQ leads an answer, and in which form (answergeneral.faq_lead, the coordinator, 27 Dec 2026): one rule for the text answer and the
answer document. Labelled by hand before any code ran on them: the 40 FAQ leads of B7's rerun (the asked question, the FAQ's own question and
the first words of its answer) and 20 pairs from the Learn pack's FAQs. SAME: the FAQ's question is the point asked in other words;
OTHER-SUBJ: another question on the same subject; OTHER-OFF: off the subject.

The marks: an FAQ is answered "straight" only where it is SAME (never another question as the answer); "off" (the honest reply with the near
page) only where it is OTHER-OFF; everything else opens with CLOSEST_QUESTION, which is true for any label."""
import pytest

from finlit.ask import answergeneral as G

LABELLED = [
    ("BND-01", "What is India's 10-year government bond yield today?",
     "What is the 10-year bond yield in India?",
     "7.34% on 4 Dec 2026 (FBIL par yield).", "SAME"),
    ("CBK-01", "What is the RBI repo rate now, and when did it last change?",
     "What is the repo rate now?",
     "6.00%, from 4 Dec 2026, after a 0.5-point rise.", "SAME"),
    ("CBK-04", "Will the RBI cut rates at the next meeting?",
     "When is the next RBI MPC, FOMC and ECB meeting?",
     "The US Federal Reserve's FOMC meets on 26–27 Jan 2027 and announces on 27 Jan; the ECB's Governing Council meets on 3–4 Feb 2027 and", "OTHER-SUBJ"),
    ("CBK-17", "How does a Fed rate cut affect the rupee and Indian stocks?",
     "What is the US Fed rate now?",
     "4.00–4.25% after a 0.25-point rise on 9 Dec 2026.", "OTHER-SUBJ"),
    ("CMD-04", "How does a $10 rise in crude affect India's import bill, inflation and fiscal deficit?",
     "How does fiscal policy affect inflation and interest rates?",
     "Fiscal policy affects inflation and interest rates mainly through demand and borrowing: a larger deficit adds to spending in the economy, which can push prices", "OTHER-OFF"),
    ("COM-30", "What is the promoter holding, and how much of it is pledged?",
     "Who owns La Opala, and are promoter shares pledged?",
     "Promoters held 66.51% on 30 Sep 2026, up 0.23 points in the quarter, with none pledged. Domestic institutions held 16.5%, down 2.1 points, foreign institutions", "OTHER-OFF"),
    ("COM-38", "What is the dividend yield and payout history?",
     "What P/E and dividend yield does Hindustan Zinc have?",
     "It trades at 10.9 × its last four quarters' profit attributable to shareholders, ₹20,830 Cr, and at 7.57 × its book value, with a dividend", "OTHER-OFF"),
    ("CTY-IN-05", "What do rural and urban consumption data show?",
     "Is rural or urban demand stronger?",
     "FinLit's data and the companies' Jul–Sep 2026 statements it holds do not split sales into rural and urban, so it cannot say. The only remarks", "OTHER-SUBJ"),
    ("CUR-07", "How large are India's foreign exchange reserves now, and how many months of imports do they cover?",
     "What share of world reserves is held in dollars, and is it falling?",
     "56.70% of the world's foreign exchange reserves were in US dollars in Apr–Jun 2026, down from 57.18% in Jan–Mar, according to the IMF's COFER data", "OTHER-OFF"),
    ("ECO-04", "How fast did China's economy grow, and how reliable are the figures?",
     "How fast is the world growing?",
     "The IMF expects 3.1% in 2026 and 3.4% in 2027.", "OTHER-SUBJ"),
    ("ECO-11", "How has the CPI basket changed with the new base year?",
     "Why is the new series different from the old one?",
     "From the January 2026 data, CPI uses 2024 as the base year, newer spending weights and 12 divisions. Old and new numbers are joined only", "SAME"),
    ("ECO-12", "What did the latest US jobs report show (payrolls, unemployment, wages)?",
     "Is the US economy slowing, and which data show it?",
     "The US figures point in different directions. Real GDP grew at an annual rate of 4.3% in Jul–Sep 2026, up from 2.2% in Apr–Jun (BEA,", "OTHER-SUBJ"),
    ("ECO-14", "Why are US payroll numbers revised so often?",
     "Is the US economy slowing, and which data show it?",
     "The US figures point in different directions. Real GDP grew at an annual rate of 4.3% in Jul–Sep 2026, up from 2.2% in Apr–Jun (BEA,", "OTHER-SUBJ"),
    ("EDU-05", "What is inflation, and why does a little of it help the economy?",
     "What is euro area inflation now?",
     "Euro area inflation was 3.7% in November 2026, down from 4.0% in October and up from 2.1% a year earlier; energy prices were 17.9% higher", "OTHER-OFF"),
    ("EST-05", "What earnings growth is expected for the Nifty 50 over the next two years?",
     "What is the Nifty Next 50?",
     "The 50 companies in the Nifty 100 but not in the Nifty 50.", "OTHER-OFF"),
    ("EST-16", "What guidance did management give for revenue and margins?",
     "Why did Antony Waste lose money on 24.7% revenue growth?",
     "Its operating profit was ₹49.2 Cr against ₹49.9 Cr a year earlier, as costs rose faster than revenue, and after depreciation, interest and tax it", "OTHER-OFF"),
    ("ETF-05", "What is a fund of funds, and why do some international funds use one?",
     "What are target maturity funds, and how do they reduce interest-rate risk?",
     "A target maturity fund holds bonds that mature close to one fixed date and returns the money on that date. Its interest-rate risk falls as", "OTHER-OFF"),
    ("ETF-06", "Which Nifty 50 ETF has the lowest tracking error and expense ratio?",
     "Do factor ETFs cost more than a Nifty 50 ETF?",
     "Usually, yes. On FinLit's list the median expense ratio of a momentum ETF was 0.70% a year and of a quality ETF 0.34%, against 0.04%", "OTHER-SUBJ"),
    ("FIS-01", "What is India's fiscal deficit target for this year, and is the government on track?",
     "What is the fiscal deficit so far this year?",
     "₹9.54 lakh Cr to October 2026, 56.3% of the full-year target.", "SAME"),
    ("FIS-12", "What changed in income tax slabs and capital- gains tax in the latest budget?",
     "Does the ₹12 lakh rebate cover share gains?",
     "No. It applies to tax at slab rates, not the flat rates on equity gains.", "OTHER-SUBJ"),
    ("M6-1", "How concentrated is India's cement industry? What share of capacity do the top five companies hold?",
     "How concentrated is the cement industry?",
     "Very. Leaving out Grasim, The India Cements and ACC so that nothing is counted twice, the 46 listed companies in FinLit's data of 17 Dec", "SAME"),
    ("M6-20", "Which industries had the largest foreign institutional selling and domestic institutional buying in the last quarter?",
     "Who is selling and who is buying FMCG shares?",
     "Weighted by value, foreign institutions owned 14.3% at 30 Sep 2026, 1.68 points less than a year earlier, and domestic institutions 20.3%, 1.85 points more.", "OTHER-SUBJ"),
    ("MAC-08", "How exposed is the world economy to a slowdown in China?",
     "How is China's economy doing now?",
     "China's industrial output grew 4.6% in the year to November 2026 and goods trade 27.8% in yuan terms, with exports up 23.4%; retail sales grew", "OTHER-SUBJ"),
    ("MFD-17", "Is there an exit load, and when does it end?",
     "What changed in fees in 2026?",
     "From 1 Apr 2026 SEBI's base expense ratio replaced the all-in expense ratio, with caps lowered by 10–15 basis points, and taxes and brokerage are", "OTHER-SUBJ"),
    ("MFD-27", "How big is the Indian mutual fund industry, and how fast is it growing?",
     "How big is the mutual fund market that distributors sell?",
     "Mutual fund assets were ₹88.89 lakh Cr in November 2026 (AMFI). SIP contributions were ₹32,160 Cr in October 2026 and SIP assets ₹17.68 lakh Cr,", "SAME"),
    ("MKT-17", "How much did foreign investors (FIIs) buy or sell this month?",
     "Did foreign investors buy or sell in November 2026?",
     "They bought a net ₹1,35,912 Cr on the exchanges.", "SAME"),
    ("MKT-19", "How much money came into equity mutual funds through SIPs last month?",
     "How much came into equity funds in November 2026?",
     "A net ₹6,929 Cr, down 79% from October.", "OTHER-SUBJ"),
    ("MKT-23", "What is the put-call ratio telling us about the Nifty?",
     "Do factor ETFs cost more than a Nifty 50 ETF?",
     "Usually, yes. On FinLit's list the median expense ratio of a momentum ETF was 0.70% a year and of a quality ETF 0.34%, against 0.04%", "OTHER-OFF"),
    ("NEW-04", "What happened in the market this week, in five points?",
     "What happens to returns if you miss the 10 best days in the market?",
     "In the five years from 22 Dec 2021 to 22 Dec 2026, the Nifty 50 rose 50.2% over 1,231 trading days. Leaving out its 10", "OTHER-OFF"),
    ("NEW-14", "Is the stock market open on this holiday?",
     "What does the bonus issue or stock split mean for my holding?",
     "Both give you more shares at a lower price and leave the value of your holding unchanged; no money comes in or goes out. A", "OTHER-OFF"),
    ("PRT-14", "What are factor exposures (value, momentum, size, quality) in my portfolio?",
     "What are smart-beta or factor ETFs (momentum, low volatility, quality)?",
     "ETFs that track an index which picks or weights shares by a trait, a factor, instead of by company size alone: momentum (prices that have", "OTHER-SUBJ"),
    ("REG-05", "What are the rules on finfluencers and unregistered investment advice?",
     "Who is allowed to give stock tips or investment advice in India?",
     "Only people registered with SEBI (1,119 investment advisers and 2,510 research analysts as on 23 Dec 2026): an investment adviser under the Investment Advisers Regulations,", "SAME"),
    ("REG-06", "What is the difference between a SEBI-registered investment adviser and a research analyst?",
     "Is this viral message about a stock tip or a \"guaranteed return\" scheme genuine?",
     "Check it against SEBI's list: only SEBI-registered advisers may give advice, 1,119 investment advisers and 2,510 research analysts as on 23 Dec 2026, and SEBI", "OTHER-SUBJ"),
    ("TRD-20", "What share of individual F&O traders lose money, according to SEBI?",
     "What changed in SEBI's F&O rules for individual traders, and when do they apply?",
     "SEBI's circular of 1 Oct 2024 (SEBI/HO/MRD/TPD-1/P/CIR/2024/132) set six measures for equity index derivatives. From 20 Nov 2024: a new index contract is worth at", "OTHER-SUBJ"),
    ("XIM-02", "How did India's services exports grow this year?",
     "Are India's IT exports still growing?",
     "Yes, by the RBI's figures. Services exports were $256.8 bn in Apr–Oct 2026, up 9.7%, and software services exports were $221.4 bn in FY26. The", "OTHER-SUBJ"),
    ("XIM-03", "What is India's current account deficit as a share of GDP?",
     "What is India's current account deficit?",
     "$19.2 bn, 2.0% of GDP, in Jul–Sep 2026.", "SAME"),
    ("XIM-13", "What tariff does the US charge on Indian textiles now?",
     "Is the US tariff still in force?",
     "The high tariff of 50%, in force from late August 2025, ended from 7 Feb 2026 under an interim India–US trade deal, FinLit's pack records.", "SAME"),
    ("XIM-16", "What are anti-dumping duties, and which products does India apply them to?",
     "How do US duties affect Indian quartz makers?",
     "The USA applies anti-dumping and countervailing duties to quartz surface products from India: Pokarna Engineered Stone's cash deposit stayed at 0% from 5 Nov 2025", "OTHER-OFF"),
    ("XIM-19", "What does the India–UK trade agreement change for exporters?",
     "Which trade agreements are in force?",
     "Since October 2025: EFTA (1 Oct 2025), Oman (1 Jun 2026), the UK (15 Jul 2026) and New Zealand (20 Oct 2026). The EU agreement", "OTHER-SUBJ"),
    ("DEA-04", "How much of the IPO is fresh issue and how much is an offer for sale?",
     "How do I apply for an IPO through UPI, and how is allotment decided?",
     "An individual applying for up to ₹2 lakh bids through a broker's app, a depository participant or a registrar, gives a UPI ID, and accepts", "OTHER-SUBJ"),
]

FRESH = [
    ("F01", "What is the Magnificent Seven's share of the S&P 500's return?",
     "What are the Magnificent Seven, and how much of the index's return came from them?",
     "The Magnificent Seven is a market nickname for seven large US technology-related companies: Alphabet, Amazon, Apple, Meta Platforms, Microsoft, Nvidia and Tesla. A group's share of an index's return is each member's weight times its return, added up, divided by the index's return. FinLit holds no S&P 500 weights, so it does not give the actual share.", "SAME"),
    ("F02", "Is Nazara a real-money gaming company?",
     "Does Nazara run real-money games?",
     "Indian law has banned online games played for money since 2025; Nazara focuses on games played for fun.", "SAME"),
    ("F03", "How did Nazara's revenue grow last quarter?",
     "How did Nazara do in Jul–Sep 2026?",
     "Revenue ₹803 Cr (+52.6%); profit ₹36 Cr after a loss a year earlier.", "SAME"),
    ("F04", "What does IGL pay for its gas?",
     "Why did IGL's profit collapse?",
     "Gas costs rose faster than CNG and piped-gas prices; profit fell to ₹24 Cr from ₹385 Cr.", "OTHER-SUBJ"),
    ("F05", "How much did state oil companies lose selling LPG below cost?",
     "What are LPG under-recoveries?",
     "Losses state retailers make selling cooking gas below cost: ₹67,900 Cr at IOC, BPCL and HPCL by 30 Sep 2026.", "SAME"),
    ("F06", "What was the Brent crude price in October 2026?",
     "How high was crude in 2026?",
     "Brent averaged $124.77 a barrel in October 2026, nearly double a year earlier (PPAC).", "SAME"),
    ("F07", "Will petrol prices be cut next month?",
     "How high was crude in 2026?",
     "Brent averaged $124.77 a barrel in October 2026, nearly double a year earlier (PPAC).", "OTHER-SUBJ"),
    ("F08", "What is sponge iron used for?",
     "What is sponge iron?",
     "Iron made from ore without melting it, used in steel furnaces.", "SAME"),
    ("F09", "What fees do alternative investment funds charge?",
     "How large are India's alternative investment funds?",
     "₹17.53 lakh Cr of commitments at end-June 2026.", "OTHER-SUBJ"),
    ("F10", "What is the total of AIF commitments in India?",
     "How large are India's alternative investment funds?",
     "₹17.53 lakh Cr of commitments at end-June 2026.", "SAME"),
    ("F11", "How many private equity deals were done in India this year?",
     "Why no deal values?",
     "Deal-level PE and VC figures need a licensed feed, which FinLit does not yet carry.", "OTHER-SUBJ"),
    ("F12", "How big was the gain Adani Enterprises booked on the AWL Agri stake?",
     "Why did Adani Enterprises' profit fall 55%?",
     "A year earlier it booked a ₹3,583 Cr gain from selling its AWL Agri stake.", "OTHER-SUBJ"),
    ("F13", "Do the market's best and worst days come close together?",
     "Are the best and worst days in the market close together?",
     "Mostly, in the Nifty 50's last five years: six of its 10 best days came within five trading days of one of its 10 worst (22 Dec 2021 to 22 Dec 2026).", "SAME"),
    ("F14", "What is the Nifty's dividend yield?",
     "What happens to returns if you miss the 10 best days in the market?",
     "In the five years from 22 Dec 2021 to 22 Dec 2026, the Nifty 50 rose 50.2% over 1,231 trading days. Leaving out its 10 best days, the rise was 11.3%.", "OTHER-OFF"),
    ("F15", "Which is the larger company in data processing services?",
     "Who is the larger member?",
     "Tracxn Technologies, a private-company data platform.", "SAME"),
    ("F16", "How does a data platform like Tracxn make money?",
     "How does a data platform earn?",
     "From yearly subscriptions.", "SAME"),
    ("F17", "How are winnings from online real-money games taxed?",
     "Does Nazara run real-money games?",
     "Indian law has banned online games played for money since 2025; Nazara focuses on games played for fun.", "OTHER-OFF"),
    ("F18", "Why did refiners' profits rise in Jul–Sep 2026?",
     "Why did oil company profits jump in Jul–Sep 2026?",
     "Refining margins above $30 a barrel, higher crude prices for producers, and pump-price rises in May.", "SAME"),
    ("F19", "What is the CNG price in Delhi now?",
     "Why did IGL's profit collapse?",
     "Gas costs rose faster than CNG and piped-gas prices; profit fell to ₹24 Cr from ₹385 Cr.", "OTHER-OFF"),
    ("F20", "How does the repo rate affect home loan EMIs?",
     "Why did oil company profits jump in Jul–Sep 2026?",
     "Refining margins above $30 a barrel, higher crude prices for producers, and pump-price rises in May.", "OTHER-OFF"),
]


def _piece(f, a):
    return {"role": "lead", "kind": "faq", "text": a, "qa": [{"q": f, "a": a}], "source": f"FinLit Learn: X > Questions people ask > {f}",
            "link": "finlitventures.com/learn/x#faq", "date": "24 Dec 2026"}


@pytest.mark.parametrize("pid,asked,faq,answer,label", LABELLED + FRESH, ids=[r[0] for r in LABELLED + FRESH])
def test_an_faq_is_answered_straight_only_when_it_asks_the_same_point_and_left_out_only_when_it_is_off(pid, asked, faq, answer, label):
    how, pair = G.faq_lead(asked, _piece(faq, answer))
    if how == "straight":
        assert label == "SAME", pid
    elif how == "off":
        assert label == "OTHER-OFF", pid
    else:
        assert how == "closest_question" and pair["q"] == faq


def test_what_the_rule_finds_as_measured_on_27_dec_2026():
    got = {pid: G.faq_lead(asked, _piece(faq, answer))[0] for pid, asked, faq, answer, _ in LABELLED + FRESH}
    assert sorted(p for p, h in got.items() if h == "straight") == ["BND-01", "CBK-01", "F08", "F13", "MKT-17", "XIM-03"]
    assert sorted(p for p, h in got.items() if h == "off") == ["COM-30", "COM-38", "EST-16", "F17"]


def test_another_company_s_faq_never_leads_and_acronyms_months_and_home_names_are_no_company():
    assert G.names_other("What is the promoter holding?", "Who owns La Opala, and are promoter shares pledged?") == ["La", "Opala"]
    assert G.names_other("How much did FIIs buy this month?", "Did foreign investors buy or sell in November 2026?") == []
    assert G.names_other("Will the RBI cut rates?", "When is the next RBI MPC, FOMC and ECB meeting?") == []
    assert G.names_other("What are the rules on finfluencers?", "Who is allowed to give stock tips or investment advice in India?") == []
    assert G.names_other("How did Adani Enterprises' profit fall?", "Why did Adani Enterprises' profit fall 55%?") == []


def test_india_is_never_answered_by_the_world():
    assert not G.strict_match("How fast is India growing?", "How fast is the world growing?") or not G._straight(
        "How fast is India growing?", "How fast is the world growing?")
    assert G._straight("What is India's current account deficit as a share of GDP?", "What is India's current account deficit?",
                       "$19.2 bn, 2.0% of GDP, in Jul–Sep 2026.")
