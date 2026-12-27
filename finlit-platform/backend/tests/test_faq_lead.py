"""Which FAQ leads an answer, and in which form (ask/faqlead.py, the coordinator, 27 Dec 2026): one rule for the text answer and the
answer document. Labelled by hand before any code ran on them: the 40 FAQ leads of B7's rerun (the asked question, the FAQ's own question and
the first words of its answer) and 20 pairs from the Learn pack's FAQs. SAME: the FAQ's question is the point asked in other words;
OTHER-SUBJ: another question on the same subject; OTHER-OFF: off the subject.

The 40 carry the FAQ's whole answer and the piece's later pairs as B7's pieces hold them (27 Dec 2026). The marks: an FAQ is answered
"straight" only where it is SAME (never another question as the answer); "off" (the honest reply with the near page) never where it is SAME;
everything else opens with CLOSEST_QUESTION, which is true for any label. An FAQ about a company the member did not name (COM-30, COM-38,
EST-16, F17) is sent away before this rule, by the caller's company list."""
import pytest

from finlit.ask import faqlead as G

LABELLED = [
    ("BND-01", "SAME", "Interest rates and bond yields",
     "What is India's 10-year government bond yield today?",
     [("What is the 10-year bond yield in India?", "7.34% on 4 Dec 2026 (FBIL par yield)."),
      ("Why did yields rise in 2026?", "The RBI raised the repo rate from 5.25% to 6.00% as inflation rose above 6%."),
      ("Have bank deposit rates risen?", "The top of the range for deposits over one year rose to 6.80% from 6.60% a year earlier.")]),
    ("CBK-01", "SAME", "RBI monetary policy",
     "What is the RBI repo rate now, and when did it last change?",
     [("What is the repo rate now?", "6.00%, from 4 Dec 2026, after a 0.5-point rise."),
      ("Why did the RBI raise rates?", "CPI inflation reached 6.09% in October 2026, above the 2–6% band; the MPC said it had to act to anchor expectations.")]),
    ("CBK-04", "OTHER-SUBJ", "Central bank meetings and the neutral rate",
     "Will the RBI cut rates at the next meeting?",
     [("When is the next RBI MPC, FOMC and ECB meeting?", "The US Federal Reserve's FOMC meets on 26–27 Jan 2027 and announces on 27 Jan; the ECB's Governing Council meets on 3–4 Feb 2027 and announces on 4 Feb; the RBI's MPC meets on 3–5 Feb 2027 and announces on 5 Feb. Sources: Federal Reserve and ECB calendars; RBI.")]),
    ("CBK-17", "OTHER-SUBJ", "US Fed and global markets",
     "How does a Fed rate cut affect the rupee and Indian stocks?",
     [("What is the US Fed rate now?", "4.00–4.25% after a 0.25-point rise on 9 Dec 2026."),
      ("Why does the Fed matter for Indian shares?", "Higher US rates can pull foreign money out of India and weaken the rupee."),
      ("When does the Fed meet next?", "26–27 Jan 2027.")]),
    ("CMD-04", "OTHER-OFF", "Central bank meetings and the neutral rate",
     "How does a $10 rise in crude affect India's import bill, inflation and fiscal deficit?",
     [("How does fiscal policy affect inflation and interest rates?", "Fiscal policy affects inflation and interest rates mainly through demand and borrowing: a larger deficit adds to spending in the economy, which can push prices up when it runs near capacity, and the central bank may then keep its policy rate higher; government borrowing also competes for savings, which can lift bond yields. In India the Centre targets a deficit of 4.3% of GDP for 2026-27 (Union Budget, 1 Feb 2026), while the RBI sets the repo rate, 6.00% from 4 Dec 2026, to keep inflation at its 4% target. How far a deficit moves either depends on how it is financed and how much spare capacity the economy has.")]),
    ("COM-30", "OTHER-OFF", "Glass - Consumer",
     "What is the promoter holding, and how much of it is pledged?",
     [("Who owns La Opala, and are promoter shares pledged?", "Promoters held 66.51% on 30 Sep 2026, up 0.23 points in the quarter, with none pledged. Domestic institutions held 16.5%, down 2.1 points, foreign institutions 0.42% and retail and others 16.58%.")]),
    ("COM-38", "OTHER-OFF", "Zinc",
     "What is the dividend yield and payout history?",
     [("What P/E and dividend yield does Hindustan Zinc have?", "It trades at 10.9 × its last four quarters' profit attributable to shareholders, ₹20,830 Cr, and at 7.57 × its book value, with a dividend yield of 2.05% ( 21 Dec 2026). Across both listed companies the median P/E is 44.1 ×, the midpoint between Hindustan Zinc and Sizemasters Technology.")]),
    ("CTY-IN-05", "OTHER-SUBJ", "Diversified FMCG",
     "What do rural and urban consumption data show?",
     [("Is rural or urban demand stronger?", "FinLit's data and the companies' Jul–Sep 2026 statements it holds do not split sales into rural and urban, so it cannot say. The only remarks in this report's sources are older: Wipro Enterprises' rating rationale of 16 Dec 2024 said muted rural off-take weighed on its Indian consumer business in FY24, when its consumer care and lighting sales grew 3%, and CavinKare changed its distribution in FY2025 to raise rural…")]),
    ("CUR-07", "OTHER-OFF", "The dollar's share of world reserves",
     "How large are India's foreign exchange reserves now, and how many months of imports do they cover?",
     [("What share of world reserves is held in dollars, and is it falling?", "56.70% of the world's foreign exchange reserves were in US dollars in Apr–Jun 2026, down from 57.18% in Jan–Mar, according to the IMF's COFER data of 30 Sep 2026. The IMF describes a gradual decline over two decades, with the share moving mostly to smaller currencies such as the Australian and Canadian dollars and the renminbi rather than to the euro, yen or pound.")]),
    ("DEA-04", "OTHER-SUBJ", "Shareholder events",
     "How much of the IPO is fresh issue and how much is an offer for sale?",
     [("How do I apply for an IPO through UPI, and how is allotment decided?", "An individual applying for up to ₹2 lakh bids through a broker's app, a depository participant or a registrar, gives a UPI ID, and accepts the UPI mandate in the UPI app by 5 pm on the day the issue closes (T): the money stays in the bank account, blocked, not paid.")]),
    ("ECO-04", "SAME", "Global growth and China",     # relabelled by the coordinator's 09:02 read (27 Dec 2026, 1a): the first clause, reliability not held
     "How fast did China's economy grow, and how reliable are the figures?",
     [("How fast is the world growing?", "The IMF expects 3.1% in 2026 and 3.4% in 2027."),
      ("How fast is China growing?", "4.5% a year in Jul–Sep 2026; 4.6% in the first nine months.")]),
    ("ECO-11", "SAME", "CPI inflation (retail)",
     "How has the CPI basket changed with the new base year?",
     [("Why is the new series different from the old one?", "From the January 2026 data, CPI uses 2024 as the base year, newer spending weights and 12 divisions. Old and new numbers are joined only through MoSPI's linking factor."),
      ("When is the next release?", "November CPI comes out on Monday 14 December 2026 at 4 pm.")]),
    ("ECO-12", "OTHER-SUBJ", "The US economy",
     "What did the latest US jobs report show (payrolls, unemployment, wages)?",
     [("Is the US economy slowing, and which data show it?", "The US figures point in different directions. Real GDP grew at an annual rate of 4.3% in Jul–Sep 2026, up from 2.2% in Apr–Jun (BEA, 23 Dec 2026), but payrolls were essentially unchanged in November 2026 (−6,000) after September and October were revised down by 78,000 together, while unemployment was 4.0% against 4.5% a year earlier (BLS, 4 Dec 2026).")]),
    ("ECO-14", "OTHER-SUBJ", "The US economy",
     "Why are US payroll numbers revised so often?",
     [("Is the US economy slowing, and which data show it?", "The US figures point in different directions. Real GDP grew at an annual rate of 4.3% in Jul–Sep 2026, up from 2.2% in Apr–Jun (BEA, 23 Dec 2026), but payrolls were essentially unchanged in November 2026 (−6,000) after September and October were revised down by 78,000 together, while unemployment was 4.0% against 4.5% a year earlier (BLS, 4 Dec 2026).")]),
    ("EDU-05", "OTHER-OFF", "The euro area economy",
     "What is inflation, and why does a little of it help the economy?",
     [("What is euro area inflation now?", "Euro area inflation was 3.7% in November 2026, down from 4.0% in October and up from 2.1% a year earlier; energy prices were 17.9% higher on a year, and inflation excluding energy was 2.2% (Eurostat, 17 Dec 2026).")]),
    ("EST-05", "OTHER-OFF", "Nifty Next 50",
     "What earnings growth is expected for the Nifty 50 over the next two years?",
     [("What is the Nifty Next 50?", "The 50 companies in the Nifty 100 but not in the Nifty 50."),
      ("Is it cheaper than the Nifty 50?", "At end-November 2026 its P/E was 17.93 against 21.30."),
      ("Which stock weighs most?", "Divi's Laboratories, 5.97% at 30 Nov 2026.")]),
    ("EST-16", "OTHER-OFF", "Waste Management",
     "What guidance did management give for revenue and margins?",
     [("Why did Antony Waste lose money on 24.7% revenue growth?", "Its operating profit was ₹49.2 Cr against ₹49.9 Cr a year earlier, as costs rose faster than revenue, and after depreciation, interest and tax it made a ₹1.8 Cr loss. It gave no numeric guidance, and FinLit's data does not say which costs rose.")]),
    ("ETF-05", "OTHER-OFF", "Bond arithmetic",
     "What is a fund of funds, and why do some international funds use one?",
     [("What are target maturity funds, and how do they reduce interest-rate risk?", "A target maturity fund holds bonds that mature close to one fixed date and returns the money on that date. Its interest-rate risk falls as that date nears, because duration shrinks with the time left. As an illustration, for a bond with a 7% coupon priced at par, a rise in yields of 1 point cuts the price by 3.99% with 5 years left, 2.58% with 3 years left and 0.93% with 1 year left. Held to the date, the return is close to the yield to maturity at purchase, less the fund's expenses; sold earlier, it depends on yields at the time.")]),
    ("ETF-06", "OTHER-SUBJ", "Smart-beta and factor ETFs",
     "Which Nifty 50 ETF has the lowest tracking error and expense ratio?",
     [("Do factor ETFs cost more than a Nifty 50 ETF?", "Usually, yes. On FinLit's list the median expense ratio of a momentum ETF was 0.70% a year and of a quality ETF 0.34%, against 0.04% for the largest Nifty 50 ETF (expense ratios as filed with AMFI, Nov–Dec 2026; list of 22 Dec 2026). The index is rebalanced more often, so trading costs inside the fund are also higher.")]),
    ("FIS-01", "SAME", "Government finances",
     "What is India's fiscal deficit target for this year, and is the government on track?",
     [("What is the fiscal deficit so far this year?", "₹9.54 lakh Cr to October 2026, 56.3% of the full-year target."),
      ("What is the target?", "4.3% of GDP, or ₹16.96 lakh Cr, for 2026-27."),
      ("Is capital spending on track?", "57.7% of the year's budget was used by October.")]),
    ("FIS-12", "OTHER-SUBJ", "Income tax and capital gains tax",
     "What changed in income tax slabs and capital- gains tax in the latest budget?",
     [("Does the ₹12 lakh rebate cover share gains?", "No. It applies to tax at slab rates, not the flat rates on equity gains."),
      ("Did rates change in 2026?", "No. The new Act took effect on 1 Apr 2026 with the same slabs.")]),
    ("M6-1", "SAME", "Cement & Cement Products",
     "How concentrated is India's cement industry? What share of capacity do the top five companies hold?",
     [("How concentrated is the cement industry?", "Very. Leaving out Grasim, The India Cements and ACC so that nothing is counted twice, the 46 listed companies in FinLit's data of 17 Dec 2026 are worth ₹ 6,80,330 Cr together; the largest five make up 86.6% of that and UltraTech alone 52.2% ( 17 Dec 2026).")]),
    ("M6-20", "OTHER-SUBJ", "Fast Moving Consumer Goods",
     "Which industries had the largest foreign institutional selling and domestic institutional buying in the last quarter?",
     [("Who is selling and who is buying FMCG shares?", "Weighted by value, foreign institutions owned 14.3% at 30 Sep 2026, 1.68 points less than a year earlier, and domestic institutions 20.3%, 1.85 points more. The largest foreign cut was in Diversified FMCG, 2.63 points.")]),
    ("MAC-08", "OTHER-SUBJ", "China: prices, property and the economy",
     "How exposed is the world economy to a slowdown in China?",
     [("How is China's economy doing now?", "China's industrial output grew 4.6% in the year to November 2026 and goods trade 27.8% in yuan terms, with exports up 23.4%; retail sales grew 1.0% in January–November and fixed-asset investment fell 8.9%, or 6.0% excluding property (National Bureau of Statistics of China, 15 Dec 2026).")]),
    ("MFD-17", "OTHER-SUBJ", "Asset Management Company",
     "Is there an exit load, and when does it end?",
     [("What changed in fees in 2026?", "From 1 Apr 2026 SEBI's base expense ratio replaced the all-in expense ratio, with caps lowered by 10–15 basis points, and taxes and brokerage are shown separately. SEBI also cut the maximum exit load from 5% to 3%.")]),
    ("MFD-27", "SAME", "Financial Products Distributor",
     "How big is the Indian mutual fund industry, and how fast is it growing?",
     [("How big is the mutual fund market that distributors sell?", "Mutual fund assets were ₹88.89 lakh Cr in November 2026 (AMFI). SIP contributions were ₹32,160 Cr in October 2026 and SIP assets ₹17.68 lakh Cr, 21.2% of the industry; equity fund net inflows fell 79% to ₹6,929 Cr in November.")]),
    ("MKT-17", "SAME", "FPI and DII flows",
     "How much did foreign investors (FIIs) buy or sell this month?",
     [("Did foreign investors buy or sell in November 2026?", "They bought a net ₹1,35,912 Cr on the exchanges."),
      ("What about December?", "Net sellers of ₹1,253 Cr in 1–11 Dec; DIIs bought ₹25,696 Cr.")]),
    ("MKT-19", "OTHER-SUBJ", "Mutual fund and SIP flows",
     "How much money came into equity mutual funds through SIPs last month?",
     [("How much came into equity funds in November 2026?", "A net ₹6,929 Cr, down 79% from October."),
      ("Did SIPs fall?", "No: ₹31,965 Cr, up 8.6% from a year earlier."),
      ("How large is the fund industry?", "₹88.89 lakh Cr of assets at end-November 2026.")]),
    ("MKT-23", "OTHER-OFF", "Smart-beta and factor ETFs",
     "What is the put-call ratio telling us about the Nifty?",
     [("Do factor ETFs cost more than a Nifty 50 ETF?", "Usually, yes. On FinLit's list the median expense ratio of a momentum ETF was 0.70% a year and of a quality ETF 0.34%, against 0.04% for the largest Nifty 50 ETF (expense ratios as filed with AMFI, Nov–Dec 2026; list of 22 Dec 2026). The index is rebalanced more often, so trading costs inside the fund are also higher.")]),
    ("NEW-04", "OTHER-OFF", "Missing the market's best days",
     "What happened in the market this week, in five points?",
     [("What happens to returns if you miss the 10 best days in the market?", "In the five years from 22 Dec 2021 to 22 Dec 2026, the Nifty 50 rose 50.2% over 1,231 trading days. Leaving out its 10 best days, the rise was 11.3%; leaving out the 20 best, it fell 10.2%. Six of those 10 best days came within five trading days of one of the 10 worst, so the best days mostly arrived in the most turbulent weeks.")]),
    ("NEW-14", "OTHER-OFF", "Shareholder events",
     "Is the stock market open on this holiday?",
     [("What does the bonus issue or stock split mean for my holding?", "Both give you more shares at a lower price and leave the value of your holding unchanged; no money comes in or goes out. A bonus issue turns the company's free reserves, securities premium or capital redemption reserve into new shares and cannot replace a dividend (ICDR regulation 294).")]),
    ("PRT-14", "OTHER-SUBJ", "Smart-beta and factor ETFs",
     "What are factor exposures (value, momentum, size, quality) in my portfolio?",
     [("What are smart-beta or factor ETFs (momentum, low volatility, quality)?", "ETFs that track an index which picks or weights shares by a trait, a factor, instead of by company size alone: momentum (prices that have risen most), low volatility (prices that have moved least), quality (high return on equity, low debt, steady earnings), value, alpha or equal weight. Rules are fixed and public, so it is still passive investing. FinLit's list held 57 factor ETFs of 369 on 22 Dec 2026; over the year to then their returns ran from -6.76% to +2.51% against −1.77% for a Nifty 50 ETF (AMFI NAVs). This describes; it is not advice.")]),
    ("REG-05", "SAME", "Stock tips and 'guaranteed return' messages",
     "What are the rules on finfluencers and unregistered investment advice?",
     [("Who is allowed to give stock tips or investment advice in India?", "Only people registered with SEBI (1,119 investment advisers and 2,510 research analysts as on 23 Dec 2026): an investment adviser under the Investment Advisers Regulations, 2013 (regulation 3: no person may act as or hold itself out as one without SEBI's certificate), or a research analyst under the Research Analysts Regulations, 2014. Brokers may send tips by bulk SMS only if SEBI lists them.")]),
    ("REG-06", "OTHER-SUBJ", "Stock tips and 'guaranteed return' messages",
     "What is the difference between a SEBI-registered investment adviser and a research analyst?",
     [("Is this viral message about a stock tip or a \"guaranteed return\" scheme genuine?", "Check it against SEBI's list: only SEBI-registered advisers may give advice, 1,119 investment advisers and 2,510 research analysts as on 23 Dec 2026, and SEBI names a promise of guaranteed returns as a red flag: its cautions of 11 Apr 2025 and 23 Nov 2026 list promises of \"assured or risk free\" or \"sure shot\" returns among the signs of fraud.")]),
    ("TRD-20", "OTHER-SUBJ", "Options arithmetic and SEBI's F&O rules",
     "What share of individual F&amp;O traders lose money, according to SEBI?",
     [("What changed in SEBI's F&O rules for individual traders, and when do they apply?", "SEBI's circular of 1 Oct 2024 (SEBI/HO/MRD/TPD-1/P/CIR/2024/132) set six measures for equity index derivatives. From 20 Nov 2024: a new index contract is worth at least ₹15 lakh, and the lot size keeps it within ₹15 lakh to ₹20 lakh at each review; each exchange offers weekly expiry on only one benchmark index; and short options expiring that day carry an extra 2% margin.")]),
    ("XIM-02", "OTHER-SUBJ", "Information Technology",
     "How did India's services exports grow this year?",
     [("Are India's IT exports still growing?", "Yes, by the RBI's figures. Services exports were $256.8 bn in Apr–Oct 2026, up 9.7%, and software services exports were $221.4 bn in FY26. The listed firms' own real growth was slower.")]),
    ("XIM-03", "SAME", "Current account and balance of payments",
     "What is India's current account deficit as a share of GDP?",
     [("What is India's current account deficit?", "$19.2 bn, 2.0% of GDP, in Jul–Sep 2026."),
      ("How was it financed?", "By FDI, ECBs and other capital inflows, which together exceeded the deficit; reserves rose $74.9 bn."),
      ("Why did income payments rise?", "Larger interest and dividend payments abroad; the RBI gives no further split in the release.")]),
    ("XIM-13", "SAME", "Textiles & Apparels",
     "What tariff does the US charge on Indian textiles now?",
     [("Is the US tariff still in force?", "The high tariff of 50%, in force from late August 2025, ended from 7 Feb 2026 under an interim India–US trade deal, FinLit's pack records. The exporters' margins rose in the quarters after: Welspun Living's from 6.3% to 11.9%.")]),
    ("XIM-16", "OTHER-OFF", "Granites & Marbles",
     "What are anti-dumping duties, and which products does India apply them to?",
     [("How do US duties affect Indian quartz makers?", "The USA applies anti-dumping and countervailing duties to quartz surface products from India: Pokarna Engineered Stone's cash deposit stayed at 0% from 5 Nov 2025 and its final countervailing duty is 2.34%. Wider tariffs hit harder: its US sales fell from ₹77,744.00 lakh in FY25 to ₹39,593.88 lakh in FY26.")]),
    ("XIM-19", "OTHER-SUBJ", "Trade policy and tariffs",
     "What does the India–UK trade agreement change for exporters?",
     [("Which trade agreements are in force?", "Since October 2025: EFTA (1 Oct 2025), Oman (1 Jun 2026), the UK (15 Jul 2026) and New Zealand (20 Oct 2026). The EU agreement is concluded but not in force.")]),
]

