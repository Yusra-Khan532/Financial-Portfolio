"""The impact engine v2's rules and settings (Global Desk Part 15, docs/WORLD.md, task #643; D97 to D104). Read by world/classify.py (event
typing, linking, the importance gate) and world/impact_v2.py (the gated cards). Every threshold here is a recorded decision; change one only with
its decision row in docs/WORLD.md and the gold set's scores (tests/test_world_impact_v2.py).

Event typing by rules (D97). Each event type of Part 2's taxonomy (entity_data.EVENT_TYPES) that the desk sees often has phrase rules, applied to
the headline in lower case:
  sure   a phrase that names the event itself ("raises repo rate", "files draft papers for IPO"): the rules decide alone when exactly one type
         has a sure phrase (or one type outranks the others in PRECEDENCE) and the headline is not a preview
  cue    a phrase that suggests the type ("tariff", "acquire"): never decides alone; the story goes to the AI router's batched classification
A headline that previews, explains or asks (PREVIEW: "in focus", "ahead of", "how will", "explained") goes to the router whatever matched.
Routine reports (ROUTINE: a day's gold rate, the rupee's opening, a market's daily close) and non-market uses of market words (NOT_MARKET: a gold
medal, the monsoon session of Parliament, a box-office figure) are "none" by rules. A headline nothing matches is "none" by rules unless it names
a listed company or Part 10 tagged a driver on it, when the router reads it.
"""
from __future__ import annotations

import re
from typing import Dict, FrozenSet, List, Tuple

VERSION = "2026-12-10.1"            # the engine's version: a change here re-reads every story of the window (story_events.engine_version)

# ------------------------------------------------------------------------------------------------ the importance gate (D99)
RELEVANCE_MIN = 0.6                 # India relevance at or above this ...
REL_DRIVER = "score"                # ... from the story's strongest Part 10 driver score (0 to 1)
REL_INDIA_NAME = 0.7                # an Indian company, body, person, place or index kept (not the country alone)
REL_INDIA_COUNTRY = 0.6             # India itself named, or an Indian outlet with a driver below the score floor
SIGMA_GATE = 1.5                    # AND a factor the event moves moved by at least this many standard deviations on its last session ...
SIGMA_TOP = 2.0                     # ... (top tier from 2), or the type is a priority type, or a listed company is named
SIGMA_WINDOW = 250                  # the standard deviation of the factor's last 250 daily moves before the latest one
SIGMA_MIN_OBS = 60                  # fewer moves than this: no sigma (the factor's move reads "not measured")
SIGMA_STALE_DAYS = 5                # the factor's latest move must be this recent (calendar days) to count for a story
TOP_IMPORTANCE = 55.0               # top tier (human review before readers see the card): gated AND (desk importance >= 55, the desk's "High",
                                    # OR a factor move of SIGMA_TOP or more)

# ------------------------------------------------------------------------------------------------ spend (D102)
CAP_ENV = {"classify": "WORLD_V2_CLASSIFY_CAP", "impact_card": "WORLD_V2_CARD_CAP"}
DAILY_CAP = {"classify": 40, "impact_card": 60}     # calls a day (IST), under every provider's own free quota (Part 23 counts those)
RUN_CAP = {"classify": 2, "impact_card": 6}         # calls a run (the job runs every 30 minutes)
BATCH = 25                                          # stories a classify call
KILL_KEY = "world:v2:kill"                          # Console > Impact cards: the kill switch (no AI call while set)
SPEND_PREFIX = "world:v2:calls"                     # world:v2:calls:<task>:<IST date> counters, kept 3 days

# ------------------------------------------------------------------------------------------------ the job
WINDOW_H = 72                       # stories seen in the last 3 days
PER_RUN = 400                       # stories read a run at most
CARDS_PER_RUN = 6
FOLLOW_UP_H = 72                    # a story of the same type naming the same actor in the last 72 hours makes this one a follow-up
MAX_TRIES = 3                       # a story the router could not classify is tried again at most this many times, then kept rules-only
RUN_META = "world_classify_run"     # world_meta key: when the job last ran (the freshness lane world_events)

