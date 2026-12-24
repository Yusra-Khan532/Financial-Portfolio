"""Global Desk Part 15 (docs/WORLD.md, task #643; D97 to D104): the impact engine v2.

What must hold (the plan's proof of done, on Part 12's gold set, with recorded answers: no live model call in CI):
  * event-type accuracy at least 0.85 (gold.FLOORS holds 0.95, a little under the measured 0.977) and entity-link precision at least 0.95
    (FLOORS 0.97; measured 0.993), with non-candidate ids dropped, never kept;
  * zero uncited claims and zero linter escapes in 200 recorded cards, every planted fault caught (uncited lines, ids that were not offered,
    a sign against the rule, figures, advice words, causal and forecast words);
  * the sign check sends a card to "insufficient evidence"; tiers follow their written criteria; the gate's thresholds are the recorded ones;
  * the spend guard: day and run caps, the kill switch, Redis down = no AI call (fail closed);
  * impact_cards is an audit table (content never changes; a waiting card is approved or rejected once, a rejection needs its reason);
  * the route: behind world_desk like every world route (403 desk_closed), v2 trimmed by plan (Free: the sector part; Equity plans: + company
    rows; Gold and Platinum: + evidence detail), and the v1 card exactly as before when there is no v2 card;
  * the review queue and the kill switch in Console (administrators only, audited);
  * the job is declared, bounded and light (registry, LIMIT_POLICY, JOBS.md, freshness lane world_events).
Every story here is dated in April 2033, far from every other test's rows; no test reaches the network or the clock."""
import gzip
import json
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit.ai import providers, validators
from finlit.ai.router import AI_LABEL, Result, facts_only
from finlit.auth import crypto
from finlit.auth.service import Ctx
from finlit.jobs import registry
from finlit.wording import problems as wording
from finlit.world import api as wapi
from finlit.world import channels as C
from finlit.world import channels_api as CA
from finlit.world import classify as K
from finlit.world import classify_data as CD
from finlit.world import entities as E
from finlit.world import gold
from finlit.world import impact as I
from finlit.world import impact_v2 as V2
from finlit.world import impact_v2_api as VA
from finlit.world import matcher as M
from finlit.world import register, wire
from finlit.world.offload import factors as F
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

FIX = Path(__file__).parent / "fixtures"
CARDS = FIX / "world" / "impact_v2" / "cards.json.gz"
NOW = datetime(2033, 4, 12, 6, 0, tzinfo=timezone.utc)


# ------------------------------------------------------------------------------------------------ the gold set (no database)
@pytest.fixture(scope="module")
def offline():
    b = E.build(json.loads(gzip.open(FIX / "finedge" / "stock_symbols.json.gz").read()))
    return M.Dictionary(b.aliases, b.entities), I.tagger_from(b.entities)


def test_every_gold_story_has_an_event_type_label():
    labels = K.gold_labels()
    assert sorted(labels) == sorted(s.id for s in gold.load())
    assert all(v == "none" or v in K.TYPES for v in labels.values())
    assert sum(1 for v in labels.values() if v != "none") >= 150          # most of the set reports an event


