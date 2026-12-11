"""Writes cards.json.gz: 200 recorded impact-card cases for tests/test_world_impact_v2.py (Global Desk Part 15, task #643).

Each case is a story of Part 12's gold set that has a driver with channel rules, with the evidence FinLit would offer (Part 9's seed rules as
written, a co-movement figure and an analog figure per rule written by Part 14's own describe functions from fixed made-up rows, and, for a story
that names a company, one made-up disclosed fact marked as a fixture), and the answers a stand-in provider gave (first answer, and the next
provider's answer when the router retries). The stand-in is this script, not a model: its sentences are built from the rule's own words, and
faults are planted on purpose so the engine's checks are measured (uncited lines, ids that were not offered, a sign against the rule, a figure
in the text, advice words, causal and forecast words, a whole answer without citations). The figures are fixed, made-up values, never real
statistics. Run from finlit-platform/backend:  .venv/bin/python tests/fixtures/world/impact_v2/make_cards.py
"""
from __future__ import annotations

import gzip
import json
import random
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from finlit.world import analogs_api as AA  # noqa: E402
from finlit.world import betas_api as BA  # noqa: E402
from finlit.world import channel_data as CDATA  # noqa: E402
from finlit.world import channels as CH  # noqa: E402
from finlit.world import classify_data as CD  # noqa: E402
from finlit.world import entity_data as ED  # noqa: E402
from finlit.world import gold  # noqa: E402
from finlit.world import impact_v2 as V2  # noqa: E402

OUT = Path(__file__).with_name("cards.json.gz")
SEED = 643
DRIVER_NAME = {x["code"]: x["name"] for x in ED.DRIVERS}
FAULTS = (["clean"] * 104 + ["uncited_line"] * 20 + ["unknown_id"] * 14 + ["wrong_sign"] * 14 + ["figure"] * 12 + ["figure_twice"] * 4
          + ["advice_retry"] * 10 + ["causal"] * 12 + ["all_uncited"] * 6 + ["company_uncited"] * 4)
TYPES = {}
for line in Path(gold.PATH).with_name("gold_events.txt").read_text(encoding="utf-8").splitlines():
    if line and not line.startswith("#"):
        TYPES[line.split()[0]] = line.split()[1]


def rules_for(driver: str):
    move = CDATA.DRIVER_NOTES[driver]["move"]
    chans = {c["code"]: c for c in CDATA.CHANNELS}
    out = []
    for n, r in enumerate(CDATA.RULES, start=1):
        if r["driver"] == driver:
            out.append((n, r, chans[r["channel"]], CH.rule_line(move, r["name"], r["tends"])))
    return out


def beta_row(rng: random.Random, sign: int) -> dict:
    beta = sign * round(rng.uniform(0.05, 0.4), 3)
    se = round(abs(beta) / rng.uniform(1.0, 4.5), 3)
    return {"factor": "brent", "status": "ok", "beta": beta, "nw_se": se, "t_stat": round(beta / se, 2), "r2": round(rng.uniform(0.01, 0.2), 3),
            "sign_stability": rng.choice([0.6, 0.8, 1.0]), "sub_windows": 5, "n": 248, "sample_start": date(2025, 12, 1),
            "sample_end": date(2026, 12, 8), "win": 250}


def analog_row(rng: random.Random, sign: int) -> dict:
    n = rng.choice([5, 9, 12, 14])
    med = sign * round(rng.uniform(0.1, 1.5), 2)
    ok = n >= 8
    return {"trigger": "brent_up_5pct_week", "entity_type": "sector", "status": "ok" if ok else "n_too_small", "n": n, "horizon": 5,
            "median": med if ok else None, "q1": (med - 0.8) if ok else None, "q3": (med + 0.8) if ok else None, "hit_rate": 0.6 if ok else None,
            "sample_start": date(2016, 3, 1), "sample_end": date(2026, 10, 2)}


def sentence(rule: dict, chan: dict, target: str) -> str:
    if any(ch.isdigit() for ch in rule["tends"]):     # the stand-in never copies a figure (FinLit shows the rule's own line beside it)
        return f"This event reaches {target} through the {chan['name'].lower()} channel, in the way FinLit's rule for that sector describes."
    return (f"This event reaches {target} through the {chan['name'].lower()} channel that FinLit's rule describes: companies there tend to "
            f"{rule['tends'].rstrip('.')}.")


