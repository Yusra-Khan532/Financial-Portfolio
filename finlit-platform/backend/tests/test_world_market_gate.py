"""Task #646 (docs/WORLD.md D109-D112): the market gate (world/market_gate.py, rules in world/gate_data.py), the government filter, source
narrowing (world/narrow.py) and importance v2 (world/desk.py).

The headlines are real: the official and media ones were read from the sources' own feeds over the 48 hours to 23:50 UTC on 10 Dec 2026
(docs/tasks/646-sample.md); PIB answered HTTP 403 from the test machine, so its lines are PIB's usual release titles. Each item is read the way
the desk reads a story: Part 2's matcher (the offline dictionary of tests/fixtures/finedge), Part 10's tagger, then the gate."""
from __future__ import annotations

import gzip
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit import wording
from finlit.world import desk, entity_data as ED, gate_data as G, gold, impact as I, market_gate as MG, matcher as M, narrow
from finlit.world import entities as E
from finlit.world.adapters import feeds
from finlit.world.adapters.official import pib_ministry
from finlit.world.tag_data import SHOW_MIN

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def reader():
    b = E.build(json.loads(gzip.open(FIX / "finedge" / "stock_symbols.json.gz").read()))
    d = M.Dictionary(b.aliases, b.entities)
    tg = I.tagger_from(b.entities)
    nx = MG.NameIndex([e for e in b.entities.values() if e["kind"] == "company" and e.get("country") == "IN"])

    def read(title, source="google-news-rss", official=False, india=False, titles=None):
        heads = titles or [title]
        ents = sorted({e for t in heads for e in d.match(t).entity_ids})
        tags = tg.tags([I.Report(title=t, india=india, source_id=source, entities=tuple(ents)) for t in heads], SHOW_MIN)
        rows = [{**b.entities[e], "id": e} for e in ents if e in b.entities]
        return MG.decide(heads, rows, [{"code": t[0], "score": t[1]} for t in tags], sources=[source], official=official,
                         india_outlet=india, outlet_country="IN" if india else "", names=nx)
    return read


# ------------------------------------------------------------------------------------------------ the government filter (real headlines)
ROUTINE = [   # (source, headline, the notice the gate names)
    ("rbi-press", "Foreign Exchange Turnover Data: November 23, 2026 – November 27, 2026", "admin"),
    ("rbi-press", "Premature redemption under Sovereign Gold Bond (SGB) Scheme - Redemption Price for premature redemption of SGB 2019-20 Series I "
                  "due on December 11, 2026", "admin"),
    ("rbi-press", "Final Directions on Concentration Norms of RCBs", "co-op"),
    ("rbi-press", "Alteration in the name of “JSC VTB Bank” to “VTB Bank (Public Joint-Stock Company)” in the Second Schedule to the Reserve Bank "
                  "of India Act, 1934", "admin"),
    ("sebi-rss", "Completion of Recovery Certificate No. 9318 of 2026 dated November 05, 2026 issued to A Person [Defaulter] PAN: ABCDE1234F "
                 "in the matter of Vedic Ayurveda Ltd (formerly known as KD Leisures Ltd.).", "enforcement"),
    ("sebi-rss", "Appeal No. 7178 of 2026 filed by A Person", "enforcement"),
    ("govuk-news", "Business Secretary appoints Lord Stockwood as new UK Investment Adviser", "appointment"),
    ("govuk-news", "New UK-India mayoral partnership for West Midlands to bring investment and growth", "mou"),
    ("eu-presscorner", "Speech by Commissioner Lahbib at the Baltic Individual Crisis Preparedness Barometer", "speech"),
    ("eu-presscorner", "Daily News 10 / 12 / 2026", "admin"),
    ("fedreg-documents", "The White House: National Pearl Harbor Remembrance Day, 2026 (Presidential Document)", "ceremony"),
    ("fedreg-documents", "US Commerce (ITA): Certain Shopping Carts and Parts Thereof From the People's Republic of China: Initiation of "
                         "Countervailing Duty Investigation (Notice)", "foreign-remedy"),
    ("boj-whatsnew", "(Research Paper) IMES DPS: Estimating the Effects of Bank Lending Attitude on Corporate Credit: A Machine Learning Approach",
     "admin"),
    ("boe-news", "First meeting of the Systemic Resilience Council", "visit"),
    ("ofac-recent", "Counter Terrorism and Counter Narcotics Designations", "crime"),
    ("wto-news", "WTO Secretariat launches new web portal for annual compilation of key WTO decisions, reports", "admin"),
    ("ecb-press", "Frank Elderson: Interview with Milano Finanza", "speech"),
    # PIB's usual release titles (PIB refused the test machine)
    ("pib-rss", "PM greets citizens on Constitution Day", "greeting"),
    ("pib-rss", "Union Sports Minister inaugurates Khelo India University Games in Jaipur", "ceremony"),
    ("pib-rss", "Raksha Mantri visits Indian Navy ships at Visakhapatnam", "visit"),
    ("pib-rss", "Ministry of Culture launches campaign to celebrate Vande Mataram", "culture"),
    ("pib-rss", "Question: Status of rural roads (written reply in Lok Sabha)", "parliament"),
]

