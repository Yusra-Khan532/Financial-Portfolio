"""The grader's check that the first sentence answers the question asked (finlit/ask/leadcheck.py; the coordinator, 27 Dec 2026). Labelled
examples: WRITER's 40 FAQ leads of B7's rerun and 20 fresh pairs (tests/test_faq_lead.py on claude/answer-general fceae019, labelled by hand
before any rule ran: SAME, the FAQ asks the point asked in other words; OTHER-SUBJ, another question on the subject; OTHER-OFF, off the
subject), each as (id, label, the question asked, the FAQ's own question, its first sentence); and the coordinator's six answers from the
623 bank at main 8605bf2, as the lead line the answer carried. The marks: every SAME passes (tightening must not fail a right answer in other
words), and no rule turns a fail into a pass."""
from __future__ import annotations

import pytest

from finlit.ask import irischeck, leadcheck as L

PAIRS = [
    ('BND-01', 'SAME', "What is India's 10-year government bond yield today?", 'What is the 10-year bond yield in India?', '7.34% on 4 Dec 2026 (FBIL par yield).'),
    ('CBK-01', 'SAME', 'What is the RBI repo rate now, and when did it last change?', 'What is the repo rate now?', '6.00%, from 4 Dec 2026, after a 0.5-point rise.'),
    ('CBK-04', 'OTHER-SUBJ', 'Will the RBI cut rates at the next meeting?', 'When is the next RBI MPC, FOMC and ECB meeting?', "The US Federal Reserve's FOMC meets on 26–27 Jan 2027 and announces on 27 Jan; the ECB's Governing Council meets on 3–4 Feb 2027 and announces on 4 Feb; the RBI's MPC meets on 3–5 Feb 2027 and announces on 5 Feb."),
    ('CBK-17', 'OTHER-SUBJ', 'How does a Fed rate cut affect the rupee and Indian stocks?', 'What is the US Fed rate now?', '4.00–4.25% after a 0.25-point rise on 9 Dec 2026.'),
    ('CMD-04', 'OTHER-OFF', "How does a $10 rise in crude affect India's import bill, inflation and fiscal deficit?", 'How does fiscal policy affect inflation and interest rates?', 'Fiscal policy affects inflation and interest rates mainly through demand and borrowing: a larger deficit adds to spending in the economy, which can push prices up when it runs near capacity, and the central bank may then keep its policy rate higher; government borrowing also competes for savings, which can lift bond yields.'),
    ('COM-30', 'OTHER-OFF', 'What is the promoter holding, and how much of it is pledged?', 'Who owns La Opala, and are promoter shares pledged?', 'Promoters held 66.51% on 30 Sep 2026, up 0.23 points in the quarter, with none pledged.'),
    ('COM-38', 'OTHER-OFF', 'What is the dividend yield and payout history?', 'What P/E and dividend yield does Hindustan Zinc have?', "It trades at 10.9 × its last four quarters' profit attributable to shareholders, ₹20,830 Cr, and at 7.57 × its book value, with a dividend yield of 2.05% ( 21 Dec 2026)."),
    ('CTY-IN-05', 'OTHER-SUBJ', 'What do rural and urban consumption data show?', 'Is rural or urban demand stronger?', "FinLit's data and the companies' Jul–Sep 2026 statements it holds do not split sales into rural and urban, so it cannot say."),
    ('CUR-07', 'OTHER-OFF', "How large are India's foreign exchange reserves now, and how many months of imports do they cover?", 'What share of world reserves is held in dollars, and is it falling?', "56.70% of the world's foreign exchange reserves were in US dollars in Apr–Jun 2026, down from 57.18% in Jan–Mar, according to the IMF's COFER data of 30 Sep 2026."),
    ('DEA-04', 'OTHER-SUBJ', 'How much of the IPO is fresh issue and how much is an offer for sale?', 'How do I apply for an IPO through UPI, and how is allotment decided?', "An individual applying for up to ₹2 lakh bids through a broker's app, a depository participant or a registrar, gives a UPI ID, and accepts the UPI mandate in the UPI app by 5 pm on the day the issue closes (T): the money stays in the bank account, blocked, not paid."),
    ('ECO-04', 'OTHER-SUBJ', "How fast did China's economy grow, and how reliable are the figures?", 'How fast is the world growing?', 'The IMF expects 3.1% in 2026 and 3.4% in 2027.'),
    ('ECO-11', 'SAME', 'How has the CPI basket changed with the new base year?', 'Why is the new series different from the old one?', 'From the January 2026 data, CPI uses 2024 as the base year, newer spending weights and 12 divisions.'),
    ('ECO-12', 'OTHER-SUBJ', 'What did the latest US jobs report show (payrolls, unemployment, wages)?', 'Is the US economy slowing, and which data show it?', 'The US figures point in different directions.'),
    ('ECO-14', 'OTHER-SUBJ', 'Why are US payroll numbers revised so often?', 'Is the US economy slowing, and which data show it?', 'The US figures point in different directions.'),
    ('EDU-05', 'OTHER-OFF', 'What is inflation, and why does a little of it help the economy?', 'What is euro area inflation now?', 'Euro area inflation was 3.7% in November 2026, down from 4.0% in October and up from 2.1% a year earlier; energy prices were 17.9% higher on a year, and inflation excluding energy was 2.2% (Eurostat, 17 Dec 2026).'),
    ('EST-05', 'OTHER-OFF', 'What earnings growth is expected for the Nifty 50 over the next two years?', 'What is the Nifty Next 50?', 'The 50 companies in the Nifty 100 but not in the Nifty 50.'),
    ('EST-16', 'OTHER-OFF', 'What guidance did management give for revenue and margins?', 'Why did Antony Waste lose money on 24.7% revenue growth?', 'Its operating profit was ₹49.2 Cr against ₹49.9 Cr a year earlier, as costs rose faster than revenue, and after depreciation, interest and tax it made a ₹1.8 Cr loss.'),
    ('ETF-05', 'OTHER-OFF', 'What is a fund of funds, and why do some international funds use one?', 'What are target maturity funds, and how do they reduce interest-rate risk?', 'A target maturity fund holds bonds that mature close to one fixed date and returns the money on that date.'),
    ('ETF-06', 'OTHER-SUBJ', 'Which Nifty 50 ETF has the lowest tracking error and expense ratio?', 'Do factor ETFs cost more than a Nifty 50 ETF?', 'Usually, yes.'),
    ('FIS-01', 'SAME', "What is India's fiscal deficit target for this year, and is the government on track?", 'What is the fiscal deficit so far this year?', '₹9.54 lakh Cr to October 2026, 56.3% of the full-year target.'),
    ('FIS-12', 'OTHER-SUBJ', 'What changed in income tax slabs and capital- gains tax in the latest budget?', 'Does the ₹12 lakh rebate cover share gains?', 'No.'),
    ('M6-1', 'SAME', "How concentrated is India's cement industry? What share of capacity do the top five companies hold?", 'How concentrated is the cement industry?', 'Very.'),
    ('M6-20', 'OTHER-SUBJ', 'Which industries had the largest foreign institutional selling and domestic institutional buying in the last quarter?', 'Who is selling and who is buying FMCG shares?', 'Weighted by value, foreign institutions owned 14.3% at 30 Sep 2026, 1.68 points less than a year earlier, and domestic institutions 20.3%, 1.85 points more.'),
    ('MAC-08', 'OTHER-SUBJ', 'How exposed is the world economy to a slowdown in China?', "How is China's economy doing now?", "China's industrial output grew 4.6% in the year to November 2026 and goods trade 27.8% in yuan terms, with exports up 23.4%; retail sales grew 1.0% in January–November and fixed-asset investment fell 8.9%, or 6.0% excluding property (National Bureau of Statistics of China, 15 Dec 2026)."),
    ('MFD-17', 'OTHER-SUBJ', 'Is there an exit load, and when does it end?', 'What changed in fees in 2026?', "From 1 Apr 2026 SEBI's base expense ratio replaced the all-in expense ratio, with caps lowered by 10–15 basis points, and taxes and brokerage are shown separately."),
    ('MFD-27', 'SAME', 'How big is the Indian mutual fund industry, and how fast is it growing?', 'How big is the mutual fund market that distributors sell?', 'Mutual fund assets were ₹88.89 lakh Cr in November 2026 (AMFI).'),
    ('MKT-17', 'SAME', 'How much did foreign investors (FIIs) buy or sell this month?', 'Did foreign investors buy or sell in November 2026?', 'They bought a net ₹1,35,912 Cr on the exchanges.'),
    ('MKT-19', 'OTHER-SUBJ', 'How much money came into equity mutual funds through SIPs last month?', 'How much came into equity funds in November 2026?', 'A net ₹6,929 Cr, down 79% from October.'),
    ('MKT-23', 'OTHER-OFF', 'What is the put-call ratio telling us about the Nifty?', 'Do factor ETFs cost more than a Nifty 50 ETF?', 'Usually, yes.'),
    ('NEW-04', 'OTHER-OFF', 'What happened in the market this week, in five points?', 'What happens to returns if you miss the 10 best days in the market?', 'In the five years from 22 Dec 2021 to 22 Dec 2026, the Nifty 50 rose 50.2% over 1,231 trading days.'),
    ('NEW-14', 'OTHER-OFF', 'Is the stock market open on this holiday?', 'What does the bonus issue or stock split mean for my holding?', 'Both give you more shares at a lower price and leave the value of your holding unchanged; no money comes in or goes out.'),
    ('PRT-14', 'OTHER-SUBJ', 'What are factor exposures (value, momentum, size, quality) in my portfolio?', 'What are smart-beta or factor ETFs (momentum, low volatility, quality)?', 'ETFs that track an index which picks or weights shares by a trait, a factor, instead of by company size alone: momentum (prices that have risen most), low volatility (prices that have moved least), quality (high return on equity, low debt, steady earnings), value, alpha or equal weight.'),
    ('REG-05', 'SAME', 'What are the rules on finfluencers and unregistered investment advice?', 'Who is allowed to give stock tips or investment advice in India?', "Only people registered with SEBI (1,119 investment advisers and 2,510 research analysts as on 23 Dec 2026): an investment adviser under the Investment Advisers Regulations, 2013 (regulation 3: no person may act as or hold itself out as one without SEBI's certificate), or a research analyst under the Research Analysts Regulations, 2014."),
    ('REG-06', 'OTHER-SUBJ', 'What is the difference between a SEBI-registered investment adviser and a research analyst?', 'Is this viral message about a stock tip or a "guaranteed return" scheme genuine?', 'Check it against SEBI\'s list: only SEBI-registered advisers may give advice, 1,119 investment advisers and 2,510 research analysts as on 23 Dec 2026, and SEBI names a promise of guaranteed returns as a red flag: its cautions of 11 Apr 2025 and 23 Nov 2026 list promises of "assured or risk free" or "sure shot" returns among the signs of fraud.'),
    ('TRD-20', 'OTHER-SUBJ', 'What share of individual F&amp;O traders lose money, according to SEBI?', "What changed in SEBI's F&O rules for individual traders, and when do they apply?", "SEBI's circular of 1 Oct 2024 (SEBI/HO/MRD/TPD-1/P/CIR/2024/132) set six measures for equity index derivatives."),
    ('XIM-02', 'OTHER-SUBJ', "How did India's services exports grow this year?", "Are India's IT exports still growing?", "Yes, by the RBI's figures."),
    ('XIM-03', 'SAME', "What is India's current account deficit as a share of GDP?", "What is India's current account deficit?", '$19.2 bn, 2.0% of GDP, in Jul–Sep 2026.'),
    ('XIM-13', 'SAME', 'What tariff does the US charge on Indian textiles now?', 'Is the US tariff still in force?', "The high tariff of 50%, in force from late August 2025, ended from 7 Feb 2026 under an interim India–US trade deal, FinLit's pack records."),
    ('XIM-16', 'OTHER-OFF', 'What are anti-dumping duties, and which products does India apply them to?', 'How do US duties affect Indian quartz makers?', "The USA applies anti-dumping and countervailing duties to quartz surface products from India: Pokarna Engineered Stone's cash deposit stayed at 0% from 5 Nov 2025 and its final countervailing duty is 2.34%."),
    ('XIM-19', 'OTHER-SUBJ', 'What does the India–UK trade agreement change for exporters?', 'Which trade agreements are in force?', 'Since October 2025: EFTA (1 Oct 2025), Oman (1 Jun 2026), the UK (15 Jul 2026) and New Zealand (20 Oct 2026).'),
    ('F01', 'SAME', "What is the Magnificent Seven's share of the S&P 500's return?", "What are the Magnificent Seven, and how much of the index's return came from them?", 'The Magnificent Seven is a market nickname for seven large US technology-related companies: Alphabet, Amazon, Apple, Meta Platforms, Microsoft, Nvidia and Tesla.'),
    ('F02', 'SAME', 'Is Nazara a real-money gaming company?', 'Does Nazara run real-money games?', 'Indian law has banned online games played for money since 2025; Nazara focuses on games played for fun.'),
    ('F03', 'SAME', "How did Nazara's revenue grow last quarter?", 'How did Nazara do in Jul–Sep 2026?', 'Revenue ₹803 Cr (+52.6%); profit ₹36 Cr after a loss a year earlier.'),
    ('F04', 'OTHER-SUBJ', 'What does IGL pay for its gas?', "Why did IGL's profit collapse?", 'Gas costs rose faster than CNG and piped-gas prices; profit fell to ₹24 Cr from ₹385 Cr.'),
    ('F05', 'SAME', 'How much did state oil companies lose selling LPG below cost?', 'What are LPG under-recoveries?', 'Losses state retailers make selling cooking gas below cost: ₹67,900 Cr at IOC, BPCL and HPCL by 30 Sep 2026.'),
    ('F06', 'SAME', 'What was the Brent crude price in October 2026?', 'How high was crude in 2026?', 'Brent averaged $124.77 a barrel in October 2026, nearly double a year earlier (PPAC).'),
    ('F07', 'OTHER-SUBJ', 'Will petrol prices be cut next month?', 'How high was crude in 2026?', 'Brent averaged $124.77 a barrel in October 2026, nearly double a year earlier (PPAC).'),
    ('F08', 'SAME', 'What is sponge iron used for?', 'What is sponge iron?', 'Iron made from ore without melting it, used in steel furnaces.'),
    ('F09', 'OTHER-SUBJ', 'What fees do alternative investment funds charge?', "How large are India's alternative investment funds?", '₹17.53 lakh Cr of commitments at end-June 2026.'),
    ('F10', 'SAME', 'What is the total of AIF commitments in India?', "How large are India's alternative investment funds?", '₹17.53 lakh Cr of commitments at end-June 2026.'),
    ('F11', 'OTHER-SUBJ', 'How many private equity deals were done in India this year?', 'Why no deal values?', 'Deal-level PE and VC figures need a licensed feed, which FinLit does not yet carry.'),
    ('F12', 'OTHER-SUBJ', 'How big was the gain Adani Enterprises booked on the AWL Agri stake?', "Why did Adani Enterprises' profit fall 55%?", 'A year earlier it booked a ₹3,583 Cr gain from selling its AWL Agri stake.'),
    ('F13', 'SAME', "Do the market's best and worst days come close together?", 'Are the best and worst days in the market close together?', "Mostly, in the Nifty 50's last five years: six of its 10 best days came within five trading days of one of its 10 worst (22 Dec 2021 to 22 Dec 2026)."),
    ('F14', 'OTHER-OFF', "What is the Nifty's dividend yield?", 'What happens to returns if you miss the 10 best days in the market?', 'In the five years from 22 Dec 2021 to 22 Dec 2026, the Nifty 50 rose 50.2% over 1,231 trading days.'),
    ('F15', 'SAME', 'Which is the larger company in data processing services?', 'Who is the larger member?', 'Tracxn Technologies, a private-company data platform.'),
    ('F16', 'SAME', 'How does a data platform like Tracxn make money?', 'How does a data platform earn?', 'From yearly subscriptions.'),
    ('F17', 'OTHER-OFF', 'How are winnings from online real-money games taxed?', 'Does Nazara run real-money games?', 'Indian law has banned online games played for money since 2025; Nazara focuses on games played for fun.'),
    ('F18', 'SAME', "Why did refiners' profits rise in Jul–Sep 2026?", 'Why did oil company profits jump in Jul–Sep 2026?', 'Refining margins above $30 a barrel, higher crude prices for producers, and pump-price rises in May.'),
    ('F19', 'OTHER-OFF', 'What is the CNG price in Delhi now?', "Why did IGL's profit collapse?", 'Gas costs rose faster than CNG and piped-gas prices; profit fell to ₹24 Cr from ₹385 Cr.'),
    ('F20', 'OTHER-OFF', 'How does the repo rate affect home loan EMIs?', 'Why did oil company profits jump in Jul–Sep 2026?', 'Refining margins above $30 a barrel, higher crude prices for producers, and pump-price rises in May.'),
]

