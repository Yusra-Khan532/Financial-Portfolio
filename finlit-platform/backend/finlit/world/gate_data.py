"""The market gate's rule lists (Global Desk task #646, docs/WORLD.md D109-D112): what makes a world story market-moving for India, and what
marks a routine government or institutional notice. Edited by hand; finlit/world/market_gate.py reads them and tests/test_world_market_gate.py
checks them against real headlines.

Every phrase is matched on whole words of the headline in lower case, punctuation read as a space ("S&P 500" is "s p 500", "U.S." is "u s"), the
way the desk's corporate-activity words are read (world/desk.py padded_words), so no pattern can run away. Built on 10 Dec 2026 from the real
feeds of every wire and media source FinLit reads (docs/tasks/646-sample.md has the hand-checked items) and from Part 12's gold set.

  NOTICES       routine government and institutional items that are not market news: visits, meetings, ceremonies, awards, appointments of
                officials, greetings, speeches, scheme launches and MoUs without a money figure, culture and sport, parliamentary questions,
                enforcement paperwork. A notice is dropped even when it names India, unless the headline also carries a market event (EVENTS)
  EVENTS        the market event types of Part 2's taxonomy (world/entity_data.py EVENT_TYPES), each with the words that mark it and the world
                drivers or NSE sectors it reaches
  PEERS         global companies mapped to the Indian sectors they are read against (a global IT services peer's guidance and Indian IT)
  PEER_EVENTS   what a global peer's headline must report to count (results, guidance, a deal, output, a default ...)
  SECTOR_WORDS  sector words read in a trade measure or a policy with a money figure ("anti-dumping duty on steel", "₹7,000 crore for shipbuilding")
Describes; never advises.
"""
from __future__ import annotations

import re
from typing import Dict, Tuple

VERSION = "2026-12-11.9"

# ------------------------------------------------------------------------------------------------ routine notices
# (code, the reason's words, phrases, exempt_if_company): exempt_if_company keeps the item for the next checks when it names an Indian listed
# company or a mapped global peer (a SEBI order against a listed company is market news for that share; a minister's visit is not).
# HARD notices are dropped even beside a market event's words ("Jaiswal trade deal" is cricket, a parliamentary reply restates old figures);
# the others give way to a market event ("Commerce Secretary meets Canada's minister on the trade pact" stays).
NOTICES: Tuple[Tuple[str, str, Tuple[str, ...], bool], ...] = (
    ("enforcement", "enforcement paperwork", (
        "recovery certificate", "notice of demand", "release order", "attachment of bank", "attachment of demat", "notice of attachment",
        "general remittance advice", "list of properties", "defaulter", "completion of recovery", "certificate of completion", "appeal no",
        "summary settlement", "debarment order", "enforcement action with former", "termination of enforcement action"), False),
    ("order", "a regulator's order in a single case", (
        "settlement order", "adjudication order", "show cause notice", "interim order", "ex parte", "order in the matter", "in the matter of",
        "cancels licence", "cancels the licence", "cancellation of licence", "certificate of registration", "approval of application",
        "approval of applications", "approves application"), True),
    ("penalty", "a regulator's penalty in a single case", ("monetary penalty", "imposes penalty", "penalty on", "imposes monetary",
                                                         "penalty of rs", "penalty for non compliance"), False),
    ("co-op", "a co-operative bank's routine notice", ("co operative bank", "cooperative bank", "co op bank", "urban co operative", "rcbs", "ucbs",
                                                       "rural co operative"), False),
    ("admin", "an administrative notice", (
        "alteration in the name", "second schedule", "premature redemption", "redemption price", "foreign exchange turnover data",
        "money market operations", "statistical notice", "information collection", "sunshine act", "privacy act", "request for nominations",
        "notice of receipt of complaint", "scheduling of", "scope ruling", "postponement of", "rescission", "extension of time", "extension of comment",
        "comment period", "public hearing", "request for comments", "denial of export privileges", "temporary denial", "web portal", "database",
        "schedule of federal open market committee meetings", "tentative schedule", "renaming", "pardon", "court of directors", "cv and questionnaire",
        "combined notice of filings", "frequently asked question", "frequently asked questions", "daily news", "factsheet", "questions and answers",
        "weekly trade focus", "trade policy review", "office space", "banknote", "banknotes", "recruitment", "vacancy", "vacancies", "tender for",
        "corrigendum", "addendum", "research paper", "working paper", "discussion paper", "study finds", "study links", "study shows", "researchers", "imes dps", "sanctions action notice",
        "news by", "world in brief", "data recap", "dispatch"), False),
    ("visit", "a visit or a meeting", (
        "visits", "visit to", "visited", "s visit", "nation visit", "on a visit", "state visit", "official visit", "tours", "toured", "on the road in", "calls on",
        "courtesy call", "meets", "met with", "meeting with", "holds meeting", "chairs meeting", "chairs review", "review meeting", "reviews progress",
        "interaction with", "interacts with", "delegation", "bilateral meeting", "roundtable", "round table", "conclave", "conference", "workshop",
        "seminar", "webinar", "symposium", "consultation meeting", "stakeholder consultation", "outreach", "first meeting of", "members exchange",
        "members discuss", "discuss", "discusses", "committee meeting", "minutes of the", "minutes of", "industry forum", "advisory group"), False),
    ("ceremony", "a ceremony, an anniversary or a tribute", (
        "ceremony", "inaugurates", "inaugurated", "inaugurate", "inauguration", "foundation stone", "flags off", "flagged off", "dedicates",
        "dedicated to the nation", "unveils statue", "commemorates", "commemorating", "commemoration", "observes", "observed", "celebrates",
        "celebrated", "celebration", "celebrations", "diwas", "divas", "jayanti", "floral tribute", "floral tributes", "pays tribute",
        "pay tribute", "paid tribute", "tributes", "homage", "remembrance", "parade", "investiture", "convocation", "passing out", "marks 10th",
        "marks 25th", "milestone of"), False),
    ("award", "an award or an honour", (
        "award", "awards", "honoured", "honored", "honours", "felicitates", "felicitated", "felicitation", "conferred", "prize", "prizes",
        "recognised for", "recognized for", "challenge winners", "wins award", "bags award"), True),
    ("appointment", "an appointment of an official", (
        "appoints", "appointed", "appointment of", "appointments", "takes charge", "assumes charge", "assumed charge", "takes over as", "sworn in",
        "takes oath", "reappointed", "re appointed", "nominated", "nomination", "non executive members", "non executive member", "non executive director",
        "steps down", "retires", "to retire", "tenure extended", "new chief executive of the dmo"), True),
    ("greeting", "a greeting, condolence or praise", (
        "greets", "greetings", "best wishes", "extends wishes", "wishes the people", "condoles", "condolence", "condolences", "grief", "anguish",
        "saddened", "passes away", "passed away", "congratulates", "congratulated", "lauds", "hails", "applauds", "praise", "praises", "thanks",
        "expresses delight", "expresses gratitude", "shares his", "shares her", "shares a glimpse", "pride"), False),
    ("speech", "a speech, interview or remarks", (
        "speech", "speeches", "speaks at", "speaks on", "remarks by", "remarks at", "address at", "addresses", "keynote", "interview with",
        "interview", "lecture", "in conversation", "op ed", "blog post", "fireside chat", "statement by commissioner"), False),
    ("culture", "culture, sport, religion, education or welfare", (
        "swachh", "swachhata", "yoga", "khelo", "sports", "sport", "tournament", "championship", "championships", "olympic", "olympics", "cricket",
        "football", "hockey", "athlete", "athletes", "chess", "kabaddi", "festival", "mahotsav", "sangamam", "biennale", "film", "films", "cinema",
        "music", "artists", "cultural", "culture", "heritage", "temple", "prayers", "darshan", "pilgrimage", "pilgrims", "museum", "literature",
        "poet", "poetry", "sanskrit", "hindi diwas", "sainik", "ncc", "cadets", "scouts", "students", "school", "schools", "university",
        "universities", "college", "colleges", "education", "exam", "exams", "scholarship", "scholarships", "youth", "women empowerment", "girl child",
        "children", "health camp", "blood donation", "awareness", "marathon", "cyclothon", "plantation drive", "tree plantation", "cleanliness",
        "veterans", "armed forces flag day", "wedding", "fashion", "celebrity", "royal", "princess", "prince", "dress", "horoscope", "recipe",
        "weather today", "nfl", "nba", "playoffs", "quarterback", "captaincy", "ipl", "squad"), False),
    ("parliament", "a parliamentary question or reply", (
        "lok sabha", "rajya sabha", "question hour", "written reply", "in reply to", "unstarred", "starred question", "standing committee",
        "parliamentary committee", "zero hour", "select committee"), False),
    ("crime", "crime, security or a court case", (
        "arrested", "arrest", "arrests", "seizes", "seized", "seizure", "narcotics", "ganja", "smuggling", "smuggled", "police", "murder", "murdered",
        "shot dead", "rape", "kidnap", "kidnapped", "on trial", "murder trial", "trial court", "sentenced", "jailed", "prison", "vice ring", "scam awareness", "cyber fraud",
        "phishing", "encounter", "manhunt", "lawsuit settlement", "class action"), True),
    ("scheme", "a scheme, campaign or portal launch without a money figure", (), False),     # read in market_gate.notice_of: launch words + these
    ("mou", "an MoU or partnership without a value", (), True),                               # read in market_gate.notice_of: MoU words
    ("explainer", "a personal-finance explainer", (
        "what it means for you", "what it means for your", "how to", "your loans", "your emis", "your savings", "your money", "first salary", "tax saving", "personal finance",
        "retirement planning", "what to do with your", "what to prioritise", "who foots the bill", "check features", "check price",
        "newsletter", "how much 1 000 invested", "years ago would be worth", "history says", "what history shows", "how a", "a long term look",
        "since 1872", "decodes", "podcast", "impact on your", "impact on you", "charted", "visual capitalist", "infographic"), True),
    ("question", "a question piece without a market event", ("what is", "why did", "who is", "how does", "who s who", "here s how", "here is how",
                                                                 "should you", "check status", "check other details", "explained", "explain",
                                                                 "things to know", "all you need to know"), True),
    ("video", "a video or live page", ("youtube", "watch video", "video of", "viral video"), False),
    ("fx-technical", "a chart-reading note", ("day trading guide", "trading guide", "intraday supports", "supports and resistances",
                                              "resistances", "downside momentum", "upside momentum", "key support", "key resistance", "technical weakness",
                                              "bearish move", "bullish move", "weekly analysis", "consolidation persists", "momentum persists",
                                              "support level", "support levels", "resistance level", "resistance levels", "bearish trend", "bullish trend", "negative momentum", "positive momentum", "bearish pressures", "bullish pressures", "price forecast",
                                              "technical analysis", "elliott wave", "fibonacci", "technical view", "trendline", "trend line",
                                              "hour ma", "day ma", "moving average", "chart image", "seasonals chart", "options research",
                                              "research recommendation", "key support", "usd jpy", "eur usd", "gbp usd", "aud usd", "usd cad",
                                              "usd chf", "nzd usd", "eur jpy", "gbp jpy", "eur gbp"), False),
    ("retrospective", "a look back, not news", ("years after", "years since", "long term look", "decades of", "since independence",
                                                 "year in review", "look back at", "looking back", "journey", "marks 25 years",
                                                 "years in wto", "anniversary"), False),
    ("protest", "a protest or political campaign", ("protest", "protests", "protesters", "protestors", "activists", "activist", "rally against", "march against"),
     False),
    ("product", "a product launch or refresh", ("lineup", "line up", "refreshes", "engine oil", "engine oils", "new model", "launched check",
                                                "smartphone launch", "glasses pro", "check other features"), False),
    ("consumer", "a shopping, deal or store piece", (
        "deals to shop", "best deals", "trending deals", "deal of the day", "deals on", "sale includes", "on sale", "for just", "price tag",
        "coupon", "coupons", "discount code", "promo code", "gift guide", "gifts for", "christmas gifts", "holiday gifts", "shoppers", "shop this",
        "christmas sales", "black friday deals", "cyber monday deals", "prime day deals", "last minute christmas", "toy shop", "toy convoy",
        "off at walmart", "off at amazon", "off at target"), False),
    ("opinion", "an opinion or a prediction piece", (
        "opinion", "better buy", "a buy", "wouldn t buy", "would not buy", "should you buy", "should i buy",
        "what you should know", "what investors need to know", "some facts to know", "here s what a",
        "could end its", "commentaries", "i m buying", "i m selling", "millionaire maker", "worth buying", "outperforms competitors",
        "underperforms competitors", "than broader market", "stock moves", "outpaces stock market", "lags stock market", "trails stock market",
        "bargain", "good upside", "too expensive", "could be worth", "i d own", "one stock", "stock i d", "worth owning", "has the edge", "makes sense", "which metal", "a boost for",
        "prediction for", "predictions for", "strategy advised", "turns cautious", "let s not", "carried away", "call wall", "repeats claim",
        "which stock", "recovery still possible"),
     False),
    ("analyst-call", "an analyst's call or rating on a share", (
        "stark warning on", "price target", "target price", "initiates coverage", "urges investors", "reiterates", "overweight", "underweight",
        "outperform rating", "neutral rating", "sell rating", "buy rating", "fair value", "undervalued", "overvalued", "intrinsic value", "to underweight", "to overweight", "focus list", "analysts are bullish",
        "analysts are bearish"), False),
    ("fund-launch", "a fund launch", ("nfo", "nfos", "new fund offer", "index fund", "index funds", "launches fund", "fund launch",
                                       "introduces nifty"), False),
    ("screener", "a stock-screener list", (
        "stocks showing", "stocks that rose above", "stocks with high", "stocks hitting", "stocks that gained", "stocks that can offer",
        "stocks delivered", "do you own any", "close above their", "close below their", "above their vwaps", "200 dma", "50 dma", "rsi trending",
        "positive breakout", "negative breakout", "forward upside", "stocks to buy", "stocks to watch", "picks for", "top picks", "short interest"), False),
    ("quote-page", "a share-price quote page", ("stock price and quote", "price and quote", "stock forum", "forum discussion",
                                                "historical prices", "stock quote", "sec filings", "option premium", "futures chain", "oi price", "live nse", "stock price chart", "share price live", "share price today live", "stock price today live",
                                                "stock price and data", "stock price quote", "share price and news", "options chain", "stock forecasts", "stock forecast"),
     False),
    ("crypto", "a crypto-asset market item", ("bitcoin", "btc", "crypto", "cryptocurrency", "cryptocurrencies", "ethereum", "solana",
                                               "dogecoin", "stablecoin", "stablecoins", "memecoin", "xrp", "blockchain", "blockchains", "web3"), False),
    ("commentary", "a commentary, preview or explainer without a market figure", (
        "what to expect", "what to watch", "what s next", "what comes next", "what s ahead", "explained", "chart of the day",
        "chart of the week", "chart master", "charts point", "returns chart", "seasonal", "seasonality", "here s why", "here s what",
        "what it means", "what s going on with", "breaks down", "may not bottom", "set to fall", "set to rise", "could soar", "could plunge",
        "valuation reset", "bull case", "bear case", "the case for", "the case against", "overblown", "peak negativity", "is divided",
        "is it enough", "too much", "live updates", "live blog", "podcast", "column", "strategies to", "ways to", "lessons from", "takeaways",
        "preview", "week ahead", "quote on", "technical analyst", "unintended consequences", "conventional wisdom", "timeline of", "market outlook",
        "2027 outlook", "outlook 2027", "year ahead", "technical view", "explainer", "inside the", "why the", "why investors",
        "what investors", "earnings bar", "high bar", "ahead of earnings", "earnings preview", "into earnings", "before earnings",
        "trading plan", "perform when", "performs when", "perform during", "performs during"), False),
    ("household", "a household or small-business angle", (
        "small businesses", "small business", "mortgage rates", "mortgage rate", "homebuyers", "home buyers", "savers", "retirees",
        "warning consumers", "families", "payment strategies", "your wallet"), False),
    ("price-report", "a routine price report", ("daily oil price", "evening update for", "morning update for", "contract closes",
                                                "options spot on", "contracts were traded", "open interest"), False),
    ("small-cap-pr", "a small foreign company's release", ("tsxv", "otcqb", "otcqx", "otc pink", "cse", "asx", "tsx venture", "nasdaq first north"),
     False),
)
HARD = frozenset(("enforcement", "penalty", "co-op", "admin", "culture", "parliament", "explainer", "foreign-currency", "screener", "quote-page",
                  "consumer", "opinion", "analyst-call", "fund-launch", "price-report",
                  "small-cap-pr", "foreign-remedy", "press-release", "crypto", "fx-technical", "retrospective", "protest", "video"))