OFFICIAL_EVENTS = [   # (source, headline): kept, and the official weight counts (a market event from an official source)
    ("fed-press", "Federal Reserve issues FOMC statement"),
    ("rbi-press", "Developments in India’s Balance of Payments for the Month of October 2026"),
    ("rbi-press", "Reserve Bank invites public comments on the draft “Reserve Bank of India (Non-Banking Financial Companies – Acquisition of "
                  "Shareholding or Control) Amendment Directions, 2026”"),
    ("fedreg-documents", "US Commerce (ITA): Silicomanganese From India: Final Results of Antidumping Duty Administrative Review; 2024-2025 (Notice)"),
    ("govuk-news", "Chancellor India deal to bring UK thousands of jobs and millions in investment"),
    ("pib-rss", "Cabinet approves ₹7,280 crore scheme to promote rare earth permanent magnet manufacturing"),
    ("pib-rss", "GST collections rise 8.5% to ₹1.82 lakh crore in November"),
    ("pib-rss", "India's merchandise exports climb 12% in November; trade deficit narrows"),
]


@pytest.mark.parametrize("source,title,notice", ROUTINE)
def test_routine_government_notices_are_dropped_with_their_reason(reader, source, title, notice):
    d = reader(title, source=source, official=True, india=source in ("rbi-press", "sebi-rss", "pib-rss"))
    assert not d["kept"] and d["notice"] == notice and d["reason"].startswith("dropped: ")
    assert MG.slim(d)["reasonLabel"] == MG.REASON_LABEL[notice] and not d["officialEvent"] and d["move"] == 0.0


@pytest.mark.parametrize("source,title", OFFICIAL_EVENTS)
def test_official_market_events_are_kept_and_carry_the_official_weight(reader, source, title):
    d = reader(title, source=source, official=True, india=source in ("rbi-press", "pib-rss"))
    assert d["kept"] and d["officialEvent"] and d["sectors"] and d["reason"].startswith("kept: ")
    assert 0.5 <= d["move"] <= 1.0


def test_an_official_item_without_a_market_event_gets_no_official_weight(reader):
    d = reader("Vice-President condoles the passing away of former Governor", source="pib-rss", official=True, india=True)
    assert not d["kept"] and d["code"] == "none"


# ------------------------------------------------------------------------------------------------ media: noise out, market news in
MEDIA_DROPPED = [
    ("The 10 best Walmart deals to shop this week: AeroPress, Shokz, Therabody and more", "consumer"),
    ("Walmart stores to make price tag change. What Californian should know", "consumer"),
    ("Prediction: These Will Be Nvidia's and Anthropic's Stock Prices by the End of 2027 (Hint: Only One Is a Buy)", "opinion"),
    ("Chevron (CVX) Stock Moves -1.04%: What You Should Know", "opinion"),
    ("JPMorgan Issues Stark Warning on UPS Stock for 2027", "analyst-call"),
    ("NSE:NIFTY Chart Image by Sarrvesh_24", "fx-technical"),
    ("Coal India Share Price - Live NSE: COALINDIA Stock Price & Chart", "quote-page"),
    ("ETH price range on Dec 10, 2026 at 6pm EST Crypto Prediction Market", "crypto"),
    ("3 Bank Stocks Tied To Higher Rates That Could Test Deposit Cost Pressure", "screener"),
]
MEDIA_KEPT = [
    "Sensex sheds 672 Points: How the US Fed rate hike hit Dalal Street",
    "Caterpillar Stock Plunges Nearly 8% Amid $45bn AI Deal Concerns",
    "Russia's Baltic Crude Oil Exports Rise 7.3% as Refining Slumps",
    "Treasuries Slip as CPI Data Backs the Case for More Fed Hikes",
    "Nvidia stock sinks 5% as chips, neoclouds take a hit amid hawkish Fed, financing worries",
    "Below $3,700: Gold slumps as Fed lifts rates and signals further increases next year",
    "Sensex rises above 84,600, Nifty holds 25,950 after US Fed’s 25 bps rate hike. What’s ahead for D-Street?",
    "Chevron CEO sends stark warning about future fuel prices",
]