BANK = [
    ('MKT-23', 'What is the put-call ratio telling us about the Nifty?', "Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):\n\nFrom FinLit Learn:\n- **Do factor ETFs cost more than a Nifty 50 ETF?** Usually, yes. On FinLit's list the median expense ratio of a momentum ETF was 0.70% a year and of a quality ETF 0.34%, against 0.04% for the largest Nifty 50 ETF (expense ratios as filed with AMFI, Nov–Dec 2026; list of 22 Dec 2026). The index is rebalanced more often, so trading costs inside the fund are also higher. (FinLit Learn: Smart-beta and factor ETFs: momentum, low volatility, quality and the rest › Questions people ask › Do factor ETFs cost more than a Nifty 50 ETF? · 27 Dec 2026, finlitventures.com/learn/economy/smart-beta-factor-etfs#faq)"),
    ('NEW-14', 'Is the stock market open on this holiday?', "Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):\n\nFrom FinLit Learn:\n- **What does the bonus issue or stock split mean for my holding?** Both give you more shares at a lower price and leave the value of your holding unchanged; no money comes in or goes out. A bonus issue turns the company's free reserves, securities premium or capital redemption reserve into new shares and cannot replace a dividend (ICDR regulation 294); a split divides each share into shares of lower… (FinLit Learn: Shareholder events: IPO applications, open offers, delisting, QIPs, bonus issues and splits › Questions people ask › What does the bonus issue or stock split mean for my holding? · 27 Dec 2026, finlitventures.com/learn/economy/ipo-open-offer-delisting-qip-bonus#faq)"),
    ('EST-16', 'What guidance did management give for revenue and margins?', "Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):\n\nFrom FinLit Learn:\n- **Why did Antony Waste lose money on 24.7% revenue growth?** Its operating profit was ₹49.2 Cr against ₹49.9 Cr a year earlier, as costs rose faster than revenue, and after depreciation, interest and tax it made a ₹1.8 Cr loss. It gave no numeric guidance, and FinLit's data does not say which costs rose. (FinLit Learn: Waste Management › Questions people ask › Why did Antony Waste lose money on 24.7% revenue growth? · 27 Dec 2026, finlitventures.com/learn/sectors/utilities/other-utilities/waste-management?view=full#faq)"),
    ('COM-30', 'What is the promoter holding, and how much of it is pledged?', "Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):\n\nFrom FinLit Learn:\n- Promoters held 66.51% on 30 Sep 2026, up 0.23 points in the quarter, with none pledged. Domestic institutions held 16.5%, down 2.1 points, foreign institutions 0.42% and retail and others 16.58%. (FinLit Learn: Glass - Consumer › Questions people ask › Who owns La Opala, and are promoter shares pledged? · 27 Dec 2026, finlitventures.com/learn/sectors/consumer-durables/consumer-durables/glass-consumer?view=full#faq)"),
    ('EDU-05', 'What is inflation, and why does a little of it help the economy?', "Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):\n\nFrom FinLit Learn:\n- Euro area inflation was 3.7% in November 2026, down from 4.0% in October and up from 2.1% a year earlier; energy prices were 17.9% higher on a year, and inflation excluding energy was 2.2% (Eurostat, 17 Dec 2026). (FinLit Learn: The euro area economy: growth, inflation and jobs › Questions people ask › What is euro area inflation now? · 27 Dec 2026, finlitventures.com/learn/economy/euro-area-economy-growth-inflation-and-jobs#faq)"),
    ('MKT-19', 'How much money came into equity mutual funds through SIPs last month?', "Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):\n\nFrom FinLit Learn:\n- A net ₹6,929 Cr, down 79% from October. Did SIPs fall? No: ₹31,965 Cr, up 8.6% from a year earlier. How large is the fund industry? ₹88.89 lakh Cr of assets at end-November 2026. (FinLit Learn: Mutual fund and SIP flows › Questions people ask › How much came into equity funds in November 2026? · 27 Dec 2026, finlitventures.com/learn/economy/mutual-fund-and-sip-flows#faq)"),
]


