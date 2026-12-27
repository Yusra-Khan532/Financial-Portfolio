"""Task #784: the founder and the co-founders are the same people with the same titles on the About page, in its crawler text and in the organisation data."""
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