@pytest.mark.parametrize("title,notice", MEDIA_DROPPED)
def test_media_noise_is_dropped(reader, title, notice):
    d = reader(title)
    assert not d["kept"] and d["notice"] == notice


@pytest.mark.parametrize("title", MEDIA_KEPT)
def test_market_news_is_kept_with_what_it_reaches(reader, title):
    d = reader(title)
    assert d["kept"] and d["sectors"] and d["move"] > 0
    assert all(s["weight"] > 0 for s in d["sectors"])


PEER = {"id": "xco:nvidia", "kind": "company", "country": "US", "name": "Nvidia"}


def test_a_global_peer_counts_only_with_an_event():
    assert "xco:nvidia" in G.PEERS
    d = MG.decide(["Nvidia stock sinks 5% after its report"], [PEER])
    assert d["kept"] and d["code"] == "peer" and d["peers"] == ["Nvidia"]
    assert MG.decide(["Nvidia shares close pennies from wiping out their Huang bounce"], [PEER])["kept"]
    assert not MG.decide(["Elon Musk's brother cashed out his Nvidia stock for a boat"], [PEER])["kept"]   # "stock" needs a move word
    assert not MG.decide(["Amazon is selling the Owala FreeSip for just $28 (plus 10 more trending deals)"],
                         [{"id": "xco:amazon", "kind": "company", "country": "US", "name": "Amazon"}])["kept"]


AMAZON = {"id": "xco:amazon", "kind": "company", "country": "US", "name": "Amazon"}


def test_a_peers_weak_event_word_needs_a_figure_or_a_move():
    """Rules 2026-12-11.2 (fresh sample #2): a deal, a stake, a contract, a bid, deliveries or a plant count only beside a figure or a move."""
    assert not MG.decide(["Mamdani, City Council strike deal on NYC Amazon delivery rules"], [AMAZON])["kept"]
    assert not MG.decide(["Amazon’s Launch Buying Continues With Relativity Deal"], [AMAZON])["kept"]
    assert MG.decide(["Amazon signs $10 billion cloud deal with OpenAI"], [AMAZON])["kept"]
    assert MG.decide(["Amazon reports third-quarter results"], [AMAZON])["kept"]          # a strong event word needs nothing more
    chevron = {"id": "xco:chevron", "kind": "company", "country": "US", "name": "Chevron"}
    assert MG.decide(["Chevron Awards Contract for New Drilling Campaign in Venezuela"], [chevron])["kept"]


def test_the_ai_driver_needs_a_market_or_spending_word():
    """Rules 2026-12-11.2: Part 10's AI capex driver reaches a market only beside a market or spending word, like the geopolitical driver."""
    ai = [{"code": "ai-capex", "score": 0.9}]
    assert not MG.decide(["Microsoft says AI speaks in a secret 'neuralese' language"], [], ai)["kept"]
    assert not MG.decide(["JPMorgan, Microsoft leaders warn Congress of AI's growing cyberthreat"], [], ai)["kept"]
    d = MG.decide(["Caterpillar Stock Falls As Nscale Pauses Construction at AI Data Center Project"], [], ai)
    assert d["kept"] and d["code"] == "driver"


# ------------------------------------------------------------------------------------------------ rules 2026-12-11.3 (precision on unseen items)
COMMENTARY_DROPPED = [   # real headlines of 10-11 Dec 2026: commentary, previews and features without a market figure or a fresh event
    ("Chart Master: S&P 500 and Nvidia charts point to more downside ahead", "commentary"),
    ("Has Nvidia reached ‘peak negativity’? Wall Street is divided as 10-Q lays bare the mounting risks.", "commentary"),
    ("Nifty Outlook: Recovery Bias Above 26,000; Eyes 26,300-27,000 - Geojit Investments Limited", "commentary"),
    ("The unintended consequences of the 1973 Oil Crisis", "commentary"),
    ("What to expect from the Fed this week", "commentary"),
    ("Tata Elxsi stock: what will drive its performance over the next five years?", "commentary"),
    ("Goldman’s Trivedi Sees Growing Risk of Repeat Yen Intervention", "forecast"),
    ("Target shares fall after Goldman Sachs downgrade", "forecast"),
    ("Mortgage Rates Mostly Hold Steady Despite Fed Rate Hike", "household"),
    ("January WTI Crude Oil Contract Closes Down $0.10, or 0.1%; Settles at $81.91 per Barrel", "price-report"),
    ("Day Trading Guide for December 11, 2026: Intraday supports, resistances for Nifty 50 stocks", "fx-technical"),
    ("Fed rate hikes and Gold’s conventional wisdom [Video]", "video"),
]
COMMENTARY_KEPT = [      # the same kinds of headline with a market figure, a rate decision, a data print or a market move in them
    "Fed cuts rates by 25 bps: what it means for India",
    "USD vs INR: Rupee snaps three-day winning streak; what lies ahead?",
    "What's driving Microsoft's latest stock market rally?",
    "Stock market outlook: US Fed meeting to FII flows - 5 factors that will dictate Sensex, Nifty next week",
    "Macquarie Research sees Nifty at 29,000 in 12 months",
    "Exxon Plans to Spend Up to $30 Billion in 2027 and Still Buy Back $20 Billion in Shares. Can the Cash Cover Both?",
]