FRESH = [
    ("F01", "SAME", "",
     "What is the Magnificent Seven's share of the S&P 500's return?",
     [("What are the Magnificent Seven, and how much of the index's return came from them?", "The Magnificent Seven is a market nickname for seven large US technology-related companies: Alphabet, Amazon, Apple, Meta Platforms, Microsoft, Nvidia and Tesla. A group's share of an index's return is each member's weight times its return, added up, divided by the index's return. FinLit holds no S&P 500 weights, so it does not give the actual share.")]),
    ("F02", "SAME", "",
     "Is Nazara a real-money gaming company?",
     [("Does Nazara run real-money games?", "Indian law has banned online games played for money since 2025; Nazara focuses on games played for fun.")]),
    ("F03", "SAME", "",
     "How did Nazara's revenue grow last quarter?",
     [("How did Nazara do in Jul–Sep 2026?", "Revenue ₹803 Cr (+52.6%); profit ₹36 Cr after a loss a year earlier.")]),
    ("F04", "OTHER-SUBJ", "",
     "What does IGL pay for its gas?",
     [("Why did IGL's profit collapse?", "Gas costs rose faster than CNG and piped-gas prices; profit fell to ₹24 Cr from ₹385 Cr.")]),
    ("F05", "SAME", "",
     "How much did state oil companies lose selling LPG below cost?",
     [("What are LPG under-recoveries?", "Losses state retailers make selling cooking gas below cost: ₹67,900 Cr at IOC, BPCL and HPCL by 30 Sep 2026.")]),
    ("F06", "SAME", "",
     "What was the Brent crude price in October 2026?",
     [("How high was crude in 2026?", "Brent averaged $124.77 a barrel in October 2026, nearly double a year earlier (PPAC).")]),
    ("F07", "OTHER-SUBJ", "",
     "Will petrol prices be cut next month?",
     [("How high was crude in 2026?", "Brent averaged $124.77 a barrel in October 2026, nearly double a year earlier (PPAC).")]),
    ("F08", "SAME", "",
     "What is sponge iron used for?",
     [("What is sponge iron?", "Iron made from ore without melting it, used in steel furnaces.")]),
    ("F09", "OTHER-SUBJ", "",
     "What fees do alternative investment funds charge?",
     [("How large are India's alternative investment funds?", "₹17.53 lakh Cr of commitments at end-June 2026.")]),
    ("F10", "SAME", "",
     "What is the total of AIF commitments in India?",
     [("How large are India's alternative investment funds?", "₹17.53 lakh Cr of commitments at end-June 2026.")]),
    ("F11", "OTHER-SUBJ", "",
     "How many private equity deals were done in India this year?",
     [("Why no deal values?", "Deal-level PE and VC figures need a licensed feed, which FinLit does not yet carry.")]),
    ("F12", "OTHER-SUBJ", "",
     "How big was the gain Adani Enterprises booked on the AWL Agri stake?",
     [("Why did Adani Enterprises' profit fall 55%?", "A year earlier it booked a ₹3,583 Cr gain from selling its AWL Agri stake.")]),
    ("F13", "SAME", "",
     "Do the market's best and worst days come close together?",
     [("Are the best and worst days in the market close together?", "Mostly, in the Nifty 50's last five years: six of its 10 best days came within five trading days of one of its 10 worst (22 Dec 2021 to 22 Dec 2026).")]),
    ("F14", "OTHER-OFF", "",
     "What is the Nifty's dividend yield?",
     [("What happens to returns if you miss the 10 best days in the market?", "In the five years from 22 Dec 2021 to 22 Dec 2026, the Nifty 50 rose 50.2% over 1,231 trading days. Leaving out its 10 best days, the rise was 11.3%.")]),
    ("F15", "SAME", "",
     "Which is the larger company in data processing services?",
     [("Who is the larger member?", "Tracxn Technologies, a private-company data platform.")]),
    ("F16", "SAME", "",
     "How does a data platform like Tracxn make money?",
     [("How does a data platform earn?", "From yearly subscriptions.")]),
    ("F17", "OTHER-OFF", "",
     "How are winnings from online real-money games taxed?",
     [("Does Nazara run real-money games?", "Indian law has banned online games played for money since 2025; Nazara focuses on games played for fun.")]),
    ("F18", "SAME", "",
     "Why did refiners' profits rise in Jul–Sep 2026?",
     [("Why did oil company profits jump in Jul–Sep 2026?", "Refining margins above $30 a barrel, higher crude prices for producers, and pump-price rises in May.")]),
    ("F19", "OTHER-OFF", "",
     "What is the CNG price in Delhi now?",
     [("Why did IGL's profit collapse?", "Gas costs rose faster than CNG and piped-gas prices; profit fell to ₹24 Cr from ₹385 Cr.")]),
    ("F20", "OTHER-OFF", "",
     "How does the repo rate affect home loan EMIs?",
     [("Why did oil company profits jump in Jul–Sep 2026?", "Refining margins above $30 a barrel, higher crude prices for producers, and pump-price rises in May.")]),
]