def main() -> None:
    rng = random.Random(SEED)
    stories = [s for s in gold.load() if any(rules_for(d) for d in sorted(s.drivers) if d in CDATA.DRIVER_NOTES)]
    faults = list(FAULTS)
    rng.shuffle(faults)
    cases = []
    for i in range(200):
        s = stories[i % len(stories)]
        fault = faults[i]
        drivers = [d for d in sorted(s.drivers) if d in CDATA.DRIVER_NOTES and rules_for(d)][:2]
        ev = V2.Evidence()
        sign = {d: rng.choice([1, 1, 1, -1, 0]) for d in drivers}
        for d in drivers:
            for n, r, chan, line in rules_for(d)[:3]:
                rid = ev.add("rule", f"rule:{n}", line)
                stats = []
                want = 1 if V2.expected_effect(r["effect"], sign[d]) == "tailwind" else -1
                b = beta_row(rng, want if rng.random() < 0.7 else -want)
                stats.append(ev.add("beta", f"beta:fb-fixture:{n}", BA.describe(b, r["name"]), status="ok", beta=b["beta"], t=b["t_stat"],
                                    signStability=b["sign_stability"], n=b["n"], sectorCode="FIX"))
                a = analog_row(rng, want)
                stats.append(ev.add("analog", f"analog:an-fixture:{n}", AA.analog_line(a, r["name"]), status=a["status"], n=a["n"],
                                    median=a["median"], sectorCode="FIX"))
                ev.rules[rid] = {"ruleId": n, "driver": d, "driverName": DRIVER_NAME.get(d, d), "channel": chan["code"], "channelName": chan["name"], "target": r["name"],
                                 "level": r["level"], "levelLabel": CH.LEVEL_LABEL[r["level"]], "sector": r["name"], "effect": r["effect"],
                                 "expected": V2.expected_effect(r["effect"], sign[d]), "strength": r["strength"],
                                 "strengthLabel": CH.STRENGTH_LABEL[r["strength"]], "line": line, "why": r["why"], "caveat": r["caveat"],
                                 "pulse": None, "sectorCode": "FIX", "stats": stats}
        cos = sorted(e for e in s.entities if e.startswith("co:"))
        if cos and ev.rules:
            rid = next(iter(ev.rules))
            sym = cos[0].split(":", 1)[1]
            fact = {"type": "export_share", "typeLabel": "Exports", "metric": "export_revenue", "label": "Revenue from exports", "value": 18.0,
                    "unit": "pct", "shown": "18%", "fy": 2026, "fyLabel": "FY26", "line": "Revenue from exports: 18% (FY26)", "basis": "disclosed",
                    "basisLabel": "Disclosed by the company",
                    "source": {"url": "https://example.com/fixture/annual-report.pdf", "title": "Annual report FY26 (fixture)", "page": 42,
                               "quote": "Fixture quote."}}
            xid = ev.add("exposure", f"exposure:fixture-{sym}", f"{sym} (fixture): {fact['line']}",
                         source={"url": fact["source"]["url"], "title": fact["source"]["title"], "page": 42})
            ev.facts[xid] = {"symbol": sym, "name": sym, "fact": fact, "rules": [rid]}
        # the stand-in provider's answer
        sectors = []
        for rid, r in ev.rules.items():
            sectors.append({"rule": rid, "effect": r["expected"], "text": sentence({"tends": CDATA.RULES[r["ruleId"] - 1]["tends"]},
                                                                                   {"name": r["channelName"]}, r["target"]),
                            "cites": [rid] + r["stats"][:1]})
        companies = [{"fact": x, "rule": f["rules"][0], "text": f"{f['name']} discloses a share of revenue from exports, the side of its business the "
                      "rule's channel reaches.", "cites": [x, f["rules"][0]]} for x, f in ev.facts.items()]
        answer = {"sectors": sectors, "companies": companies}
        second = None
        planted = {"fault": fault}
        if fault == "uncited_line":
            sectors[0]["cites"] = [c for c in sectors[0]["cites"] if c != sectors[0]["rule"]]
            planted["dropped"] = 1
        elif fault == "unknown_id":
            sectors[0]["cites"].append("S99")
            planted["unknown"] = 1
        elif fault == "wrong_sign":
            k = next((x for x in sectors if x["effect"] != "mixed"), sectors[0])
            k["effect"] = V2.FLIP[k["effect"]] if k["effect"] != "mixed" else "tailwind"
        elif fault in ("figure", "figure_twice"):
            sectors[0]["text"] = sectors[0]["text"].rstrip(".") + ", as it did in 2022."
            second = json.loads(json.dumps(answer))
            if fault == "figure":
                second["sectors"][0]["text"] = sentence({"tends": CDATA.RULES[ev.rules[sectors[0]['rule']]["ruleId"] - 1]["tends"]},
                                                        {"name": ev.rules[sectors[0]["rule"]]["channelName"]}, ev.rules[sectors[0]["rule"]]["target"])
        elif fault == "advice_retry":
            bad = json.loads(json.dumps(answer))
            bad["sectors"][0]["text"] = "Investors should buy " + ev.rules[sectors[0]["rule"]]["target"] + " shares on this news."
            second, answer = answer, bad
        elif fault == "causal":
            sectors[-1]["text"] = sectors[-1]["text"].rstrip(".") + ", and this will likely lift their shares."
            planted["dropped"] = 1
        elif fault == "all_uncited":
            for x in sectors:
                x["cites"] = []
        elif fault == "company_uncited" and companies:
            companies[0]["cites"] = [companies[0]["fact"]]
            planted["dropped"] = 1
        etype = TYPES.get(s.id, "none")
        mag = {"figure": None, "factor": None}
        if rng.random() < 0.4:
            z = round(rng.uniform(1.5, 3.2) * rng.choice([1, -1]), 2)
            mag["factor"] = {"key": "brent", "label": "Brent crude (spot)", "unit": "%", "date": "2026-12-08", "move": round(z * 1.6, 2),
                             "sigma": 1.6, "z": z, "level": "large" if abs(z) >= 2 else "notable", "n": 250,
                             "line": f"Brent crude (spot): {z * 1.6:+.2f}% on 2026-12-08, {abs(z):.1f} standard deviations of its daily moves over the previous 250 sessions."}
        cases.append({"case": i + 1, "story": {"id": 900000 + i + 1, "version": 1, "title": s.title, "gold": s.id},
                      "event": {"event_type": etype, "top_tier": bool(mag["factor"] and abs(mag["factor"]["z"]) >= 2), "scheduled": etype in CD.SCHEDULED,
                                "novelty": "new", "magnitude": mag},
                      "move": {"basis": "rule", "line": "The direction could not be told: the lines read for the move each rule is written for.",
                               "signs": sign},
                      "evidence": ev.as_json(), "answers": [json.dumps(answer)] + ([json.dumps(second)] if second else []), "planted": planted})
    doc = {"how": " ".join(__doc__.split()), "seed": SEED, "engine": V2.ENGINE, "cases": cases}
    OUT.write_bytes(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8"), mtime=0))
    print(len(cases), OUT)


if __name__ == "__main__":
    main()