@pytest.mark.parametrize("title,notice", COMMENTARY_DROPPED)
def test_commentary_without_a_figure_or_a_fresh_event_is_dropped(reader, title, notice):
    d = reader(title)
    assert not d["kept"] and d["notice"] == notice, d["reason"]


@pytest.mark.parametrize("title", COMMENTARY_KEPT)
def test_commentary_with_a_figure_or_a_fresh_event_is_kept(reader, title):
    assert reader(title)["kept"]


def test_the_ai_driver_needs_market_substance():
    """Rules 2026-12-11.3: an AI story is market news with a spending or earnings word, a money figure, chips beside an export or supply word,
    a data centre beside a power or building word, or shares beside a move word; not a product, a study or an opinion."""
    ai = [{"code": "ai-capex", "score": 0.9}]
    assert not MG.decide(["Microsoft unveils new AI agent for Office"], [], ai)["kept"]
    assert not MG.decide(["AI Shifts China’s Economic Calculus With Focus on Job Risks"], [], ai)["kept"]
    assert MG.decide(["Europe seeks to halt global US controls on AI hardware"], [], ai)["kept"]
    assert MG.decide(["AI financing fears and sticky inflation trigger broad Wall Street sell-off"], [], ai)["kept"]
    assert MG.ai_market(MG.padded_words(["Nscale pauses construction at AI data center"]), ["Nscale pauses construction at AI data center"])


BOEING = {"id": "xco:boeing", "kind": "company", "country": "US", "name": "Boeing"}
TESLA = {"id": "xco:tesla", "kind": "company", "country": "US", "name": "Tesla"}


def test_a_layoff_or_a_takeover_word_alone_is_not_a_peers_event():
    assert not MG.decide(["Boeing lays off hundreds of Washington workers as it struggles to ramp up 737 MAX production"], [BOEING])["kept"]
    assert not MG.decide(["Is a Tesla and SpaceX merger coming?"], [TESLA])["kept"]
    assert MG.decide(["Pfizer to acquire Metsera for $4.9 billion"],
                     [{"id": "xco:pfizer", "kind": "company", "country": "US", "name": "Pfizer"}])["kept"]
    assert not MG.decide(["New Risk Assessment Warns Against Investment in Ecuador’s Planned Amazon Oil Auctions"], [AMAZON])["peers"] \
        if MG.decide(["New Risk Assessment Warns Against Investment in Ecuador’s Planned Amazon Oil Auctions"], [AMAZON])["kept"] else True


NVIDIA = {"id": "xco:nvidia", "kind": "company", "country": "US", "name": "Nvidia"}
JPM = {"id": "xco:jpmorgan", "kind": "company", "country": "US", "name": "JPMorgan Chase"}


def test_rules_4_a_peers_news_needs_market_substance():
    """Rules 2026-12-11.4 (the first fresh items after 2026-12-11.3, real headlines of 11 Dec 2026)."""
    assert not MG.decide(["Amazon India targets 10% of India's textile exports by 2030, expands AI and rail logistics push"], [AMAZON])["kept"]
    assert not MG.decide(["Amazon unveils new initiatives to boost India’s exports"], [AMAZON])["kept"]          # a weak word without a figure
    assert not MG.decide(["Critical Microsoft vulnerability – Arctic Wolf shares more details and guidance"],
                         [{"id": "xco:microsoft", "kind": "company", "country": "US", "name": "Microsoft"}])["kept"]
    assert not MG.decide(["SIA shares rebound almost 7% on JPMorgan upgrade"], [JPM])["kept"]                    # the bank is the analyst
    assert not MG.decide(["US lawmakers blast Nvidia CEO after classified hearing"], [NVIDIA])["kept"]
    assert MG.decide(["Nvidia Set to Erase $952 Billion Jump From Huang’s Return as CEO"], [NVIDIA])["kept"]
    assert MG.decide(["Nvidia proposes renting its chips to foreign customers to limit smuggling"], [NVIDIA])["kept"]
    assert MG.decide(["Microsoft shares fall 4% in worst daily drop since June"],
                     [{"id": "xco:microsoft", "kind": "company", "country": "US", "name": "Microsoft"}])["kept"]
    assert MG.share_move(MG.padded_words(["Nvidia stock gives back its Huang bump entirely"]))
    assert not MG.share_move(MG.padded_words(["Automakers' November shares of China's NEV exports"]))
    assert "xco:broadcom" in G.PEERS and "xco:amd" in G.PEERS