def _piece(page, pairs):
    return {"role": "lead", "kind": "faq", "text": pairs[0][1], "qa": [{"q": q, "a": a} for q, a in pairs],
            "source": f"FinLit Learn: {page or 'X'} \u203a Questions people ask \u203a {pairs[0][0]}", "link": "finlitventures.com/learn/x#faq",
            "date": "24 Dec 2026"}


@pytest.mark.parametrize("pid,label,page,asked,pairs", LABELLED + FRESH, ids=[r[0] for r in LABELLED + FRESH])
def test_an_faq_is_answered_straight_only_when_it_asks_the_same_point_and_never_left_out_when_it_does(pid, label, page, asked, pairs):
    how, pair = G.faq_lead(asked, _piece(page, pairs))
    if how == "straight":
        assert label == "SAME", pid
    elif how == "off":
        assert label != "SAME", pid
    else:
        assert how == "closest_question" and (pair["q"], pair["a"]) in pairs


def test_what_the_rule_finds_as_measured_on_27_dec_2026():
    got = {pid: G.faq_lead(asked, _piece(page, pairs))[0] for pid, _, page, asked, pairs in LABELLED + FRESH}
    # the coordinator's one-sided class (27 Dec 2026) asked a word the FAQ's question and answer do not carry; his 09:02 read (point 1a) makes
    # a FAQ that asks a part of the question in other words straight (ECO-04), and BND-01's "government" beside a 10-year bond yield is
    # passed over by his short named list (09:07)
    assert sorted(p for p, h in got.items() if h == "straight") == ["BND-01", "ECO-04", "F08", "F13", "MKT-17"]
    # the subject rule (the coordinator, 27 Dec 2026, point C): MKT-23 (the put-call ratio, answered by factor ETFs' cost), NEW-14 (a market
    # holiday, answered by a bonus issue), F14 (another company's dividend yield) and EDU-05 (what inflation is, answered by euro area
    # inflation now) share no subject with their FAQ: off, never closest
    # and (09:07) EST-05 (the Nifty Next 50 is not the Nifty 50's earnings), NEW-04 (nothing particular asked), REG-06 (a difference asked,
    # no comparison held) and XIM-16 (US duties on quartz makers for India's own duties)
    assert sorted(p for p, h in got.items() if h == "off") == ["EDU-05", "EST-05", "F07", "F11", "F14", "F20", "MKT-23", "NEW-04", "NEW-14",
                                                               "REG-06", "XIM-16"]