VIDEO = re.compile(r"^\s*(watch|video|live)\s*[:|]|\[(video|audio|podcast)\]", re.I)
# A commentary headline that opens with its kind ("Outlook: ...", "Analysis | ...", "Inside ...", "How ...") or asks a question (task #646, D109).
COMMENTARY_HEAD = re.compile(r"^\s*(([\w&' ]{0,30}\b)?(outlook|analysis|opinion|column|view|preview|explainer|commentary|editorial)\s*[:|]"
                             r"|inside\b|how\b(?! the\b))", re.I)
# A commentary item stays only beside a market figure, a central bank or one of these fresh market events: a real rate decision, a data print or
# a market move the headline reports is news even in a "what it means" headline ("Rupee snaps three-day winning streak; what lies ahead?");
# a company's own words or an analyst's call are not enough.
COMMENTARY_KEEPS = frozenset(("cb-rate-decision", "inflation-data", "growth-data", "jobs-data", "trade-data", "budget", "tariff", "trade-remedy",
                              "sanctions", "opec-decision", "supply-disruption", "regulator-rule", "drug-regulator", "default-insolvency",
                              "fx-intervention", "sovereign-rating", "india-rates", "fuel-policy", "market-rule", "market-move", "commodity-move",
                              "sector-move", "flows-data"))
# Commentary that is never news on its own (a chart reading, a case for or against, a column, a feature): it stays only beside the size of a
# market move, a central bank's meeting or decision (CB_EVENT_WORDS) or a data print or rate decision (COMMENTARY_DATA); a market move's words alone do not keep it ("Chart Master:
# S&P 500 and Nvidia charts point to more downside"), nor does a money figure ("Here's what Berkshire's $76 billion stake says").
COMMENTARY_STRONG = ("chart of the day", "chart of the week", "chart master", "charts point", "returns chart", "seasonal", "seasonality",
                     "here s why", "bull case", "bear case", "the case for", "the case against", "overblown", "peak negativity",
                     "is divided", "is it enough", "too much", "podcast", "column", "strategies to", "ways to", "lessons from", "quote on",
                     "technical analyst", "unintended consequences", "conventional wisdom", "timeline of", "technical view", "inside the",
                     "trading plan", "perform when", "performs when", "perform during", "performs during")