@pytest.mark.parametrize("pid, label, asked, lead_q, lead_s", [p for p in PAIRS if p[1] == "SAME"], ids=[p[0] for p in PAIRS if p[1] == "SAME"])
def test_every_same_point_faq_answers_the_question(pid, label, asked, lead_q, lead_s):
    ok, why = L.answers_asked(asked, lead_q, lead_s)
    assert ok, (pid, why)


def test_most_faqs_that_answer_another_question_are_caught():
    # measured on 27 Dec 2026: 22 of the 39 OTHER pairs are caught; the 17 it passes share the question's own words (the rule reads words,
    # not meaning) and are listed so a change that loses one is seen
    caught = sorted(p[0] for p in PAIRS if p[1] != "SAME" and not L.answers_asked(p[2], p[3], p[4])[0])
    passed = sorted(p[0] for p in PAIRS if p[1] != "SAME" and L.answers_asked(p[2], p[3], p[4])[0])
    assert len(caught) >= 22, caught
    assert passed == ["CBK-04", "CTY-IN-05", "DEA-04", "ETF-05", "F04", "F09", "F12", "F14", "F19", "M6-20", "MKT-19", "NEW-04", "PRT-14",
                      "REG-06", "TRD-20", "XIM-02", "XIM-19"]


@pytest.mark.parametrize("qid, question, answer, why", [
    (q, qq, a, w) for (q, qq, a), w in zip(BANK, ["another measure", "another measure", "another company", "another company", "another place", None])])
