"""Task #665 (search stage S5, 13 Dec 2026 audit): an F&O Academy practice tool's crawler page said its one line, a link to its lesson and the lessons'
reminder, "This lesson is education only", under a tool. It now says what the tool takes and gives (the same words the app's tool page shows, copied
from frontend/src/content/academy by serverCopy662.test.ts), the lesson that explains it with that lesson's summary, and a reminder that names a tool."""
import html
import re

from finlit import seo

BASE = "https://finlitventures.com"
ADVICE = re.compile(r"\b(buy now|sell now|target|best|top pick|recommend\w*|should)\b", re.I)


def text(h: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"</?a\b[^>]*>", "", h))))


def test_each_tool_page_says_what_it_takes_and_gives_and_its_lesson():
    a = seo._data_file("fno_academy.json")
    assert len(a["tools"]) == 3
    for t in a["tools"]:
        r = seo.render_fno(BASE, t["id"])
        assert r is not None and r.status == 200 and r.robots == "index"
        body = text(r.body)
        assert t["about"] and all(p in body for p in t["about"]), t["id"]
        kind, ln = seo.fno_item(t["lesson"])
        assert kind == "lesson"
        m = ln["module"]
        assert f"Explained in lesson {m['n']}.{ln['index'] + 1}, {ln['title']}, in module {m['n']}, {m['title']}: {ln['summary']}" in body, t["id"]
        assert f'href="/learn/fno-academy/{ln["id"]}"' in r.body
        assert "This tool is education only, not investment advice." in body and "This lesson is education only" not in body, t["id"]
        assert r.body.index(t["about"][0].split(":")[0][:30]) < r.body.index('aria-label="Main pages"')
        assert not ADVICE.findall(" ".join(t["about"])), t["id"]


def test_a_lesson_keeps_its_own_reminder():
    a = seo._data_file("fno_academy.json")
    first = a["modules"][0]["lessons"][0]["id"]
    body = text(seo.render_fno(BASE, first).body)
    assert "This lesson is education only, not investment advice." in body and "This tool is" not in body
    assert a["toolRisk"].replace("This tool is", "This lesson is") == a["risk"]