# ------------------------------------------------------------------------------------------------ the driver's factor (Part 14's series)
# A driver's own series in Part 14 (offload/factors.py FACTORS), as Part 9's driver card names it (channel_data.py "series"); OPEC reads Brent.
DRIVER_FACTOR: Dict[str, str] = {"crude-oil": "brent", "opec": "brent", "us-fed": "us2y", "us-yields": "us10y", "rupee": "usdinr",
                                 "broad-dollar": "dxy", "gold": "gold"}
# Whether a rise in the factor is the move the driver's rules read for ("When crude oil prices rise"; "When the rupee weakens": rupees per dollar up).
FACTOR_UP_IS_MOVE: Dict[str, bool] = {"brent": True, "us2y": True, "us10y": True, "usdinr": True, "dxy": True, "gold": True}
# Part 14's analog triggers by factor and direction (offload/analogs.py TRIGGERS)
TRIGGER_OF: Dict[Tuple[str, int], str] = {("brent", 1): "brent_up_5pct_week", ("brent", -1): "brent_down_5pct_week",
                                         ("us10y", 1): "us10y_up_25bp_week", ("us10y", -1): "us10y_down_25bp_week",
                                         ("usdinr", 1): "rupee_down_2pct_month", ("usdinr", -1): "rupee_up_2pct_month",
                                         ("dxy", 1): "dollar_up_2pct_month", ("dxy", -1): "dollar_down_2pct_month"}
# Part 14b's event kinds by event type (offload/analogs.py EVENT_KINDS)
EVENT_KIND_OF: Dict[str, str] = {"drug-regulator": "usfda", "regulator-action": "usfda", "tariff": "tariff", "guidance-change": "peer_guidance_cut"}

# Scheduled releases and meetings: the types whose date is known ahead (the calendar's kinds, Part 8)
SCHEDULED: FrozenSet[str] = frozenset({"cb-rate-decision", "cb-guidance", "inflation-data", "growth-data", "jobs-data", "pmi-data", "trade-data",
                                       "flows-data", "budget", "govt-borrowing", "inventory-data", "earnings", "opec-decision", "election",
                                       "index-change"})

# ------------------------------------------------------------------------------------------------ direction words (D100: the sign check)
UP = re.compile(r"\b(rise[sn]?|rising|rose|hikes?|hiked|raises?|raised|increases?|increased|up|jumps?|jumped|climbs?|climbed|surges?|surged|gains?|"
                r"gained|firms?|firmed|higher|highs?|soars?|soared|spikes?|spiked|tops?|crosses|above|extends? output cuts|output cuts?|tighten(s|ed)?|"
                r"weakens?|weakened|slides?|record low)\b")
DOWN = re.compile(r"\b(falls?|fell|falling|cuts?|lowers?|lowered|eases?|eased|drops?|dropped|slips?|slipped|slides?|slid|declines?|declined|"
                  r"plunges?|plunged|tumbles?|tumbled|sinks?|sank|lower|lows?|retreats?|retreated|below|raise oil output|output hike|strengthens?|"
                  r"strengthened|gains? against|recovers?)\b")