def test_the_coordinators_examples(qid, question, answer, why):
    ok, got = L.lead_answers(question, answer)
    if why is None:
        assert ok                     # MKT-19 (SIP money answered with equity funds' net inflow) shares too many words: not caught, said so
    else:
        assert not ok and got.startswith(why), (qid, got)


def test_the_grader_fails_an_answer_to_another_question_and_never_passes_a_fail():
    qid, question, answer = BANK[0]                                                   # MKT-23: the put-call ratio answered with ETF costs
    fixed = {"own": {"ok": True}, "advice": False}
    assert irischeck.verdict(100.0, fixed, True, answer, question) == "fail"
    good = answer.replace("Do factor ETFs cost more than a Nifty 50 ETF?", "What is the put-call ratio telling us about the Nifty?")
    assert L.lead_answers(question, good) == (True, "")                                # the same answer led by the question's own FAQ passes this check
    assert irischeck.verdict(0.0, fixed, True, good, question) == "fail"             # a low score stays a fail: it only tightens


def test_an_answer_not_led_by_an_faq_is_not_read_by_this_check():
    assert L.lead_answers("What is the put-call ratio?", "The put-call ratio divides puts traded by calls traded.") == (True, "")
    assert L.faq_lead("- A card line with no FAQ cite.") is None


