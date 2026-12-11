"""The Global Desk media lane's curated lists (Part 4, task #587, D53): which outlets' articles in GDELT's files the lane keeps, what each outlet
is called on the page, and the search terms of the Google News lane. Edited by hand; tests/test_world_media.py checks their shape.

OUTLETS: registrable web domain -> (the outlet's name, its home country as ISO 3166 alpha-2). GDELT's Knowledge Graph lists every site it reads,
local radio and content farms among them (aol.co.uk was seen in the raw stream), so an article from GDELT is kept only when its domain is here.
The list starts from India's business and general press, the world's wires and business press, and the main papers of the economies that move
Indian markets; it covers English and the languages GDELT translates (Hindi, Chinese, Japanese, Arabic, German, French and more). Add an outlet
by adding one line.

SEARCHES: the Google News search feeds (register row google-news-rss, D16): key, plain name, query and edition. The India edition topics follow the
Lab's Market mood job (lab/mood.py); the US edition topics are the US sector searches of the lab-global-mood branch, ported here by hand because
the desk is where US-edition coverage is shown (main's Lab page has no Global switch to show them).
"""
from __future__ import annotations

from typing import Dict, Tuple

OUTLETS: Dict[str, Tuple[str, str]] = {
    # ------------------------------------------------------------------------------------------------ India: business press
    "indiatimes.com": ("The Times of India group", "IN"), "economictimes.com": ("The Economic Times", "IN"),
    "economictimes.indiatimes.com": ("The Economic Times", "IN"), "timesofindia.indiatimes.com": ("The Times of India", "IN"),
    "livemint.com": ("Mint", "IN"), "business-standard.com": ("Business Standard", "IN"), "financialexpress.com": ("Financial Express", "IN"),
    "thehindubusinessline.com": ("BusinessLine", "IN"), "moneycontrol.com": ("Moneycontrol", "IN"), "ndtvprofit.com": ("NDTV Profit", "IN"),
    "cnbctv18.com": ("CNBC TV18", "IN"), "businesstoday.in": ("Business Today", "IN"), "zeebiz.com": ("Zee Business", "IN"),
    "fortuneindia.com": ("Fortune India", "IN"), "outlookbusiness.com": ("Outlook Business", "IN"), "thehindu.com": ("The Hindu", "IN"),
    "financialexpress.in": ("Financial Express", "IN"), "bqprime.com": ("BQ Prime", "IN"), "inc42.com": ("Inc42", "IN"),
    "entrackr.com": ("Entrackr", "IN"), "the-ken.com": ("The Ken", "IN"), "theprint.in": ("ThePrint", "IN"), "thewire.in": ("The Wire", "IN"),
    "scroll.in": ("Scroll", "IN"), "moneylife.in": ("Moneylife", "IN"), "businessworld.in": ("BW Businessworld", "IN"),
    "goodreturns.in": ("Goodreturns", "IN"), "investing.com": ("Investing.com", "US"), "equitymaster.com": ("Equitymaster", "IN"),
    "cnbc.com": ("CNBC", "US"), "etnownews.com": ("ET Now", "IN"), "timesnownews.com": ("Times Now", "IN"),
    "hindustantimes.com": ("Hindustan Times", "IN"), "indianexpress.com": ("The Indian Express", "IN"), "newindianexpress.com": ("The New Indian Express", "IN"),
    "deccanherald.com": ("Deccan Herald", "IN"), "deccanchronicle.com": ("Deccan Chronicle", "IN"), "telegraphindia.com": ("The Telegraph India", "IN"),
    "tribuneindia.com": ("The Tribune", "IN"), "dailyexcelsior.com": ("Daily Excelsior", "IN"), "freepressjournal.in": ("Free Press Journal", "IN"),
    "ndtv.com": ("NDTV", "IN"), "indiatoday.in": ("India Today", "IN"), "news18.com": ("News18", "IN"), "republicworld.com": ("Republic World", "IN"),
    "firstpost.com": ("Firstpost", "IN"), "outlookindia.com": ("Outlook India", "IN"), "theweek.in": ("The Week", "IN"),
    "thestatesman.com": ("The Statesman", "IN"), "dnaindia.com": ("DNA India", "IN"), "wionews.com": ("WION", "IN"),
    "ptinews.com": ("Press Trust of India", "IN"), "uniindia.com": ("United News of India", "IN"), "ianslive.in": ("IANS", "IN"),
    "devdiscourse.com": ("Devdiscourse", "IN"), "lokmattimes.com": ("Lokmat Times", "IN"), "siasat.com": ("Siasat", "IN"),
    "oneindia.com": ("Oneindia", "IN"), "zeenews.india.com": ("Zee News", "IN"), "india.com": ("India.com", "IN"),
    "abplive.com": ("ABP Live", "IN"), "aajtak.in": ("Aaj Tak", "IN"), "jagran.com": ("Dainik Jagran", "IN"), "bhaskar.com": ("Dainik Bhaskar", "IN"),
    "amarujala.com": ("Amar Ujala", "IN"), "livehindustan.com": ("Live Hindustan", "IN"), "navbharattimes.indiatimes.com": ("Navbharat Times", "IN"),
    "prabhasakshi.com": ("Prabhasakshi", "IN"), "khaskhabar.com": ("Khaskhabar", "IN"), "patrika.com": ("Rajasthan Patrika", "IN"),
    "prajavani.net": ("Prajavani", "IN"), "vijaykarnataka.com": ("Vijay Karnataka", "IN"), "eenadu.net": ("Eenadu", "IN"),
    "sakshi.com": ("Sakshi", "IN"), "dinamalar.com": ("Dinamalar", "IN"), "dinamani.com": ("Dinamani", "IN"), "mathrubhumi.com": ("Mathrubhumi", "IN"),
    "manoramaonline.com": ("Malayala Manorama", "IN"), "onmanorama.com": ("Onmanorama", "IN"), "anandabazar.com": ("Anandabazar Patrika", "IN"),
    "gujaratsamachar.com": ("Gujarat Samachar", "IN"), "divyabhaskar.co.in": ("Divya Bhaskar", "IN"), "sandesh.com": ("Sandesh", "IN"),
    "loksatta.com": ("Loksatta", "IN"), "lokmat.com": ("Lokmat", "IN"), "maharashtratimes.com": ("Maharashtra Times", "IN"),
    "punjabkesari.in": ("Punjab Kesari", "IN"), "etvbharat.com": ("ETV Bharat", "IN"), "assamtribune.com": ("The Assam Tribune", "IN"),
    "greaterkashmir.com": ("Greater Kashmir", "IN"), "thehansindia.com": ("The Hans India", "IN"), "telanganatoday.com": ("Telangana Today", "IN"),
    "dtnext.in": ("DT Next", "IN"), "mid-day.com": ("Mid-day", "IN"), "ommcomnews.com": ("Ommcom News", "IN"), "orissapost.com": ("Orissa POST", "IN"),
    "thenewsminute.com": ("The News Minute", "IN"), "medianama.com": ("MediaNama", "IN"), "autocarindia.com": ("Autocar India", "IN"),
    "autocarpro.in": ("Autocar Professional", "IN"), "rushlane.com": ("Rushlane", "IN"), "et-auto.com": ("ETAuto", "IN"),
    "pharmabiz.com": ("Pharmabiz", "IN"), "expresspharma.in": ("Express Pharma", "IN"), "steelguru.com": ("SteelGuru", "IN"),
    "mercomindia.com": ("Mercom India", "IN"), "energy.economictimes.indiatimes.com": ("ETEnergyWorld", "IN"), "fibre2fashion.com": ("Fibre2Fashion", "IN"),
    "rbi.org.in": ("Reserve Bank of India", "IN"), "pib.gov.in": ("Press Information Bureau", "IN"), "sebi.gov.in": ("SEBI", "IN"),
    # ------------------------------------------------------------------------------------------------ world wires and business press
    "reuters.com": ("Reuters", "GB"), "apnews.com": ("Associated Press", "US"), "afp.com": ("AFP", "FR"), "bloomberg.com": ("Bloomberg", "US"),
    "ft.com": ("Financial Times", "GB"), "wsj.com": ("The Wall Street Journal", "US"), "marketwatch.com": ("MarketWatch", "US"),
    "barrons.com": ("Barron's", "US"), "economist.com": ("The Economist", "GB"), "forbes.com": ("Forbes", "US"), "fortune.com": ("Fortune", "US"),
    "businessinsider.com": ("Business Insider", "US"), "fool.com": ("The Motley Fool", "US"), "yahoo.com": ("Yahoo", "US"),
    "finance.yahoo.com": ("Yahoo Finance", "US"), "seekingalpha.com": ("Seeking Alpha", "US"), "thestreet.com": ("TheStreet", "US"),
    "kiplinger.com": ("Kiplinger", "US"), "fxstreet.com": ("FXStreet", "ES"), "forexlive.com": ("ForexLive", "US"), "oilprice.com": ("OilPrice.com", "US"),
    "spglobal.com": ("S&P Global", "US"), "argusmedia.com": ("Argus Media", "GB"), "mining.com": ("Mining.com", "CA"), "kitco.com": ("Kitco", "CA"),
    "pymnts.com": ("PYMNTS", "US"), "axios.com": ("Axios", "US"), "politico.com": ("Politico", "US"), "politico.eu": ("Politico Europe", "BE"),
    "nytimes.com": ("The New York Times", "US"), "washingtonpost.com": ("The Washington Post", "US"), "latimes.com": ("Los Angeles Times", "US"),
    "usatoday.com": ("USA Today", "US"), "cnn.com": ("CNN", "US"), "foxbusiness.com": ("Fox Business", "US"), "foxnews.com": ("Fox News", "US"),
    "nbcnews.com": ("NBC News", "US"), "cbsnews.com": ("CBS News", "US"), "abcnews.go.com": ("ABC News", "US"), "npr.org": ("NPR", "US"),
    "theguardian.com": ("The Guardian", "GB"), "bbc.co.uk": ("BBC News", "GB"), "bbc.com": ("BBC News", "GB"), "telegraph.co.uk": ("The Telegraph", "GB"),
    "thetimes.co.uk": ("The Times", "GB"), "independent.co.uk": ("The Independent", "GB"), "standard.co.uk": ("Evening Standard", "GB"),
    "cityam.com": ("City A.M.", "GB"), "sky.com": ("Sky News", "GB"), "proactiveinvestors.co.uk": ("Proactive Investors", "GB"),
    "thisismoney.co.uk": ("This is Money", "GB"), "financial-news.co.uk": ("Financial News", "GB"), "lloydslist.com": ("Lloyd's List", "GB"),
    "splash247.com": ("Splash247", "SG"), "tradewindsnews.com": ("TradeWinds", "NO"), "hellenicshippingnews.com": ("Hellenic Shipping News", "GR"),
    "theloadstar.com": ("The Loadstar", "GB"), "joc.com": ("Journal of Commerce", "US"), "freightwaves.com": ("FreightWaves", "US"),
    "eurasiareview.com": ("Eurasia Review", "US"), "foreignpolicy.com": ("Foreign Policy", "US"), "thediplomat.com": ("The Diplomat", "US"),
    "techcrunch.com": ("TechCrunch", "US"), "theverge.com": ("The Verge", "US"), "wired.com": ("Wired", "US"), "zdnet.com": ("ZDNET", "US"),
    "theregister.com": ("The Register", "GB"), "fiercepharma.com": ("Fierce Pharma", "US"), "fiercebiotech.com": ("Fierce Biotech", "US"),
    "statnews.com": ("STAT", "US"), "electrek.co": ("Electrek", "US"), "insideevs.com": ("InsideEVs", "US"), "decrypt.co": ("Decrypt", "US"),
    "coindesk.com": ("CoinDesk", "US"), "cointelegraph.com": ("Cointelegraph", "US"), "theblock.co": ("The Block", "US"),
    "globenewswire.com": ("GlobeNewswire", "US"), "prnewswire.com": ("PR Newswire", "US"), "businesswire.com": ("Business Wire", "US"),
    "benzinga.com": ("Benzinga", "US"), "zacks.com": ("Zacks", "US"), "morningstar.com": ("Morningstar", "US"), "nasdaq.com": ("Nasdaq", "US"),
    "ainvest.com": ("AInvest", "US"), "finanznachrichten.de": ("Finanznachrichten", "DE"), "investors.com": ("Investor's Business Daily", "US"),
    # ------------------------------------------------------------------------------------------------ Asia and the Middle East
    "scmp.com": ("South China Morning Post", "HK"), "nikkei.com": ("Nikkei", "JP"), "asia.nikkei.com": ("Nikkei Asia", "JP"),
    "japantimes.co.jp": ("The Japan Times", "JP"), "japantoday.com": ("Japan Today", "JP"), "kyodonews.net": ("Kyodo News", "JP"),
    "nhk.or.jp": ("NHK", "JP"), "asahi.com": ("Asahi Shimbun", "JP"), "yomiuri.co.jp": ("Yomiuri Shimbun", "JP"), "mainichi.jp": ("Mainichi", "JP"),
    "caixinglobal.com": ("Caixin Global", "CN"), "caixin.com": ("Caixin", "CN"), "chinadaily.com.cn": ("China Daily", "CN"),
    "globaltimes.cn": ("Global Times", "CN"), "xinhuanet.com": ("Xinhua", "CN"), "news.cn": ("Xinhua", "CN"), "cgtn.com": ("CGTN", "CN"),
    "yicaiglobal.com": ("Yicai Global", "CN"), "sina.com.cn": ("Sina", "CN"), "163.com": ("NetEase", "CN"), "qq.com": ("Tencent News", "CN"),
    "cfi.net.cn": ("China Finance Online", "CN"), "cnfol.com": ("CNFOL", "CN"), "eastmoney.com": ("East Money", "CN"), "stcn.com": ("Securities Times", "CN"),
    "cs.com.cn": ("China Securities Journal", "CN"), "21jingji.com": ("21st Century Business Herald", "CN"), "thepaper.cn": ("The Paper", "CN"),
    "hkej.com": ("Hong Kong Economic Journal", "HK"), "thestandard.com.hk": ("The Standard", "HK"), "rthk.hk": ("RTHK", "HK"),
    "taipeitimes.com": ("Taipei Times", "TW"), "focustaiwan.tw": ("Focus Taiwan", "TW"), "digitimes.com": ("DigiTimes", "TW"),
    "koreaherald.com": ("The Korea Herald", "KR"), "koreatimes.co.kr": ("The Korea Times", "KR"), "yna.co.kr": ("Yonhap", "KR"),
    "kedglobal.com": ("KED Global", "KR"), "fnnews.com": ("Financial News Korea", "KR"), "mk.co.kr": ("Maeil Business", "KR"),
    "straitstimes.com": ("The Straits Times", "SG"), "businesstimes.com.sg": ("The Business Times", "SG"), "channelnewsasia.com": ("CNA", "SG"),
    "theedgesingapore.com": ("The Edge Singapore", "SG"), "theedgemalaysia.com": ("The Edge Malaysia", "MY"), "thestar.com.my": ("The Star Malaysia", "MY"),
    "nst.com.my": ("New Straits Times", "MY"), "bangkokpost.com": ("Bangkok Post", "TH"), "nationthailand.com": ("The Nation Thailand", "TH"),
    "thejakartapost.com": ("The Jakarta Post", "ID"), "jakartaglobe.id": ("Jakarta Globe", "ID"), "inquirer.net": ("Inquirer", "PH"),
    "philstar.com": ("The Philippine Star", "PH"), "vnexpress.net": ("VnExpress", "VN"), "baomoi.com": ("Bao Moi", "VN"),
    "dawn.com": ("Dawn", "PK"), "tribune.com.pk": ("The Express Tribune", "PK"), "thenews.com.pk": ("The News International", "PK"),
    "aaj.tv": ("Aaj News", "PK"), "arynews.tv": ("ARY News", "PK"), "brecorder.com": ("Business Recorder", "PK"),
    "thedailystar.net": ("The Daily Star", "BD"), "bdnews24.com": ("bdnews24", "BD"), "tbsnews.net": ("The Business Standard", "BD"),
    "mzamin.com": ("Manab Zamin", "BD"), "dailymirror.lk": ("Daily Mirror", "LK"), "economynext.com": ("EconomyNext", "LK"),
    "kathmandupost.com": ("The Kathmandu Post", "NP"), "nepalnews.com": ("Nepal News", "NP"), "aljazeera.com": ("Al Jazeera", "QA"),
    "aljazeera.net": ("Al Jazeera Arabic", "QA"), "arabnews.com": ("Arab News", "SA"), "argaam.com": ("Argaam", "SA"), "zawya.com": ("Zawya", "AE"),
    "gulfnews.com": ("Gulf News", "AE"), "khaleejtimes.com": ("Khaleej Times", "AE"), "thenationalnews.com": ("The National", "AE"),
    "agbi.com": ("AGBI", "AE"), "alarabiya.net": ("Al Arabiya", "AE"), "aawsat.com": ("Asharq Al-Awsat", "SA"), "asharq.com": ("Asharq Business", "SA"),
    "timesofisrael.com": ("The Times of Israel", "IL"), "jpost.com": ("The Jerusalem Post", "IL"), "haaretz.com": ("Haaretz", "IL"),
    "globes.co.il": ("Globes", "IL"), "tehrantimes.com": ("Tehran Times", "IR"), "irna.ir": ("IRNA", "IR"), "hurriyetdailynews.com": ("Hürriyet Daily News", "TR"),
    "dailysabah.com": ("Daily Sabah", "TR"), "aa.com.tr": ("Anadolu Agency", "TR"), "ahram.org.eg": ("Al-Ahram", "EG"), "vetogate.com": ("Veto", "EG"),
    "youm7.com": ("Youm7", "EG"),
    # ------------------------------------------------------------------------------------------------ Europe
    "handelsblatt.com": ("Handelsblatt", "DE"), "faz.net": ("Frankfurter Allgemeine", "DE"), "spiegel.de": ("Der Spiegel", "DE"),
    "sueddeutsche.de": ("Süddeutsche Zeitung", "DE"), "zeit.de": ("Die Zeit", "DE"), "welt.de": ("Die Welt", "DE"), "dw.com": ("Deutsche Welle", "DE"),
    "boerse.de": ("boerse.de", "DE"), "boerse-online.de": ("Börse Online", "DE"), "wiwo.de": ("WirtschaftsWoche", "DE"), "tagesschau.de": ("Tagesschau", "DE"),
    "br.de": ("Bayerischer Rundfunk", "DE"), "n-tv.de": ("n-tv", "DE"), "lesechos.fr": ("Les Echos", "FR"), "lefigaro.fr": ("Le Figaro", "FR"),
    "lemonde.fr": ("Le Monde", "FR"), "latribune.fr": ("La Tribune", "FR"), "boursorama.com": ("Boursorama", "FR"), "france24.com": ("France 24", "FR"),
    "bfmtv.com": ("BFM", "FR"), "ilsole24ore.com": ("Il Sole 24 Ore", "IT"), "corriere.it": ("Corriere della Sera", "IT"), "repubblica.it": ("La Repubblica", "IT"),
    "ansa.it": ("ANSA", "IT"), "milanofinanza.it": ("Milano Finanza", "IT"), "expansion.com": ("Expansión", "ES"), "elpais.com": ("El País", "ES"),
    "cincodias.elpais.com": ("Cinco Días", "ES"), "eleconomista.es": ("El Economista", "ES"), "elmundo.es": ("El Mundo", "ES"),
    "fd.nl": ("Het Financieele Dagblad", "NL"), "nos.nl": ("NOS", "NL"), "nrc.nl": ("NRC", "NL"), "lecho.be": ("L'Echo", "BE"), "tijd.be": ("De Tijd", "BE"),
    "nzz.ch": ("Neue Zürcher Zeitung", "CH"), "letemps.ch": ("Le Temps", "CH"), "swissinfo.ch": ("Swissinfo", "CH"), "finews.ch": ("finews", "CH"),
    "derstandard.at": ("Der Standard", "AT"), "diepresse.com": ("Die Presse", "AT"), "e24.no": ("E24", "NO"), "dn.se": ("Dagens Nyheter", "SE"),
    "di.se": ("Dagens Industri", "SE"), "borsen.dk": ("Børsen", "DK"), "hs.fi": ("Helsingin Sanomat", "FI"), "kauppalehti.fi": ("Kauppalehti", "FI"),
    "irishtimes.com": ("The Irish Times", "IE"), "independent.ie": ("Irish Independent", "IE"), "rte.ie": ("RTÉ", "IE"),
    "bankier.pl": ("Bankier.pl", "PL"), "money.pl": ("Money.pl", "PL"), "pb.pl": ("Puls Biznesu", "PL"), "rp.pl": ("Rzeczpospolita", "PL"),
    "money.ro": ("Money.ro", "RO"), "zf.ro": ("Ziarul Financiar", "RO"), "portfolio.hu": ("Portfolio.hu", "HU"), "hn.cz": ("Hospodářské noviny", "CZ"),
    "kathimerini.gr": ("Kathimerini", "GR"), "naftemporiki.gr": ("Naftemporiki", "GR"), "rbc.ru": ("RBC", "RU"), "kommersant.ru": ("Kommersant", "RU"),
    "vedomosti.ru": ("Vedomosti", "RU"), "interfax.ru": ("Interfax", "RU"), "tass.ru": ("TASS", "RU"), "tass.com": ("TASS", "RU"), "vesti.ru": ("Vesti", "RU"),
    "kyivindependent.com": ("The Kyiv Independent", "UA"), "ukrinform.net": ("Ukrinform", "UA"), "euractiv.com": ("Euractiv", "BE"),
    "euronews.com": ("Euronews", "FR"),
    # ------------------------------------------------------------------------------------------------ the Americas, Africa and Oceania
    "theglobeandmail.com": ("The Globe and Mail", "CA"), "financialpost.com": ("Financial Post", "CA"), "cbc.ca": ("CBC News", "CA"),
    "bnnbloomberg.ca": ("BNN Bloomberg", "CA"), "valor.globo.com": ("Valor Econômico", "BR"), "infomoney.com.br": ("InfoMoney", "BR"),
    "folha.uol.com.br": ("Folha de S.Paulo", "BR"), "estadao.com.br": ("Estadão", "BR"), "exame.com": ("Exame", "BR"), "eleconomista.com.mx": ("El Economista México", "MX"),
    "elfinanciero.com.mx": ("El Financiero", "MX"), "ambito.com": ("Ámbito", "AR"), "lanacion.com.ar": ("La Nación", "AR"), "df.cl": ("Diario Financiero", "CL"),
    "businessday.ng": ("BusinessDay", "NG"), "businesslive.co.za": ("Business Day", "ZA"), "news24.com": ("News24", "ZA"), "moneyweb.co.za": ("Moneyweb", "ZA"),
    "theeastafrican.co.ke": ("The EastAfrican", "KE"), "nation.africa": ("Nation", "KE"), "afr.com": ("Australian Financial Review", "AU"),
    "smh.com.au": ("The Sydney Morning Herald", "AU"), "theage.com.au": ("The Age", "AU"), "theaustralian.com.au": ("The Australian", "AU"),
    "abc.net.au": ("ABC News Australia", "AU"), "nzherald.co.nz": ("NZ Herald", "NZ"), "stuff.co.nz": ("Stuff", "NZ"), "rnz.co.nz": ("RNZ", "NZ"),
}