def test_rules_4_commentary_outlets_minor_central_banks_and_the_monsoon():
    opinion = MG.decide(["Boeing: A Slow Recovery, But Good Upside As Production And Margins Normalize"], [BOEING],
                        outlet_domain="seekingalpha.com")
    assert not opinion["kept"]
    news = MG.decide(["Microsoft shares fall as Cleveland Research highlights Microsoft 365, Copilot concerns (MSFT:NASDAQ)"],
                     [{"id": "xco:microsoft", "kind": "company", "country": "US", "name": "Microsoft"}], outlet_domain="seekingalpha.com")
    assert news["kept"]
    assert not MG.decide(["Swiss National Bank keeps interest rates at zero despite rising inflation"])["kept"]
    assert MG.decide(["Fed raises rates by 25 basis points"])["kept"]
    monsoon = [{"code": "monsoon", "score": 0.9}]
    assert not MG.decide(["Hong Kong braces for heavy rain and thunderstorms as monsoon brings chill"], [], monsoon)["kept"]


def test_rules_5_quote_pages_digests_and_trade_pacts(reader):
    """Rules 2026-12-11.5 (real headlines of 11 Dec 2026)."""
    assert reader("UWTU - REX 3x Long Crude Oil No K-1 ETNs Stock Price and Quote")["notice"] == "quote-page"
    assert reader("DSP Nifty Midcap 150 Qul 50 Dir IDCW-P (0P0001PE41.BO) Stock Forum & Discussion - Yahoo Finance")["notice"] == "quote-page"
    assert reader("World in Brief: Eisenkot inches from victory; American inflation stubbornly high")["notice"] == "admin"
    assert reader("India-Canada Cepa: What PM Modi and Carney hope to seal, and who stands to gain")["kept"]
    assert reader("First Tick: Top global cues to watch in today's trade", india=True)["kept"]


def test_rules_6_us_prints_trading_plans_and_campaigns(reader):
    """Rules 2026-12-11.6 (real headlines of 11 Dec 2026)."""
    us = MG.decide(["Inflation Eases in November as Gasoline Prices Dip"])
    assert us["kept"] and us["event"]["code"] == "inflation-data", us["reason"]
    assert "Financial Services" in [s["name"] for s in us["sectors"]]
    assert not MG.decide(["Inflation Eases in November as Gasoline Prices Dip"], outlet_country="GB")["kept"]
    assert not reader("Trading Plan: Can Nifty 50, Bank Nifty extend losses for another session?", india=True)["kept"]
    assert not reader("How does Vietnam's stock market perform when the Fed raises interest rates?")["kept"]
    assert reader("Biocon, Cipla, Dr Reddy's: Jefferies Sees Earnings Recovery Ahead. Which Pharma Stock Has The Edge?", india=True)["notice"]
    assert not reader("US stock trading hours extension makes sense but it won't draw in many more Indians", india=True)["kept"]
    assert not reader("Minister to take part in an anti-inflation campaign today", india=True)["kept"]
    assert reader("Retail inflation eases to 3.1% in November", india=True)["kept"]


def test_rules_7_filings_pages_recaps_and_which_metal(reader):
    """Rules 2026-12-11.7 (real headlines of 11 Dec 2026)."""
    assert reader("UWTU - REX 3x Long Crude Oil No K-1 ETNs Latest SEC Filings")["notice"] == "quote-page"
    assert not reader("Data recap: US Fed hike, agriculture census, an airline's woes", india=True)["kept"]
    assert not reader("Gold vs silver after Fed rate hike: Which metal faces greater downside risk", india=True)["kept"]
    assert not reader("Oil Prices Stay High: A Boost for ConocoPhillips' Operations?")["kept"]


def test_rules_8_predictions_anchor_rounds_and_labour_data(reader):
    """Rules 2026-12-11.8 (real headlines of 11 Dec 2026)."""
    assert not reader("Nifty 50 Prediction for Tomorrow: 25,700 Line, 26,000 Call Wall", india=True)["kept"]
    assert not reader("Let's not get carried away by November's stronger rupee", india=True)["kept"]
    assert reader("Atomberg Technologies raises Rs 596 cr in anchor round", india=True)["kept"]
    assert MG.decide(["News Wrap: Labor Department says inflation remains high"])["kept"]