COMMENTARY_STRONG_HEAD = re.compile(r"^\s*(([\w&' ]{0,30}\b)?(outlook|analysis|opinion|column|view|commentary|editorial)\s*[:|]|inside\b)", re.I)
# A hypothetical or a trading plan is commentary that only the size of a move keeps: a central bank's words in it are the scenario, not news
# ("How does Vietnam's stock market perform when the Fed raises interest rates?").
COMMENTARY_HYPO = ("what happens to", "trading plan", "perform when", "performs when", "perform during", "performs during", "what happens when", "what happens if")
# Part 10's driver read beside these words is a campaign or a hardship story, not the data ("anti-inflation campaign").
DRIVER_AVOID = {"india-cpi": ("campaign", "families")}
CB_EVENT_WORDS = ("meeting", "decision", "rate", "rates", "hike", "hikes", "hiked", "cut", "cuts", "policy", "minutes")
COMMENTARY_DATA = frozenset(("cb-rate-decision", "inflation-data", "growth-data", "jobs-data", "trade-data", "budget", "india-rates",
                             "sovereign-rating"))
# A bank's, broker's or analyst's forecast or call is commentary of the strong kind ("Goldman's Trivedi sees growing risk of repeat yen
# intervention", "Target shares fall after Goldman Sachs downgrade"), even when the bank is a global peer; a call on an Indian listed company
# is read by the company checks instead ("HDFC Bank shares in focus as Macquarie flags management churn").
FORECASTERS = ("goldman", "goldman sachs", "goldman s", "jpmorgan", "jp morgan", "morgan stanley", "citi", "citigroup", "bofa",
               "bank of america", "ubs", "barclays", "nomura", "jefferies", "bernstein", "hsbc", "macquarie", "clsa", "wells fargo", "deutsche bank",
               "analyst", "analysts", "strategist", "strategists", "economist", "economists", "brokerage", "brokerages")
FORECAST_WORDS = ("say", "sees", "see", "expects", "expect", "predicts", "predict", "thinks", "think", "warns", "warn", "downgrade", "downgrades",
                  "downgraded", "upgrade", "upgrades", "upgraded", "bets", "forecasts", "flags", "likes", "favours", "favors",
                  "is bullish", "is bearish", "turns bullish", "turns bearish")
# The size of a market move: "2.1%", "40 bps", "500 points".
MOVE_FIGURE = re.compile(r"\d[\d,.]*\s?(?:%|per\s?cent\b|bps\b|basis points\b|pts\b|points\b)", re.I)
OPINION_HEAD = re.compile(r"^\s*(prediction|predictions|opinion)\s*[:|]", re.I)      # "Prediction: These Will Be ..." (a headline that opens so)
# A share-price quote page: an aggregator's page title that is only the company's name and "Share Price".
QUOTE_PAGE = re.compile(r"^[\w&.,()\-' ]{2,70} (share|stock) price\s*$", re.I)
# A list of stocks ("Inox Wind among 6 stocks hitting 52-week low", "These 9 stocks delivered gains").
SCREENER = re.compile(r"\b(among|these|top)\s+\d+\s+([\w-]+\s+){0,3}(stocks|shares|smallcaps?|midcaps?)\b|\blists?\s+\d+\s+stocks\b"
                      r"|\b\d{1,3}\s+stocks\s+(in|on|from|hit|that|with|to)\b|\b(one|two|three|four|five|six|seven|eight|nine|ten)\s+([\w-]+\s+){0,2}stocks to\b"
                      r"|^\s*\d{1,2}\s+([\w.&'-]+\s+){0,3}(stocks|shares)\b", re.I)
LAUNCH_WORDS = ("launches", "launched", "launch", "unveils", "unveiled", "rolls out", "rolled out", "introduces", "kicks off", "starts", "begins",
                "organises", "organizes", "organised", "organized", "hosts", "hosted", "holds", "held")
SCHEME_WORDS = ("scheme", "portal", "app", "campaign", "initiative", "mission", "abhiyan", "yojana", "programme", "program", "drive", "website",
                "dashboard", "platform", "helpline", "pakhwada", "fortnight", "awareness", "exhibition", "expo", "fair", "mela", "camp", "contest",
                "competition", "hackathon", "challenge", "pavilion", "showcase")
MOU_WORDS = ("mou", "mous", "memorandum of understanding", "letter of intent", "signs agreement", "signed agreement", "sign agreement", "partnership",
             "partners with", "collaboration", "collaborate", "collaborates", "ties up", "tie up", "joins hands", "cooperation agreement")
# A notice that names one of these officials stays for the next checks: a central bank governor, a finance minister, a regulator's chair.
KEEP_OFFICIALS = ("governor", "deputy governor", "finance minister", "fed chair", "fed chairman", "chair of the federal reserve", "federal reserve chair",
                  "sebi chairman", "sebi chairperson", "sebi chief", "treasury secretary", "chancellor of the exchequer", "ecb president",
                  "monetary policy committee", "mpc member", "finance secretary", "chief economic adviser")

# ------------------------------------------------------------------------------------------------ the market events
# Each event: code (Part 2's EVENT_TYPES), the reason's words, `any` (one must be in the headline), `ctx` (when given, one must be too; "@cb" a
# central bank named, "@num" a figure, "@india" India named or an Indian publisher, "@us" the United States named), `need` (every one must
# hold), `avoid` (none may be in the headline), `drivers` (the world drivers whose Part 9 rules give the sectors) or `sectors` (NSE codes, when no driver
# fits), `official` (an official release of it carries the official weight in importance v2, D111). Read in this order; every event found counts.
CB_WORDS = ("fed", "federal reserve", "fomc", "federal open market committee", "rbi", "reserve bank", "ecb", "european central bank", "boj",
            "bank of japan", "boe", "bank of england", "pboc", "people s bank of china", "central bank", "central banks", "snb", "rba", "mpc",
            "monetary policy committee", "powell", "lagarde", "ueda", "malhotra", "warsh", "bank rate", "bank negara", "bank of korea", "bank of canada")
MOVE_WORDS = ("falls", "fall", "fell", "rises", "rise", "rose", "jumps", "jump", "slumps", "slump", "tumbles", "tumble", "surges", "surge",
              "rallies", "rally", "slides", "slide", "drops", "drop", "gains", "gain", "climbs", "climb", "sinks", "sink", "plunges", "plunge", "soars",
              "soar", "sell off", "selloff", "rout", "record high", "record low", "high", "low", "lower", "higher", "opens", "open", "ends", "closes",
              "slips", "slip", "edges", "edge", "dips", "dip", "steady", "flat", "weak", "weaker", "strong", "stronger", "firm", "firmer", "recover",
              "recovers", "rebound", "rebounds", "extends", "extend", "is back", "comeback", "strengthens", "weakens", "strength", "weakness", "pares", "trims", "crash", "crashes", "volatile", "pressure", "losses", "loss",
              "down", "up", "hits", "hit", "mixed", "retreat", "retreats", "eases", "ease", "advances", "declines", "decline", "spike", "spikes",
              "drifts", "drift", "worst", "steadies", "wobbles", "tank", "tanks", "wipes", "wiped", "wiping out", "plummets", "skids", "sheds",
              "bounce", "sliding", "falling", "rising", "tumbling", "slipping", "gives back", "give back", "erases", "erased", "snaps", "snapped",
              "winning streak", "losing streak", "erase", "sour", "sours", "turns sour", "shaking", "shakes", "rattles", "rattled", "jolts")