def test_india_is_never_answered_by_the_world():
    assert not G.strict_match("How fast is India growing?", "How fast is the world growing?") or not G.straight(
        "How fast is India growing?", "How fast is the world growing?")
    assert G.straight("What is India's current account deficit as a share of GDP?", "What is India's current account deficit?",
                       "$19.2 bn, a 2.0% share of GDP, in Jul–Sep 2026.")                        # India and India: straight


def test_a_source_s_levels_are_read_whether_split_by_the_angle_quote_or_an_escaped_one_and_a_title_may_hold_a_colon():
    src = "FinLit Learn: Investing outside India: the routes and the limits \u203a Questions people ask \u203a Which ETFs give exposure to the Nasdaq 100?"
    assert G._heading(src) == "Which ETFs give exposure to the Nasdaq 100?"
    assert G._page({"source": src}) == "Investing outside India: the routes and the limits"
    assert G._heading(src.replace("\u203a", "&gt;")) == "Which ETFs give exposure to the Nasdaq 100?"


def _pack_faqs():
    """Every question-and-answer pair of every Learn page's FAQ (the pack's ai_answers), with its page."""
    from finlit.learn import pack
    ids = sorted({k[0] for k in pack.keys()} | set(pack.concept_files()))
    out = []
    for i in ids:
        d = pack.doc(i, "quick") or {}
        pairs = [(str(x.get("q") or "").strip(), str(x.get("a") or "").strip()) for x in d.get("ai_answers") or [] if isinstance(x, dict)]
        pairs = [p for p in pairs if p[0].endswith("?") and p[1]]
        if pairs:
            out.append((str(d.get("title") or i), pairs))
    return out