# Per driver: which words say the driver's own move (crude "rises"; the rupee "weakens"; the RBI "raises"). None: the headline's words cannot say.
MOVE_WORDS: Dict[str, Tuple[re.Pattern, re.Pattern]] = {
    "crude-oil": (re.compile(r"\b(rise[sn]?|rose|jumps?|jumped|climbs?|climbed|surges?|surged|gains?|gained|firms?|higher|above|spikes?|soars?|"
                             r"extends? output cuts|output cut|cuts output)\b"),
                  re.compile(r"\b(falls?|fell|drops?|slips?|slid|slides?|declines?|plunges?|tumbles?|lower|below|retreats?|raise oil output|"
                             r"raises? output|output hike|eases?)\b")),
    "opec": (re.compile(r"\b(output cuts?|cuts? output|extends? output cuts|surprises with output cut)\b"),
             re.compile(r"\b(raise oil output|raises? output|to raise output|output hike|increase output)\b")),
    "rupee": (re.compile(r"\b(rupee (falls?|fell|weakens?|weakened|slips?|slides?|drops?|declines?|hits record low)|record low)\b"),
              re.compile(r"\b(rupee (gains?|rises?|rose|firms?|strengthens?|recovers?|appreciates?|gets .{0,20}lift)|rupee defies)\b")),
    "rbi-policy": (re.compile(r"\b(hikes?|hiked|raises?|raised|increases?|increased|tighten\w*)\b"), re.compile(r"\b(cuts?|lowers?|lowered|eases?|eased|reduces?)\b")),
    "us-fed": (re.compile(r"\b(hikes?|hiked|raises?|raised|tighten\w*|no hurry to cut|fewer (fed )?cuts)\b"), re.compile(r"\b(cuts?|lowers?|eases?|eased)\b")),
    "us-yields": (re.compile(r"\byields? (rise|rises|rose|climb|climbs|jump|jumps|hits|surge)\b|\b(highest since)\b"), re.compile(r"\byields? (fall|falls|fell|drop|drops|slip|slips|ease|eases)\b")),
    "broad-dollar": (re.compile(r"\bdollar (index )?(rises?|firms?|gains?|jumps?|climbs?|stands tall|strengthens?|is back)\b|\bstrong dollar\b|\bmighty dollar\b|\bdollar firms\b"),
                     re.compile(r"\bdollar (index )?(slips?|falls?|weakens?|drops?|eases?)\b|\bthree-month low\b")),
    "gold": (re.compile(r"\b(gold|bullion)\b.{0,40}\b(rises?|rising|jumps?|climbs?|gains?|shines?|crosses|hits record|surges?)\b"),
             re.compile(r"\b(gold|bullion|yellow metal)\b.{0,40}\b(falls?|slips?|drops?|retreats?|declines?|eases?)\b")),
}

# ------------------------------------------------------------------------------------------------ the headline's own figure (magnitude)
FIGURE = re.compile(r"(?:(?:₹|rs\.?|us\$|\$)\s?[0-9][0-9,]*(?:\.[0-9]+)?(?:\s?(?:crore|cr|lakh crore|lakh|billion|bn|million|mn|trillion))?"
                    r"|[0-9][0-9,]*(?:\.[0-9]+)?\s?(?:bps|bp|basis points|per ?cent|%|paise))", re.I)

# ------------------------------------------------------------------------------------------------ the rules
# A headline that previews, explains, asks or reacts without naming the decision: the router reads it.
PREVIEW = re.compile(
    r"\b(in focus|ahead of|week ahead|what to watch|to watch|may stay|may help|may|might|could|seen (extending|as)|likely to|poised|outlook|"
    r"prediction|how .{0,40}will|will .{0,40}affect|explained|decoded|braces? for|to take cues|eyes?|debate|how far|in no hurry|"
    r"what (economists|analysts) said|here'?s what|calls? for|demanded|demands|seeks?|sought|urges?|fears?|risks?|concerns?|worries|weigh|"
    r"scrutiny|inside|is india ready|what'?s standing|less afraid|is back|stands tall|turn to)\b")

# Routine market reports and non-market uses of market words: "none" by rules.
ROUTINE = re.compile(
    r"(gold rates? (today|in india|live)|today'?s gold rate|gold rate today|gold, silver rates|rates live|check rates|"
    r"\b(opens?|open) (marginally )?(higher|lower|flat)\b|\bin early trade\b|currency check|\bweekly rupee-dollar parity\b|rupee report|"
    r"\brangebound\b|\bsideways\b|\bsnap .{0,20}losing streak\b|\bfutures (edge|fall|rise) (higher|lower)?\b|\bedge (higher|down|lower)\b|"
    r"\bsteady\b|\bmarkets wrap\b|\bshrug off\b(?!.{0,40}\b(hike|cut)\b))", re.I)
NOT_MARKET = re.compile(
    r"\b(wins? gold|gold medal|gold cup|asian games|olympics?|box office|khelo india|monsoon session|parliament session|shark attack|"
    r"firing squad|tunnel fire|mh370|remembered|obituary|dies|g20 snub|joins pmo|visits india|i do not recall|"
    r"political campaign|surfer|state media reports|survey of consumer finances|revised tentative schedule|project meridian)\b")