EVENTS: Tuple[Dict, ...] = (
    dict(code="cb-rate-decision", name="central bank rate decision", official=True,
         any=("repo rate", "rate cut", "rate cuts", "rate hike", "rate hikes", "hikes rates", "hikes rate", "raises rates", "raises interest rates",
              "raise rates", "raised rates", "cuts rates", "cut rates", "cuts interest rates", "cuts rate", "holds rates", "keeps rates", "leaves rates",
              "rates on hold", "rates unchanged", "rate unchanged", "policy rate", "interest rate decision", "rate decision", "monetary policy",
              "bps hike", "bps cut", "basis point", "basis points", "fomc statement", "issues fomc statement", "economic projections", "bank rate",
              "hawkish", "dovish", "quantitative tightening", "fed funds", "policy stance", "pauses", "pause", "rate path", "dot plot", "rates again",
              "interest rates", "rate outlook", "rate bets", "more hikes", "further hikes", "rate hike bets", "minutes of the federal open market committee", "interest rate", "hikes", "raises", "cuts", "rate rise", "rate rises",
              "further rises", "further rate rises", "holds", "keeps", "rate", "rates",
              "fomc minutes", "mpc minutes", "monetary policy summary", "discount rate", "discount rate meetings"),
         ctx=("@cb",), drivers=()),
    dict(code="inflation-data", name="inflation data", official=True,
         any=("cpi", "inflation", "consumer prices", "consumer price", "wpi", "wholesale prices", "wholesale price", "pce", "producer prices", "ppi",
              "retail inflation", "price index", "core inflation", "food inflation", "food prices", "price pressure", "price pressures",
              "rising prices"),
         ctx=("@num", "rises", "rose", "falls", "fell", "eases", "eased", "cools", "cooled", "slows", "slowed", "accelerates", "quickens", "jumps",
              "data", "print", "figures", "reading", "comes in", "hits", "unexpectedly", "expected", "higher than", "lower than", "hotter", "softer",
              "drops", "dropped", "climbs", "steady", "persists", "sticky", "boosts", "fears", "concerns", "cements", "picks up",
              "cooling", "cool", "accelerate", "slows as expected", "inches down", "inches up", "stubbornly", "remains", "remained", "high",
              "elevated", "rising", "continues", "broad based", "reflect", "bulletin", "relief", "recedes", "receded", "dip", "dips"),
         avoid=("years after", "since 1872", "long term look", "history", "pay rises", "explained", "campaign", "families"), drivers=()),
    dict(code="growth-data", name="growth or activity data", official=True,
         any=("gdp", "gva", "economic growth", "growth rate", "industrial output", "industrial production", "iip", "factory output", "factory activity",
              "pmi", "purchasing managers", "retail sales", "core sector", "eight core", "manufacturing activity", "services activity", "recession",
              "economy grew", "economy shrank", "economy expands", "economy contracts", "economic output"),
         avoid=("years after", "since", "history", "wto accession", "wto entry", "editorial", "to accelerate economic growth",
                "to boost economic growth", "to drive economic growth", "boost growth", "cpec"),
         ctx=("@num", "grows", "grew", "expands", "expanded", "contracts", "contracted", "shrinks", "shrank", "slows", "slowed", "rises", "rose",
              "falls", "fell", "data", "figures", "estimate", "estimates", "forecast", "forecasts", "projection", "outlook", "beats", "misses",
              "accelerates", "decelerates", "picks up", "eases", "jumps", "slips", "recession", "cuts", "raises", "revises", "revised", "hits"), drivers=()),
    dict(code="jobs-data", name="jobs data", official=True,
         any=("payrolls", "nonfarm", "non farm", "jobless claims", "unemployment rate", "jobs report", "jobs data", "labour market", "labor market",
              "job openings", "jobless rate", "wage growth"), ctx=(), drivers=()),
    dict(code="trade-data", name="trade or balance-of-payments data", official=True,
         any=("trade deficit", "trade surplus", "current account", "balance of payments", "merchandise exports", "merchandise trade", "exports rise",
              "exports fall", "exports grow", "exports grew", "exports rose", "exports fell", "exports decline", "imports rise", "imports fall",
              "imports surge", "trade gap", "export growth", "import bill", "gold imports", "goods trade", "exports plunge", "exports jump",
              "exports surge", "exports drop", "exports hit", "imports jump", "imports plunge", "export shipments", "oilmeal exports",
              "soymeal exports", "record exports", "exports record", "exports climb", "exports climbed", "exports slump", "exports soar",
              "imports climb", "imports slump"), ctx=(), drivers=("rupee",)),
    dict(code="flows-data", name="investor flows or reserves", official=False,
         any=("fpi", "fpis", "fii", "fiis", "foreign portfolio", "forex reserves", "foreign exchange reserves", "forex kitty", "foreign investors",
              "foreign funds", "mutual fund inflows", "equity inflows", "sip inflows", "fund inflows", "fund outflows", "etf inflows", "etf outflows",
              "dii", "diis", "domestic institutional", "redemptions", "mutual fund investors", "mf inflows", "mf outflows"), ctx=(),
         drivers=("fpi-flows",)),
    dict(code="budget", name="budget, tax or borrowing step", official=True,
         any=("gst collection", "gst collections", "gst mop up", "gst revenue", "gst council", "gst rate", "gst rates", "tax collection",
              "tax collections", "direct tax", "indirect tax", "fiscal deficit", "budget deficit", "union budget", "interim budget", "budget 2027",
              "market borrowing", "borrowing programme", "borrowing calendar", "bond auction", "treasury auction", "debt ceiling",
              "government shutdown", "stimulus", "tax cut", "tax cuts", "tax hike", "windfall tax", "excise duty", "customs duty", "fiscal stimulus",
              "spending bill", "fiscal package", "fiscal cost", "fiscal space", "subsidy bill", "cash transfer", "cash transfers", "fiscal"), ctx=(), drivers=("union-budget",)),
    dict(code="sovereign-rating", name="sovereign rating action", official=False,
         any=("sovereign rating", "rating upgrade", "rating downgrade", "upgrades india", "downgrades india", "credit rating", "outlook to positive",
              "outlook to negative", "outlook to stable"), ctx=("moody s", "fitch", "s p", "s p global", "rating", "ratings", "@india"),
         drivers=("fpi-flows", "rupee")),
    dict(code="tariff", name="tariff or trade measure", official=True,
         any=("tariff", "tariffs", "import duty", "import duties", "export duty", "export duties", "duty on", "duties on", "basic customs duty",
              "reciprocal tariff", "section 232", "section 301", "trade deal", "trade deals", "trade pact", "trade agreement", "free trade agreement",
              "free trade deal", "fta", "ftas", "cepa", "ceca", "bta", "bilateral trade agreement", "trade talks", "trade negotiations", "trade war", "trade truce",
              "export ban", "export bans", "export curb", "export curbs", "export restrictions", "import ban", "import curbs", "import restrictions",
              "entity list", "export controls", "export control", "tech curbs", "chip curbs", "technology curbs", "trade barriers", "trade surplus with", "market access", "kill switch",
              "minimum import price", "trade remedies", "trade defence", "trade defense", "cbam", "carbon border", "energy security pact",
              "energy pact", "energy trade", "u s china", "us china", "china deal", "board of trade", "deal with india", "india deal", "india trade", "us india deal", "india us deal"),
         ctx=("@india", "@us", "trump", "china", "chinese", "beijing", "eu", "european union", "brussels", "wto", "global", "world trade"),
         avoid=("captaincy", "ipl", "auction", "player", "players", "squad", "nfl", "nba", "transfer window"), drivers=("us-tariffs",), product=True),
    dict(code="trade-remedy", name="anti-dumping, countervailing or safeguard measure", official=True,
         any=("anti dumping", "antidumping", "countervailing", "safeguard duty", "safeguard duties", "safeguard measure", "less than fair value",
              "sales at less than fair value", "dumping", "dgtr", "trade remedies authority", "tra proposes", "tra to investigate", "anti subsidy"),
         ctx=("@india",), drivers=("china-steel",), product=True),
    dict(code="sanctions", name="sanctions on oil, shipping or a major economy", official=True,
         any=("sanction", "sanctions", "sanctioned", "designations", "designation", "blacklist", "blacklists", "embargo", "price cap",
              "shadow fleet", "general license"),
         ctx=("iran", "iranian", "russia", "russian", "venezuela", "venezuelan", "oil", "crude", "tanker", "tankers", "shipping", "refinery",
              "refiners", "rosneft", "lukoil", "gazprom", "energy", "lng", "china", "chinese", "chips", "semiconductor", "bank sepah", "north korea",
              "syria", "myanmar", "belarus"), drivers=("crude-oil", "geopolitical-shock")),
    dict(code="opec-decision", name="OPEC+ decision", official=True,
         any=("opec", "opec+", "output cut", "output cuts", "production cut", "production cuts", "output hike", "output increase", "production quota",
              "production quotas", "supply cut", "supply cuts"), ctx=(), drivers=("opec", "crude-oil")),
    dict(code="supply-disruption", name="commodity supply shock", official=False,
         any=("outage", "outages", "refinery fire", "pipeline", "force majeure", "supply disruption", "supply disruptions", "supply shock",
              "halts production", "halt production", "halted production", "shut in", "shuts down", "blockade", "strait of hormuz", "hormuz",
              "red sea", "suez", "houthi", "houthis", "tanker attack", "attack on tanker", "shipping lane", "shipping lanes", "chokepoint", "chokepoints",
              "inventories", "inventory", "stockpiles", "crude stocks", "crude imports", "oil imports", "lng imports", "oil output", "crude output",
              "crude oil production", "oil production", "permian output", "mine closure", "smelter", "smelters", "bans", "ban", "export ban",
              "exports ban", "refiners", "refiner", "procure crude", "crude from", "crude purchases", "russian oil", "russian crude", "buy crude"),
         ctx=("oil", "crude", "refinery", "refineries", "pipeline", "lng", "gas", "fuel", "fuels", "copper", "aluminium", "aluminum", "zinc",
              "nickel", "iron ore", "steel", "coal", "mine", "mining", "shipping", "tanker", "tankers", "freight", "hormuz", "red sea", "suez",
              "houthi", "chokepoint", "chokepoints", "permian", "barrels", "bpd", "bauxite", "alumina", "nickel ore", "lithium", "cobalt"),
         drivers=(), commodity=True),
    dict(code="commodity-move", name="commodity price move", official=False,
         any=("oil prices", "oil price", "crude prices", "crude oil prices", "crude oil", "brent", "wti", "gold prices", "gold price", "gold rate",
              "gold rates", "gold futures", "silver prices", "silver rate", "mcx gold", "mcx silver", "bullion", "copper prices", "aluminium prices",
              "steel prices", "iron ore", "lng prices", "gas prices", "natural gas prices", "palm oil", "edible oil", "coal prices", "oil futures",
              "crude futures", "gold silver", "silver", "oil", "gold", "soybeans", "soybean", "soymeal", "corn", "wheat", "sugar output",
              "sugar prices", "sugar production", "cotton prices", "rubber prices", "coffee prices", "cocoa prices", "steel exports", "steel imports",
              "steel output", "steel production", "crude steel"),
         commodity=True, avoid=("medal", "medals", "gold medal", "olympic", "engine oil", "engine oils", "olive oil", "golden"),
         ctx=MOVE_WORDS + ("@num", "prices", "rate today", "today", "outlook", "check", "demand", "supply", "imports", "assess", "focus",
                           "resilient", "pressure", "under pressure"), drivers=()),
    dict(code="market-move", name="market move", official=False,
         any=("sensex", "nifty", "nifty 50", "dow", "dow jones", "s p 500", "nasdaq", "wall street", "nikkei", "us equities",
              "hang seng", "shanghai composite", "china stocks", "chinese stocks", "shanghai",
              "shenzhen", "csi300", "csi 300", "hong kong stocks", "japanese stocks", "japan stocks", "topix", "global markets", "world stocks", "asian markets", "asian stocks", "emerging markets", "em stocks", "us stocks", "u s stocks", "indian shares", "indian equities",
              "indian stocks", "dalal street", "bond yields", "treasury yields", "treasury yield", "10 year yield", "bond market", "bond rally",
              "bonds", "gilts", "rupee", "rupees", "dollar", "dollar index", "greenback", "yen", "euro", "yuan", "renminbi", "forwards", "usd inr",
              "market rally", "markets", "stock market", "stock markets", "share market", "equity markets", "risk assets", "safe havens",
              "safe haven", "benchmarks", "benchmark indices", "global cues", "market cues", "tech stocks", "global stocks", "european stocks", "stock futures", "us futures",
              "tech futures", "equity futures", "index futures"),
         avoid=("sri lankan rupee", "lankan rupee", "pakistani rupee", "pakistan rupee", "nepalese rupee", "mauritian rupee", "indonesian rupiah", "prediction market",
                "prediction markets", "betting", "pkr"),
         ctx=MOVE_WORDS + ("@num", "points", "pts", "per cent", "percent", "bets", "fears", "worries", "cues", "setup", "trade setup",
                           "wrap", "highlights", "today", "outlook"), drivers=()),
    dict(code="regulator-rule", name="a regulator's rule", official=True,
         any=("circular", "circulars", "framework", "norms", "rules", "regulations", "consultation paper", "amends", "amendment", "amendments",
              "eases", "tightens", "mandates", "proposes", "proposed", "new rules", "guidelines", "guidance", "directions", "draft", "risk weight",
              "risk weights", "crr", "slr", "lcr", "provisioning", "liquidity", "variable rate repo", "vrr", "vrrr", "open market operation",
              "omo", "forex swap", "buy sell swap", "f o", "f o contracts", "derivatives", "introduce", "margin", "margins", "lot size", "capital framework", "capital rules",
              "final rules", "finalizes rule", "finalises rule", "reforms", "simplify", "relaxes", "relaxation", "deadline", "timelines", "extends"),
         ctx=("sebi", "rbi", "reserve bank", "irdai", "pfrda", "trai", "cerc", "dgca", "fssai", "ifsca", "nse", "bse"), drivers=(), regulator=True),
    dict(code="drug-regulator", name="drug regulator action", official=True,
         any=("usfda", "us fda", "fda", "warning letter", "import alert", "form 483", "483 observations", "eir", "anda", "fda approval",
              "fda nod", "fda approves", "cdsco", "dcgi", "nppa", "drug prices", "drug pricing", "most favoured nation", "most favored nation",
              "biosimilar", "generic drug", "generic drugs", "drug approval", "obesity drug", "glp 1", "semaglutide"), ctx=(),
         drivers=("usfda",)),
    dict(code="default-insolvency", name="default or credit event", official=False,
         any=("default", "defaults", "defaulted", "insolvency", "bankruptcy", "chapter 11", "nclt", "ibc", "downgrade", "downgraded", "downgrades",
              "debt restructuring", "missed payment", "missed payments", "bailout", "bank failure", "bank run", "banking crisis", "credit crunch",
              "liquidation", "liquidity crisis", "contagion"),
         ctx=("@india", "sovereign", "bank", "banks", "banking", "china", "chinese", "property", "developer", "developers", "evergrande", "contagion",
              "crisis", "private credit", "bond market", "bonds"), drivers=("fpi-flows",)),
    dict(code="fx-intervention", name="currency intervention", official=True,
         any=("intervene", "intervened", "intervention", "interventions", "capital controls", "devaluation", "devalues", "devalued", "currency peg",
              "dollar sales", "dollar bids", "sells dollars", "fixing", "midpoint"),
         ctx=("rupee", "yen", "yuan", "dollar", "currency", "currencies", "forex", "fx", "renminbi", "won", "lira"), drivers=("rupee", "broad-dollar")),
    dict(code="ipo-listing", name="an Indian listing or share sale", official=False,
         any=("ipo", "ipos", "listing", "listing gains", "to list", "plans to list", "list within", "debut", "debuts", "public issue", "offer for sale", "ofs", "qip", "block deal",
              "block deals", "bulk deal", "stake sale", "rights issue", "anchor investors", "grey market premium", "subscribed", "subscription status",
              "allotment", "primary market", "anchor round", "anchor book"), ctx=("@india_ipo",), sectors=("IN050103",)),
    dict(code="index-change", name="an index change", official=False,
         any=("index inclusion", "index exclusion", "msci", "ftse russell", "rebalancing", "rebalance", "index review", "added to nifty",
              "removed from nifty"), ctx=(), drivers=("fpi-flows",)),
    dict(code="fuel-policy", name="fuel or farm price step", official=True,
         any=("petrol price", "petrol prices", "diesel price", "diesel prices", "fuel price", "fuel prices", "lpg price", "lpg prices", "atf price",
              "atf prices", "jet fuel", "cng price", "cng prices", "png price", "msp", "minimum support price", "sugar export", "sugar exports",
              "rice export", "rice exports", "wheat export", "wheat exports", "wheat procurement", "kharif sowing", "rabi sowing", "sowing",
              "fertiliser subsidy", "fertilizer subsidy", "urea", "dap", "edible oil import", "pulses import", "onion export"), ctx=(), drivers=(), commodity=True),
    dict(code="policy-money", name="a policy step with a money figure", official=True,
         any=("approves", "approved", "allocates", "allocated", "outlay", "incentive", "incentives", "subsidy", "subsidies", "pli",
              "production linked", "scheme", "mission", "investment", "investments", "projects worth", "project worth", "procurement", "orders worth",
              "capex", "capital expenditure", "spending", "plan", "package", "fund", "funding", "corpus", "disinvestment", "privatisation",
              "privatization", "auction", "auctions", "bids", "tender", "contract", "contracts"),
         ctx=("@num",), need=("@india",), drivers=("union-budget",), product=True),
    dict(code="india-rates", name="Indian lending or deposit rates", official=False,
         any=("rates rise", "rates fall", "rate rise", "lending rates", "lending rate", "deposit rates", "deposit rate", "loan rates", "home loan rates",
              "mclr", "repo linked", "borrowing costs"), need=("@india",), drivers=("rbi-policy",)),
    dict(code="market-rule", name="an Indian market rule", official=False,
         any=("rules", "norms", "framework", "auction rules", "closing auction", "trading hours", "settlement", "t 0", "t 1", "circuit filters",
              "lot sizes", "expiry"),
         ctx=("stock", "stocks", "exchange", "exchanges", "trading", "derivatives", "f o", "closing auction"), need=("@india",), sectors=("IN050103",)),
    dict(code="ai-capex", name="AI spending, funding or risk", official=False,
         any=("ai", "artificial intelligence", "genai", "generative ai", "xai", "openai", "anthropic", "big tech", "hyperscaler", "hyperscalers",
              "data centre", "data center", "data centres", "data centers", "gpu", "gpus"),
         ctx=("raises", "funding", "capex", "spending", "spend", "investment", "invest", "invests", "valuation", "bubble", "risk", "risks", "jitters",
              "controls", "export controls", "curbs", "export curbs",
              "fears", "sell off", "selloff", "chips", "billion", "trillion", "stocks", "shares", "deal", "order", "orders", "contract", "contracts"),
         avoid=("copyright", "stroke", "chatgpt spots", "students", "school"), drivers=("ai-capex",)),
    dict(code="conflict", name="a conflict escalation where oil, trade or defence is at stake", official=False,
         any=("strike", "strikes", "airstrike", "airstrikes", "missile", "missiles", "attack", "attacks", "drone attack", "drone attacks", "war",
              "invasion", "offensive", "ceasefire", "escalation", "troops", "military", "bombing", "shelling", "blockade", "car bomb", "killed in"),
         ctx=("russia", "russian", "ukraine", "ukrainian", "kyiv", "moscow", "israel", "israeli", "gaza", "hamas", "hezbollah", "lebanon", "iran",
              "iranian", "tehran", "houthi", "houthis", "yemen", "red sea", "saudi", "riyadh", "gulf", "iraq", "syria", "pakistan", "pakistani",
              "kashmir", "taiwan", "south china sea", "north korea", "venezuela", "power grid", "refinery", "oil", "india"),
         avoid=("victims", "hardship", "tracing", "survivors", "refugees", "funeral", "buried", "mourn", "mourns", "documentary", "film", "book",
                "legal status", "teenager"), drivers=("geopolitical-shock",)),
    dict(code="china-policy", name="China's economic policy step", official=False,
         any=("central economic work conference", "economic work conference", "politburo", "economic priorities", "stimulus", "property support",
              "priorities for economic", "key priorities", "economic management",
              "rrr cut", "loan prime rate", "lpr"),
         ctx=("china", "chinese", "beijing", "xi", "pboc"), drivers=("china-steel", "base-metals")),
    dict(code="sector-move", name="an Indian sector's share move", official=False,
         any=("stocks", "shares", "stock", "index", "indices", "sector", "counters"), ctx=MOVE_WORDS, need=("@india",), drivers=(), sector_noun=True),
    dict(code="sector-rotation", name="a rotation between Indian sectors", official=False,
         any=("rotation", "rotate", "rotates", "rotating", "lead next rally", "lead the next rally", "to lead", "outperform", "outperformers", "laggards", "leaders", "rerating",
              "re rating", "sector bets", "sectors to", "sectoral", "overweight", "underweight"), need=("@india",), drivers=(), sector_many=True),
)
# A regulator's rule reaches the sector it regulates.
REGULATOR_SECTORS: Tuple[Tuple[Tuple[str, ...], str], ...] = (
    (("sebi",), "IN0501"), (("rbi", "reserve bank"), "IN0501"), (("irdai",), "IN050104"), (("pfrda", "ifsca"), "IN0501"), (("trai",), "IN1001"),
    (("cerc",), "IN1101"), (("dgca",), "IN090102"), (("fssai",), "IN0401"),
    (("nse", "bse"), "IN050103"),
)
OFFICIAL_EVENTS = frozenset(e["code"] for e in EVENTS if e.get("official"))

