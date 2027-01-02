"""Live search audit of finlitventures.com (search growth, 12 Dec 2026): what Google and AI crawlers receive, page by page.

Run it after any redesign, new logo, page move or new page type, and once a month (docs/search-growth/PIPELINE.md, stage 0):

    .venv/bin/python scripts/seo_audit.py                       # the live site, report to stdout (Markdown)
    .venv/bin/python scripts/seo_audit.py --json out.json       # the raw findings too
    .venv/bin/python scripts/seo_audit.py --base http://localhost:8000 --sample 3 --at-once 4 --pause 0     # a local server: fast

Read-only and polite: GET only, one request at a time with a pause of 2 s after each. Most of the time goes into the links (1,458 on 23 Dec 2026), so
a run takes about 70 minutes (68 that evening, the live site at 0.4 to 1.0 s an answer nearly all the time).
On 23 Dec 2026 four at once slowed the live site to 6.6 s an answer within 49 seconds (workspace task #720): not on the live site. It checks:
- the site files (robots.txt, sitemap.xml, llms.txt, favicon.ico, security.txt, the web manifest and its icons) and the hosts (www, http, app.);
- for every page type (home, company, fund, glossary, tools, sectors, learn, news, legal...): the status, title, description, canonical, robots,
  H1, the crawler text (<main data-seo>), JSON-LD types and logos, the share image and the tab icons, the same HTML for Googlebot and GPTBot,
  advice words;
- every logo and share image named in the HTML: does it load, and is it the current logo pack (task #553) or the 28 Nov artwork;
- a sample of sitemap addresses per type and every internal link found: anything that does not answer 200 (a moved or removed page);
- 40 random company pages: how many carry the facts block (stage S3);
- made-up addresses under each kind of page: each must answer 404, not 200;
- six pages opened in Chrome, one after another, as Google does: the title and description after the page has drawn itself must still be the ones the
  server sent (until #2647, 25 Dec 2026, the site's own code replaced both on every public page, and Google showed the slogan as our title). A page that
  does not load or draw is "not checked", never passed. This part alone, in about a minute, for example after a deploy:

    .venv/bin/python scripts/seo_audit.py --drawn-only
"""
from __future__ import annotations

import argparse
import asyncio
import html
import json
import os
import random
import re
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlsplit

import httpx

UA = {"Googlebot": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
      "GPTBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.2; +https://openai.com/gptbot)"}
# Made-up addresses under each kind of page with a value in it: each must answer 404, never 200 (a "soft 404" Google treats as a thin duplicate).
# Made-up values of the right shape (task #662: an IPO is a number, a lesson a known word), so the server's lookup is what answers, not the address check.
FAKE = ["/stocks/ZZNOTREAL", "/funds/999999999", "/funds/zz-made-up", "/glossary/zz-not-a-term", "/sectors/zz-not-a-sector", "/etfs/ZZNOTREAL", "/superinvestors/zz-nobody",
        "/superinvestors/name/zz-nobody", "/ipo/zz-not-an-ipo", "/ipo/9999999", "/prism/ZZNOTREAL", "/timeline/ZZNOTREAL", "/learn/sectors/zz-not-a-doc",
        "/learn/fno-academy/zz-not-a-lesson", "/news/journal/zz-not-a-post", "/blog/zz-not-a-post", "/companies/zz", "/legal/zz-not-a-doc", "/zz-not-a-page"]
# One representative address per page type; the sitemap sample adds more of each.
PAGES = ["/", "/about", "/contact", "/plans", "/stocks/TCS", "/stocks/RELIANCE", "/stocks/HDFCBANK", "/companies", "/glossary",
         "/glossary/return-on-capital-employed-roce", "/funds", "/screener", "/compare", "/sectors", "/sector-rotation", "/results",
         "/ipo", "/macro", "/fii-dii", "/superinvestors", "/etfs", "/dcf-calculator", "/sip-calculator", "/xirr-calculator",
         "/sharpe-ratio-calculator", "/eps-calculator", "/calculators", "/learn", "/news", "/news/journal", "/blog", "/world/sources",
         "/world/methodology", "/methodology", "/legal/privacy", "/legal/terms", "/legal/disclosures", "/legal/cookies", "/legal/refunds", "/legal/disclaimer", "/status", "/research",
         "/sectors/rotation", "/sectors/finance", "/sectors/information-technology", "/etfs/NIFTYBEES", "/etfs/GOLDBEES", "/superinvestors/rekha-jhunjhunwala",
         "/superinvestors/radhakishan-damani", "/prism/TCS", "/timeline/TCS", "/discover/themes", "/learn/fno-academy", "/learn/fno-academy/delta",
         "/learn/fno-academy/payoff-diagram", "/ipo/1913", "/world/gauges", "/mcp", "/faq"]   # task #662: real investors (rakesh-jhunjhunwala is in no filing), an IPO, a lesson