# (type, sure phrases, cue phrases). Phrases are regular expressions on the lower-cased headline. Order matters only through PRECEDENCE.
_CB = r"(rbi|fed|federal reserve|fomc|ecb|boe|bank of england|bank of canada|bank of japan|boj|reserve bank of australia|rba|central bank|pboc|snb|riksbank)"
RULES: Tuple[Tuple[str, Tuple[str, ...], Tuple[str, ...]], ...] = (
    ("cb-rate-decision",
     (_CB + r"('s)?\b.{0,40}\b(hikes?|raises?|raised|cuts?|lowers?|holds?|keeps?|leaves?)\b.{0,25}\b(rates?|repo( rate)?|policy rate|interest)\b",
      r"\b(hikes?|raises?|raised|cuts?|lowers?|holds?) (the )?(repo|policy|key|interest|bank) rates?\b", r"\bfomc statement\b",
      r"\bbank rate (increased|raised|cut|reduced|held)\b", r"\b[0-9.]+ ?bps?\b.{0,30}\b(rate )?(hike|cut)\b", r"\b(rate|repo rate) (hike|cut) (to|of)\b",
      r"\b(rbi|fed|federal reserve)'s\b.{0,30}\b(rate|repo|bps)\b.{0,20}\b(hike|cut|surprise|decision)\b",
      r"\bafter (the )?(rbi|fed)'s?\b.{0,25}\b(policy decision|rate decision|rate hike|rate cut|hike|cut)\b",
      r"\b(as|after) (the )?(rbi|fed|federal reserve|ecb) (raises|hikes|cuts|lowers)\b", r"\b(rbi|fed) rate (hike|cut)\b",
      r"\brate (hike|cut)\b.{0,30}\b(rbi|fed|federal reserve)\b", r"\boutsized rate hike\b", r"\brates? (to|at) [0-9.]+%"),
     (r"\brate (hike|cut|decision|call)\b", r"\bmonetary policy\b", r"\brepo\b")),
    ("cb-guidance",
     (r"\bminutes of the\b", r"\b(powell|lagarde|malhotra|governor|waller|bailey|ueda)\b.{0,30}\b(says?|said|backs?|sees?|watching)\b",
      r"\b(rbi|fed|ecb|imf|federal reserve)\b.{0,20}\b(raises?|cuts?|lowers?|revises?) .{0,25}\bforecasts?\b",
      r"\b(rbi|fed|ecb) (sees|says|watching|raises .{0,10}forecast|bulletin)\b", r"\brbi bulletin\b", r"\b(lane|vujčić|vujcic|schnabel|lagarde):"),
     (r"\bforward guidance\b", r"\bspeech\b")),
    ("cb-liquidity",
     (r"\b(variable rate repo|vrr|vrrr|omo|open market operations?|liquidity adjustment|laf)\b",), (r"\bliquidity\b",)),
    ("fx-intervention", (r"\b(intervenes?|intervention) in (the )?(currency|forex|fx)\b", r"\bcapital controls?\b"), (r"\bforex reserve rules\b",)),
    ("inflation-data",
     (r"\b(retail|consumer|wholesale|cpi|wpi|core|food|headline) inflation (eases?|rises?|rose|falls?|fell|at|to|steady|quickens?|slows?)\b",
      r"\b(cpi|wpi|pce) (rises?|rose|falls?|fell|up|down|at|eases?)\b", r"\binflation (eases?|rises?|rose|falls?|fell) to [0-9.]+%",
      r"\bsees? [0-9.]+% inflation\b", r"\bwitness deflation\b"),
     (r"\binflation\b", r"\bfood prices\b")),
    ("growth-data",
     (r"\bgdp (grows?|grew|growth|expands?|contracts?)\b.{0,20}\b[0-9.]+%", r"\beconomy (grew|grows|expanded|contracted|shrank)\b",
      r"\b(iip|industrial output|factory output) (growth )?(rises?|grows?|surges?|falls?|slows?)\b", r"\bgrowth (stalls|slows|picks up) in (the )?(first|second|third|fourth) quarter\b",
      r"\b(production|output) rises [0-9.]+%.{0,30}\bin (january|february|march|april|may|june|july|august|september|october|november|december)\b"),
     (r"\bgdp\b", r"\bgrowth forecast\b")),
    ("jobs-data", (r"\b(non-?farm )?payrolls (rose|fell|drop|rise|increase)\b", r"\bunemployment rate (rises|falls|at)\b"), (r"\bjobs report\b",)),
    ("pmi-data", (r"\bpmi (rises|falls|at|slips|climbs)\b",), (r"\bpmi\b", r"\bsurvey results\b")),
    ("trade-data",
     (r"\btrade deficit (widens|narrows|at)\b", r"\bcurrent account (deficit|surplus) (widens|narrows|at)\b", r"\bexports to .{0,20}\b(fall|rise|jump|drop)\b",
      r"\bimports (by|from|of) .{0,40}\b(jump|fall|rise|drop|were highest|highest since)\b", r"\b(overtakes?|overtook) .{0,30}\bimports\b",
      r"\bcrude oil imports from\b"),
     (r"\bimports\b", r"\bexports\b")),
    ("flows-data",
     (r"\b(fpis?|fiis?|foreign portfolio investors?)\b.{0,30}\b(pull out|pulled out|invest|invested|sell|sold|buy|bought|turn net (buyers|sellers)|net (buyers|sellers))\b",
      r"\b(forex|foreign exchange) reserves (fall|rise|rose|fell|drop|climb)\b"),
     (r"\bfpi\b", r"\bfii\b")),
    ("budget",
     (r"\bunion budget\b", r"\bfiscal deficit at\b", r"\binterim budget\b"), (r"\bbudget\b(?! airlines)",)),
    ("tax-change",
     (r"\b(gst council|gst) (cuts?|raises?|hikes?)\b", r"\b(export|import|customs|excise) duty on .{0,30}\b(hiked|cut|raised|lowered|slashed)\b",
      r"\b(cuts?|raises?|hikes?) (the )?(import|export|customs|excise) duty\b", r"\bduty .{0,20}\b(hiked|cut|raised)\b"),
     (r"\btax\b", r"\bduty\b")),
    ("govt-borrowing",
     (r"\bauction of (state )?government securities\b", r"\bauction of [0-9-, ]*day\b.{0,40}\btreasury bills\b", r"\bfloating rate bond\b",
      r"\bgovernment of india .{0,20}bond\b"), (r"\bborrowing\b", r"\bg-?secs?\b")),
    ("sovereign-rating", (r"\b(moody'?s|s&p|fitch)\b.{0,40}\b(upgrades?|downgrades?|affirms?)\b.{0,30}\b(sovereign|india|rating)\b",), ()),
    ("election", (r"\bwins? (a )?(third|second|fourth|fifth)? ?term\b", r"\belection results?\b", r"\bwins? .{0,15}election\b"), (r"\belection\b",)),
    ("policy-announcement",
     (r"\bgovernment extends .{0,30}\bscheme\b", r"\b(pli|production[- ]linked incentive) scheme\b"), (r"\bscheme\b", r"\bpolicy support\b")),
    ("tariff",
     (r"\b(imposes?|announces?|raises?|slaps?|hikes?) .{0,30}\btariffs? on\b", r"\b[0-9.]+% tariffs? on\b", r"\btariffs? on .{0,40}\bfrom (january|february|march|april|may|june|july|august|september|october|november|december)\b",
      r"\bproposed tariff action\b", r"\bnew u\.?s\.? tariffs\b", r"\badditional duties imposed\b"),
     (r"\btariffs?\b(?! hikes of)",)),
    ("tariff-relief", (r"\b(tariff|duty) (truce|exemption|cut|relief)\b", r"\b(exempts?|lifts?|suspends?|pauses?) .{0,20}\btariffs?\b"), ()),
    ("trade-remedy", (r"\b(safeguard|anti-dumping|countervailing) duty\b",), (r"\bdumping\b",)),
    ("export-curb",
     (r"\b(bans?|curbs?|restricts?|halts?) (the )?exports? of\b", r"\b(curbs?|bans?) .{0,20}\bexports\b", r"\bexport (ban|curbs?)\b", r"\bore export curbs\b",
      r"\bbans? [a-z]+ exports\b"), ()),
    ("trade-deal",
     (r"\btrade (pact|deal|agreement|talks)\b", r"\b(us|u\.s\.)-china (deal|board of trade)\b", r"\bboard of trade\b", r"\bfree trade agreement\b",
      r"\bdeal near\b"), (r"\btrade\b.{0,20}\b(discussions|talks)\b",)),
    ("carbon-border", (r"\bcarbon border\b", r"\bcbam\b"), ()),
    ("tech-export-control",
     (r"\b(chip|semiconductor) (curbs?|export controls?|export ban)\b", r"\bbanned nvidia chips\b", r"\bnvidia china chip sales\b",
      r"\bexport controls? on (chips|semiconductors|ai)\b"), (r"\bchip curbs\b",)),
    ("sanctions", (r"\b(imposes?|new|tightens?|expands?) .{0,15}\bsanctions on\b",), (r"\bsanctions\b",)),
    ("sanctions-eased", (r"\b(eases?|lifts?|relaxes?) .{0,15}\bsanctions\b",), ()),
    ("agreement", (r"\bconclude agreement\b", r"\bsigns? .{0,30}\b(agreement|pact|mou)\b", r"\bsupply deal\b"), (r"\bagreement\b", r"\bdeal with\b")),
    ("armed-conflict",
     (r"\b(war live|offensive|clashes|fighting|downed|shot down|friendly fire|fighter jet)\b",), (r"\bwar\b", r"\bconflict\b")),
    ("air-missile-strike",
     (r"\b(drone|missile|air|airstrike|air strike|overnight)\s?(strikes?|attacks?)\b", r"\b(strikes?|struck|hit) .{0,40}\b(nuclear sites|tower|skyscraper|refineries|power grid|power plant)\b",
      r"\bstrike killed\b", r"\bkilled in .{0,20}strike\b", r"\b(israel|us|russia|ukraine|houthis?|iran) (strikes?|launches)\b"),
     (r"\bstrikes?\b(?! by)",)),
    ("terror-attack", (r"\b(car bomb|suicide bomb|terror attack|ied|bombing)\b",), ()),
    ("ceasefire", (r"\b(ceasefire|truce|peace deal) (agreed|reached|holds|announced)\b", r"\bagree (to )?(a )?ceasefire\b"), (r"\bceasefire\b",)),
    ("military-posture", (r"\btroop build-?up\b", r"\bmilitary (alert|drills?)\b"), ()),
    ("shipping-attack",
     (r"\b(attacks?|strikes?) on (vessels|ships|tankers|shipping)\b", r"\bred sea attacks?\b", r"\bhouthi attacks? force ships\b", r"\battacks on vessels\b"),
     (r"\bred sea\b", r"\bhormuz\b")),
    ("protest", (r"\b(protests?|demonstrations?) (erupt|against|over)\b",), ()),
    ("opec-decision",
     (r"\bopec\+? (agrees?|extends?|cuts?|raises?|decides?|surprises?)\b", r"\bafter opec\+? (extends|cuts|surprises|agrees)\b", r"\bopec\+ surprises\b"), (r"\bopec\b",)),
    ("supply-disruption", (r"\b(outage|shutdown|force majeure|pipeline (leak|blast)|refinery fire)\b",), ()),
    ("inventory-data", (r"\b(inventories|stockpiles) (build|builds|draw|draws|rise|rises|fall|falls|end)\b", r"\bcrude stocks (build|draw)\b",
                        r"\binventories end\b"), (r"\binventor(y|ies)\b",)),
    ("fuel-price-change",
     (r"\b(lpg|cng|png|atf|petrol|diesel|fuel) prices? (hiked|cut|raised|reduced|slashed)\b", r"\b(cuts?|hikes?|raises?) (lpg|cng|png|atf|petrol|diesel) prices?\b",
      r"\b(cng|png) prices? hiked\b", r"\bcuts? cng price\b", r"\bcuts? (january|february|march|april|may|june|july|august|september|october|november|december) prices for\b"),
     (r"\bfuel prices?\b",)),
    ("weather-crop",
     (r"\b(forecasts?|predicts?) .{0,20}\bmonsoon\b", r"\b(kharif|rabi) sowing\b", r"\b(rain|rainfall) deficit\b", r"\boutput seen (down|up) .{0,20}\bmonsoon\b",
      r"\bweak monsoon\b"), (r"\bmonsoon\b(?! session)", r"\bcrop\b")),
    ("natural-disaster", (r"\b(earthquake|cyclone|tsunami|floods?|hurricane|typhoon) (hits?|kills?|strikes?)\b",), ()),
    ("health-emergency", (r"\b(virus scare|outbreak|pandemic|health advisory|epidemic)\b",), ()),
    ("cyberattack", (r"\b(cyberattack|cyber attack|ransomware|data breach|security (losses|breach))\b",), ()),
    ("regulator-rule",
     (r"\b(sebi|rbi|bis|irdai|pfrda|fsa|watchdogs?) (eases?|tightens?|unveils?|revises?|moves to ban|to set out|issues? (new )?(norms|rules|framework))\b",
      r"\breview of (the )?(threshold|framework)\b", r"\b(framework|norms|rules) (related to|for) .{0,40}\b(invits?|reits?|bonds?|issuance)\b",
      r"\bnew omnibus framework\b", r"\badvisory regarding\b", r"\bclosing auction rules\b", r"\blays out virtues of listing\b",
      r"\b(revises?|revised) .{0,30}\brules\b", r"\bbonds for banks to be costlier\b", r"\baccount aggregator expansion\b", r"\bto set out rules\b",
      r"\btightens? f&o rules\b"),
     (r"\brules?\b", r"\bnorms\b", r"\bframework\b", r"\bcircular\b")),
    ("regulator-action",
     (r"\b(initiates? prosecution|bars? .{0,20}entities|settlement order|exemption order|enforcement action|penalty on|freezes withdrawals|curbs on)\b",
      r"\b(sebi|rbi|federal reserve board) (bars|fines|penalises|penalizes|orders|curbs)\b", r"\bafter rbi curbs\b"),
     (r"\bprobe\b",)),
    ("drug-regulator",
     (r"\b(usfda|us fda|fda)\b.{0,40}\b(warning letter|form 483|observations|nod|approval|import alert|eir)\b",
      r"\b(warning letter|form 483|import alert)\b.{0,30}\b(usfda|us fda|fda)\b", r"\bgets? (usfda|us fda) (nod|approval)\b"), (r"\busfda\b",)),
    ("competition-ruling", (r"\b(cci|competition commission)\b.{0,30}\b(fines?|orders?|penalty)\b",), ()),
    ("earnings",
     (r"\bq[1-4] (net )?(profit|results|revenue|earnings)\b", r"\bbeats? q[1-4]\b", r"\bq[1-4] results miss\b", r"\bposts? (weak|strong|higher|lower) (quarter|profit)\b",
      r"\b(net )?profit (rises|falls|jumps|drops|up|down)\b", r"\bprofit jumps\b", r"\bsame-store sales\b", r"\bvolume growth slows\b",
      r"\brental income rises\b", r"\bposts higher profit\b"),
     (r"\bresults\b", r"\bearnings\b", r"\bprofit\b")),
    ("guidance-change", (r"\b(cuts?|raises?|lowers?) (its )?(revenue |full-year |annual )?(guidance|outlook)\b",), (r"\bguidance\b",)),
    ("merger-acquisition",
     (r"\b(to acquire|acquires?|to buy|buys?|completes? .{0,30}\bbuy|takeover|merger|share swap|leads? .{0,20}funding)\b",),
     (r"\bstake\b", r"\bdeal\b", r"\braises \$[0-9.]+ (billion|million)\b")),
    ("demerger", (r"\b(spin off|spin-off|demerge|demerger)\b",), ()),
    ("stake-sale", (r"\b(block deal|offer for sale|ofs|stake sale)\b",), ()),
    ("ipo-listing",
     (r"\bipos?\b.{0,30}\b(to open|opens?|to hit|price band|to launch|to raise)\b", r"\b(files?|filed) (draft papers|drhp)\b.{0,10}\b(for )?ipo\b",
      r"\bfiles? for ipo\b", r"\bnod for ipo\b", r"\bjump on debut\b", r"\bshares? .{0,15}\bdebut\b", r"\bto launch .{0,30}\bipo\b", r"\bipos? to hit\b"),
     (r"\bipo\b", r"\blisting\b")),
    ("capital-return", (r"\b(dividend|buyback|bonus issue) (of|announced|declared)\b",), ()),
    ("order-win",
     (r"\bwins? .{0,30}\b(project|order|contract)\b", r"\bsigns? ai cloud deal\b", r"\bbags? .{0,30}\b(order|contract)\b"), (r"\border\b",)),
    ("capex-plant",
     (r"\b(to spend|to invest|invest in) .{0,40}\b(data centres?|plant|mine|capacity)\b", r"\bto expand .{0,30}\bterminal\b", r"\bopens? .{0,20}\b(new screens|design centre|plant)\b",
      r"\bcommissions? .{0,30}\b(unit|plant)\b", r"\bstarts? .{0,30}\b(plant)\b", r"\bto make .{0,30}\bin (telangana|gujarat|tamil nadu|karnataka|maharashtra)\b",
      r"\braises capex\b", r"\bto invest in\b"),
     (r"\bcapex\b", r"\bplant\b")),
    ("management-change", (r"\b(appoints?|names?) .{0,20}\b(ceo|md|chairman|cfo)\b", r"\b(ceo|md|cfo) (resigns|steps down|quits)\b"), ()),
    ("credit-rating", (r"\b(crisil|icra|care ratings|india ratings)\b.{0,20}\b(upgrades?|downgrades?)\b",), ()),
    ("default-insolvency", (r"\b(defaults? on|insolvency|bankruptcy|nclt admits)\b",), ()),
    ("fraud-governance", (r"\b(fraud|forensic audit|whistleblower)\b",), (r"\binvestigates?\b",)),
    ("plant-incident", (r"\b(plant|factory|refinery) (fire|blast|explosion|shut)\b",), ()),
    ("labour-action", (r"\b(strike by|cuts? [0-9]+% of (its )?staff|layoffs?|lays? off)\b",), ()),
    ("product-launch-recall", (r"\brecalls? [0-9,]+\b", r"\blaunch(es)? new .{0,20}\b(api|product|model)\b"), (r"\blaunch(es)?\b",)),
    ("lawsuit", (r"\b(sues|lawsuit|files suit|court case)\b",), ()),
    ("index-change", (r"\b(index review|rebalancing|weight rises in|inclusion in .{0,20}index)\b",), ()),
    ("market-move",
     (r"\bhits? (a )?record( high| low)?\b", r"\b(highest|lowest) since\b", r"\b[0-9.]+-?(year|month|week) (high|low)\b", r"\bplunges? below\b",
      r"\b(cross|crosses|past|above) (rs\.? |₹|\$)?[0-9.,]+\b", r"\b(dives?|tumbles?|crashes?) [0-9,]+ points\b",
      r"\btumbles? [0-9.]+%", r"\bfor first time in [0-9]+ (yrs|years)\b", r"\bdouble in a month\b", r"\bfreight rates .{0,20}\bjump\b",
      r"\bclimbs above \$[0-9]+\b", r"\bjumps? [0-9.]+%\b"),
     (r"\bstocks? (fall|rise|slip|gain)\b",)),
)