# Which driver a central bank's decision reaches through (Part 9's rules are written for the Fed and the RBI; the other central banks reach India
# through the dollar and foreign money).
CB_DRIVER: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...]], ...] = (
    (("rbi", "reserve bank", "mpc", "malhotra", "monetary policy committee", "repo rate"), ("rbi-policy",)),
    (("fed", "federal reserve", "fomc", "federal open market committee", "powell", "warsh", "fed funds", "dot plot"), ("us-fed",)),
)
CB_OTHER = ("broad-dollar", "fpi-flows")
# The central banks whose decisions move India's markets; another central bank's decision (Peru's, Switzerland's) reaches India only when its
# own release is read (CB_SOURCES), as the Bank of England's is.
MAJOR_CBS = ("fed", "federal reserve", "fomc", "rbi", "reserve bank", "mpc", "ecb", "european central bank", "boj", "bank of japan", "boe",
             "bank of england", "pboc", "people s bank of china", "powell", "lagarde", "ueda", "malhotra", "warsh", "monetary policy committee",
             "repo rate")
# Data releases: India's own reach India's drivers; the United States' the Fed's and US yields'; others the dollar and foreign money.
DATA_DRIVERS = {
    "inflation-data": {"IN": ("india-cpi",), "US": ("us-fed", "us-yields"), "": ("fpi-flows",)},
    "growth-data": {"IN": ("india-gdp",), "US": ("us-yields",), "": ("fpi-flows",)},
    "jobs-data": {"IN": ("india-gdp",), "US": ("us-fed", "us-yields"), "": ("fpi-flows",)},
    "budget": {"IN": ("union-budget",), "US": ("us-yields",), "": ("fpi-flows",)},
}
# Market moves: which driver a market's move reaches through.
MARKET_DRIVERS: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...]], ...] = (
    (("rupee", "rupees", "usd inr", "forwards"), ("rupee",)),
    (("dollar", "dollar index", "greenback", "yen", "euro", "yuan", "renminbi"), ("broad-dollar",)),
    (("bond yields", "treasury yields", "treasury yield", "10 year yield", "bond market", "bond rally", "bonds", "gilts"), ("us-yields",)),
)
MARKET_OTHER = ("fpi-flows",)
COMMODITY_DRIVERS: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...]], ...] = (
    (("gold", "bullion", "silver", "mcx gold", "mcx silver"), ("gold",)),
    (("oil", "crude", "brent", "wti", "refinery", "refineries", "pipeline", "fuel", "fuels", "petrol", "diesel", "atf", "jet fuel", "barrels",
      "bpd", "permian", "tanker", "tankers"), ("crude-oil",)),
    (("lng", "gas", "cng", "png", "natural gas"), ("gas-lng",)),
    (("copper", "aluminium", "aluminum", "zinc", "nickel", "lead", "smelter", "smelters", "mine", "mining", "bauxite", "alumina", "lithium",
      "cobalt"), ("base-metals",)),
    (("steel", "iron ore"), ("china-steel",)),
    (("palm oil", "edible oil", "soyoil", "soybeans", "soybean", "soymeal"), ("palm-oil",)),
    (("hormuz", "red sea", "suez", "houthi", "houthis", "shipping", "freight", "chokepoint", "chokepoints", "shipping lane", "shipping lanes"),
     ("shipping-chokepoints",)),
    (("msp", "minimum support price", "sowing", "kharif", "rabi", "wheat", "rice", "sugar", "pulses", "onion", "urea", "dap", "fertiliser",
      "fertilizer", "corn", "cotton", "rubber", "coffee", "cocoa"), ("monsoon",)),
)