def test_a_question_that_is_its_own_faq_word_for_word_is_always_answered_straight_on_every_page():
    """The coordinator (27 Dec 2026, after TRD-17): asked word for word, every FAQ of every page leads straight, by its own pair."""
    faqs = _pack_faqs()
    assert len(faqs) > 100
    missed = []
    for page, pairs in faqs:
        for q, a in pairs:
            how, pair = G.faq_lead(q, _piece(page, pairs))
            if how != "straight" or pair["q"] != q:
                missed.append((page, q, how, pair and pair["q"]))
    assert missed == []


SWAPS = [   # the coordinator's near pairs (27 Dec 2026): three words in four shared, and the fourth is the whole question
    ("How are capital gains on equity funds taxed?", "How are capital gains on debt funds taxed?"),
    ("What are the benefits of investing in gold ETFs?", "What are the risks of investing in gold ETFs?"),
    ("What is the minimum amount to invest in a corporate bond?", "What is the maximum amount to invest in a corporate bond?"),
    ("How is a long-term gain on shares taxed?", "How is a short-term gain on shares taxed?"),
    ("What happens to my SIP if I miss one payment?", "What happens to my EMI if I miss one payment?"),
    ("Can an NRI buy sovereign gold bonds?", "Can a minor buy sovereign gold bonds?"),
    ("How much stamp duty is paid when shares are bought?", "How much stamp duty is paid when shares are sold?"),
    ("What does a call option buyer pay?", "What does a put option buyer pay?"),
    ("How do I transfer shares from one demat account to another?", "How do I transfer shares from my demat account to a relative?"),
    ("Why do bond prices fall when yields rise?", "If yields fall 1%, how much does a bond with a duration of 7 years gain?"),   # B7: BND-04
]


@pytest.mark.parametrize("asked,held", SWAPS)
def test_one_word_swapped_is_never_straight_either_way_round(asked, held):
    for a, h in ((asked, held), (held, asked)):
        how, pair = G.faq_lead(a, _piece("X", [(h, "An answer.")]))
        assert how == "closest_question" and pair["q"] == h