# Google News search feeds (D16, register row google-news-rss): (key, name, query, edition (hl, gl, ceid)). "when:1d" keeps each answer to the
# last day. Read every 30 minutes (the register's refresh), one search at a time.
IN_EDITION = ("en-IN", "IN", "IN:en")
US_EDITION = ("en-US", "US", "US:en")
# The US-edition searches for the global peers ask only for market substance (task #646, D110): a peer's results, guidance, share move, deal,
# capex, output, plant, sanctions or tariffs. Asked for the company's name alone, Google News answered mostly its products, city news and
# lawsuits ("Amazon delivery robot spotted in Austin"), which the market gate then had to leave out.
# "stock" and "shares" alone brought in "Is Amazon stock a buy?" pieces, so a share move is asked for in words, and opinion and prediction
# pieces are excluded in the query (" -opinion -prediction").
_MARKET_TERMS = ("(earnings OR revenue OR guidance OR capex OR billion OR output OR production OR plant OR sanctions OR tariffs OR exports OR "
                 "\"shares fall\" OR \"shares rise\" OR \"stock falls\" OR \"stock rises\" OR slump OR surge)")
SEARCHES: Tuple[Tuple[str, str, str, Tuple[str, str, str]], ...] = (
    ("india", "Indian markets", "Sensex OR Nifty OR \"Indian stock market\"", IN_EDITION),
    ("fii", "Foreign investors in India", "FII OR FPI India equities", IN_EDITION),
    ("rbi", "RBI and rupee", "RBI OR rupee dollar", IN_EDITION),
    ("fed", "US Federal Reserve", "\"Federal Reserve\" OR Fed rates", IN_EDITION),
    ("crude", "Crude oil", "crude oil OR Brent OR OPEC", IN_EDITION),
    ("china", "China economy and markets", "China economy OR \"China stocks\"", IN_EDITION),
    ("global", "Global economy", "\"global economy\" OR recession OR inflation", IN_EDITION),
    ("trade", "Tariffs and trade", "tariffs OR \"trade deal\" India", IN_EDITION),
    ("us_tech", "US technology", "(Nvidia OR Apple OR Microsoft OR \"tech stocks\") " + _MARKET_TERMS + " -opinion -prediction", US_EDITION),
    ("us_banks", "US banks and finance", "(JPMorgan OR \"bank stocks\" OR \"Goldman Sachs\") " + _MARKET_TERMS + " -opinion -prediction", US_EDITION),
    ("us_energy", "US energy", "(Exxon OR Chevron OR \"energy stocks\") " + _MARKET_TERMS + " -opinion -prediction", US_EDITION),
    ("us_health", "US healthcare", "(\"Eli Lilly\" OR UnitedHealth OR \"healthcare stocks\") " + _MARKET_TERMS + " -opinion -prediction", US_EDITION),
    ("us_consumer", "US consumer", "(Amazon OR Walmart OR \"consumer stocks\") " + _MARKET_TERMS + " -opinion -prediction", US_EDITION),
    ("us_industrials", "US industrials", "(Boeing OR Caterpillar OR \"industrial stocks\") " + _MARKET_TERMS + " -opinion -prediction", US_EDITION),
    ("us_auto", "Electric vehicles and autos", "(Tesla OR \"electric vehicles\" OR \"auto stocks\") " + _MARKET_TERMS + " -opinion -prediction", US_EDITION),
    ("us_crypto", "Crypto", "Bitcoin OR crypto", US_EDITION),
)