@pytest.mark.asyncio
async def test_event_types_and_links_on_the_gold_set(offline):
    d, tagger = offline
    res = await K.score_gold(gold.load(), d, tagger=tagger)
    ev, lk = res["events"], res["links"]
    print("\nPart 15 gold set:", json.dumps({"events": ev, "links": lk, "dropped": res["dropped"], "calls": res["calls"]}))
    assert ev["n"] == 300 and ev["accuracy"] >= 0.85 and lk["precision"] >= 0.95            # the plan's proof of done
    assert ev["accuracy"] >= gold.FLOORS["events"]["accuracy"] and lk["precision"] >= gold.FLOORS["links"]["precision"]
    if gold.MEASURED["events"]["n"] == ev["n"] and CD.VERSION == "2026-12-10.1":            # the record is current while the engine is
        assert ev["correct"] == gold.MEASURED["events"]["correct"] and lk["fp"] == gold.MEASURED["links"]["fp"]
        assert ev["byRules"]["n"] == gold.MEASURED["events"]["byRules"] and ev["byRouter"]["n"] == gold.MEASURED["events"]["byRouter"]
    assert res["calls"] == -(-ev["byRouter"]["n"] // CD.BATCH)                                # batched: 25 stories a call
    assert res["dropped"] == 4                                                                # the 4 ids that were not offered
    for m in res["misses"]:
        assert not set(m["falseLinks"]) & {"co:KOTAKBANK", "co:IRFC", "co:ATHERENERG", "cmd:aluminium-x"}


def test_the_rules_never_link_an_amount_or_a_medal(offline):
    d, _ = offline
    for title, gone in (("HealthQuad leads ₹105-cr funding in PathnSitu Biotechnologies", "cur:INR"),
                        ("Indian shooter wins gold at Asian Games", "cmd:gold"), ("Gold Cup final: India to face Japan on Sunday", "cmd:gold"),
                        ("Oil Firm With Indian Roots Is Quietly Building A Nigerian Empire", "cmd:crude")):
        m = d.match(title)
        kept, dropped = K.keep_links(m.links, title)
        assert gone not in kept, title
    kept, _ = K.keep_links(d.match("Rupee gains 14 paise to 92.89 against US dollar").links, "Rupee gains 14 paise to 92.89 against US dollar")
    assert "cur:INR" in kept                                                                  # the word "rupee" is the currency


@pytest.mark.asyncio
async def test_the_rules_carry_on_when_the_router_cannot_be_asked(offline):
    d, tagger = offline
    from finlit.world.impact import Report
    items = []
    for s in gold.load():
        m = d.match(s.title)
        tags = tagger.tags([Report(title=s.title, india=s.india_outlet, source_id=s.source_id, entities=tuple(sorted(m.entity_ids)))], show_min=0.0)
        items.append(K.Item(s.id, s.title, m, (), s.india_outlet, max((t[1] for t in tags), default=0.0)))
    events, st = await K.classify_items(items, None, {})
    assert st["calls"] == 0 and st["rulesOnly"] == gold.MEASURED["events"]["byRouter"] and st["rules"] == gold.MEASURED["events"]["byRules"]
    labels = K.gold_labels()
    acc = sum(1 for e in events if labels[e.id] == e.type) / len(events)
    print(f"\nrules alone (router down): accuracy {acc:.3f}")
    assert acc >= 0.8 and all(e.method in ("rules", "rules-only") for e in events)


def test_a_type_outside_the_taxonomy_fails_the_schema_and_a_non_candidate_id_is_dropped(offline):
    d, _ = offline
    it = K.Item("s1", "Sun Pharma's Halol plant gets warning letter from USFDA", d.match("Sun Pharma's Halol plant gets warning letter from USFDA"))
    bad = json.dumps({"stories": [{"id": "s1", "type": "price-target", "entities": [], "confidence": "high"}]})
    assert any("not one of" in p for p in validators.check(bad, K.spec()).problems)
    good = json.dumps({"stories": [{"id": "s1", "type": "drug-regulator", "entities": ["co:SUNPHARMA", "co:RELIANCE"], "confidence": "high"},
                                   {"id": "s9", "type": "none", "entities": [], "confidence": "low"}]})
    ch = validators.check(good, K.spec())
    assert ch.problems == []
    out, n = K.read_answer(ch.data, [it])
    assert out["s1"]["entities"] == ["co:SUNPHARMA"] and out["s1"]["dropped"] == ["co:RELIANCE"] and n == 1 and "s9" not in out
    p = K.prompt_for([it], {"co:SUNPHARMA": "Sun Pharmaceutical Industries"})
    assert "id s1:" in p.user and "co:SUNPHARMA (Sun Pharmaceutical Industries)" in p.user and len(K.prompt_hash(p)) == 16


def test_rules_type_cases():
    assert K.rules_type("RBI Hikes Repo Rate to 6.00% as India Battles Broad-Based Inflation Pressures").type == "cb-rate-decision"
    r = K.rules_type("How Fed rate hike will affect Indian stock market? Impact on Sensex, Nifty decoded here")
    assert not r.decided and r.preview                                                        # an explainer: the router reads it
    assert K.rules_type("Indian shooter wins gold at Asian Games").type == "none"
    assert K.rules_type("Today's Gold Rate in India December 6: Gold prices steady").type == "none"
    assert K.rules_type("Greenhouse gas emissions hit record, UN says").decided is False      # a record that is not a market's
    assert K.rules_type("Ola Electric shares fall as market share drops", company=True).decided is False
    assert K.rules_type("Local cricket club elects a new captain").type == "none"


# ------------------------------------------------------------------------------------------------ the fields and the gate (no database)
def test_the_gate_uses_the_recorded_thresholds():
    assert (CD.RELEVANCE_MIN, CD.SIGMA_GATE, CD.SIGMA_TOP, CD.TOP_IMPORTANCE) == (0.6, 1.5, 2.0, 55.0)
    g = K.gate("cb-rate-decision", 0.9, None, False, 40)
    assert g.gated and not g.top and "priority event type" in g.reasons
    assert not K.gate("earnings", 0.9, 1.2, False, 40).gated                                  # not priority, small move, no company
    assert K.gate("earnings", 0.9, 1.6, False, 40).gated                                      # a 1.5-sigma move opens the gate
    assert K.gate("earnings", 0.9, None, True, 40).gated                                      # a listed company named
    assert not K.gate("cb-rate-decision", 0.5, 3.0, True, 90).gated                           # India relevance first
    assert K.gate("tariff", 0.7, -2.4, False, 20).top and K.gate("tariff", 0.7, None, False, 60).top
    # task #646 (D109): a story the desk's market gate drops gets no card, whatever else it has; None (no desk reading) changes nothing
    off = K.gate("cb-rate-decision", 0.9, 3.0, True, 90, {"kept": False, "reasonLabel": "Routine government notice"})
    assert not off.gated and not off.top and off.reasons[0] == "not on the desk: Routine government notice"
    assert K.gate("cb-rate-decision", 0.9, None, False, 60, {"kept": True}).top and K.gate("cb-rate-decision", 0.9, None, False, 60, None).top


def test_relevance_and_split():
    ents = {"co:TCS": {"kind": "company", "country": "IN"}, "cty:IN": {"kind": "country"}, "cb:FED": {"kind": "central_bank", "country": "US"},
            "cmd:crude": {"kind": "commodity"}}
    assert K.relevance(["co:TCS"], ents, 0.0) == (True, 0.7)
    assert K.relevance(["cty:IN"], ents, 0.0) == (True, 0.6)
    assert K.relevance(["cb:FED"], ents, 0.0) == (False, 0.0)
    assert K.relevance(["cb:FED"], ents, 0.85) == (True, 0.85)
    kinds = {k: v["kind"] for k, v in ents.items()}
    assert K.split_entities(["co:TCS", "cty:IN", "cb:FED", "cmd:crude"], kinds) == (["co:TCS", "cb:FED"], ["cty:IN"], ["cmd:crude"])
    assert K.factors_for(["crude-oil", "opec", "rupee", "monsoon"]) == ["brent", "usdinr"]
    assert K.figure("Banks raise repo linked lending rates by 50 bps after RBI's December rate hike") == "50 bps"
    assert K.figure("FPIs pull out ₹12,000 crore from Indian equities") == "₹12,000 crore"
    assert K.direction("Rupee falls 3 paise to close at 93", "rupee") == 1 and K.direction("Rupee gains 14 paise", "rupee") == -1
    assert K.direction("OPEC+ agrees to raise oil output from January", "crude-oil") == -1
    assert K.direction("Bank stocks gain as RBI cuts rates", "rbi-policy") == -1 and K.direction("Nothing here", "rbi-policy") == 0


def test_sigma_move():
    start = date(2032, 1, 1)
    pts = [[start + timedelta(days=i), 100.0 * (1.001 if i % 2 else 0.999) ** (i % 7)] for i in range(300)]
    pts.append([start + timedelta(days=300), pts[-1][1] * 1.08])                              # a large last move
    m = K.sigma_move(pts, "logret", start + timedelta(days=301))
    assert m and m["level"] == "large" and m["z"] > 2 and m["n"] == CD.SIGMA_WINDOW
    assert K.sigma_move(pts, "logret", start + timedelta(days=320)) is None                   # stale
    assert K.sigma_move(pts[:40], "logret", start + timedelta(days=41)) is None               # too short
    # the job reads its points through offload.tasks.known_series, which gives ISO date strings (factors.known): the same answer, no TypeError
    # (the first live runs on 11 Dec 2026 failed with "unsupported operand type(s) for -: 'datetime.date' and 'str'")
    known = F.known(pts, start + timedelta(days=301), 1)
    assert isinstance(known[-1][0], str)
    assert K.sigma_move(known, "logret", start + timedelta(days=301)) == m
    assert K.sigma_move(known, "logret", start + timedelta(days=320)) is None


# ------------------------------------------------------------------------------------------------ spend (no database)
class FakeRedis:
    def __init__(self, broken=False):
        self.d, self.broken = {}, broken

    def _chk(self):
        if self.broken:
            raise ConnectionError("redis down")

    async def get(self, k):
        self._chk()
        return self.d.get(k)

    async def set(self, k, v, ex=None):
        self._chk()
        self.d[k] = v

    async def delete(self, k):
        self._chk()
        self.d.pop(k, None)

    async def incr(self, k):
        self._chk()
        self.d[k] = int(self.d.get(k) or 0) + 1
        return self.d[k]

    async def decr(self, k):
        self._chk()
        self.d[k] = int(self.d.get(k) or 0) - 1
        return self.d[k]

    async def expire(self, k, s):
        self._chk()


@pytest.mark.asyncio
async def test_the_spend_guard():
    r = FakeRedis()
    s = K.Spend(r, NOW, env={})
    assert s.caps == {"classify": 40, "impact_card": 60}
    for _ in range(CD.RUN_CAP["classify"]):
        assert (await s.take("classify"))[0]
    ok, why = await s.take("classify")
    assert not ok and "this run's" in why                                                     # the run cap
    s2 = K.Spend(r, NOW, env={"WORLD_V2_CLASSIFY_CAP": "3"})
    assert (await s2.take("classify"))[0]
    ok, why = await s2.take("classify")
    assert not ok and "today's 3 classify calls" in why and r.d[s2.key("classify")] == 3      # the day cap (IST), not overshot
    assert s.key("classify").endswith("2033-04-12")
    await K.set_kill(r, True)
    ok, why = await K.Spend(r, NOW).take("impact_card")
    assert not ok and "kill switch" in why
    await K.set_kill(r, False)
    assert (await K.Spend(r, NOW).take("impact_card"))[0]
    ok, why = await K.Spend(FakeRedis(broken=True), NOW).take("impact_card")
    assert not ok and "Redis" in why                                                          # fail closed
    assert not (await K.Spend(None, NOW).take("classify"))[0]
    used = await K.Spend(r, NOW).used()
    assert used["used"]["classify"] == 3 and used["used"]["impact_card"] == 1 and used["killed"] is None


# ------------------------------------------------------------------------------------------------ the 200 recorded cards (no database)
def replay_card(case, ev):
    """The router's handling of the recorded answers: each checked with the same spec; a failure goes to the next answer (the next provider),
    a second failure to the facts-only result."""
    problems = []
    for n, a in enumerate(case["answers"][:2]):
        ch = validators.check(a, V2.spec(ev))
        if not ch.problems:
            return Result(task=V2.TASK, ok=True, facts_only=False, label=AI_LABEL, data=ch.data, text=a, provider=f"stand-in-{n + 1}",
                          tokens={"calls": n + 1})
        problems += ch.problems
    return facts_only(V2.TASK, {}, [], problems)


@pytest.fixture(scope="module")
def cards():
    doc = json.loads(gzip.open(CARDS).read())
    out = []
    for c in doc["cases"]:
        ev = V2.Evidence.from_json(c["evidence"])
        res = replay_card(c, ev)
        out.append((c, ev, V2.decide(c["story"], c["event"], ev, res, c["move"], c["event"]["top_tier"])))
    return out


def test_two_hundred_cards_zero_uncited_claims(cards):
    assert len(cards) == 200
    shown = [(c, ev, o) for c, ev, o in cards if o.status in ("published", "review")]
    assert len(shown) >= 150
    claims = 0
    for c, ev, o in shown:
        ids = set(ev.ids())
        for s in o.output["sectors"]:
            claims += 1
            assert s["id"] in s["cites"] and set(s["cites"]) <= ids, c["case"]
            assert all(x["id"] in s["cites"] or x["id"] in ev.rules[s["id"]]["stats"] for x in [*s["stats"]])
        for x in o.output["companies"]:
            claims += 1
            assert x["id"] in x["cites"] and x["rule"] in x["cites"] and set(x["cites"]) <= ids, c["case"]
        used = {i for s in o.output["sectors"] for i in s["cites"]} | {i for x in o.output["companies"] for i in x["cites"]}
        assert {e["id"] for e in o.output["evidence"]} == used                                # the evidence list is what the claims cite
    print(f"\n200 cards: {len(shown)} shown, {claims} claims, every one cited")


def test_two_hundred_cards_zero_linter_escapes(cards):
    escapes = 0
    for c, ev, o in cards:
        if o.status not in ("published", "review"):
            continue
        assert o.lint["ok"] and o.lint["problems"] == []
        texts = V2.strings(o.output)
        escapes += sum(1 for t in texts if wording(t))
        ai = [s["text"] for s in o.output["sectors"]] + [x["text"] for x in o.output["companies"]]
        escapes += sum(1 for t in ai if V2.CAUSAL.search(t) or V2.has_figure(t, V2.names_of(ev)))
    assert escapes == 0


def test_every_planted_fault_is_caught(cards):
    by = {}
    for c, ev, o in cards:
        by.setdefault(c["planted"]["fault"], []).append((c, ev, o))
    assert sum(len(v) for v in by.values()) == 200 and len(by) == 10
    assert all(o.status == "insufficient" and "sign" in o.reason for _, _, o in by["wrong_sign"])
    assert all(o.status == "insufficient" and "uncited" in o.reason for _, _, o in by["all_uncited"])
    assert all(o.status == "insufficient" and "facts only" in o.reason for _, _, o in by["figure_twice"])
    for c, ev, o in by["uncited_line"]:
        first = json.loads(c["answers"][0])["sectors"][0]["rule"]
        assert first not in [s["id"] for s in o.output.get("sectors", [])] and o.counts["uncited"] >= 1
    for c, ev, o in by["unknown_id"]:
        assert o.status in ("published", "review") and all("S99" not in s["cites"] for s in o.output["sectors"]) and o.counts["unknownIds"] == 1
    for c, ev, o in by["causal"]:
        assert o.counts["causal"] == 1 and all("will" not in s["text"] for s in o.output.get("sectors", []))
    for c, ev, o in by["figure"] + by["advice_retry"]:
        assert o.status in ("published", "review")                                            # the next provider's clean answer
    for c, ev, o in by["company_uncited"]:
        assert o.output.get("companies", []) == [] or all(x["rule"] in x["cites"] for x in o.output["companies"])
    for c, ev, o in by["clean"]:
        assert o.status in ("published", "review") and o.counts["kept"] == o.counts["lines"]
    assert all(o.status == ("review" if c["event"]["top_tier"] else "published") for c, _, o in by["clean"])


def test_every_figure_on_a_card_comes_from_finlit(cards):
    for c, ev, o in cards:
        if o.status not in ("published", "review"):
            continue
        lines = " ".join(i["line"] for i in ev.items) + " " + json.dumps(c["event"]) + " " + " ".join(V2.names_of(ev))
        for s in o.output["sectors"]:
            assert not V2.has_figure(s["text"], V2.names_of(ev))
            for st in s["stats"]:
                assert st["line"] in lines


def test_tiers_follow_their_criteria():
    rule = {"strength": "strong", "strengthLabel": "Direct link"}
    beta = {"kind": "beta", "status": "ok", "beta": -0.3, "t": -2.5, "signStability": 1.0}
    assert V2.tier_of(rule, [beta], False, "headwind")[0] == "high"
    assert V2.tier_of(rule, [{**beta, "signStability": 0.6}], False, "headwind")[0] == "medium"
    assert V2.tier_of(rule, [beta], False, "tailwind")[0] == "low"                            # a figure against the rule never helps
    assert V2.tier_of({"strength": "moderate"}, [beta], False, "headwind")[0] == "medium"
    assert V2.tier_of(rule, [{"kind": "analog", "status": "ok", "n": 9, "median": -0.4}], False, "headwind")[0] == "medium"
    assert V2.tier_of(rule, [{"kind": "analog", "status": "n_too_small", "n": 5, "median": None}], False, "headwind")[0] == "low"
    assert V2.tier_of(rule, [], True, "headwind")[0] == "medium"
    assert V2.tier_of(rule, [beta], True, "mixed")[0] == "medium"
    assert [k for k, _ in V2.CRITERIA] == ["high", "medium", "low"]
    assert V2.expected_effect("headwind", -1) == "tailwind" and V2.expected_effect("mixed", -1) == "mixed" and V2.expected_effect("tailwind", 0) == "tailwind"


def test_every_line_of_the_engine_passes_the_wording_check():
    texts = [V2.DISCLAIMER, V2.INSUFFICIENT, V2.INSUFFICIENT_WHY, V2.LABEL_REVIEWED, V2.LABEL_NOT_REVIEWED, *V2.CAVEATS, *[c for _, c in V2.CRITERIA],
             *V2.TIER_LABEL.values(), *VA.STATUS_LABEL.values()]   # the prompts name the banned words on purpose; they are never shown
    assert [t for t in texts if wording(t)] == []
    assert V2.DISCLAIMER.endswith("not investment advice.") and V2.LABEL_REVIEWED == "AI-assisted · reviewed"


def test_plan_placement():
    card = {"state": "card", "sectors": [{"id": "R1", "stats": [{"id": "S1"}], "cites": ["R1", "S1"]}],
            "companies": [{"id": "X1", "cites": ["X1", "R1"]}], "evidence": [{"id": "R1"}, {"id": "S1"}, {"id": "X1"}]}
    free = V2.for_plan(card, "free")
    assert free["companies"] == [] and free["evidence"] == [] and free["sectors"][0]["stats"] == []
    assert free["locked"] == {"companies": {"count": 1, "plans": "equity"}, "evidence": {"count": 3, "plans": "gold"}}
    eq = V2.for_plan(card, "equity")
    assert eq["companies"] and eq["companies"][0]["cites"] == [] and eq["evidence"] == [] and eq["locked"] == {"evidence": {"count": 3, "plans": "gold"}}
    for lv in ("gold", "admin"):
        g = V2.for_plan(card, lv)
        assert g["evidence"] and g["sectors"][0]["stats"] and g["locked"] == {}
    assert V2.for_plan({"state": "insufficient"}, "free") == {"state": "insufficient"}
    mk = lambda key, role="member": Ctx(user_id="u1", role=role, plan_key=key)   # noqa: E731
    assert V2.plan_level(None) == "free" and V2.plan_level(Ctx()) == "free"
    assert [V2.plan_level(mk(k)) for k in ("free", "mfetf", "equity", "combined", "gold", "platinum")] == \
        ["free", "free", "equity", "equity", "gold", "gold"]
    assert V2.plan_level(mk("free", "admin")) == "admin"


def test_reader_view():
    row = {"id": 5, "status": "published", "output": {"state": "card"}, "created_at": NOW, "reviewed_at": None}
    assert V2.reader_view(row)["label"] == "AI-assisted · not reviewed"
    assert V2.reader_view({**row, "status": "approved", "reviewed_at": NOW})["label"] == "AI-assisted · reviewed"
    for st in ("review", "rejected", "lint_failed"):
        assert V2.reader_view({**row, "status": st}) is None                                  # the v1 card alone
    assert V2.reader_view({**row, "status": "insufficient", "output": {"state": "insufficient"}})["state"] == "insufficient"
    assert V2.reader_view(None) is None
    assert V2.due(None, "tariff", 1, NOW)
    last = {"engine_version": V2.ENGINE, "event_type": "tariff", "story_version": 1, "created_at": NOW}
    assert not V2.due(last, "tariff", 1, NOW) and not V2.due(last, "tariff", 2, NOW + timedelta(hours=2))
    assert V2.due(last, "tariff", 2, NOW + timedelta(hours=13)) and V2.due(last, "sanctions", 1, NOW)


def test_the_router_serves_both_tasks():
    assert {"classify", "impact_card"} <= set(providers.TASKS)
    assert providers.priorities({"priorities": {"card": 2}}) == {"card": 2, "impact_card": 2}
    assert providers.priorities({"priorities": {"card": 2, "impact_card": 5}})["impact_card"] == 5


def test_the_job_is_declared_bounded_and_light():
    job = registry.by_name({})["world-classify"]
    assert job.args[0] == "refresh-world-classify" and job.interval_min == 30 and job.weight_mb == 210 and job.cls == "light"   # #899: declared at the gate's measured figure (tests/fixtures/jobs_weights_899.json)
    assert job.max_runtime_min - float(job.args[job.args.index("--max-minutes") + 1]) >= 3
    assert registry.LIMIT_POLICY["world-classify"].startswith("deadline:") and "world_events" in job.owns
    doc = (Path(__file__).parents[2] / "docs" / "JOBS.md").read_text(encoding="utf-8")
    assert sum(1 for line in doc.splitlines() if line.startswith("| world-classify (")) == 1
    from finlit.jobs import freshness
    assert any(x.key == "world_events" and x.fact == "world_classify_run" for x in freshness.WORLD_LANES)
    worker = (Path(__file__).parents[1] / "finlit" / "worker.py").read_text(encoding="utf-8")
    assert 'args.cmd == "refresh-world-classify"' in worker and 'args.cmd == "world-classify-record"' in worker


# ------------------------------------------------------------------------------------------------ the database
ENTS = [("cmd:crude", "commodity", "Crude oil"), ("cty:IN", "country", "India")]
STORIES = {
    "opec": [(60, "et-markets", "The Economic Times", "Brent crude jumps 4% as OPEC+ extends output cuts", "media", ("cmd:crude",), "IN"),
             (50, "eia-today-in-energy", None, "U.S. crude oil inventories fell last week", "official", (), "US")],
    "palm": [(55, "mint-markets", "Mint", "Malaysian crude palm oil futures rise on strong export demand", "media", (), "IN")],
    "none": [(40, "bbc-world", "BBC News", "Local cricket club elects a new captain", "media", (), None)],
}


async def _clean(store):
    async with store.pool.acquire() as conn:
        ids = [r["id"] for r in await conn.fetch("SELECT id FROM news_stories WHERE first_seen BETWEEN '2033-04-01' AND '2033-04-30'")]
        if ids:
            await conn.execute("ALTER TABLE impact_cards DISABLE TRIGGER impact_cards_audit")
            await conn.execute("DELETE FROM impact_cards WHERE story_id = ANY($1::bigint[])", ids)
            await conn.execute("ALTER TABLE impact_cards ENABLE TRIGGER impact_cards_audit")
        await conn.execute("DELETE FROM news_items WHERE published_at BETWEEN '2033-04-01' AND '2033-04-30'")
        await conn.execute("DELETE FROM news_stories WHERE first_seen BETWEEN '2033-04-01' AND '2033-04-30'")
        await conn.execute("DELETE FROM world_classify_runs WHERE run_at BETWEEN '2033-04-01' AND '2033-04-30'")
    try:
        await store.redis.delete(CD.KILL_KEY)
        for task in CD.DAILY_CAP:
            await store.redis.delete(K.Spend(store.redis, NOW).key(task))
    except Exception:
        pass


async def _seed(store):
    await register.sync(store.pool)
    await E.sync_seed(store.pool)
    out = {}
    async with store.pool.acquire() as conn:
        await conn.executemany("INSERT INTO entities (id, kind, name, source) VALUES ($1, $2, $3, 'test') ON CONFLICT (id) DO NOTHING", ENTS)
        for key, rows in STORIES.items():
            items = []
            for mins, sid, outlet, title, kind, names, country in rows:
                at = NOW - timedelta(minutes=mins)
                url = f"https://example.org/t643-{key}-{mins}"
                iid = await conn.fetchval(
                    "INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, fetched_at, language, kind, "
                    "tip_flag, outlet, country, extra) VALUES ($1, $2, $3, $3, $4, $5, $6, $6, 'en', $7, false, $8, $9, '{}'::jsonb) RETURNING id",
                    sid, wire.digest(url), url, title, wire.simhash(title), at, kind, outlet, country)
                await conn.executemany("INSERT INTO news_item_entities (item_id, entity_id, method, confidence) VALUES ($1, $2, 'exact', 1)",
                                       [(iid, e) for e in names])
                items.append((iid, at))
            sid_ = await conn.fetchval("INSERT INTO news_stories (title, first_seen, last_seen, lead_item, outlets, status, entities) VALUES ($1, $2, $3, "
                                       "$4, $5, 'open', $6) RETURNING id", rows[0][3], min(a for _, a in items), max(a for _, a in items), items[0][0],
                                       len(items), sorted({e for r in rows for e in r[5]}))
            await conn.execute("UPDATE news_items SET story_id = $1 WHERE id = ANY($2::bigint[])", sid_, [i for i, _ in items])
            out[key] = sid_
    return out


def fake_ask(calls):
    """A stand-in provider for the job: classify answers "none" with an id that was not offered; impact cards cite every rule with its effect."""
    async def ask(task, prompt, sp):
        calls.append(task)
        if task == "classify":
            ids = re.findall(r"^id (\S+):", prompt.user, re.M)
            text = json.dumps({"stories": [{"id": i, "type": "none", "entities": ["co:NOTOFFERED"], "confidence": "low"} for i in ids]})
        else:
            sectors = []
            for rid, eff in re.findall(r"^(R\d+) \(Channel rule\):.*effect for this move: (\w+);", prompt.user, re.M):
                sectors.append({"rule": rid, "effect": eff, "text": "This event reaches the sector through the channel FinLit's rule describes.",
                                "cites": [rid]})
            text = json.dumps({"sectors": sectors[:V2.MAX_RULES], "companies": []})
        ch = validators.check(text, sp)
        assert ch.problems == [], ch.problems
        return Result(task=task, ok=True, facts_only=False, label=AI_LABEL, data=ch.data, text=text, provider="stand-in", tokens={"calls": 1})
    return ask


@pytest.mark.asyncio
async def test_the_job_types_gates_and_writes_cards(store):  # noqa: F811
    await _clean(store)
    await C.sync_seed(store.pool)
    ids = await _seed(store)
    calls = []
    # a Brent series up to the day before (its publication lag is a day), read through offload.tasks.known_series exactly as on the server:
    # the factor move must come out (the first live runs failed on the ISO dates that series gives)
    brent = F.FACTORS["brent"].ref
    start = NOW.date() - timedelta(days=300)
    pts = [(start + timedelta(days=i), 80.0 * (1.004 if i % 2 else 0.996) ** (i % 5)) for i in range(299)]
    pts.append((start + timedelta(days=299), pts[-1][1] * 1.06))
    async with store.pool.acquire() as conn:
        await conn.executemany("INSERT INTO macro_points (series, d, v) VALUES ($1, $2, $3) ON CONFLICT (series, d) DO UPDATE SET v = EXCLUDED.v",
                               [(brent, d, v) for d, v in pts])
    try:
        await I.run(store, now=NOW)
        r = await K.run(store, now=NOW, ask=fake_ask(calls))
        assert r["status"] == "ok" and r["stories"] == 3 and r["rules"] >= 2
        async with store.pool.acquire() as conn:
            ev = {x["story_id"]: dict(x) for x in await conn.fetch("SELECT * FROM story_events WHERE story_id = ANY($1::bigint[])", list(ids.values()))}
            assert ev[ids["opec"]]["event_type"] == "opec-decision" and ev[ids["opec"]]["method"] == "rules"
            assert ev[ids["opec"]]["gated"] and "priority event type" in json.loads(ev[ids["opec"]]["gate"])["reasons"]
            assert json.loads(ev[ids["opec"]]["gate"])["importance"] > 0                       # the desk's importance v2 (task #646)
            assert ev[ids["opec"]]["scheduled"] and "brent" in ev[ids["opec"]]["factors"]
            assert json.loads(ev[ids["opec"]]["magnitude"])["figure"] == "4%"
            fm = json.loads(ev[ids["opec"]]["magnitude"])["factor"]
            assert fm and fm["key"] == "brent" and fm["date"] == pts[-1][0].isoformat() and fm["level"] == "large" and "standard deviations" in fm["line"]
            assert ev[ids["none"]]["event_type"] == "none" and not ev[ids["none"]]["gated"]
            for x in ev.values():
                assert "co:NOTOFFERED" not in x["actors"] + x["subjects"]
            card = await conn.fetchrow("SELECT * FROM impact_cards WHERE story_id = $1", ids["opec"])
            assert card is not None and card["status"] in ("published", "review") and card["lint_ok"] and card["engine_version"] == V2.ENGINE
            assert card["provider"] == "stand-in" and len(card["prompt_hash"]) == 16 and card["evidence_ids"][0] == "R1"
            out = json.loads(card["output"])
            assert out["sectors"] and all(s["id"] in s["cites"] for s in out["sectors"]) and out["event"]["type"] == "opec-decision"
            assert await conn.fetchval("SELECT value FROM world_meta WHERE key = $1", CD.RUN_META) == NOW.isoformat()
            run = await conn.fetchrow("SELECT * FROM world_classify_runs WHERE run_at = $1", NOW)
            assert run["stories"] == 3 and run["status"] == "ok"
        assert calls.count("impact_card") == 1
        # nothing changed: nothing read again, no new card
        r2 = await K.run(store, now=NOW, ask=fake_ask(calls))
        assert r2["stories"] == 0 and calls.count("impact_card") == 1
        # the kill switch: no AI call, the job still completes by rules
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE news_stories SET version = version + 1, tagged_version = version + 1 WHERE id = $1", ids["palm"])
        await K.set_kill(store.redis, True)
        n = len(calls)
        r3 = await K.run(store, now=NOW, ask=fake_ask(calls))
        assert r3["stories"] == 1 and len(calls) == n and (r3["status"] == "ok" or "kill switch" in r3["waiting"])
    finally:
        await _clean(store)
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM macro_points WHERE series = $1 AND d BETWEEN $2 AND $3", brent, start, NOW.date())


@pytest.mark.asyncio
async def test_the_job_on_the_real_router_path(store, monkeypatch):  # noqa: F811
    """As the server runs it (worker refresh-world-classify): no stand-in ask, the real AI router with no provider key set. The run completes
    by the rules (ok, or waiting with the reason) and records itself; it never fails for want of the router."""
    for k in ("WORLD_GEMINI_API_KEY", "CLOUDFLARE_AI_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "GROQ_API_KEY", "SAMBANOVA_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    await _clean(store)
    await C.sync_seed(store.pool)
    await _seed(store)
    await K.set_kill(store.redis, False)
    try:
        await I.run(store, now=NOW)
        r = await K.run(store, now=NOW)
        assert r["status"] in ("ok", "waiting") and r["stories"] == 3, r
        async with store.pool.acquire() as conn:
            run = await conn.fetchrow("SELECT * FROM world_classify_runs WHERE run_at = $1", NOW)
            assert run is not None and run["status"] == r["status"]
    finally:
        await _clean(store)


@pytest.mark.asyncio
async def test_impact_cards_is_an_audit_table(store):  # noqa: F811
    await _clean(store)
    ids = await _seed(store)
    try:
        async with store.pool.acquire() as conn:
            cid = await conn.fetchval(
                "INSERT INTO impact_cards (story_id, story_version, engine_version, provider, prompt_hash, evidence_ids, output, lint, lint_ok, status, "
                "top_tier) VALUES ($1, 1, $2, 'stand-in', '0123456789abcdef', '{R1}', '{\"state\": \"card\"}', '{}', true, 'review', true) RETURNING id",
                ids["opec"], V2.ENGINE)
            with pytest.raises(Exception, match="audit table"):
                await conn.execute("UPDATE impact_cards SET output = '{}' WHERE id = $1", cid)
            with pytest.raises(Exception, match="audit table"):
                await conn.execute("DELETE FROM impact_cards WHERE id = $1", cid)
            with pytest.raises(Exception):
                await conn.execute("UPDATE impact_cards SET status = 'rejected', reviewer = 'x', reviewed_at = now(), review_reason = '' WHERE id = $1", cid)
            await conn.execute("UPDATE impact_cards SET status = 'approved', reviewer = 'x', reviewed_at = now() WHERE id = $1", cid)
            with pytest.raises(Exception, match="once"):
                await conn.execute("UPDATE impact_cards SET status = 'rejected', reviewer = 'x', reviewed_at = now(), review_reason = 'no reason' WHERE id = $1", cid)
            with pytest.raises(Exception):                                                    # a shown card must pass the linter
                await conn.execute("INSERT INTO impact_cards (story_id, story_version, engine_version, prompt_hash, output, lint_ok, status) "
                                   "VALUES ($1, 2, $2, 'fedcba9876543210', '{}', false, 'published')", ids["opec"], V2.ENGINE)
    finally:
        await _clean(store)


async def _mfa_admin(app, email):  # noqa: F811
    c = await make_admin(app, email)
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return c


async def _desk(app, on: bool):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    wapi._flag["at"] = 0.0


def _card(sid):
    return {"engine": V2.ENGINE, "title": V2.TITLE, "state": "card", "storyId": sid,
            "event": {"type": "opec-decision", "name": "OPEC+ output decision", "magnitude": None, "magnitudeLabel": "Not measured"},
            "sectors": [{"id": "R1", "target": "Paints", "text": "This event reaches Paints through the input cost channel.", "effect": "headwind",
                         "tier": "medium", "tierLabel": "Medium confidence", "tierWhy": ["Channel rule: direct link"], "cites": ["R1", "S1"],
                         "stats": [{"id": "S1", "kindLabel": "Co-movement", "line": "Over 248 sessions ..."}], "ruleLine": "When crude oil prices rise, ..."}],
            "companies": [{"id": "X1", "symbol": "ZZ643A", "name": "ZZ643A", "rule": "R1", "cites": ["X1", "R1"], "text": "A disclosed fact.",
                           "fact": {"line": "Revenue from exports: 18% (FY26)"}}],
            "evidence": [{"id": "R1", "kind": "rule", "line": "When ..."}, {"id": "S1", "kind": "beta", "line": "Over ..."},
                         {"id": "X1", "kind": "exposure", "line": "ZZ643A: ..."}],
            "tier": "medium", "tierLabel": "Medium confidence", "criteria": [c for _, c in V2.CRITERIA], "caveats": list(V2.CAVEATS),
            "disclaimer": V2.DISCLAIMER}


@pytest.mark.asyncio
async def test_the_route_plans_and_the_review_queue(app, anon):  # noqa: F811
    store = app.state.store
    await _clean(store)
    await C.sync_seed(store.pool)
    await CA.forget(store)
    ids = await _seed(store)
    await I.run(store, now=NOW)
    await _desk(app, False)
    free = await signed_in(app, "world-v2-free@example.com")
    equity = await signed_in(app, "world-v2-equity@example.com", plan="equity")
    goldm = await signed_in(app, "world-v2-gold@example.com", plan="gold")
    try:
        path = f"/api/world/stories/{ids['opec']}/impact"
        for c in (anon, free, goldm):
            r = await c.get(path)
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed"
        admin = await _mfa_admin(app, "world-v2-admin@example.com")
        assert (await anon.get("/api/world/admin/impact-cards")).status_code in (401, 403)
        assert (await free.get("/api/world/admin/impact-cards")).status_code in (401, 403)
        await _desk(app, True)
        # no v2 card: the v1 card exactly as before, v2 null
        v1 = (await anon.get(path)).json()
        assert v1["v2"] is None and v1["title"] == "How this reaches India" and v1["state"] == "linked"
        async with store.pool.acquire() as conn:
            cid = await conn.fetchval(
                "INSERT INTO impact_cards (story_id, story_version, engine_version, provider, prompt_hash, evidence_ids, output, lint, lint_ok, status, "
                "top_tier, tier) VALUES ($1, 1, $2, 'stand-in', 'aaaaaaaaaaaaaaaa', '{R1,S1,X1}', $3::jsonb, '{\"ok\": true}', true, 'review', true, 'medium') "
                "RETURNING id", ids["opec"], V2.ENGINE, json.dumps(_card(ids["opec"])))
        await store.redis.incr(V2.GEN_KEY)
        assert (await anon.get(path)).json()["v2"] is None                                   # waiting for review: readers see v1
        board = (await admin.get("/api/world/admin/impact-cards")).json()
        assert [q["id"] for q in board["queue"]] == [cid] and board["queue"][0]["statusLabel"] == "Waiting for review"
        assert board["gold"]["floors"]["events"] == {"accuracy": 0.95} and board["spend"]["caps"]["impact_card"] == 60
        r = await admin.post(f"/api/world/admin/impact-cards/{cid}/reject", json={"reason": ""})
        assert r.status_code == 422                                                           # a rejection needs its reason
        r = await admin.post(f"/api/world/admin/impact-cards/{cid}/approve", json={})
        assert r.status_code == 200 and r.json()["queue"] == []
        assert (await admin.post(f"/api/world/admin/impact-cards/{cid}/reject", json={"reason": "late"})).status_code == 409
        # approved: the plans see their parts
        a = (await anon.get(path)).json()["v2"]
        assert a["label"] == "AI-assisted · reviewed" and a["sectors"][0]["text"] and a["sectors"][0]["stats"] == []
        assert a["companies"] == [] and a["evidence"] == [] and a["locked"]["companies"]["plans"] == "equity" and a["level"] == "free"
        f = (await free.get(path)).json()["v2"]
        assert f["level"] == "free" and f["companies"] == []
        e = (await equity.get(path)).json()["v2"]
        assert e["level"] == "equity" and e["companies"][0]["symbol"] == "ZZ643A" and e["evidence"] == [] and "evidence" in e["locked"]
        g = (await goldm.get(path)).json()["v2"]
        assert g["level"] == "gold" and g["evidence"] and g["sectors"][0]["stats"] and g["locked"] == {}
        ad = (await admin.get(path)).json()["v2"]
        assert ad["level"] == "admin" and ad["evidence"]
        # the kill switch, audited
        r = await admin.post("/api/world/admin/impact-cards/kill", json={"on": True, "reason": "test"})
        assert r.status_code == 200 and "kill switch" in (r.json()["spend"]["killed"] or "")
        r = await admin.post("/api/world/admin/impact-cards/kill", json={"on": False})
        assert r.json()["spend"]["killed"] is None
        async with store.pool.acquire() as conn:
            acts = {x["action"] for x in await conn.fetch("SELECT action FROM audit_events WHERE action LIKE 'impact_%' AND at >= now() - interval '1 hour'")}
        assert {"impact_card_approve", "impact_engine_kill_on", "impact_engine_kill_off"} <= acts
    finally:
        await _desk(app, False)
        await _clean(store)