def test_the_same_thing_in_other_words_or_fewer_words_may_still_be_straight():
    assert G.straight("How are capital gains on equity funds taxed?", "How are equity funds' capital gains taxed?")         # word order
    assert G.straight("How are gains on equity funds taxed?", "How are capital gains on equity funds taxed?")            # fewer words
    assert not G.swapped("How are equity funds taxed?", "What is the tax on equity funds?")                          # tax/taxed
    assert G.straight("How do I move shares to another demat account?", "How do I transfer shares to another demat account?")  # moved/transferred
    assert not G.swapped("What is a stock split?", "What is a share split?")


def test_the_nearest_pair_is_the_one_naming_the_question_s_own_acronym():
    """B7, MKT-19: SIP money is not equity funds' net inflow; the pair that names SIPs is nearer than one sharing more general words."""
    pairs = [("How much came into equity funds in November 2026?", "Net equity inflows were ₹29,911 crore."),
             ("Did SIPs fall?", "No: ₹31,965 Cr, up 8.6% from a year earlier.")]
    how, pair = G.faq_lead("How much money came into equity mutual funds through SIPs last month?", _piece("Mutual fund flows", pairs))
    assert how == "closest_question" and pair["q"] == "Did SIPs fall?"


MORE_SWAPS = [   # the coordinator's three classes (27 Dec 2026) and OWN-AI's IT case
    ("What does a high P/E mean?", "What does a high P/B mean?"),
    ("What is the limit for 80C?", "What is the limit for 80D?"),
    ("When is TDS not deducted?", "When is TDS deducted?"),
    ("Which fertilizer companies grew fastest?", "Which IT companies grew fastest?"),
    ("When does T+1 settlement apply?", "When does T+2 settlement apply?"),
]


@pytest.mark.parametrize("asked,held", MORE_SWAPS)
def test_a_short_name_or_a_not_on_one_side_is_never_straight_either_way_round(asked, held):
    for a, h in ((asked, held), (held, asked)):
        how, pair = G.faq_lead(a, _piece("X", [(h, "An answer.")]))
        assert how == "closest_question" and pair["q"] == h


@pytest.mark.parametrize("asked,held,answer", [
    ("What is a preference share?", "What is a share?", "A share is a unit of a company's ownership."),
    ("What is margin funding?", "What is margin?", "Margin is the money a trader puts down to take a position."),
    ("What is a bond ladder?", "What is a bond?", "A bond is a loan to a company or a government."),
    ("What happens when a stock is sold short?", "What happens when a stock is sold?", "The seller is paid on T+1."),
])
def test_an_asked_word_the_faq_question_lacks_must_stand_in_its_answer(asked, held, answer):
    how, _ = G.faq_lead(asked, _piece("X", [(held, answer)]))
    assert how == "closest_question"
    said = answer + " A preference share, margin funding, a bond ladder and a short sale are explained here too."
    assert G.straight(asked, held, said)                                       # the answer speaks of it: straight


@pytest.mark.parametrize("asked,held", [   # the coordinator's true pairs (27 Dec 2026): the same question in other words
    ("What is the lock-in for ELSS funds?", "How long is money locked in an ELSS fund?"),
    ("Explain what working capital means", "What is working capital?"),
    ("How much tax do I pay on ETF gains?", "How are gains on ETFs taxed?"),
    ("Which banks have the lowest bad loans?", "Which banks have the smallest gross NPA ratio?"),
    ("Tell me what a REIT is", "What is a REIT?"),
    ("Can NRIs invest in Indian mutual funds?", "Can an NRI invest in mutual funds in India?"),
    ("What are the charges for selling stocks?", "What fees do I pay when I sell shares?"),
])
def test_the_same_question_in_other_words_is_straight(asked, held):
    how, pair = G.faq_lead(asked, _piece("X", [(held, "An answer.")]))
    assert how == "straight" and pair["q"] == held


@pytest.mark.parametrize("asked,held", [   # each true pair's near miss, and the coordinator's wrong pairs
    ("Which stocks do FIIs buy?", "Which stocks do domestic institutions buy?"),
    ("Which banks have the lowest bad loans?", "Which banks have the highest bad loans?"),
    ("How much tax do I pay on ETF gains?", "How much is the charge on ETF gains?"),
    ("What are the risks of gold ETFs?", "What are the risks of silver ETFs?"),
    ("How do I apply for an SME IPO?", "How do I apply for a mainboard IPO?"),
    ("How are dividends taxed for non-residents?", "How are dividends taxed for residents?"),
    ("What is a preference share?", "What is a share?"),
    ("What is a share?", "What is a preference share?"),
    ("When does T+1 settlement apply?", "When does T+0 settlement apply?"),
    ("How long should I hold gold?", "How should I hold gold?"),            # "how long" asks a duration
    ("How long does an IPO take?", "How does an IPO work?"),
    ("What is a good ROE for a bank?", "What is a good ROA for a bank?"),
    ("What does a high P/E mean?", "What does a high P/B mean?"),
    ("How is PPF taxed?", "How is EPF taxed?"),
    ("What happens if a company misses its interest payment?", "What happens if a company misses its dividend payment?"),
    ("How do I open a demat account?", "How do I close a demat account?"),
    ("What is a front-end load?", "What is a back-end load?"),
    ("What if TDS is not deducted?", "What if TDS is deducted?"),
    ("What is the fee for selling shares?", "What is the fee for buying shares?"),
    ("How is tax charged on a gift?", "How is tax charged on a sale of shares?"),
    ("What is the lock-in for anchor investors?", "What is the lock-in for ELSS funds?"),
    ("How much tax do companies pay?", "How much in dividends do companies pay?"),
])
def test_a_near_miss_beside_a_true_pair_is_never_straight(asked, held):
    how, _ = G.faq_lead(asked, _piece("X", [(held, "An answer.")]))
    assert how == "closest_question"


def test_one_equal_word_list_is_public_for_the_grader():
    """B3's grader (leadcheck, #2840) imports these two names; there is no second list."""
    assert {"tax", "taxed", "taxation", "taxes"} in G.EQUAL_WORDS and ("bad loans", "bad-loans") in G.EQUAL_PHRASES
    assert not any({"cost", "fee"} <= g for g in G.EQUAL_WORDS) and not any({"big", "large"} <= g for g in G.EQUAL_WORDS)
    assert not hasattr(G, "_EQUAL")


# ---- the subject and the names (the coordinator, 27 Dec 2026, point C, a follow-up to #2836)