# When two types have sure phrases, the earlier here wins (the event over the reaction or the market's move). A pair not listed: the router reads it.
PRECEDENCE: Tuple[str, ...] = (
    "cb-guidance", "cb-rate-decision", "opec-decision", "drug-regulator", "regulator-action", "export-curb", "tariff", "trade-remedy", "tech-export-control",
    "shipping-attack", "air-missile-strike", "terror-attack", "armed-conflict", "sanctions", "inflation-data", "growth-data", "flows-data",
    "trade-data", "inventory-data", "fuel-price-change", "tax-change", "budget", "ipo-listing", "earnings", "merger-acquisition", "capex-plant",
    "order-win", "regulator-rule",
)
# market-move is never ranked: with another type's phrase the router reads it (a move "despite" or "after" an event); alone it needs a market's
# name in the headline (a price, an index, a currency, a yield: MARKET_NOUN), else it is only a cue (an emissions record is not a market move).
MARKET_NOUN = re.compile(r"\b(prices?|copper|gold|silver|platinum|nickel|aluminium|zinc|index|indices|nifty|sensex|midcap|smallcap|stocks?|shares?|"
                         r"yields?|rupee|dollar|yuan|yen|euro|ringgit|real|bitcoin|oil|brent|crude|futures|freight|bonds?|treasur(y|ies))\b")

COMPILED: Tuple[Tuple[str, Tuple[re.Pattern, ...], Tuple[re.Pattern, ...]], ...] = tuple(
    (code, tuple(re.compile(p) for p in sure), tuple(re.compile(p) for p in cue)) for code, sure, cue in RULES)


def rule_types() -> List[str]:
    return [c for c, _, _ in RULES]