# ------------------------------------------------------------------------------------------------ sector words (trade measures, money-figure policies)
# phrase -> NSE sector, industry or basic-industry code (an industry reaches its sector).
SECTOR_WORDS: Tuple[Tuple[Tuple[str, ...], str], ...] = (
    (("steel", "nails", "pipe", "pipes", "tubes", "tubular", "wire rod", "plate", "flat products", "stainless", "ferro", "silicomanganese",
      "ferroalloys", "iron"), "IN010301"),
    (("aluminium", "aluminum", "copper", "zinc", "titanium", "non ferrous"), "IN010302"),
    (("critical mineral", "critical minerals", "mining", "mineral", "minerals", "rare earth", "rare earths", "coal block", "coal blocks"), "IN010304"),
    (("coal",), "IN030104"),
    (("paper", "paperboard", "cardboard", "lined paper", "jute"), "IN010401"),
    (("chemical", "chemicals", "amine", "glycol", "choline", "acid", "polymer", "pvc", "petrochemical", "petrochemicals", "dioxide"), "IN010101"),
    (("fertiliser", "fertilizer", "fertilisers", "fertilizers", "urea", "dap", "agrochemical", "pesticide"), "IN010102"),
    (("cement",), "IN010203"),
    (("textile", "textiles", "yarn", "fabric", "garment", "garments", "apparel", "cotton"), "IN020301"),
    (("shrimp", "seafood", "marine products", "food products", "mushrooms", "honey", "spices", "tea", "coffee", "rice", "basmati", "sugar"), "IN040101"),
    (("auto", "autos", "automobile", "automobiles", "car", "cars", "vehicle", "vehicles", "ev", "evs", "electric vehicle", "electric vehicles",
      "two wheeler", "two wheelers"), "IN0201"),
    (("auto parts", "auto components", "brake", "brakes", "tyre", "tyres", "tire", "tires", "control units", "engine"), "IN020102"),
    (("pharma", "pharmaceutical", "pharmaceuticals", "drug", "drugs", "medicine", "medicines", "api", "apis", "generic", "generics"), "IN060101"),
    (("medical device", "medical devices"), "IN060102"),
    (("solar", "photovoltaic", "renewable", "renewables", "green energy", "green hydrogen", "wind power", "power", "electricity", "transmission", "battery",
      "batteries", "energy storage"), "IN1101"),
    (("semiconductor", "semiconductors", "chip", "chips", "electronics", "electronic", "memory devices", "smartphone", "smartphones",
      "laptops", "chipmaker", "chipmakers"), "IN080103"),
    (("defence", "defense", "missile", "missiles", "fighter", "warship", "warships", "submarine", "drone", "drones", "aircraft"), "IN070201"),
    (("shipbuilding", "shipyard", "shipyards", "ship repair"), "IN070201"),
    (("rail", "railway", "railways", "metro", "wagons", "locomotives", "vande bharat"), "IN070202"),
    (("highway", "highways", "road", "roads", "expressway", "infrastructure", "construction"), "IN070101"),
    (("housing", "real estate", "realty", "homes"), "IN020501"),
    (("port", "ports", "logistics", "freight corridor", "airport", "airports", "sagarmala", "shipping"), "IN090103"),
    (("consumer durables", "white goods", "appliances"), "IN0202"),
    (("psu bank", "psu banks", "bank nifty", "private banks"), "IN0501"),
    (("airline", "airlines", "aviation", "flight", "flights"), "IN090102"),
    (("telecom", "5g", "6g", "spectrum", "satcom", "broadband"), "IN1001"),
    (("bank", "banks", "banking", "lender", "lenders", "nbfc", "nbfcs", "insurance", "insurer", "insurers", "credit", "loans", "fintech",
      "payments"), "IN0501"),
    (("metal", "metals", "nifty metal"), "IN0103"),     # the sector named whole, for a rotation ("PSU banks and metals lead"; task #646)
    (("it stocks", "it shares", "it index", "nifty it", "it sector", "it majors", "it pack", "it companies", "tech stocks"), "IN080101"),
    (("software", "it services", "ai", "artificial intelligence", "data centre", "data center", "data centres", "data centers",
      "cloud"), "IN080101"),
    (("oil", "crude", "gas", "lng", "refinery", "refining", "petroleum", "fuel", "petrol", "diesel"), "IN0301"),
    (("fmcg", "consumer goods", "edible oil", "food", "foods"), "IN0401"),
    (("tourism", "hotel", "hotels", "hospitality"), "IN020601"),
    (("machinery", "capital goods", "equipment", "excavators", "boom lifts", "racks", "shopping carts", "lawn mowers", "machine tools"), "IN0702"),
    (("gold", "jewellery", "jewelry", "gems", "diamonds"), "IN020201"),
)

