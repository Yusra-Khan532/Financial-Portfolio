"""Task #784: the founder and the co-founders are the same people with the same titles on the About page, in its crawler text and in the organisation data."""
import json
import re
from pathlib import Path

from finlit import seo, seo_pages

SITE = Path(__file__).resolve().parents[2] / "frontend/src/content/site.ts"


def _page():
    text = SITE.read_text(encoding="utf-8")
    block = text[text.index("export const COFOUNDERS"):]
    return re.findall(r'\{ name: "([^"]+)", role: "([^"]+)", background: "([^"]+)" \}', block[:block.index("];")])


def test_the_organisation_data_names_the_founder_first_then_the_five_cofounders_of_the_about_page():
    org = seo.organization("https://finlitventures.com")[0]
    people = [(p["name"], p["jobTitle"]) for p in org["founder"]]
    assert all(p["@type"] == "Person" for p in org["founder"]) and people[0] == ("Nishant Jain", "Founder")
    assert people[1:] == [(n, r) for n, r, _ in _page()] and len(people) == 6


def test_the_crawler_text_of_the_about_page_names_each_with_role_and_background():
    text = Path(seo_pages.__file__).read_text(encoding="utf-8")
    line = next(x for x in text.splitlines() if '("The co-founders"' in x)
    for name, role, background in _page():
        assert f"{name}: {role[0].lower()}{role[1:]} ({background})." in line
    assert [line.index(name) for name, _, _ in _page()] == sorted(line.index(name) for name, _, _ in _page())


def test_the_questions_are_the_same_for_people_crawlers_and_search_data_and_name_the_same_people():
    front = SITE.parent / "aboutQuestions.json"
    assert front.read_bytes() == (Path(seo_pages.__file__).parent / "about_questions.json").read_bytes()
    asked = {x["q"]: x["a"] for x in seo_pages.ASKED}
    assert asked["What is FinLit Ventures?"] == seo.ABOUT_FIRST and asked["Is FinLit Ventures connected with other companies called FinLit?"] == seo.DISAMBIGUATION
    who = asked["Who founded FinLit Ventures?"]
    names = ["Nishant Jain"] + [n for n, _, _ in _page()]
    assert all(n in who for n in names) and [who.index(n) for n in names] == sorted(who.index(n) for n in names)
    for n, role, _ in _page():
        title = re.sub(r" \([A-Z]+\)$", "", role.removeprefix("Co-founder").removeprefix(" and ").removeprefix(", "))
        assert f"{n} ({title})" in who
    page = seo.render_static("https://finlitventures.com", "about")
    data = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page.head, re.S)]
    faq = next(d for d in data if d["@type"] == "FAQPage")
    assert {q["name"]: q["acceptedAnswer"]["text"] for q in faq["mainEntity"]} == asked
    assert all(f"<h2>{seo._e(q)}</h2><p>{seo._e(a)}</p>" in page.body for q, a in asked.items())


def test_the_team_address_opens_the_about_page_and_is_not_in_the_sitemap():
    assert seo.redirect_for("/team") == "/about" and "team" not in seo.PUBLIC