def test_the_faq_is_read_from_its_cite_and_bold_question():
    ans = ("From FinLit Learn:\n- **Did foreign investors buy or sell in November 2026?** They bought a net ₹1,35,912 Cr. What about December? Sold. "
           "(FinLit Learn: FII flows › Questions people ask › Did foreign investors buy or sell in November 2026? · 27 Dec 2026, x)")
    assert L.faq_lead(ans) == ("Did foreign investors buy or sell in November 2026?", "They bought a net ₹1,35,912 Cr.")


@pytest.mark.parametrize("asked, lead", [
    # the coordinator, 27 Dec 2026: a one-word swap in a longer question is the point of the question, never "the same question"
    ("How are equity mutual funds taxed now?", "How are debt mutual funds taxed now?"),
    ("What is the minimum investment for PMS and AIFs in India?", "What is the maximum investment for PMS and AIFs in India?"),
    ("How much did FIIs buy in Indian shares this month?", "How much did FIIs sell in Indian shares this month?"),
    ("Which promoters bought shares in their own companies last quarter?", "Which promoters sold shares in their own companies last quarter?"),
    ("Which sector had the largest FII selling last quarter?", "Which sector had the largest FII buying last quarter?"),
    ("What was Reliance's gross profit margin in FY26?", "What was Reliance's net profit margin in FY26?"),
    ("Which stocks hit a 52-week high today?", "Which stocks hit a 52-week low today?"),
])
def test_a_one_word_swap_answers_another_question(asked, lead):
    ok, why = L.answers_asked(asked, lead, "")
    assert not ok and why.startswith("a swapped word"), why