def test_rules_9_option_pages_hypotheticals_and_analysts_saying(reader):
    """Rules 2026-12-11.9 (real headlines of 11 Dec 2026)."""
    assert reader("Nifty 26000 CE 15 DEC 2026: Option Premium, OI & Price", india=True)["notice"] == "quote-page"
    assert reader("Crude Oil Dec 37 (CLZ37.NYM) Futures Chain - Yahoo Finance")["notice"] == "quote-page"
    assert not reader("What happens to US dollar if AI bubble bursts? 3 reasons a bank is worried", india=True)["kept"]
    assert reader("China's Bond Rally to Extend After Key Meeting, Analysts Say")["notice"] == "forecast"


def test_a_sector_the_headline_names_leads_the_chips():
    """The owner: a China chip-curbs story leads with IT and electronics, not the tariff's textiles; the strongest rule comes next."""
    d = MG.decide(["US tariffs and new China curbs hit chipmakers"], [], [{"code": "us-tariffs", "score": 0.9}])
    assert d["kept"] and d["sectors"][0]["name"] == "Information Technology", [s["name"] for s in d["sectors"]]
    assert [s["weight"] for s in d["sectors"][1:]] == sorted((s["weight"] for s in d["sectors"][1:]), reverse=True)


def test_a_rotation_between_indian_sectors_is_kept_with_the_sectors_it_names():
    """The owner: "rotation of sectors". A rotation names two or more Indian sectors; each is reached."""
    d = MG.decide(["Sector rotation: PSU banks and metals lead as IT stocks lag on Dalal Street"], india_outlet=True)
    assert d["kept"] and d["event"]["code"] == "sector-rotation" and d["event"]["type"] == "market-move"
    assert {s["name"] for s in d["sectors"]} == {"Metals & Mining", "Financial Services", "Information Technology"}
    assert MG.decide(["Investors rotate from IT stocks to banks and autos"], india_outlet=True)["event"]["code"] == "sector-rotation"


def test_the_notice_is_read_from_the_lead_headline_only(reader):
    lead_fed = reader("", titles=["Fed raises rates by 25 basis points, signals more hikes", "How to protect your savings as the Fed hikes rates"])
    assert lead_fed["kept"]
    lead_explainer = reader("", titles=["How to protect your savings as the Fed hikes rates", "Fed raises rates by 25 basis points, signals more hikes"])
    assert not lead_explainer["kept"] and lead_explainer["notice"] == "explainer"


def test_press_release_wires_need_a_named_peer_with_an_event():
    d = MG.decide(["FP Markets Wins Best Forex Broker at the Global Forex Awards 2026"], [], sources=["prnewswire"])
    assert not d["kept"] and d["notice"] == "press-release"
    assert MG.decide(["NVIDIA Announces Financial Results for Third Quarter Fiscal 2027"], [PEER], sources=["prnewswire"])["kept"]


def test_exchange_ticker_tags_are_not_market_words():
    d = MG.decide(["Can Musk Earn $1T From Tesla Without a SpaceX Merger? - Tesla (NASDAQ:TSLA)"])
    assert not d["kept"]


def test_another_countrys_rupee_is_not_indias():
    d = MG.decide(["Pakistani rupee gains 0.2% against the dollar in interbank trade"], outlet_country="PK")
    assert not d["kept"] and d["notice"] == "foreign-currency"


# ------------------------------------------------------------------------------------------------ the name index, the move, links
COMPANIES = [
    {"id": "co:AURIONPRO", "name": "Aurionpro Solutions Ltd", "kind": "company", "country": "IN", "industry": "IN050101"},
    {"id": "co:ZENVSTEEL", "name": "Zenvora Steel Ltd", "kind": "company", "country": "IN", "industry": "IN030201"},
    {"id": "co:ZENVPOWER", "name": "Zenvora Power Company Ltd", "kind": "company", "country": "IN", "industry": "IN060101"},
]


def test_the_name_index_reads_a_short_name_beside_a_company_event():
    nx = MG.NameIndex(COMPANIES)
    assert [e["id"] for e in nx.find(["Aurionpro shares jump 19% on strong Q2"])] == ["co:AURIONPRO"]
    assert [e["id"] for e in nx.find(["Aurionpro wins ₹150 crore order"])] == ["co:AURIONPRO"]
    assert nx.find(["Aurionpro of the sea: a film review"]) == []         # no company event beside it
    assert nx.find(["Zenvora shares fall"]) == []                         # "Zenvora" alone is two companies' word
    assert [e["id"] for e in nx.find(["Zenvora Steel shares fall 4%"])] == ["co:ZENVSTEEL"]


