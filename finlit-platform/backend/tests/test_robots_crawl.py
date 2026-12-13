"""Crawl waste (workspace task #681, from the founder's browser audits of 13 Dec 2026: Cloudflare P3 and Search Console P1).

robots.txt keeps crawlers off what has no search value: the update check (/version.json, 11,706 crawler requests in 7 days), tools that are never in
search (noindex), and parameter copies of /dcf-calculator (and the old /dcf) and /compare that carry a canonical to the bare page. Every page that may be in search stays open,
and the AI crawlers' group repeats the * group's rules, since a crawler named in a group follows only that group.
Rules are matched the way Google and Bing match them: the longest matching rule wins, Allow wins a tie, `*` is any text and `$` the end."""
import re
from pathlib import Path

from finlit import seo

ROBOTS = (Path(__file__).resolve().parents[2] / "frontend" / "public" / "robots.txt").read_text()


def groups(text: str) -> dict:
    """{user agent (lower case): [(rule, path)]}: consecutive User-agent lines share the rules that follow them."""
    out, agents, rules_started = {}, [], False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = (x.strip() for x in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if rules_started:
                agents, rules_started = [], False
            agents.append(value.lower())
            out.setdefault(value.lower(), [])
        elif key in ("allow", "disallow") and agents:
            rules_started = True
            for a in agents:
                out[a].append((key, value))
    return out


def allowed(rules: list, url: str) -> bool:
    best, verdict = -1, True
    for kind, path in rules:
        if not path:
            continue
        pattern = "^" + re.escape(path).replace(r"\*", ".*").replace(r"\$", "$")
        if re.match(pattern, url) and (len(path) > best or (len(path) == best and kind == "allow")):
            best, verdict = len(path), kind == "allow"
    return verdict


G = groups(ROBOTS)
STAR, AI = G["*"], G["gptbot"]

WASTE = ["/version.json", "/version.json?_=1797113761000", "/funds/compare?ids=120503,118989", "/funds/compare", "/etfs/compare?ids=NIFTYBEES,JUNIORBEES",
         "/etfs/compare-index-funds", "/research/stress-lab", "/research/stress-lab/KRBL", "/dcf-calculator?sym=TCS", "/dcf?sym=TCS", "/compare?c=TCS,INFY"]
OPEN = ["/", "/dcf-calculator", "/compare", "/stocks/TCS", "/stocks/544983", "/companies/f", "/funds", "/funds/120503", "/etfs", "/etfs/NIFTYBEES", "/glossary",
        "/glossary/price-to-earnings-ratio", "/sip-calculator", "/sectors", "/blog", "/about", "/screener", "/learn/economy/pmi", "/research",
        "/sitemap.xml", "/sitemaps/stocks.xml", "/sitemaps/pages.xml", "/llms.txt", "/brand/icon-512.png", "/assets/index-abc123.js"]


def test_crawlers_stay_off_the_update_check_and_the_pages_that_are_never_in_search():
    for url in WASTE:
        assert not allowed(STAR, url), url
        assert not allowed(AI, url), url


def test_every_page_that_may_be_in_search_stays_open_to_search_engines():
    public = ["/" + k for k in seo.PUBLIC if k and not seo.is_private(k)] + [href for _, href in seo.NAV]
    for url in OPEN + public:
        assert allowed(STAR, url), url
        if not url.startswith("/prism"):
            assert allowed(AI, url), url


def test_the_bare_tool_pages_stay_open_where_their_parameter_copies_are_closed():
    assert allowed(STAR, "/dcf-calculator") and allowed(STAR, "/compare") and allowed(STAR, "/compare-stocks-guide")
    assert not allowed(STAR, "/dcf-calculator?sym=RELIANCE&growth=12") and not allowed(STAR, "/compare?c=A,B,C")


def test_the_ai_crawlers_group_repeats_every_rule_of_the_star_group():
    missing = [rule for rule in STAR if rule[0] == "disallow" and rule not in AI and not rule[1].startswith("/api/")]
    assert missing == [], f"the AI crawlers' group does not repeat {missing}: a crawler named in a group ignores the * group"
    assert ("disallow", "/api/") in AI and ("disallow", "/prism") in AI and ("disallow", "/") not in AI
    for bot in ("gptbot", "oai-searchbot", "claudebot", "claude-searchbot", "perplexitybot", "applebot-extended", "google-extended"):
        assert G[bot] == AI, bot


def test_the_private_pages_are_closed_to_every_crawler():
    for url in ("/account", "/dashboard", "/console", "/admin", "/login", "/watchlist", "/holdings", "/alerts", "/api/scores", "/api/v1/scores"):
        assert not allowed(STAR, url), url
        assert not allowed(AI, url), url


def test_the_matcher_follows_the_longest_rule():
    rules = [("allow", "/"), ("disallow", "/a"), ("allow", "/a/b"), ("disallow", "/x*y$")]
    assert allowed(rules, "/") and not allowed(rules, "/a") and allowed(rules, "/a/b/c") and not allowed(rules, "/x1y") and allowed(rules, "/x1yz")
