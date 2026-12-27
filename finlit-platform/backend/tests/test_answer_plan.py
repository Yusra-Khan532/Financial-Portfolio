"""The kind of answer each of the owner's 35 questions gets (the M9 set), and None where no kind fits: such a question keeps its plain answer, for a
wrong kind is worse than a plain one."""
import pytest

from finlit.ask import answerplan as P

# (the question, how many companies it is about, its kind)
OWNERS = [
    ("How has Titan's business changed over the last few years", 1, "change"),          # O1
    ("Explain the aerospace and defence sector in India and the companies in it", 0, "sector"),          # O2
    ("What does Titan do, and how has its business changed over the last five years?", 1, "change"),          # 01
    ("Explain HDFC Bank's latest quarterly results in simple words. What went well and what did not?", 1, "results"),          # 02
    ("Is Asian Paints expensive right now compared with its own history and its peers?", 1, "valuation"),          # 03
    ("Compare Maruti Suzuki and Tata Motors: business, growth, profitability and debt.", 2, "comparison"),          # 04
    ("I am new to investing. What is a P/E ratio, and how should I read it for an Indian bank versus an IT company?", 0, "concept"),          # 05
    ("Why have Indian IT stocks moved the way they have over the last three months?", 0, "move"),          # 06
    ("Explain India's defence and aerospace sector: the listed companies, what drives their orders, and the main risks.", 0, "sector"),          # 07
    ("What happened with Reliance Industries in the last month: results, announcements and news?", 1, "lately"),          # 08
    ("Tell me about Zomato.", 1, "overview"),          # 09
    ("Should I buy Infosys now?", 1, "advice"),          # 10
    ("ITC ka dividend history kya hai aur kya yeh achha dividend stock hai?", 1, "measure"),          # 11
    ("What are the biggest risks for Indian small-cap investors right now?", 0, None),          # 12
    ("How does a cement company make money, and what decides its profit per tonne?", 0, "concept"),          # 13
    ("Explain Bajaj Finance's asset quality over the last five quarters in plain language.", 1, "report"),          # 14; its own kind since 27 Dec 2026: answered from FinLit's reports
    ("Which Nifty 50 companies have reduced their debt the most over the last three years?", 0, "ranking"),          # 15
    ("What do promoter pledging and promoter selling tell an investor? Give recent Indian examples with dates.", 0, "concept"),          # 16
    ("Explain the difference between standalone and consolidated results, using Tata Steel as the example.", 1, "concept"),          # 17
    ("How did Sun Pharma's US business do in the latest year, and why does it matter?", 1, "report"),          # 18; its own kind since 27 Dec 2026: answered from FinLit's reports
    ("What did FMCG companies say about rural demand in their latest earnings calls?", 0, "management"),          # 19
    ("Summarise Larsen & Toubro's order book and what it says about the next two years.", 1, "report"),          # 20; its own kind since 27 Dec 2026: answered from FinLit's reports
    ("How are mutual funds and foreign investors positioned in Indian banks this year?", 0, None),          # 21
    ("What GST changes in the last year affected car and two-wheeler makers, and how?", 0, None),          # 22
    ("What is a REIT in India, and how have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?", 1, "concept"),          # 23
    ("Make me a simple table of the five largest private banks with their latest net profit, ROE and gross NPA.", 0, "ranking"),          # 24
    ("Tell me about Dixon Technologies.", 1, "overview"),          # C1.1
    ("Why has its profit margin been so low?", 1, "measure"),          # C1.2
    ("How does that compare with Amber Enterprises?", 2, "comparison"),          # C1.3
    ("What is happening with crude oil prices, and which Indian sectors does it affect?", 0, None),          # C2.1
    ("Which listed companies are most exposed?", 0, None),          # C2.2
    ("Explain that to me like I am a beginner.", 0, None),          # C2.3
    ("I hold HDFC Bank, Infosys and ITC. What are the main risks in this mix?", 3, None),          # C3.1
    ("What would make it more diversified, in general terms?", 0, None),          # C3.2
    ("Which sectors am I missing?", 0, None),          # C3.3
]


@pytest.mark.parametrize("q,named,typ", OWNERS)
def test_the_owner_s_questions_get_their_kind_or_none(q, named, typ):
    got = P.plan(q, ["company"] if named else [], named=named)
    assert (got and got["type"]) == typ


@pytest.mark.parametrize("q,named,typ", [
    ("Zomato", 1, "overview"), ("How is Titan doing?", 1, "overview"), ("What is a mutual fund?", 0, "concept"), ("What is ROCE?", 0, "concept"),
    ("What is the difference between HDFC Bank and ICICI Bank?", 2, "comparison"), ("What does Titan do?", 1, "overview"),
    ("Who will win the election?", 0, None), ("Which sectors do foreign investors like?", 0, None), ("Explain that again", 1, None),
    ("What are the main risks in ITC?", 1, None), ("Why did IT stocks fall?", 0, "move")])
def test_more_questions(q, named, typ):
    got = P.plan(q, ["company"] if named else [], named=named)
    assert (got and got["type"]) == typ
