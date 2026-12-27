"""The sector card's empty lines (the coordinator, 27 Dec 2026, from the local run of the owner's 35, row 07). In a risks or drivers section each
piece starts with the chunker's context line, "<report>, <section>: <heading>." (task #844: so a search knows which industry a risk is about),
and the card took that line as the point: "Risk (Execution and delivery): Aerospace & Defense, Risks and who is most exposed: Execution and
delivery." A point whose text is only its own heading or path never goes out: it takes the piece's first real sentence; with none, the point
is dropped; a section with nothing real left is not held, so the card names it as not held. Checked over every deep report in the repository:
before this, 227 of 268 reports gave such a point (1,873 of 7,766 points)."""
from __future__ import annotations

import glob
import json
import re

import pytest

from finlit.ask import cards, sectorcard as SC
from finlit.learn import chunker

AD = cards.Doc("AD", "Aerospace & Defense", "Aerospace & Defense", "/learn/sectors/capital-goods/aerospace-defense", "industry",
               cards.doc_keys("Aerospace & Defense"))


class Conn:
    def __init__(self, title, lead, pieces):
        self.title, self.lead, self.pieces = title, lead, pieces

    async def fetch(self, sql, *args):
        if "FROM doc_section" in sql:
            return [{"view": "full", "section_key": "risk", "title": self.title, "access": "free", "as_of": None, "answer_line": self.lead}]
        return [{"heading": h, "text": t, "table_rows": None, "as_of": None} for h, t in self.pieces]


T = "Risks and who is most exposed"


async def test_a_point_takes_its_first_real_sentence_after_the_context_line():
    got = await SC._section(Conn(T, "Order timing is the main risk.", [
        (T, "Order timing is the main risk."),
        ("Execution and delivery", f"Aerospace & Defense, {T}: Execution and delivery. Late deliveries move revenue to later years. More text."),
        ("Order timing and one buyer", f"Aerospace & Defense, {T}: Order timing and one buyer. The Ministry of Defence buys most of the output.")]),
        AD, "risk", ["free"])
    assert [t.split(" [")[0] for _h, t in got["items"]] == ["Late deliveries move revenue to later years.", "The Ministry of Defence buys most of the output."]


async def test_a_point_with_nothing_but_its_heading_is_dropped_and_an_empty_section_is_not_held():
    got = await SC._section(Conn(T, "Order timing is the main risk.", [
        (T, "Order timing is the main risk."),
        ("Execution and delivery", f"Aerospace & Defense, {T}: Execution and delivery."),
        ("Exports", "Exports.")]), AD, "risk", ["free"])
    assert got["items"] == [] and got["lead"].startswith("Order timing is the main risk.")
    empty = await SC._section(Conn(T, "", [("Execution and delivery", f"Aerospace & Defense, {T}: Execution and delivery.")]), AD, "risk", ["free"])
    assert empty is None                                     # nothing real to say: the card names the part as not held


class RepoConn:
    def __init__(self, doc, pcs):
        self.doc, self.pcs = doc, pcs

    async def fetch(self, sql, *args):
        key = args[1] if "FROM doc_section" in sql else args[2]
        sec = next((s for s in self.doc["sections"] if s["key"] == key), None)
        if sec is None:
            return []
        if "FROM doc_section" in sql:
            return [{"view": "full", "section_key": key, "title": sec["title"], "access": "free", "as_of": None, "answer_line": sec.get("lead") or ""}]
        return [{"heading": p["heading"], "text": p["text"], "table_rows": p["table_rows"], "as_of": None} for p in self.pcs if p["section_key"] == key]


def _norm(s):
    return " ".join(re.sub(r"[^a-z0-9& ]+", " ", (s or "").lower()).split())


async def test_over_every_deep_report_no_point_is_only_its_heading_or_path():
    files = sorted(glob.glob("finlit/learn/data/deep/*.json"))
    assert len(files) >= 250
    bad, points = [], 0
    for f in files:
        doc = json.load(open(f, encoding="utf-8"))
        pcs = chunker.pieces(doc, doc.get("as_of") or "2026-12-27")
        d = cards.Doc(doc["doc_id"], doc["title"], doc["title"], doc.get("path") or "/x", doc.get("level") or "industry", cards.doc_keys(doc["title"]))
        for key in dict.fromkeys([k for k, _rx in cards.TOPICS] + ["overview", "cos", "drivers", "risk", "policy", "watch"]):
            got = await SC._section(RepoConn(doc, pcs), d, key, ["free", "paid"])
            if not got:
                continue
            labels = {_norm(f"{doc['title']}, {got['title']}"), _norm(got["title"])}
            for h, line in got["items"]:
                points += 1
                t = _norm(line.split(" [FinLit Learn:")[0])
                labels_h = labels | {_norm(h), _norm(f"{doc['title']}, {got['title']}: {h}"), _norm(f"{got['title']}: {h}")}
                if not t or t in labels_h:
                    bad.append((doc["title"], key, h))
            lead = _norm(got["lead"].split(" [FinLit Learn:")[0])
            if got["lead"] and lead in labels:
                bad.append((doc["title"], key, "(lead)"))
    assert points > 3000 and bad == [], bad[:5]


async def test_a_point_that_repeats_the_lead_is_not_said_twice():
    got = await SC._section(Conn("Growth drivers", "", [
        ("Buying Indian", "Aerospace & Defense, Growth drivers: Buying Indian. Procurement from Indian makers drives the industry. More."),
        ("Exports", "Aerospace & Defense, Growth drivers: Exports. Exports have grown from a small base.")]), AD, "drivers", ["free"])
    assert got["lead"].startswith("Procurement from Indian makers drives the industry.")
    assert [t.split(" [")[0] for _h, t in got["items"]] == ["Exports have grown from a small base."]