# ------------------------------------------------------------------------------------------------ global peers
# Global companies FinLit reads against Indian sectors (Part 2's foreign companies, world/entity_data.py FOREIGN_COMPANIES), by entity id:
# the NSE sectors their results, guidance, deals and output are read against. A peer counts only when its headline reports such an event
# (PEER_EVENTS): Chevron's output does, Chevron's new engine oil does not.
PEERS: Dict[str, Tuple[str, ...]] = {
    "xco:accenture": ("IN0801",), "xco:cognizant": ("IN0801",), "xco:ibm": ("IN0801",), "xco:oracle": ("IN0801",), "xco:microsoft": ("IN0801",),
    "xco:alphabet": ("IN0801",), "xco:amazon": ("IN0801",), "xco:meta": ("IN0801",), "xco:openai": ("IN0801",), "xco:apple": ("IN0801",),
    "xco:nvidia": ("IN0801", "IN0702"), "xco:tsmc": ("IN0801", "IN0702"), "xco:micron": ("IN0801",), "xco:asml": ("IN0801",),
    "xco:samsung": ("IN0202", "IN0801"), "xco:intel": ("IN0801",), "xco:broadcom": ("IN0801",), "xco:amd": ("IN0801",), "xco:qualcomm": ("IN0801",), "xco:foxconn": ("IN0202", "IN0801"),
    "xco:aramco": ("IN0301",), "xco:exxonmobil": ("IN0301",), "xco:chevron": ("IN0301",), "xco:shell": ("IN0301",), "xco:totalenergies": ("IN0301",),
    "xco:bp": ("IN0301",), "xco:glencore": ("IN0103",), "xco:bhp": ("IN0103",), "xco:rio-tinto": ("IN0103",), "xco:vale": ("IN0103",),
    "xco:arcelormittal": ("IN0103",), "xco:toyota": ("IN0201",), "xco:volkswagen": ("IN0201",), "xco:tesla": ("IN0201",), "xco:byd": ("IN0201",),
    "xco:hyundai": ("IN0201",), "xco:suzuki": ("IN0201",), "xco:mazda": ("IN0201",), "xco:goodyear": ("IN0201",), "xco:bosch": ("IN0201",),
    "xco:schaeffler": ("IN0201",), "xco:timken": ("IN0702",), "xco:skf": ("IN0702",), "xco:cummins": ("IN0702",), "xco:siemens-ag": ("IN0702",),
    "xco:siemens-energy": ("IN0702",), "xco:abb": ("IN0702",), "xco:hitachi-energy": ("IN0702",), "xco:honeywell": ("IN0702",),
    "xco:boeing": ("IN0702", "IN0901"), "xco:airbus": ("IN0702", "IN0901"), "xco:novo-nordisk": ("IN0601",), "xco:eli-lilly": ("IN0601",),
    "xco:pfizer": ("IN0601",), "xco:sanofi": ("IN0601",), "xco:novartis": ("IN0601",), "xco:gsk": ("IN0601",), "xco:abbott": ("IN0601",),
    "xco:bayer": ("IN0601", "IN0101"), "xco:basf": ("IN0101",), "xco:linde": ("IN0101",), "xco:unilever": ("IN0401",), "xco:nestle": ("IN0401",),
    "xco:pg": ("IN0401",), "xco:colgate": ("IN0401",), "xco:walmart": ("IN0206",), "xco:whirlpool": ("IN0202",), "xco:lg-electronics": ("IN0202",),
    "xco:3m": ("IN0702",), "xco:sony": ("IN0202",), "xco:goldman-sachs": ("IN0501",), "xco:jpmorgan": ("IN0501",), "xco:morgan-stanley": ("IN0501",),
    "xco:citigroup": ("IN0501",), "xco:bank-of-america": ("IN0501",), "xco:blackrock": ("IN0501",), "xco:hsbc": ("IN0501",),
    "xco:berkshire": ("IN0501",), "xco:alibaba": ("IN0206",), "xco:huawei": ("IN1001",), "xco:vodafone": ("IN1001",), "xco:netflix": ("IN0204",),
}
PEER_EVENTS = ("results", "earnings", "net profit", "profit", "profits", "revenue", "revenues", "sales", "quarter", "quarterly", "q1", "q2", "q3",
               "q4", "guidance", "outlook", "forecast", "forecasts", "acquire", "acquires", "acquired", "acquisition", "merger", "takeover", "buyout",
               "stake", "deal", "orders", "order book", "contract", "contracts", "capex", "spending", "investment", "invest",
               "invests", "plant", "capacity", "output", "production", "buyback", "buy back", "dividend",
               "market cap", "valuation", "bankruptcy", "default", "debt", "deliveries", "shipments",
               "demand", "prices", "tariff", "tariffs", "ban", "probe", "antitrust", "results of operations",
               "completed acquisition", "material agreement", "deal wins", "client spending", "ai spending", "data centre", "data center",
               "chips", "chip", "chip sales", "export", "exports", "supply", "listing", "bid", "bids", "drilling", "beats estimates",
               "tops estimates", "misses estimates")
PEER_SHARE_WORDS = ("shares", "stock", "stocks")       # a peer's shares count as its event only beside a move word ("Nvidia stock falls 5%")
# A peer's weak event words count only beside a figure or a move word (fresh sample #2, 11 Dec 2026): "Mamdani strikes Amazon deal" is city
# news, "Amazon signs $10 billion deal" and "Boeing deliveries fall" are not.
# A takeover or listing word is weak too (task #646, precision): "Is a Tesla-SpaceX merger coming?" is talk, "Pfizer to acquire Metsera for $4.9
# billion" is a deal. A layoff alone is not a peer's market event.
PEER_WEAK_EVENTS = ("deal", "stake", "contract", "contracts", "bid", "bids", "deliveries", "plant", "acquire", "acquires", "acquired",
                    "acquisition", "merger", "takeover", "buyout", "listing", "export", "exports", "supply", "demand", "investment",
                    "invest", "invests", "capacity", "valuation", "market cap", "orders", "ban", "probe", "spending", "data centre",
                    "data center", "chips", "chip", "production", "output", "shipments", "debt")
# A layoff is not a peer's market event, even beside production or supply words ("Boeing lays off hundreds as it struggles to ramp up 737
# production"), unless a share figure comes with it.
PEER_AVOID = ("layoff", "layoffs", "lay off", "lays off", "laid off", "job cuts", "cuts jobs", "to cut jobs", "workforce reduction", "jobs",
              "workforce", "workers", "employees", "staff", "vulnerability", "vulnerabilities", "flaw", "exploited", "cve", "lockup", "lock up",
              "short interest", "affair", "hearing", "lawmakers", "lawmaker", "unlocks", "long term", "heiress", "heir")
# A target or a forecast years away is not a peer's market event ("Amazon targets 10% of India's textile exports by 2030").
FAR_YEAR = re.compile(r"\b20(2[89]|[3-9]\d)\b")
# Outlets that publish mostly commentary and stock-picking pieces: their items are read as commentary of the strong kind (D109).
COMMENTARY_OUTLETS = frozenset(("seekingalpha.com", "tikr.com", "simplywall.st", "247wallst.com", "fool.com", "kalkine.ca", "kalkine.com",
                                "kalkinemedia.com", "trefis.com", "zacks.com", "investorplace.com", "marketbeat.com", "insidermonkey.com",
                                "gurufocus.com", "nasdaq.com", "finimize.com", "tipranks.com", "stocktwits.com"))
# The global banks that are also brokers: named with a forecast word they are the analyst, not the story ("SIA shares rebound on JPMorgan upgrade").
# A peer's value moving in money ("Nvidia set to erase $952 billion jump"): these words beside a money figure; "hits a $1 trillion target" is not.
VALUE_MOVES = ("jump", "jumps", "erase", "erases", "erased", "wipes", "wiped", "wiping out", "sheds", "slumps", "plunges", "surges", "soars",
               "tumbles", "sinks", "loses", "lost", "gains", "rallies", "slides", "drops", "falls", "rises", "market value", "market cap")
# A peer's chips beside an export, control or supply word are its market news ("Nvidia proposes renting its chips to foreign customers to limit
# smuggling", "Huang lays out sweeping export controls"), as for the AI driver.
PEER_CHIP_PAIR = ("smuggling", "diversion", "diverted", "renting", "rent", "control", "safeguards", "flowing", "export controls", "sweeping")
# An SEC-style news brief names its ticker after the headline ("(CAT:NYSE)"): news, even from a commentary outlet.
NEWS_TICKER = re.compile(r"\([A-Z][A-Z.]{0,6}:(NYSE|NASDAQ|NYSEARCA|NYSEAMERICAN|OTC|TSX|LSE)\)\s*$")
BANK_PEERS = frozenset(("xco:goldman-sachs", "xco:jpmorgan", "xco:morgan-stanley", "xco:citigroup", "xco:bank-of-america", "xco:hsbc",
                        "xco:blackrock"))
# A peer's name that is also a place or a thing: the peer does not count beside these words.
PEER_NAME_AVOID = {"xco:amazon": ("rainforest", "amazon oil", "amazon basin", "deforestation", "amazon river", "amazon region", "ecuador",
                                  "brazilian amazon", "indigenous")}
GLOBAL_COMPANY_WORDS = PEER_EVENTS

# The figures that make a scheme, an MoU or a policy step a money matter: ₹500 crore, Rs 1.2 lakh crore, $30 billion, £1.2bn, €150,000, 12%.
MONEY = re.compile(r"(?:₹|\brs\.?\s?\d|\binr\s?\d|\$\s?\d|€\s?\d|£\s?\d|\b\d[\d,.]*\s?(?:crore|cr|lakh|billion|bn|million|mn|trillion|tn)\b)", re.I)
NUMBER = re.compile(r"\d")

# ------------------------------------------------------------------------------------------------ what else a story needs
# A world driver read only as geopolitical (Part 10's geopolitical-shock) reaches a market only when the headlines name one of these: a war
# report alone is not market news ("Tracing the victims of one of Russia's deadliest attacks" is not; "Houthi attack lifts oil" is).
GEO_MARKET_WORDS = ("oil", "crude", "brent", "gas", "lng", "energy", "fuel", "shipping", "tanker", "tankers", "freight", "hormuz", "red sea", "suez",
                    "strait", "markets", "market", "stocks", "shares", "bonds", "yields", "dollar", "rupee", "gold", "prices", "price", "sanctions",
                    "tariff", "tariffs", "trade", "exports", "imports", "supply", "refinery", "refineries", "pipeline", "defence deal", "defense deal",
                    "arms deal", "missiles on", "make in india", "investors", "economy", "economic", "airspace", "flights", "airlines", "riyadh",
                    "saudi", "gulf", "aramco", "opec", "india", "indian", "pakistan")
# Part 10's AI capex driver reaches a market only when the headlines name a market or spending word (fresh sample #2, 11 Dec 2026): an AI
# product, a research note or a hearing is not market news ("Microsoft says AI speaks a secret language"); a data-centre pause that sinks
# Caterpillar, chip exports or AI spending are.
AI_DRIVER = "ai-capex"
# Market substance only (task #646, precision): a spending or earnings word, a money figure, a chip word beside an export or supply word, a
# data-centre word beside a power or building word, or a share word beside a move word. "Microsoft unveils an AI agent" and "Is AI a bubble?" are not.
AI_STRONG_WORDS = ("capex", "ai risk", "ai risks", "big tech", "ai spending", "ai capex", "spending", "earnings", "revenue", "results", "guidance", "selloff", "sell off", "jitters",
                   "funding", "financing", "export controls", "export curbs", "chip exports", "chip curbs", "chip ban", "hyperscaler",
                   "hyperscalers", "it services", "it stocks", "outsourcing")