def _one(q, a="An answer.", page="X"):
    return {"role": "lead", "kind": "faq", "text": a, "qa": [{"q": q, "a": a}], "source": f"FinLit Learn: {page} \u203a Questions people ask \u203a {q}",
            "link": "finlitventures.com/learn/x#faq", "date": "24 Dec 2026"}


COMPANIES = [("Tata Motors", "Tata Motors Passenger Vehicles"), ("Bajaj Finance", "Bajaj Finserv"), ("HDFC Bank", "HDFC Life"),
             ("Adani Power", "Adani Green"), ("Siemens", "Siemens Energy")]


@pytest.mark.parametrize("one,other", COMPANIES)
def test_two_companies_are_never_straight_or_closest_either_way_round(one, other):
    for a, b in ((one, other), (other, one)):
        asked = f"What were the highlights of {a}' latest quarterly results?" if a.endswith("s") else f"What were the highlights of {a}'s latest quarterly results?"
        held = f"What were the highlights of {b}' latest quarterly results?" if b.endswith("s") else f"What were the highlights of {b}'s latest quarterly results?"
        how, _ = G.faq_lead(asked, _one(held, "Revenue rose 8%.", b))
        assert how == "off", (asked, held)
        assert not G.straight(asked, held) or G.names_lacking(asked, held) or G.names_lacking(held, asked)


def test_names_lacking_is_the_shared_name_rule():
    assert G.names_lacking("What were the highlights of Tata Motors' latest quarterly results?",
                           "What were the highlights of Tata Motors Passenger Vehicles' latest quarterly results?") == {"passenger", "vehicles"}
    assert G.names_lacking("Why did Varun Beverages' margins fall?", "Why did Varun Beverages' margins fall?") == set()   # "s'" is a name's own
    assert G.names_lacking("How did gross bad loans move?", "How did gross NPAs move?") == set()                        # read by the equal words
    assert G.names_lacking("What did FPIs do in November 2026?", "What did foreign investors do in November 2026?") == set()   # a month is no name
    assert G.names_lacking("Which IT companies grew fastest?", "Which fertilizer companies grew fastest?") == set()
    assert G.names_lacking("Which fertilizer companies grew fastest?", "Which IT companies grew fastest?") == {"it"}


@pytest.mark.parametrize("asked,held,answer", [
    ("What is the put-call ratio telling us about the Nifty?", "Do factor ETFs cost more than a Nifty 50 ETF?",                    # MKT-23
     "Yes: their expense ratios run 0.3% to 0.5% against about 0.05% for a Nifty 50 ETF."),
    ("Which are India's top 10 export products and destinations?", "How much buffalo meat and poultry does India export?",       # XIM-07
     "India exported 14,19,650.98 tonnes of buffalo meat worth $5,098.54 million and poultry products worth $317.79 million in FY26."),
    ("Is the stock market open on this holiday?", "What does the bonus issue or stock split mean for my holding?",              # NEW-14
     "Both give you more shares at a lower price and leave the value of your holding unchanged."),
    ("How is private investment (capex) trending in India?", "How large are India's alternative investment funds?",             # CTY-IN-04
     "₹17.53 lakh Cr of commitments at end-June 2026."),
    ("How did India's services exports grow this year?", "Which markets are growing fastest for engineering exports?",          # XIM-02
     "Oman, up 127.6% in Apr–Oct 2026."),
])
def test_a_closest_question_must_share_the_subject_never_only_nifty_market_india_or_fund(asked, held, answer):
    assert G.faq_lead(asked, _one(held, answer))[0] == "off"


@pytest.mark.parametrize("asked,held,answer", [
    ("Is this viral message about a stock tip or a \"guaranteed return\" scheme genuine?",                                              # NEW-16
     "Is a stock tip or \"guaranteed return\" message genuine?", "Almost never: SEBI-registered advisers do not promise returns."),
    ("How do microfinance lenders' collection problems show up in their results?",                                                    # BNK-15
     "How do microfinance problems show up in the results?", "In credit costs and stage 3 loans."),
    ("How exposed is the world economy to a slowdown in China?", "How is China's economy doing now?", "Industrial output grew 4.6%."),  # MAC-08
    ("What is the total of AIF commitments in India?", "How large are India's alternative investment funds?",                          # an acronym
     "₹17.53 lakh Cr of commitments at end-June 2026."),
])
def test_the_same_subject_in_other_words_stays_the_closest_question(asked, held, answer):
    """NEW-16 and BNK-15 read as the same question but ask a word the FAQ's question and answer lack (viral, lenders): the one-sided class
    the coordinator ruled for #2836 stays the closest question, never off. (BND-01 is straight by the short named list.)"""
    assert G.faq_lead(asked, _one(held, answer))[0] == "closest_question"


def test_a_faq_asking_a_part_of_the_question_in_other_words_is_straight():
    """The coordinator (27 Dec 2026, 09:02, point 1a): BND-01's FAQ asks the same question in other words, "government" standing inside its
    phrase: straight, with no "FinLit answers this as" line. "Margin funding" is not "margin": a word at the head never counts."""
    assert G.faq_lead("What is India's 10-year government bond yield today?",
                      _one("What is the 10-year bond yield in India?", "6.6% on 24 Dec 2026."))[0] == "straight"
    assert not G.straight("What is margin funding?", "What is margin?", "Margin is the money a trader puts down to take a position.")


# ---- line one with its subject; the frame in the scope line, never twice (the coordinator, 27 Dec 2026)

@pytest.mark.parametrize("line,held,want", [
    ("They bought a net ₹1,35,912 Cr on the exchanges.", "Did foreign investors buy or sell in November 2026?",                     # MKT-17
     "Foreign investors bought a net ₹1,35,912 Cr on the exchanges."),
    ("Both give you more shares at a lower price.", "What does the bonus issue or stock split mean for my holding?",
     "Both the bonus issue and stock split give you more shares at a lower price."),
    ("It grew 4.6% in the year to November 2026.", "How fast is China's industrial output growing?",
     "China's industrial output grew 4.6% in the year to November 2026."),
    ("Its P/E was 17.93 against 21.30.", "Is the Nifty Next 50 cheaper than the Nifty 50?", "The Nifty Next 50's P/E was 17.93 against 21.30."),
    ("Their margins fell.", "Why did Varun Beverages' profit fall?", "Varun Beverages' margins fell."),
    ("6.00%, from 4 Dec 2026, after a 0.5-point rise.", "What is the repo rate now?", "The repo rate is 6.00%, from 4 Dec 2026, after a 0.5-point rise."),
    ("$19.2 bn, 2.0% of GDP.", "What is India's current account deficit?", "India's current account deficit is $19.2 bn, 2.0% of GDP."),
    ("Real GDP grew 8.2% in Jul–Sep 2026.", "How fast did India's GDP grow?", "Real GDP grew 8.2% in Jul–Sep 2026."),            # stands as it is
    ("4.5% a year in Jul–Sep 2026.", "How fast is China growing?", "China: 4.5% a year in Jul–Sep 2026."),                         # a bare figure
])
def test_line_one_never_stands_without_its_subject(line, held, want):
    assert G.answer_line(line, held) == want