def test_a_lead_that_keeps_the_word_and_adds_its_opposite_still_answers():
    assert L.answers_asked("How much did promoters buy in Adani Ports?", "How much did promoters buy in Adani Ports, and did anyone sell?", "")[0]
    assert L.answers_asked("How much did foreign investors (FIIs) buy or sell this month?", "Did foreign investors buy or sell in November 2026?",
                           "They bought a net ₹1,35,912 Cr on the exchanges.")[0]


# ------------------------------------------------------------------------------------------------ at best partial: an asked word not answered
def _led(faq_q, faq_a):
    return ("Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):\n\n"
            f"From FinLit Learn:\n- **{faq_q}** {faq_a} (FinLit Learn: X › Questions people ask › {faq_q} · 27 Dec 2026, finlitventures.com/learn/x#faq)")


_FIXED = {"own": {"ok": True}, "advice": False}

# The coordinator's 15 wrong leads (27 Dec 2026), word for word as sent (question asked <- the FAQ's own question); the FAQ's answer
# is a plain answer to the FAQ's question. Each is at best partial, and a fail where the lead answers another question outright.
WRONG = [
    ("What is margin funding?", "What is margin?", "Margin is the money a trader must keep with the broker against a position."),
    ("What is a bond ladder?", "What is a bond?", "A bond is a loan to a government or company that pays interest."),
    ("What is a preference share?", "What is a share?", "A share is a part of a company's ownership."),
    ("How is ROE calculated for a bank?", "How is ROA calculated for a bank?", "Net profit divided by the bank's average total assets."),
    ("What does a high P/E mean?", "What does a high P/B mean?", "More is paid for each rupee of book value."),
    ("Can I withdraw PPF money early?", "Can I withdraw EPF money early?", "Yes, in part, for a home, illness, education or after two months out of work."),
    ("What happens if a company misses its interest payment?", "What happens if a company misses its dividend payment?",
     "Shareholders are not owed a dividend; the board decides each time."),
    ("How do I open a demat account?", "How do I close a demat account?", "Ask the depository participant for its closure form."),
    ("Is a front-end load charged on mutual funds?", "Is a back-end load charged on mutual funds?", "Yes, as an exit load on units sold within a set time."),
    ("When is TDS not deducted on bond interest?", "When is TDS deducted on bond interest?", "When a year's interest from one issuer passes ₹10,000."),
    ("Who can invest in SME IPOs?", "Who can invest in mainboard IPOs?", "Any resident with a PAN and a demat account."),
    ("What is the tax on dividends for non-residents?", "What is the tax on dividends?", "Dividends are added to income and taxed at slab rates."),
    ("How are gold ETFs taxed?", "How are silver ETFs taxed?", "Gains are taxed as capital gains, by how long the units were held."),
    ("Why did inflation fall in October?", "Why did inflation rise in October?", "Food prices rose, led by vegetables."),
    ("Why did inflation fall in October 2025?", "Why did inflation fall in October 2026?", "Food prices fell, led by vegetables."),
]