def test_move_of_weights_the_event_kind_and_a_figure():
    c = MG.compiled()
    pad = MG.padded_words(["Fed raises rates by 25 bps"])
    assert MG.move_of([{"code": "cb-rate-decision"}], [], False, ["Fed raises rates by 25 bps"], pad) == 1.0
    pad = MG.padded_words(["Index change: stock added to the Nifty"])
    assert MG.move_of([{"code": "index-change"}], [], False, ["Index change: stock added to the Nifty"], pad) == 0.6
    raw = ["Crude jumps 4% on supply fears"]
    assert MG.move_of([{"code": "commodity-move"}], [], False, raw, MG.padded_words(raw)) == 1.0       # 0.8 + the figure's 0.2
    assert MG.move_of([], [{"code": "crude-oil", "score": 0.5}], False, ["x"], " x ") == 0.3
    assert MG.move_of([], [], True, ["x"], " x ") == G.MOVE_COMPANY and MG.move_of([], [], False, ["x"], " x ") == 0.0
    assert set(G.MOVE_POWER) == {e["code"] for e in G.EVENTS} and c["move"]


def test_slim_and_links():
    d = MG.decide(["US imposes 50% tariff on Indian textiles and shrimp"], [{"id": "co:TRIDENT", "kind": "company", "country": "IN",
                                                                            "name": "Trident Ltd", "industry": "IN040101"}])
    d = MG.with_links(d)
    assert d["kept"] and all(s["href"] == f"/world?reach={s['code']}" for s in d["sectors"])
    s = MG.slim({**d, "sectors": d["sectors"] * 5, "shares": [{"symbol": "TRIDENT", "name": "Trident Ltd", "sector": "Textiles", "via": "named",
                                                                "href": "/stocks/TRIDENT"}] * 10})
    assert len(s["sectors"]) <= 8 and len(s["shares"]) == 8 and s["reasonLabel"] is None and s["shares"][0]["href"] == "/stocks/TRIDENT"
    assert set(s) == {"kept", "code", "reason", "notice", "event", "drivers", "officialEvent", "move", "sized", "rules", "learned", "ruleReason", "sectors", "shares", "reasonLabel"}   # learned, ruleReason: the learned check (D138), None when it did not read the story
    x = MG.with_links({"sectors": [], "shares": [{"symbol": "TCS"}]})
    assert x["shares"][0]["href"] == "/stocks/TCS"


def test_tld_country():
    assert MG.tld_country("dawn.com.pk") == "PK" and MG.tld_country("thehindu.co.in") == "IN" and MG.tld_country("bbc.co.uk") == "GB"
    assert MG.tld_country("reuters.com") == "" and MG.tld_country(None) == "" and MG.tld_country("localhost") == ""


# ------------------------------------------------------------------------------------------------ one notion of an event (Part 15)
def test_every_gate_event_names_a_part15_type():
    p15 = {e["code"] for e in ED.EVENT_TYPES}
    assert set(G.PART15_TYPE.values()) <= p15
    for e in G.EVENTS:
        assert e["code"] in p15 or e["code"] in G.PART15_TYPE, e["code"]
    d = MG.decide(["China's steel exports climb 12% in November"])
    assert d["kept"] and d["event"]["type"] in p15


# ------------------------------------------------------------------------------------------------ importance v2 (D111)
def test_importance_v2_weights_are_the_recorded_ones():
    assert (desk.W_REACH, desk.W_MOVE, desk.W_COVERAGE, desk.W_RECENCY, desk.W_OFFICIAL) == (35, 20, 25, 10, 10)
    assert desk.W_REACH + desk.W_MOVE + desk.W_COVERAGE + desk.W_RECENCY + desk.W_OFFICIAL == 100
    assert (desk.HIGH, desk.MEDIUM, desk.REACH_K, desk.SHARE_W, desk.SHARES_MAX, desk.COVERAGE_FULL, desk.RECENCY_HALF_H) == (59, 30, 2.75, 0.5, 3, 12, 6)
    t = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
    # a routine official notice can no longer reach Medium by being official and recent: the official part needs a market event
    notice = desk.importance(0.0, 0.0, 1, False, t, t)
    assert notice["parts"]["official"] == 0 and notice["level"] == "low"
    fed = desk.importance(6.0, 1.0, 12, True, t, t)
    assert fed["level"] == "high" and fed["parts"] == {"reach": 31.1, "move": 20.0, "coverage": 25.0, "recency": 10.0, "official": 10}
    one = desk.importance(1.0, 0.6, 2, False, t - timedelta(hours=6), t)
    assert one["parts"] == {"reach": 10.7, "move": 12.0, "coverage": 10.7, "recency": 5.0, "official": 0} and one["level"] == "medium"


