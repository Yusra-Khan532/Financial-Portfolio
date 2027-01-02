"""Search growth M1 and M8 (docs/search-growth/PROGRESS.md): one clear identity in the home page's JSON-LD and the About page, the owner's facts of 27 Nov 2026
(founder Nishant Jain, founded December 2026, contact@finlitventures.com), and Claude's search crawlers under the same robots.txt rule as the other AI crawlers."""
import json
import re
from datetime import date
from pathlib import Path

from finlit import seo
from test_seo import BASE, INDEX

ROBOTS = (Path(__file__).resolve().parents[2] / "frontend" / "public" / "robots.txt").read_text()


def test_the_organization_says_what_finlit_is_the_same_way_everywhere():
    org, site = seo.organization(BASE, date(2026, 11, 27))
    assert org["name"] == "FinLit" and org["alternateName"] == site["alternateName"] == ["FinLit Ventures", "finlitventures"] and site["name"] == "FinLit"
    assert org["slogan"] == "Indian stock and mutual fund research platform" and org["description"].startswith("FinLit (finlitventures.com) is an Indian stock and mutual fund research platform.")
    assert org["areaServed"] == {"@type": "Country", "name": "India"} and org["founder"][0]["name"] == "Nishant Jain"
    assert org["contactPoint"]["email"] == "contact@finlitventures.com" and "gmail" not in json.dumps(org)
    # other profiles only once their links are confirmed: Instagram was confirmed by the team in task #549 (6 Dec 2026, the footer's Follow buttons),
    # X, YouTube and Crunchbase by the founder's P5 reports (13 Dec 2026, task #690); Wellfound by the P5-E report (18 Dec 2026, task #765)
    assert org["sameAs"] == ["https://www.linkedin.com/company/finlitventures/", "https://www.instagram.com/finlit.ventures/",
                             "https://x.com/FinLitVentures", "https://www.youtube.com/@FinlitVentures", "https://www.crunchbase.com/organization/finlit-ventures",
                             "https://wellfound.com/company/finlit-ventures"]
    assert not re.search(r"\b(best|top pick|buy|sell|multibagger)\b", json.dumps(org).lower())


def test_the_founding_date_never_shows_before_the_owner_s_december_2026():
    assert "foundingDate" not in seo.organization(BASE, date(2026, 11, 30))[0]
    assert seo.organization(BASE, date(2026, 12, 1))[0]["foundingDate"] == "2026-12"
    page = seo.inject(INDEX, seo.render_static(BASE, ""))
    blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]
    assert [b["@type"] for b in blocks] == ["Organization", "WebSite"] and blocks[0]["alternateName"] == ["FinLit Ventures", "finlitventures"]


def test_the_about_page_opens_with_what_finlit_is_for_readers_that_run_no_scripts():
    body = seo.render_static(BASE, "about").body
    first = re.search(r"<h1>.*?</h1><p>(.*?)</p>", body, re.S).group(1)
    assert "FinLit (finlitventures.com) is an Indian stock and mutual fund research platform." in first


def test_claude_s_search_crawlers_follow_the_same_rule_as_the_other_ai_crawlers():
    group = ROBOTS.split("User-agent: GPTBot", 1)[1].split("\n\n", 1)[0]
    agents = re.findall(r"^User-agent: (\S+)", "User-agent: GPTBot" + group, re.M)
    for bot in ("ClaudeBot", "Claude-SearchBot", "Claude-User", "PerplexityBot", "OAI-SearchBot"):
        assert bot in agents, bot
    rules = re.findall(r"^(Allow|Disallow): (\S+)", group, re.M)
    assert ("Disallow", "/api/") in rules and ("Disallow", "/prism") in rules and ("Disallow", "/") not in rules   # public pages stay open to them


# Task #686 (the AI answers panel, P9, 13 Dec 2026): Google's AI Overview and Gemini warned readers not to confuse FinLit with similarly named companies,
# and Gemini cited another FinLit's About page; llms.txt and the glossary page still said 450 terms while the glossary held 1,261.
LLMS = (Path(__file__).resolve().parents[2] / "frontend" / "public" / "llms.txt").read_text()


def test_the_site_says_which_site_is_finlit_ventures_the_same_way_in_the_json_ld_the_about_page_and_llms_txt():
    org = seo.organization(BASE, date(2026, 12, 13))[0]
    assert org["disambiguatingDescription"] == seo.DISAMBIGUATION and org["foundingLocation"] == {"@type": "Place", "name": "Jabalpur, India"}
    assert seo.DISAMBIGUATION.startswith("FinLit Ventures runs finlitventures.com,") and "not connected with other companies" in seo.DISAMBIGUATION
    about = seo.render_static(BASE, "about").body
    assert f"<p>{seo._e(seo.DISAMBIGUATION)}</p>" in about
    assert about.index("is an Indian stock and mutual fund research platform") < about.index("is not connected with other companies")   # what FinLit is, first
    assert seo.DISAMBIGUATION in " ".join(LLMS.split())
    assert seo.DISAMBIGUATION not in seo.render_static(BASE, "screener").body        # said on About, not on every page
    for words in (json.dumps(org).lower(), seo.DISAMBIGUATION.lower()):
        assert not re.search(r"\b(finology|finolity|scam|fake)\b", words)               # never a claim about anyone else


def test_the_glossary_count_comes_from_the_glossary_itself():
    n = len(seo.TERMS)
    about = f"{n // 100 * 100:,}+"
    pg = seo.PUBLIC["glossary"]
    assert pg.title == f"Investing Glossary: {about} Terms in Plain English | FinLit" and len(pg.title) <= 70
    assert pg.description.startswith(f"{about} investing and finance terms") and pg.intro.startswith(f"{n:,} investing terms")
    m = re.search(r"\[Glossary\]\(https://finlitventures.com/glossary\): ([\d,]+)\+ investing terms", LLMS)
    assert m and int(m.group(1).replace(",", "")) == n // 100 * 100, "llms.txt's glossary count is not the glossary's"
    assert not re.search(r"\b4[45]\d (investing )?terms\b", LLMS + pg.title + pg.description + pg.intro)


def test_llms_txt_names_the_same_profiles_as_the_organization_and_no_other():
    # task #690: one list (seo.PROFILES) for the JSON-LD; llms.txt's "Who FinLit is" must link exactly those, so the two never drift apart
    who = LLMS.split("## Who FinLit is", 1)[1].split("\n## ", 1)[0]
    assert re.findall(r"\]\((https://[^)]+)\)", who) == list(seo.PROFILES)
    assert seo.organization(BASE, date(2026, 12, 13))[0]["sameAs"] == list(seo.PROFILES)
    page = seo.inject(INDEX, seo.render_static(BASE, ""))
    org = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)][0]
    assert org["sameAs"] == list(seo.PROFILES)                                        # what the home page actually serves


def test_the_home_title_opens_with_the_company_name():
    """A search for the brand showed the home page under a slogan, with no company name in the title (the owner, 25 Dec 2026)."""
    t = seo.PUBLIC[""].title
    assert t.startswith("FinLit Ventures: ") and "Indian Stock" in t and len(t) <= 60
