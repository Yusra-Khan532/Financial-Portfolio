"""Task #665 (search stage S5, the tool template): the /calculators and /methodology hubs and the calculators' WebApplication data.

The hubs answered 404 in the live audit of 13 Dec 2026. Their lines live twice: frontend/src/content/hubs.ts (with lib/nav.ts's "calc" group) for
people, backend/finlit/seo_pages.py for crawlers; these tests keep the two equal and the links real."""
import json
import re
from datetime import date
from pathlib import Path

from finlit import seo, seo_pages
from test_seo import BASE

FRONT = Path(__file__).resolve().parents[2] / "frontend" / "src"


def _ts_string(s: str) -> str:
    return s.replace('\\"', '"')


def _calc_menu():
    src = (FRONT / "lib" / "nav.ts").read_text(encoding="utf-8")
    block = src[src.index('{ id: "calc"'):]
    block = block[:block.index("] },")]
    return [(m.group(1), m.group(2), m.group(3), "gold: true" in (m.group(4) or ""))
            for m in re.finditer(r'i\("(/[^"]+)", "([^"]+)", "([^"]+)", "[^"]+"(?:, \{([^}]*)\})?\)', block)]


def test_the_calculators_hub_is_the_menu_s_own_list_with_each_page_s_method():
    menu = _calc_menu()
    assert [(p, label, line, gold) for p, label, line, gold, _ in seo_pages.CALC_HUB] == menu
    assert "/xirr-calculator" not in [p for p, *_ in menu]          # task #484: off every menu, so off the hub too
    hubs = (FRONT / "content" / "hubs.ts").read_text(encoding="utf-8")
    block = hubs[hubs.index("CALC_METHOD"):hubs.index("};")]
    front = {p: _ts_string(t) for p, t in re.findall(r'"(/[^"]+)": "((?:[^"\\]|\\.)*)"', block)}
    assert front == {p: method for p, _, _, _, method in seo_pages.CALC_HUB}


def test_the_methodology_hub_lines_equal_the_page_s_and_every_link_opens():
    hubs = (FRONT / "content" / "hubs.ts").read_text(encoding="utf-8")
    groups = []
    for title, body in re.findall(r'\{ title: "([^"]+)", items: \[(.*?)\] \}', hubs, re.S):
        groups.append((title, tuple((p, n, _ts_string(l)) for p, n, l in re.findall(r'\{ to: "([^"]+)", name: "([^"]+)", line: "((?:[^"\\]|\\.)*)" \}', body))))
    assert tuple(groups) == seo_pages.METHOD_HUB
    note = re.search(r'export const PRISM_NOTE = "((?:[^"\\]|\\.)*)";', hubs).group(1)
    assert _ts_string(note) == seo_pages.PRISM_NOTE
    for _, items in seo_pages.METHOD_HUB:
        for path, _, _ in items:
            k = path.strip("/")
            assert k in seo.PUBLIC and seo.PUBLIC[k].index, path            # only indexed public pages, which every visitor can open


def test_both_hubs_are_routed_footed_and_in_the_sitemap():
    app = (FRONT / "App.tsx").read_text(encoding="utf-8")
    assert '<Route path="calculators" element={<CalculatorsHubPage />} />' in app and '<Route path="methodology" element={<MethodologyHubPage />} />' in app
    layout = (FRONT / "components" / "Layout.tsx").read_text(encoding="utf-8")
    assert '<Link to="/calculators">Calculators</Link>' in layout and '<Link to="/methodology">Methodology</Link>' in layout
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 13))
    for p in ("calculators", "methodology"):
        assert f"<loc>{BASE}/{p}</loc>" in xml, p
        assert seo.is_known(p) and len(seo.PUBLIC[p].title) <= 60 and len(seo.PUBLIC[p].description) <= 160


def test_the_hubs_give_crawlers_every_item_as_a_link_with_its_line():
    calc = seo.render_static(BASE, "calculators")
    assert calc.status == 200 and calc.robots == "index"
    for path, label, line, gold, method in seo_pages.CALC_HUB:
        assert f'<a href="{path}">' in calc.body and seo_pages._e(method) in calc.body, path
        assert (seo_pages.GOLD_TOOL in calc.body.split(f'<a href="{path}">', 1)[1].split("</li>", 1)[0]) == gold, path
    meth = seo.render_static(BASE, "methodology")
    assert meth.status == 200 and seo_pages._e(seo_pages.PRISM_NOTE) in meth.body
    for _, items in seo_pages.METHOD_HUB:
        for path, name, line in items:
            assert f'<a href="{path}">{seo_pages._e(name)}</a>: {seo_pages._e(line)}' in meth.body, path


def test_the_calculators_say_they_run_in_the_browser_and_only_the_free_ones_say_free():
    for p, free in seo.CALCULATORS.items():
        r = seo.render_static(BASE, p)
        blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.head, re.S)]
        assert [b["@type"] for b in blocks] == ["BreadcrumbList", "WebApplication"], p
        app = blocks[1]
        assert app["url"] == f"{BASE}/{p}" and app["name"] == seo.PUBLIC[p].h1 and app["applicationCategory"] == "FinanceApplication"
        assert app["isAccessibleForFree"] is free and ("offers" in app) == free, p
        assert "aggregateRating" not in app and "review" not in app          # FinLit collects no ratings; none is made up
    assert seo.CALCULATORS["dcf-calculator"] is False                                  # frontend/src/pages/Dcf.tsx: PageHeader plan="gold", the calculator in a Gold Gate
    free_pages = {"sip-calculator": "SipCalculator.tsx", "xirr-calculator": "XirrCalculator.tsx", "eps-calculator": "EpsCalculator.tsx",
                  "sharpe-ratio-calculator": "RiskRatioCalculators.tsx", "sortino-ratio-calculator": "RiskRatioCalculators.tsx"}
    for p, f in free_pages.items():
        assert seo.CALCULATORS[p] is True and 'plan="free"' in (FRONT / "pages" / f).read_text(encoding="utf-8"), p
    assert [b["@type"] for b in map(json.loads, re.findall(r'<script type="application/ld\+json">(.*?)</script>', seo.render_static(BASE, "screener").head, re.S))] == ["BreadcrumbList", "WebPage"]   # task #913: what the page is, never an app