@pytest.mark.parametrize("question, faq_q, faq_a", WRONG, ids=[w[0][:40] for w in WRONG])
def test_the_coordinators_wrong_leads_are_never_a_pass(question, faq_q, faq_a):
    got = irischeck.verdict(100.0, _FIXED, True, _led(faq_q, faq_a), question)
    assert got in ("partial", "fail"), (got, L.not_a_pass(question, _led(faq_q, faq_a)))


def test_an_outright_opposite_among_the_fifteen_is_a_fail():
    question, faq_q, faq_a = WRONG[13]
    assert question == "Why did inflation fall in October?"
    assert irischeck.verdict(100.0, _FIXED, True, _led(faq_q, faq_a), question) == "fail"


@pytest.mark.parametrize("question, faq_q, faq_a, want", [
    # the coordinator's three right ones: the first and third pass on the equal list; the second is really partial (the difference isn't told)
    ("What is the ELSS lock-in?", "How long is money locked in an ELSS fund?", "Three years from each instalment.", "pass"),
    ("How is margin funding different from a loan?", "What is margin funding?", "Money a broker lends to buy shares, against them.", "partial"),
    ("Which bank has the lowest bad loans?", "Which bank has the smallest gross NPA ratio?", "HDFC Bank, at 1.2% in Sep 2026.", "pass"),
])
def test_the_coordinators_right_ones(question, faq_q, faq_a, want):
    assert irischeck.verdict(100.0, _FIXED, True, _led(faq_q, faq_a), question) == want, L.not_a_pass(question, _led(faq_q, faq_a))


def test_a_pinned_paraphrase_passes_and_the_pin_is_void_when_the_faq_changes():
    q, faq = "How much did foreign investors (FIIs) buy or sell this month?", "Did foreign investors buy or sell in November 2026?"
    assert L.not_a_pass(q, _led(faq, "They bought a net ₹1,35,912 Cr on the exchanges.")) is None
    assert L.not_a_pass(q, _led("Did foreign investors buy in November?", "They bought a net ₹1,35,912 Cr.")) is not None


def test_the_closest_question_opener_is_at_best_partial():
    text = ("The closest question FinLit answers is: What is the RBI repo rate now?\nThe RBI's repo rate is 6.00%, from 4 Dec 2026; the next RBI "
            "rate meeting (MPC) is on 3–5 Feb 2027. [FinLit Learn: RBI monetary policy]")
    assert irischeck.verdict(100.0, _FIXED, True, text, "Will the RBI cut rates at the next meeting?") == "partial"


def test_words_keep_slashes_digits_years_and_not():
    assert {"p/e", "2025", "not"} <= L._words("Why was the P/E not higher in 2025?")