# Opened in a browser too, one after another: the server's title and description against those the page shows once it has drawn itself.
DRAWN = ["/", "/stocks/TCS", "/funds/120586", "/about", "/glossary", "/learn"]
CHROMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")   # GitHub's ubuntu runner has the first one installed
# How Google's renderer names itself. "Googlebot" also keeps these visits out of the site's visitor figures (backend/finlit/visits.py BOT).
CHROME_UA = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Googlebot/2.1; +http://www.google.com/bot.html) Chrome/140.0.0.0 Safari/537.36"
CHROME_S = 90
BROKEN_H1 = ("This page did not finish loading", "Something went wrong on this page")   # frontend/src/components/ErrorBoundary.tsx
ADVICE = re.compile(r"\b(multibagger|top pick|undervalued|overvalued|target price|fair value|strong buy|must buy)\b", re.I)      # never allowed
VERBS = re.compile(r"\b(buy|sell|hold|accumulate|reduce your|avoid)\b", re.I)    # allowed only when they describe, never as advice: a person reads each one
# Advice words are fine inside the disclaimer and a few fixed phrases; the scan removes those first.
ADVICE_OK = re.compile(r"not a recommendation to buy, sell or hold[^.]*\.|buy, sell or hold any security|buy-back|buyback|sell-off|"
                       r"shareholding|holdings?\b|holders?\b|household|threshold|stakeholders?", re.I)
WHY_THIN = re.compile(r"No figures are shown for .{1,120}? yet: ([^<]{1,200}?\.)(?:<|\s|$)")   # the reason a company page without figures gives (seofacts.why_none)
OLD_LOGO_HINTS = ("og-finlit-1200x630", "finlit-ventures-logo", "finlit-ventures-pdf-logo")   # the 28 Nov 2026 walking-figure artwork
NEW_LOGO_HINTS = ("finlit-lockup", "finlit-mark", "icon-512", "favicon", "apple-touch-icon")    # the 6 Dec 2026 pack (task #553)
# Sentences a person has read (task #915, 22 Dec 2026) that say what a company, a bank or a fund does, never what a reader should do. Exact words, removed
# before the scan, so any other sentence with one of the verbs is still listed for a person to read.
READ_OK = re.compile("|".join(re.escape(x) for x in (
    "Can I still sell my gold fund of funds units?", "sells bonds to the RBI and agrees to buy them back", "which buy vehicles from makers and sell and service them",
    "covers the companies that design, build and sell finished vehicles in India", "Makers of the packs that hold food, medicines, cosmetics and goods")), re.I)
# Moved addresses whose new page is kept out of search on purpose, with the reason (the same list as tests/test_seo_pipeline.py).
MOVED_NOINDEX_OK = {"/sector-rotation": "Sector Rotation is for Gold members (decided 12 Dec 2026)"}