AI_CHIP_WORDS = ("ai hardware", "hardware", "chip", "chips", "chipmaker", "chipmakers", "gpu", "gpus", "semiconductor", "semiconductors", "nvidia", "h20", "h200")
AI_CHIP_PAIR = ("export", "exports", "curbs", "controls", "ban", "smuggling", "transfers", "sales", "shortage", "tariff", "tariffs", "orders", "demand", "supply", "prices")
AI_DC_WORDS = ("data centre", "data center", "data centres", "data centers", "datacenter", "datacenters", "data centre s", "data center s")
AI_DC_PAIR = ("power", "electricity", "grid", "pause", "pauses", "halt", "halts", "construction", "buildout", "build out", "financing", "capacity",
              "investment", "investments", "debt", "bonds", "credit")
AI_SHARE_WORDS = ("shares", "stock", "stocks", "markets", "market", "tech", "nasdaq", "valuations", "valuation")
# Data of another economy reaches India only when it is one of the large ones whose data move world markets (China, Japan, the euro area, the UK).
# A data print that names no country, from an outlet of no known country, is the United States' when it uses these words ("Inflation Eases in
# November as Gasoline Prices Dip", "Recent CPI Data Shows Inflation Eased"): India's own prints come from Indian outlets or name India.
US_DATA_CUES = ("labor department", "labor statistics", "bls", "gasoline", "cpi", "consumer price index", "pce", "nonfarm", "payrolls", "jobless claims")
MAJOR_ECONOMIES = ("china", "chinese", "beijing", "japan", "japanese", "tokyo", "boj", "euro area", "eurozone", "euro zone", "germany", "german",
                   "ecb", "uk", "u k", "britain", "british", "bank of england", "boe", "pboc", "yuan", "yen", "euro", "global", "world")
# The rupee driver of an item about another country's rupee (Pakistan, Sri Lanka, Nepal, Mauritius): those outlets and words.
FOREIGN_RUPEE_COUNTRIES = frozenset(("PK", "LK", "NP", "MU", "SC", "ID"))
FOREIGN_RUPEE_WORDS = ("pakistan", "pakistani", "pkr", "sri lanka", "sri lankan", "lkr", "nepal", "nepalese", "nepali", "mauritius", "mauritian",
                       "karachi", "lahore", "islamabad", "colombo", "kathmandu", "sbp", "state bank of pakistan", "open market rate", "interbank market", "nbp",
                       "national bank of pakistan", "rs276", "rs277", "rs278", "rs279", "rs280", "cbsl", "central bank of sri lanka",
                       "301st consecutive day")
# A company named only by Part 2's matcher must also be the subject of a company event in the headline (a share move, a result, an order, a deal,
# a stake, a listing, a regulator's step): "Who Is Trent Harding? Australian Tourist Hit By Bus" names no company event.
CORP_CUES = ("shares", "share", "stock", "stocks", "scrip", "counter", "m cap", "mcap", "market cap", "q1", "q2", "q3", "q4", "results", "earnings",
             "profit", "net profit", "revenue", "margin", "order", "orders", "contract", "contracts", "stake", "ipo", "listing", "debut",
             "deal", "acquire", "acquires", "acquisition", "merger", "demerger", "amalgamation", "buyback", "dividend", "bonus", "split", "raises",
             "qip", "ofs", "block deal", "bulk deal", "open offer", "delisting", "rating", "downgrade", "upgrade", "plant", "capacity", "capex",
             "expansion", "board", "approves", "sebi", "rbi", "nclt", "insolvency", "penalty", "probe", "raid", "tax demand", "gst notice", "pact",
             "partnership", "ties up", "inks", "wins", "bags", "secures", "invest", "investment", "fundraise", "unit", "subsidiary", "jv",
             "joint venture", "rally", "rallies", "surge", "surges", "jump", "jumps", "falls", "slump", "slumps", "crash", "crashes", "gains",
             "plunge", "plunges", "tumbles", "52 week", "upper circuit", "lower circuit", "investors", "investor", "shareholders", "shareholder",
             "cyberattack", "data breach", "recall", "ceo", "chairman", "cfo", "fda", "usfda", "warning letter", "approval", "nod", "rejig",
             "restructuring", "guidance", "outlook", "valuation", "write off", "loss", "losses", "default", "debt", "bonds", "bond", "ncd",
             "ncds", "loan", "loans", "credit")
# Sources that are company press releases or filings: an item from them stays only when it names a mapped global peer with an event (D110);
# a press release by anyone else, or a small issuer's filing, is not world market news for India.
PEER_ONLY_SOURCES = frozenset(("sec-8k", "prnewswire", "globenewswire", "businesswire"))
# Federal Register sources: a US trade-remedy or patent (section 337) notice counts only when it names India or Indian goods (D110). The US
# Commerce Department and the ITC publish dozens a week on other countries' goods; those are routine for an Indian reader.
FEDREG_SOURCES = frozenset(("fedreg-public-inspection", "fedreg-documents"))
FEDREG_REMEDY_PREFIXES = ("US Commerce (ITA):", "US ITC:")
# Upper-case short forms that are also NSE symbols but stand for something else in a headline: never read as a share by the name index.
NOT_SYMBOLS = frozenset(("CEO", "CFO", "IPO", "GDP", "USD", "INR", "FII", "FPI", "DII", "ETF", "MSCI", "NSE", "BSE", "RBI", "GST", "AI", "EV",
                         "SEBI", "FDA", "US", "UK", "EU", "IMF", "OPEC", "LNG", "CPI", "WPI", "PMI", "IIP", "PLI", "MSP", "FTA", "QIP", "OFS", "NCD",
                         "SIP", "MF", "NAV", "AUM", "ESG", "ITA", "OK", "MD", "PSU", "PSB", "LPG", "CNG", "ATF", "API", "IT", "ONE", "NEW", "NOW",
                         "BIG", "TOP", "WIN", "ALL", "ITI", "SAT"))
# Everyday headline words that are also the first word of a listed company's name: never read alone as that company by the name index.
HEADLINE_WORDS = frozenset("""
market markets dollar rupee share shares stock stocks consecutive quantum global growth price prices rate rates trade deal deals world first new
best top big high low record day week month year years india indian china chinese us america american europe british japan asia asian gulf
union central state national federal reserve capital fund funds money cash credit gold silver oil gas power energy green clean solar wind water
digital smart future next prime royal crown star sun moon sky ocean earth life health care home homes city metro rail road auto motor motors
media news film films music sports sport games game play tech technology data cloud network systems system solutions services service group
industries industry international global vision value alpha beta delta omega apex peak summit link bridge gateway sunrise sunshine shree shri
sri jai om ram krishna laxmi lakshmi ganesh hindustan bharat jindal mishra sharma gupta jain patel shah agarwal goyal mehta singh kumar khan
consolidated amid after before against over under about across around despite ahead behind into onto upon within without while when where
""".split())
# Drivers about India's own economy: a story reaches them only when it is about India (India named, or an Indian publisher), so an Australian
# budget's inflation words do not reach India's CPI driver.
INDIA_ONLY_DRIVERS = frozenset(("india-cpi", "india-gdp", "rbi-policy", "union-budget", "sebi-rules", "monsoon"))

# Importance v2's market-move part (D111): how strongly the kind of market event a story reports moves prices, 0 to 1. Decisions and data
# that reprice a whole market (a rate decision, inflation, a tariff, an OPEC+ decision, sanctions) count in full; one company's or one sector's
# news less. A headline that gives the size of a move (a number beside a move word: "falls 3%", "jumps ₹40") adds MOVE_FIGURE_BONUS.
MOVE_POWER: Dict[str, float] = {
    "cb-rate-decision": 1.0, "india-rates": 1.0, "tariff": 1.0, "opec-decision": 1.0, "inflation-data": 0.9, "growth-data": 0.9, "budget": 0.9,
    "sanctions": 0.9, "supply-disruption": 0.9, "fx-intervention": 0.9, "sovereign-rating": 0.9, "jobs-data": 0.8, "flows-data": 0.8,
    "commodity-move": 0.8, "market-move": 0.8, "default-insolvency": 0.8, "fuel-policy": 0.8, "conflict": 0.8, "trade-data": 0.7,
    "trade-remedy": 0.7, "regulator-rule": 0.7, "drug-regulator": 0.7, "policy-money": 0.7, "market-rule": 0.7, "ai-capex": 0.7,
    "china-policy": 0.7, "sector-move": 0.7, "sector-rotation": 0.7, "ipo-listing": 0.6, "index-change": 0.6,
}
MOVE_DRIVER = 0.6           # a world driver of Part 10 alone, times its match score
MOVE_COMPANY = 0.5          # a listed company's or a global peer's own news
MOVE_FIGURE_BONUS = 0.2

# Part 15's event taxonomy (world/entity_data.EVENT_TYPES, D97): twenty of the gate's event codes are Part 15's own codes with the same meaning;
# the other ten are mapped here to Part 15's nearest type, carried as `event.type` on the decision, so the desk's gate and the impact engine
# name an event the same way (D109). The gate's codes stay finer where the desk needs them (a sector rotation, an Indian market rule). Every
# value must be a Part 15 code (tests/test_world_market_gate.py).
PART15_TYPE: Dict[str, str] = {
    "ai-capex": "capex-plant", "china-policy": "policy-announcement", "commodity-move": "market-move", "conflict": "armed-conflict",
    "fuel-policy": "fuel-price-change", "india-rates": "cb-rate-decision", "market-rule": "regulator-rule", "policy-money": "policy-announcement",
    "sector-move": "market-move", "sector-rotation": "market-move",
}