def test_a_pronoun_whose_subject_cannot_be_read_gives_no_line():
    assert G.answer_line("They did.", "Explain the market to me") == ""


def test_the_frame_is_one_scope_line_and_never_twice():
    assert G.ANSWERED_AS.format(ask="Who may advise?") == 'FinLit answers this as: "Who may advise?"'
    assert G.CLOSEST_QUESTION == G.ANSWERED_AS
    for framed in ('The closest question FinLit answers is: "Who may advise?" Only SEBI-registered people.',      # REG-06, XIM-25
                   'FinLit answers this as: "Who may advise?" Only SEBI-registered people.'):
        assert G.unframed(framed) == "Only SEBI-registered people."
    assert G.unframed("Only SEBI-registered people.") == "Only SEBI-registered people."


@pytest.mark.parametrize("asked,held,answer,page,want", [      # the coordinator's pairs (27 Dec 2026, 09:11)
    ("What is the repo rate?", "What is the repo rate now?", "6.00%, from 4 Dec 2026.", "RBI monetary policy", "straight"),
    ("how did bajaj finserv do last quarter?", "How did Bajaj Finance do last quarter?", "Profit rose 22%.", "Bajaj Finance", "off"),
    ("what does siemens energy make?", "What does Siemens make?", "Trains and factory automation.", "Siemens", "off"),
    ("What is the reverse repo rate?", "What is the repo rate now?", "6.00%, from 4 Dec 2026.", "RBI monetary policy", "not straight"),
    ("How are gold ETFs taxed?", "How are silver ETFs taxed?", "At slab rate if held under 24 months.", "ETFs", "not straight"),
    ("What is the repo rate in Japan?", "What is the repo rate now?", "6.00%, from 4 Dec 2026.", "RBI monetary policy", "off"),
    ("What is the US 10-year bond yield?", "What is the 10-year bond yield in India?", "6.6% on 24 Dec 2026.", "Interest rates and bond yields", "off"),
    ("How do I open a demat account?", "How do I close a demat account?", "Submit a closure form to your DP.", "Demat accounts", "not straight"),
    ("What is India's 10-year government bond yield today?", "What is the 10-year bond yield in India?", "6.6% on 24 Dec 2026.",
     "Interest rates and bond yields", "straight"),                                                                                   # BND-01
    ("What earnings growth is expected for the Nifty 50 over the next two years?", "What is the Nifty Next 50?",                     # EST-05
     "The 50 companies in the Nifty 100 but not in the Nifty 50.", "Nifty Next 50", "off"),
    ("What happened in the market this week, in five points?", "What happens to returns if you miss the 10 best days in the market?",  # NEW-04
     "In five years the Nifty 50 rose 50.2%; leaving out its 10 best days, 11.3%.", "Missing the market's best days", "off"),
    ("What is the difference between a SEBI-registered investment adviser and a research analyst?",                                  # REG-06
     'Is this viral message about a stock tip or a "guaranteed return" scheme genuine?',
     "Check it against SEBI's list: only SEBI-registered advisers may give advice, 1,119 investment advisers and 2,510 research analysts.",
     "Scams and tips", "off"),
    ("What are anti-dumping duties, and which products does India apply them to?", "How do US duties affect Indian quartz makers?",  # XIM-16
     "The US Department of Commerce applies anti-dumping duties on quartz surfaces from India.", "Granites & Marbles", "off"),
    ("Will the RBI cut rates at the next meeting?", "When is the next RBI MPC, FOMC and ECB meeting?", "The MPC meets on 4–6 Feb 2027.",
     "Central bank meetings", "closest_question"),                                                                    # India's as well
])
def test_the_coordinators_pairs(asked, held, answer, page, want):
    how, _ = G.faq_lead(asked, _one(held, answer, page))
    assert how != "straight" if want == "not straight" else how == want


def test_a_figure_asked_that_the_faq_does_not_name_is_never_a_part_of_it():
    assert not G.straight("If yields fall 2%, how much does a bond with a duration of 7 years gain?",
                          "If yields fall 1%, how much does a bond with a duration of 7 years gain?", "About 7%.")


def test_line_one_names_what_was_asked_when_the_faq_asks_a_part_of_it():
    assert G.answer_line("7.34% on 4 Dec 2026.", "What is the 10-year bond yield in Vegaland?", "What is Vegaland's 10-year government bond yield today?") == \
        "Vegaland's 10-year government bond yield is 7.34% on 4 Dec 2026."             # the coordinator's own example, in Vegaland
    assert G.answer_line("4%, with 2% to 6% held acceptable.", "What is the VCB's inflation target?",
                         "What is inflation targeting, and what is the VCB's target band?") == "The VCB's inflation target is 4%, with 2% to 6% held acceptable."
    assert G.answer_line("4.5% a year.", "How fast is Vegaland growing?", "") == "Vegaland: 4.5% a year."          # no question given: as before


def test_the_subject_of_a_progressive_question_stops_at_its_verb():
    assert G.subject_of('Is the "China plus one" shift helping Indian specialty chemical makers?') == 'the "China plus one" shift'
    assert G.subject_of("Is rural or urban demand stronger?") == "rural or urban demand"


def test_an_abbreviation_ends_no_sentence():
    # NEW-15 (B7, 27 Dec 2026): line one was cut at "a.m." and the next opened "m. Eastern; ..."
    assert G._sentences("The jobs report is out at 8:30 a.m. Eastern; the December CPI follows on 13 Jan. Next one.") == \
        ["The jobs report is out at 8:30 a.m. Eastern; the December CPI follows on 13 Jan.", "Next one."]
    assert G._sentences("Trading ends at 3:30 p.m. The next session opens Monday.") == ["Trading ends at 3:30 p.m.", "The next session opens Monday."]