def test_reach_sum_and_scope():
    m = {"sectors": [{"weight": 1.0}, {"weight": 0.75}], "shares": [{"symbol": "A"}, {"symbol": "B"}, {"symbol": "C"}, {"symbol": "D"}]}
    assert desk.reach_sum(m) == 1.75 + 1.5                     # at most three shares, half a sector each
    assert desk.scope_of(["IN"]) == "domestic" and desk.scope_of(["IN", "US"]) == "global" and desk.scope_of([]) == "global"
    assert desk.kept({}) and desk.kept({"market": {"kept": True}}) and not desk.kept({"market": {"kept": False}})


# ------------------------------------------------------------------------------------------------ gold recall (Part 12's labelled set)
def test_gold_recall_for_driver_labelled_india_stories(reader):
    must = kept = 0
    for s in gold.load():
        if not (s.drivers and s.india):
            continue
        must += 1
        kept += int(reader(s.title, source=s.source_id or "", official=(s.source_id or "").startswith("wire-"), india=s.india_outlet)["kept"])
    assert must >= 150 and kept / must >= 0.97, (kept, must)


# ------------------------------------------------------------------------------------------------ source narrowing (D110)
def test_pib_keeps_the_economic_ministries_only():
    assert narrow.keep("pib-rss", "x", {"ministry": "Ministry of Finance"}) == (True, None)
    assert narrow.keep("pib-rss", "x", {"ministry": "Ministry of Petroleum & Natural Gas"}) == (True, None)
    assert narrow.keep("pib-rss", "x", {"ministry": "Ministry of Culture"}) == (False, "pib-ministry")
    assert narrow.keep("pib-rss", "x", {"ministry": "Ministry of Social Justice & Empowerment"}) == (False, "pib-ministry")   # not "power"
    assert narrow.keep("pib-rss", "x", {"ministry": "Ministry of Power"}) == (True, None)
    assert narrow.keep("pib-rss", "x", {}) == (True, None)                 # no ministry read: stored, and the gate reads it
    assert pib_ministry('<div class="MinistryNameSubhead">Ministry of Steel</div>') == "Ministry of Steel"
    assert pib_ministry("<p>no ministry line</p>") is None


def test_eu_press_corner_keeps_trade_competition_energy_and_the_economy():
    assert narrow.areas_of(["POLICY_AREA=TRADEPOL,BUSINDUS", "TYPE=IP"]) == ["TRADEPOL", "BUSINDUS"]
    assert narrow.keep("eu-presscorner", "x", {"areas": ["TRADEPOL"]}) == (True, None)
    assert narrow.keep("eu-presscorner", "x", {"areas": ["EDUC", "CULT"]}) == (False, "eu-area")
    assert narrow.keep("eu-presscorner", "x", {}) == (True, None)
    xml = ('<?xml version="1.0"?><rss version="2.0"><channel><item><title>Commission imposes duties on steel</title>'
           '<link>https://ec.europa.eu/commission/presscorner/detail/en/ip_26_1</link><pubDate>Thu, 10 Dec 2026 10:00:00 GMT</pubDate>'
           '<category>POLICY_AREA=TRADEPOL</category></item></channel></rss>')
    rows = feeds.parse(xml)
    assert rows and rows[0]["cats"] == ["POLICY_AREA=TRADEPOL"]


def test_sec_8k_and_the_press_wires_keep_named_global_peers_only():
    assert narrow.keep("sec-8k", "CITIGROUP INC files 8-K: Regulation FD Disclosure")[0]
    assert narrow.keep("sec-8k", "TINY BIOTECH CORP files 8-K: Other Events") == (False, "not-a-peer")
    assert narrow.keep("prnewswire", "NVIDIA Announces Financial Results for Third Quarter")[0]
    assert narrow.keep("prnewswire", "FP Markets Wins Best Forex Broker Award") == (False, "not-a-peer")
    assert narrow.keep("bbc-world", "anything") == (True, None)            # other sources are never narrowed
    assert len(narrow.peer_names()[0]) >= 80
    assert set(narrow.REASONS) == {"pib-ministry", "eu-area", "not-a-peer"}


# ------------------------------------------------------------------------------------------------ wording: describe, never advise
def test_reason_texts_and_labels_describe_only():
    texts = list(MG.REASON_LABEL.values()) + list(narrow.REASONS.values()) + [e["name"] for e in G.EVENTS]
    texts += [label for _c, label, _p, _e in G.NOTICES]
    for t in texts:
        assert wording.problems(t) == [], t
    for word in ("most impacted", "top gainer", "best"):
        assert all(word not in t.lower() for t in texts), word