class Page(HTMLParser):
    """Collects what a crawler reads from one HTML page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.meta: Dict[str, str] = {}
        self.links: List[Dict[str, str]] = []      # <link ...>
        self.hrefs: List[str] = []                 # <a href> inside the crawler block
        self.all_hrefs: List[str] = []
        self.h1: List[str] = []
        self.ld: List[str] = []
        self.seo_text: List[str] = []
        self._in = {"title": False, "h1": False, "ld": False, "seo": 0}
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        if tag == "title":
            self._in["title"] = not self.title   # the page's own is the first; a drawn page's charts have titles too
        elif tag == "meta":
            key = a.get("name") or a.get("property")
            if key:
                self.meta[key.lower()] = a.get("content", "")
        elif tag == "link":
            self.links.append(a)
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._in["ld"] = True
            self.ld.append("")
        elif tag == "main" and "data-seo" in a:
            self._in["seo"] = 1
        elif self._in["seo"] and tag not in ("br", "img", "hr", "meta", "link", "input"):
            self._in["seo"] += 1
        if tag == "h1":
            self._in["h1"] = True
            self.h1.append("")
        if tag == "a" and a.get("href"):
            self.all_hrefs.append(a["href"])
            if self._in["seo"]:
                self.hrefs.append(a["href"])

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in["title"] = False
        elif tag == "script":
            self._in["ld"] = False
        elif tag == "h1":
            self._in["h1"] = False
        if self._in["seo"] and tag not in ("br", "img", "hr", "meta", "link", "input"):
            self._in["seo"] -= 1

    def handle_data(self, data: str) -> None:
        if self._in["title"]:
            self.title += data
        if self._in["ld"] and self.ld:
            self.ld[-1] += data
        if self._in["h1"] and self.h1:
            self.h1[-1] += data
        if self._in["seo"]:
            self.seo_text.append(data)


def ld_items(raw: List[str]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for s in raw:
        try:
            v = json.loads(s)
        except ValueError:
            out.append({"@type": "INVALID JSON"})
            continue
        stack = v if isinstance(v, list) else [v]
        for item in stack:
            if isinstance(item, dict):
                out.extend(item.get("@graph", [item]) if "@graph" in item else [item])
    return out


def logos_in(items: List[Dict[str, Any]]) -> List[str]:
    """Every logo or image URL named in the JSON-LD, however deep."""
    found: List[str] = []

    def walk(v: Any, key: str = "") -> None:
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, k)
        elif isinstance(v, list):
            for x in v:
                walk(x, key)
        elif isinstance(v, str) and key in ("logo", "image", "url") and re.search(r"\.(png|jpe?g|webp|svg|gif)(\?|$)", v, re.I):
            found.append(v)
    walk(items)
    return found


def one_line(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


async def chrome_dom(url: str) -> str:
    """The page's HTML after Chrome has loaded it and run its code. Raises RuntimeError with the reason when there is none."""
    exe = os.environ.get("CHROME") or next((x for x in map(shutil.which, CHROMES) if x), None)
    if not exe:
        raise RuntimeError("no Chrome on this machine")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:   # a first visit each time
        args = ["--headless", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}", f"--user-agent={CHROME_UA}", "--virtual-time-budget=15000", "--dump-dom", url]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            args.insert(0, "--no-sandbox")   # Chrome does not start as root otherwise
        p = await asyncio.create_subprocess_exec(exe, *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        try:
            out, _ = await asyncio.wait_for(p.communicate(), CHROME_S)
        except asyncio.TimeoutError:
            raise RuntimeError(f"not loaded within {CHROME_S} s") from None
        finally:
            if p.returncode is None:
                p.kill()
                await p.wait()
    if p.returncode != 0 or not out:
        raise RuntimeError(f"Chrome ended with code {p.returncode}")
    return out.decode("utf-8", "replace")


def undrawn(dom: str, g: Page) -> str:
    """Why this HTML is not a page the site has drawn ("" when it is): then its title is still the server's only because nothing ran."""
    if 'id="root"' not in dom:
        return "the page did not load"
    if g.seo_text:
        return "the page did not draw itself: it still shows the server's text"
    heads = [one_line(h) for h in g.h1 if one_line(h)]
    if not heads:
        return "the page did not finish drawing: no heading"
    return next((f'the page shows "{h}"' for h in heads if h in BROKEN_H1), "")


class Audit:
    def __init__(self, base: str, sample: int, seed: int, at_once: int = 1, pause: float = 2.0) -> None:
        self.base = base.rstrip("/")
        self.sample = sample
        self.rnd = random.Random(seed)
        self.sem = asyncio.Semaphore(at_once)
        self.pause = pause
        self.status_cache: Dict[str, Tuple[int, str]] = {}
        self.findings: Dict[str, Any] = {"base": self.base, "date": date.today().isoformat()}
        self.problems: List[Tuple[str, str, str]] = []   # (severity, area, text)

    def flag(self, sev: str, area: str, text: str) -> None:
        self.problems.append((sev, area, text))

    async def get(self, c: httpx.AsyncClient, url: str, ua: str = "Googlebot", follow: bool = False) -> httpx.Response:
        async with self.sem:
            for attempt in range(3):
                try:
                    r = await c.get(url, headers={"User-Agent": UA.get(ua, ua)}, follow_redirects=follow, timeout=30)
                    await asyncio.sleep(self.pause)   # inside the turn: the next request waits for it too
                    return r
                except httpx.HTTPError:
                    if attempt == 2:
                        raise
                    await asyncio.sleep(2 * (attempt + 1))
        raise RuntimeError("unreachable")

    async def status(self, c: httpx.AsyncClient, url: str) -> Tuple[int, str]:
        """Status of a URL without following redirects, with the redirect target (cached)."""
        if url not in self.status_cache:
            try:
                r = await self.get(c, url)
                self.status_cache[url] = (r.status_code, r.headers.get("location", ""))
            except Exception as e:  # noqa: BLE001 - an unreachable URL is itself a finding
                self.status_cache[url] = (0, type(e).__name__)
        return self.status_cache[url]

    async def site_files(self, c: httpx.AsyncClient) -> List[str]:
        f: Dict[str, Any] = {}
        r = await self.get(c, self.base + "/robots.txt")
        robots = r.text if r.status_code == 200 else ""
        f["robots"] = {"status": r.status_code, "sitemaps": re.findall(r"(?im)^sitemap:\s*(\S+)", robots),
                       "agents": re.findall(r"(?im)^user-agent:\s*(\S+)", robots), "disallow": sorted(set(re.findall(r"(?im)^disallow:\s*(\S*)", robots)))}
        if r.status_code != 200:
            self.flag("high", "robots", f"robots.txt answers {r.status_code}")
        for bot in ("GPTBot", "OAI-SearchBot", "PerplexityBot", "ClaudeBot", "Claude-SearchBot", "Claude-User", "Google-Extended"):
            if bot.lower() not in robots.lower():
                self.flag("low", "robots", f"{bot} is not named in robots.txt (it then follows the * group)")
        r = await self.get(c, self.base + "/sitemap.xml")
        text = r.text if r.status_code == 200 else ""
        parts: Dict[str, int] = {}
        if "<sitemapindex" in text:   # task #664 part 3: an index of one sitemap per page type; read each part
            body = []
            for part in [html.unescape(x) for x in re.findall(r"<loc>([^<]+)</loc>", text)]:
                rp = await self.get(c, part)
                parts[part] = rp.status_code
                if rp.status_code != 200:
                    self.flag("high", "sitemap", f"the sitemap part {part} answers {rp.status_code}")
                else:
                    body.append(rp.text)
            text = "\n".join(body)
        locs = [html.unescape(x) for x in re.findall(r"<loc>([^<]+)</loc>", text)]   # XML writes & as &amp; (task #665)
        mods = re.findall(r"<lastmod>([^<]+)</lastmod>", text)
        kinds: Dict[str, List[str]] = defaultdict(list)
        for u in locs:
            p = urlsplit(u).path.strip("/")
            head = p.split("/")[0] if p else "(home)"
            kinds[head if "/" in p else (head if head in ("stocks", "funds", "glossary") else "pages")].append(u)
        common = Counter(mods).most_common(3)
        f["sitemap"] = {"status": r.status_code, "urls": len(locs), "is_index": "<sitemapindex" in r.text, "parts": parts, "with_lastmod": len(mods),
                        "by_type": {k: len(v) for k, v in sorted(kinds.items())},
                        "lastmod_most_common": common, "hosts": sorted({urlsplit(u).netloc for u in locs})}
        if r.status_code != 200 or not locs:
            self.flag("high", "sitemap", f"sitemap.xml answers {r.status_code} with {len(locs)} addresses")
        # task #664's target: under a tenth of the lastmod dates on any one day (real last-change days spread; a stamp does not)
        f["sitemap"]["lastmod_top_share"] = round(common[0][1] / len(mods), 4) if mods else None
        if mods and common[0][1] / len(mods) > 0.1:
            self.flag("medium", "sitemap", f"{common[0][1]} of {len(mods)} lastmod dates are the same day ({common[0][0]}): more than a tenth, so perhaps a stamp rather than real last-change dates")
        if not f["sitemap"]["is_index"] and len(locs) > 5000:
            self.flag("low", "sitemap", f"one flat sitemap of {len(locs)} addresses (the plan: an index plus stocks/funds/glossary/pages children)")
        r = await self.get(c, self.base + "/llms.txt")
        f["llms"] = {"status": r.status_code, "chars": len(r.text)}
        for word in ("FinLit IQ", "Silver", "Basic plan", "Everything stays free", "Health Score"):   # the same list as tests/test_seo_pipeline.py RETIRED_WORDS
            if r.status_code == 200 and word.lower() in r.text.lower():
                self.flag("medium", "llms.txt", f"llms.txt still says \"{word}\" (retired or changed)")
        for path in ("/favicon.ico", "/.well-known/security.txt", "/manifest.webmanifest", "/apple-touch-icon.png", "/icon-512.png"):
            st, _ = await self.status(c, self.base + path)
            f.setdefault("files", {})[path] = st
            if st != 200:
                self.flag("medium", "files", f"{path} answers {st}")
        r = await self.get(c, self.base + "/manifest.webmanifest")
        if r.status_code == 200:
            try:
                for icon in r.json().get("icons", []):
                    st, _ = await self.status(c, urljoin(self.base + "/", icon["src"]))
                    if st != 200:
                        self.flag("medium", "manifest", f"manifest icon {icon['src']} answers {st}")
            except ValueError:
                self.flag("medium", "manifest", "manifest.webmanifest is not valid JSON")
        host = urlsplit(self.base).netloc
        if host == "finlitventures.com":
            for alt in ("https://www.finlitventures.com/", "http://finlitventures.com/", "https://app.finlitventures.com/"):
                st, loc = await self.status(c, alt)
                f.setdefault("hosts", {})[alt] = [st, loc]
                # every alternative host, the app host too since task #706 (18 Dec 2026), must answer a page with a permanent redirect to the main site
                if st not in (301, 308) or not str(loc or "").startswith("https://finlitventures.com/"):
                    self.flag("high", "hosts", f"{alt} answers {st} ({loc or 'no Location'}), not a permanent redirect to https://finlitventures.com/")
            # ...while the app host keeps answering /api itself: the browser extension may still call it there (task #706)
            st, loc = await self.status(c, "https://app.finlitventures.com/api/health")
            f["hosts"]["https://app.finlitventures.com/api/health"] = [st, loc]
            if st != 200:
                self.flag("high", "hosts", f"https://app.finlitventures.com/api/health answers {st} ({loc or 'no Location'}): the extension's API calls there break")
        self.findings["files"] = f
        return locs

    async def page(self, c: httpx.AsyncClient, path: str) -> Dict[str, Any]:
        url = self.base + path
        out: Dict[str, Any] = {"path": path}
        r = await self.get(c, url, "Googlebot")
        out["status"] = r.status_code
        if r.status_code in (301, 302, 307, 308):
            out["location"] = r.headers.get("location", "")
            return out
        g = Page()
        g.feed(r.text)
        r2 = await self.get(c, url, "GPTBot")
        out["same_for_bots"] = r.content == r2.content
        text = re.sub(r"\s+", " ", " ".join(g.seo_text)).strip()
        items = ld_items(g.ld)
        canon = next((l.get("href", "") for l in g.links if l.get("rel") == "canonical"), "")
        icons = [l.get("href", "") for l in g.links if "icon" in l.get("rel", "")]
        out.update({"title": g.title.strip(), "title_len": len(g.title.strip()), "description": g.meta.get("description", ""),
                    "canonical": canon, "robots": g.meta.get("robots", ""), "h1": [h.strip() for h in g.h1], "words": len(text.split()),
                    "seo_links": len(g.hrefs), "ld_types": sorted({str(i.get("@type")) for i in items}), "ld_images": sorted(set(logos_in(items))),
                    "og_image": g.meta.get("og:image", ""), "twitter_card": g.meta.get("twitter:card", ""), "icons": icons,
                    "internal_links": sorted({h for h in g.all_hrefs if h.startswith("/") and not h.startswith("//")})})
        clean = READ_OK.sub(" ", ADVICE_OK.sub(" ", text))
        out["advice_words"] = sorted({m.group(0).lower() for m in ADVICE.finditer(clean)})
        out["verbs"] = [clean[max(0, m.start() - 70):m.end() + 40].strip() for m in VERBS.finditer(clean)][:3]
        out["sentences"] = [x.strip() for x in re.split(r"(?<=[.!?:])\s+|\s{2,}", text) if x.strip()]
        return out

    def judge(self, p: Dict[str, Any]) -> None:
        path = p["path"]
        if p["status"] in (301, 302, 307, 308):
            return
        if p["status"] != 200:
            self.flag("high" if p["status"] >= 500 else "medium", "pages", f"{path} answers {p['status']}")
            return
        noindex = "noindex" in p["robots"]
        if not p["title"]:
            self.flag("high", "pages", f"{path}: no <title>")
        elif p["title_len"] > 70 and not noindex:
            self.flag("low", "pages", f"{path}: title is {p['title_len']} characters (Google shows about 60-70)")
        if not noindex:
            d = len(p["description"])
            if d == 0:
                self.flag("medium", "pages", f"{path}: no meta description")
            elif d > 170:
                self.flag("low", "pages", f"{path}: description is {d} characters (about 155 show)")
            if not p["canonical"]:
                self.flag("medium", "pages", f"{path}: no canonical link")
            elif p["canonical"].rstrip("/") != (self.base + path).rstrip("/"):
                self.flag("low", "pages", f"{path}: canonical points elsewhere ({p['canonical']})")
            if len(p["h1"]) != 1:
                self.flag("low", "pages", f"{path}: {len(p['h1'])} H1 headings")
            if p.get("own_words", p["words"]) < 120:
                self.flag("medium", "content", f"{path}: only {p.get('own_words', p['words'])} words of its own in the crawler text (the rest is the shared link block)")
        if not p["same_for_bots"]:
            self.flag("low", "pages", f"{path}: Googlebot and GPTBot got different HTML (could be a timestamp; check it is not cloaking)")
        if p["advice_words"]:
            self.flag("high", "compliance", f"{path}: advice words in crawler text: {', '.join(p['advice_words'])}")
        for v in p.get("verbs", []):
            self.flag("low", "compliance", f"{path}: read this wording (describe, never advise): \"…{v}…\"")
        if not p["og_image"] and not noindex:
            self.flag("medium", "pages", f"{path}: no og:image (share previews show no picture)")

    async def words(self, c: httpx.AsyncClient, path: str) -> Tuple[str, str]:
        """The title and description in the server's HTML."""
        r = await self.get(c, self.base + path)
        if r.status_code != 200:
            raise RuntimeError(f"the server answers {r.status_code}")
        g = Page()
        g.feed(r.text)
        return one_line(g.title), one_line(g.meta.get("description", ""))

    async def drawn(self, c: httpx.AsyncClient) -> None:
        """Google draws a page before it reads the title and description: what the site's own code leaves there against what the server sent."""
        rows: List[Dict[str, Any]] = []
        for path in DRAWN:   # one after another
            row: Dict[str, Any] = {"path": path}
            rows.append(row)
            try:
                sent = await self.words(c, path)
                async with self.sem:
                    dom = await chrome_dom(self.base + path)
                    await asyncio.sleep(self.pause)
                g = Page()
                g.feed(dom)
                if why := undrawn(dom, g):
                    raise RuntimeError(why)
                now = (one_line(g.title), one_line(g.meta.get("description", "")))
                if now != sent:
                    sent = await self.words(c, path)   # a figure in the text may have moved in between
            except Exception as e:  # noqa: BLE001 - one page that cannot be read never ends the audit, and never counts as passed
                row["not_checked"] = str(e) or type(e).__name__
                self.flag("medium", "drawn", f"{path}: title and description after drawing NOT CHECKED ({row['not_checked']})")
                continue
            for sev, what, a, b in (("high", "title", sent[0], now[0]), ("medium", "description", sent[1], now[1])):
                row[what] = {"server": a, "drawn": b, "same": a == b}
                if a != b:
                    self.flag(sev, "drawn", f'{path}: the {what} changes when the page draws itself. Server: "{a}". Drawn: "{b}"')
        self.findings["drawn"] = rows

    async def run_drawn(self) -> None:
        async with httpx.AsyncClient(http2=False, headers={"Accept": "text/html,application/xhtml+xml"}) as c:
            await self.drawn(c)

    async def run(self) -> None:
        async with httpx.AsyncClient(http2=False, headers={"Accept": "text/html,application/xhtml+xml"}) as c:
            locs = await self.site_files(c)
            by_type: Dict[str, List[str]] = defaultdict(list)
            for u in locs:
                p = urlsplit(u).path
                by_type[p.strip("/").split("/")[0] or "(home)"].append(p or "/")
            picks: List[str] = list(PAGES)
            for kind, paths in sorted(by_type.items()):
                picks += self.rnd.sample(paths, min(self.sample, len(paths)))
            picks = list(dict.fromkeys(picks))
            pages = await asyncio.gather(*(self.page(c, p) for p in picks))
            ok = [p for p in pages if p["status"] == 200]
            # The shared link block: sentences on more than a third of the pages. A page's own words are the rest.
            seen = Counter(x for p in ok for x in set(p.get("sentences", [])))
            for p in ok:
                p["own_words"] = sum(len(x.split()) for x in p.pop("sentences", []) if seen[x] <= max(2, len(ok) // 3))
            for p in pages:
                self.judge(p)
            # The same title on different indexable addresses: Google sees duplicates.
            titles: Dict[str, List[str]] = defaultdict(list)
            for p in ok:
                if "noindex" not in p["robots"]:
                    titles[p["title"]].append(p["path"])
            for t, ps in titles.items():
                if len(ps) > 1:
                    self.flag("high", "duplicates", f"{len(ps)} indexable pages share the title \"{t}\": {', '.join(ps)}")
            # Indexable pages that the sitemap leaves out.
            listed = {urlsplit(u).path for u in locs}
            for p in ok:
                if "noindex" not in p["robots"] and p["path"] not in listed and p["path"] != "/" and p["canonical"].rstrip("/") == (self.base + p["path"]).rstrip("/"):
                    self.flag("low", "sitemap", f"{p['path']} is indexable but not in the sitemap")
            # A permanent redirect must land on an indexable page.
            for p in pages:
                if p["status"] in (301, 308) and p.get("location"):
                    tgt = urljoin(self.base + "/", p["location"])
                    r = await self.get(c, tgt)
                    g = Page()
                    g.feed(r.text)
                    if r.status_code != 200 or ("noindex" in g.meta.get("robots", "") and p["path"] not in MOVED_NOINDEX_OK):
                        self.flag("medium", "moved", f"{p['path']} redirects to {p['location']}, which answers {r.status_code} {g.meta.get('robots', '')}".strip())
            # Made-up addresses must answer 404.
            for fake in FAKE:
                st, loc = await self.status(c, self.base + fake)
                self.findings.setdefault("fake", {})[fake] = st
                if st == 200:
                    self.flag("medium", "soft404", f"{fake} (made up) answers 200, not 404: every misspelt address becomes a duplicate page")
            # Old logo artwork, counted once per file.
            old: Dict[str, int] = Counter()
            for p in ok:
                for img in {p["og_image"], *p["ld_images"]}:
                    if any(h in img for h in OLD_LOGO_HINTS):
                        old[img.replace(self.base, "")] += 1
            for img, n in old.items():
                self.flag("high", "brand", f"{img} is the 28 Nov logo artwork (not the 6 Dec logo pack), used on {n} of {len(ok)} pages audited")
            self.findings["pages"] = pages
            await self.drawn(c)
            # Company pages with the facts block (stage S3): a random sample of 40 from the sitemap.
            stocks = self.rnd.sample(by_type.get("stocks", []), min(40, len(by_type.get("stocks", []))))
            got = await asyncio.gather(*(self.get(c, self.base + p) for p in stocks))
            thin = [p for p, r in zip(stocks, got) if r.status_code == 200 and "How healthy is" not in r.text]
            text = {p: r.text for p, r in zip(stocks, got)}
            why = {p: (m.group(1) if (m := WHY_THIN.search(html.unescape(text[p]))) else "no reason given") for p in thin}
            other = {p: r.status_code for p, r in zip(stocks, got) if r.status_code != 200}
            self.findings["company_facts"] = {"sampled": len(stocks), "with_facts": len(stocks) - len(thin) - len(other), "thin": thin, "why": why, "not_200": other,
                                              "symbols": [p.rsplit("/", 1)[-1] for p in stocks]}
            silent = [p for p, w in why.items() if w == "no reason given"]
            if silent:
                self.flag("medium", "content", f"{len(silent)} of the thin company pages do not say why they have no figures: {', '.join(p.rsplit('/', 1)[-1] for p in silent)}")
            if stocks and len(thin) > len(stocks) // 20:
                self.flag("high", "content", f"{len(stocks) - len(thin)} of {len(stocks)} random company pages carry the facts block; the rest are thin "
                          f"(for example {', '.join(t.rsplit('/', 1)[-1] for t in thin[:5])})")
            # Every image named as a share picture, JSON-LD logo or tab icon: does it load?
            imgs = sorted({urljoin(self.base + "/", u) for p in pages for u in [p.get("og_image", "")] + p.get("ld_images", []) + p.get("icons", []) if u})
            self.findings["images"] = {u.replace(self.base, ""): (await self.status(c, u))[0] for u in imgs}
            for u, st in self.findings["images"].items():
                if st != 200:
                    self.flag("high", "brand", f"image {u} answers {st} (named in the HTML)")
            # Internal links from the crawler HTML and a sitemap sample: anything not 200 is a moved or removed page.
            links = sorted({l.split("#")[0] for p in pages for l in p.get("internal_links", []) if l.split("#")[0]})
            sample = [urlsplit(u).path for kind, ps in by_type.items() for u in self.rnd.sample(ps, min(self.sample * 3, len(ps)))]
            check = sorted(set(links) | set(sample))
            res = await asyncio.gather(*(self.status(c, self.base + l) for l in check))
            bad = {l: s for l, s in zip(check, res) if s[0] != 200}
            self.findings["links_checked"] = len(check)
            self.findings["links_not_200"] = bad
            for l, (st, loc) in bad.items():
                where = "sitemap" if l in sample else "an internal link"
                if st in (301, 308):
                    self.flag("medium", "moved", f"{l} ({where}) answers {st} to {loc}: link to the new address directly")
                elif st in (302, 307):
                    self.flag("low", "moved", f"{l} ({where}) answers a temporary {st} to {loc}")
                else:
                    self.flag("high", "moved", f"{l} ({where}) answers {st}")

    def problem_lines(self) -> List[str]:
        order = {"high": 0, "medium": 1, "low": 2}
        return [f"- **{sev}** · {area} · {text}" for sev, area, text in dict.fromkeys(sorted(self.problems, key=lambda x: (order[x[0]], x[1], x[2])))]

    def drawn_lines(self) -> List[str]:
        out = ["## Title and description after the page has drawn itself", ""]
        for r in self.findings.get("drawn", []):
            says = f"**not checked** ({r['not_checked']})" if "not_checked" in r else "; ".join(f"{w} {'same' if r[w]['same'] else '**differs**'}" for w in ("title", "description"))
            out.append(f"- {r['path']}: {says}")
        return out

    def report_drawn(self) -> str:
        return "\n".join([f"# Titles after drawing: {self.base} ({self.findings['date']})", "", *self.drawn_lines(), "", "## Problems found", "", *(self.problem_lines() or ["None."])]) + "\n"

    def report(self) -> str:
        f = self.findings
        files = f["files"]
        lines = [f"# Live search audit: {f['base']} ({f['date']})", "",
                 f"- robots.txt {files['robots']['status']}; sitemaps listed: {', '.join(files['robots']['sitemaps']) or 'none'}",
                 f"- sitemap.xml {files['sitemap']['status']}: {files['sitemap']['urls']} addresses, index: {files['sitemap']['is_index']}, by type: {files['sitemap']['by_type']}",
                 f"- most common lastmod dates: {files['sitemap']['lastmod_most_common']}",
                 f"- llms.txt {files['llms']['status']} ({files['llms']['chars']} characters); files: {files.get('files')}",
                 f"- hosts: {files.get('hosts', {})}",
                 f"- pages audited: {len(f['pages'])}; links and sitemap addresses checked: {f['links_checked']}",
                 f"- company pages with the facts block: {f.get('company_facts', {}).get('with_facts')} of {f.get('company_facts', {}).get('sampled')} sampled",
                 *(f"  - {p.rsplit('/', 1)[-1]}: {w}" for p, w in f.get("company_facts", {}).get("why", {}).items()), "",
                 "## Problems found (most serious first)", ""]
        lines += self.problem_lines()
        lines += ["", *self.drawn_lines()]
        lines += ["", "## Pages", "", "| page | status | title chars | desc chars | H1 | words (own) | JSON-LD | share image |", "|---|---|---|---|---|---|---|---|"]
        for p in f["pages"]:
            if p["status"] != 200:
                lines.append(f"| {p['path']} | {p['status']} {p.get('location', '')} | | | | | | |")
                continue
            lines.append(f"| {p['path']} | 200{' noindex' if 'noindex' in p['robots'] else ''} | {p['title_len']} | {len(p['description'])} | {len(p['h1'])} | {p['words']} ({p.get('own_words', '')}) | "
                         f"{', '.join(p['ld_types'])} | {p['og_image'].replace(f['base'], '')} |")
        lines += ["", "## Images named in the HTML", ""] + [f"- {u}: {st}" for u, st in f["images"].items()]
        lines += ["", "## Made-up addresses (each should answer 404)", ""] + [f"- {u}: {st}" for u, st in f.get("fake", {}).items()]
        return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", default="https://finlitventures.com")
    ap.add_argument("--sample", type=int, default=2, help="sitemap addresses audited per page type (and 3x that checked for status)")
    ap.add_argument("--seed", type=int, default=12)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--at-once", type=int, default=1, help="requests at a time (default 1; 4 only for a local server)")
    ap.add_argument("--pause", type=float, default=2.0, help="seconds to wait after each request (default 2)")
    ap.add_argument("--drawn-only", action="store_true", help="only the six pages opened in Chrome (about a minute)")
    a = ap.parse_args()
    if a.at_once < 1 or a.pause < 0:
        ap.error("--at-once must be 1 or more, --pause 0 or more")
    audit = Audit(a.base, a.sample, a.seed, a.at_once, a.pause)
    asyncio.run(audit.run_drawn() if a.drawn_only else audit.run())
    sys.stdout.write(audit.report_drawn() if a.drawn_only else audit.report())
    if a.json:
        a.json.write_text(json.dumps({"findings": audit.findings, "problems": audit.problems}, indent=1, default=str))
    return 1 if any(s == "high" for s, _, _ in audit.problems) else 0


if __name__ == "__main__":
    sys.exit(main())
