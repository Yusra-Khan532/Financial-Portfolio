"""Task #767 (docs/finlit-ai/PLAN.md B3): how many questions an answer card answers, and whether every figure on a card is traced to its source.
Measured, not guessed.

    DATABASE_URL=... python scripts/ask_cards_eval.py [--live https://finlitventures.com] [--out result.json] [--show 40]

Runs against a database the Learn loader has written (doc, doc_section, ai_piece). Question sets:
  bank      the team's question bank (finlit/ask/qbank.json, 596 questions): the share a card answers, by intent;
  learn     the 36 investor questions of scripts/learn_piece_questions.json (task #760);
  lookups   48 company lookups and comparisons in fixed wordings over the 16 companies below (with --live only: the figures are read from the
            live site's public company routes, as a visitor, through the same tool code the website uses).
Every card is checked: each figure on it (a number with or without a unit) must appear in what the card was built from (the Glossary entry, the
section's own text, or the company routes' values formatted the house way); a card with any figure not found counts as untraced. --show prints
that many cards for reading (the correctness sample: does the card answer the question it was given?).
A calculation card (task #767 follow-up) is checked another way: its result is worked out again month by month or by bisection (simulate())
and must match to 0.05%; the parsing of the question's figures is checked by reading every such card.
Two plans: the tier a Free member sees (free pieces) and the tier Gold and Platinum see (free and paid)."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

HERE = Path(__file__).resolve().parent
COMPANIES = ["TCS", "INFY", "HDFCBANK", "ICICIBANK", "RELIANCE", "ITC", "LT", "SBIN", "BHARTIARTL", "HINDUNILVR", "MARUTI", "SUNPHARMA",
             "ULTRACEMCO", "ASIANPAINT", "TITAN", "WIPRO"]
WORDINGS = ["What is {n}'s P/E?", "{s} market cap", "ROE of {n}", "What is the share price of {n}?", "{n} debt to equity and ROCE",
            "compare {n} and {m}"]
NUM = re.compile(r"(?<![A-Za-z])[−-]?\d[\d,]*(?:\.\d+)?")


def figures_in(text: str) -> List[str]:
    """The figures on a card, without the source brackets (a date there is the source's own) and without list numbers ("1. ")."""
    body = re.sub(r"\[[^\]]*\]", " ", text)
    body = re.sub(r"^\s*-\s*\d+\.\s", "- ", body, flags=re.M)
    body = re.sub(r"\bSource: .*$", " ", body, flags=re.M)
    return [m.group(0).replace("−", "-") for m in NUM.finditer(body)]


def traced(card_text: str, source_text: str) -> List[str]:
    """The card's figures not found in its source (empty: all traced): written as the source writes it, or the house rounding of a source value
    (2 decimals, or a crore figure in lakh crore)."""
    src = source_text.replace("−", "-")
    vals = []
    for m in NUM.finditer(src):
        try:
            v = float(m.group(0).replace(",", ""))
        except ValueError:
            continue
        vals += [v, v / 100000]
    miss = []
    for f in figures_in(card_text):
        if f in src:
            continue
        d = len(f.split(".")[1]) if "." in f else 0
        x = float(f.replace(",", ""))
        if not any(abs(round(v, d) - x) < 1e-9 or abs(round(abs(v), d) - abs(x)) < 1e-9 for v in vals):
            miss.append(f)
    return miss


def simulate(calc: Dict[str, Any]) -> Optional[float]:
    """A calculation card's result worked out a second, independent way: month by month or year by year, and by bisection instead of the
    closed formula. The card counts as traced only when its result matches this to 0.05%."""
    sh, x = calc["shape"], calc["inputs"]

    def solve(f, lo=-0.99, hi=5.0):            # f increasing in r
        for _ in range(300):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
        return (lo + hi) / 2

    def grow(p, r, n):
        v = p
        for _ in range(int(n)):
            v *= 1 + r
        return v
    if sh == "sip":
        bal = 0.0
        for _ in range(int(x["years"]) * 12):
            bal = (bal + x["p"]) * (1 + x["rate"] / 1200)
        return bal
    if sh == "emi":
        def left(pay):
            b = x["p"]
            for _ in range(int(x["years"]) * 12):
                b = b * (1 + x["rate"] / 1200) - pay
            return -b
        return solve(left, 0, x["p"])
    if sh in ("cagr", "deal"):
        return 100 * solve(lambda r: grow(x["start"], r, x["years"]) - x["end"])
    if sh == "pv":
        return solve(lambda v: grow(v, x["rate"] / 100, x["years"]) - x["fv"], 0, x["fv"])
    if sh == "lump":
        return grow(x["p"], x["rate"] / 100, x["years"])
    if sh == "double":
        return solve(lambda t: (1 + x["rate"] / 100) ** t - 2, 0, 200)
    if sh == "recover":
        left_ = 100 - x["loss"]
        return 100 * solve(lambda g: left_ * (1 + g) - 100, 0, 1000)
    if sh == "real":
        basket_then, basket_now, money_now = 100.0, 100 * (1 + x["inflation"] / 100), 100 * (1 + x["nominal"] / 100)
        return 100 * (money_now / basket_now * basket_then / 100 - 1)
    if sh == "ytm":
        def gap(y):
            return -(sum(x["coupon"] / (1 + y) ** t for t in range(1, int(x["years"]) + 1)) + 100 / (1 + y) ** x["years"] - x["price"])
        return 100 * solve(gap, -0.5, 1.0)
    if sh == "duration":
        return x["duration"] * x["change"] * (-1 if x["up"] else 1)
    return None


def calc_ok(card: Dict[str, Any]) -> List[str]:
    """[] when the card's result matches the independent working, else the reason."""
    want = simulate(card["calc"])
    got = card["calc"]["result"]
    if want is None or abs(want - got) > max(1e-6, abs(want) * 5e-4):
        return [f"result {got} vs independent {want}"]
    return []


class NoCache:
    """A store with no Redis: every card is built afresh."""
    class _R:
        async def get(self, k):
            return None

        async def set(self, *a, **k):
            return None

    def __init__(self, pool):
        self.pool, self.redis = pool, self._R()


async def source_of_card(conn, gw, card: Dict[str, Any]) -> str:
    """What a card was built from: the Glossary entry and, for a definition with today's figure, the India economy page; the doc section; the
    India economy page; the company routes."""
    if card["kind"] in ("economy", "define", "terms"):
        extra = json.dumps(await gw.json("/api/macro"), ensure_ascii=False) if gw and "/macro" in json.dumps(card["pages"]) else ""
        if card["kind"] == "economy":
            return extra
        return await source_of_doc_card(conn, card) + " " + extra
    if card["kind"] in ("figures", "compare"):
        syms = [p["to"].split("/")[-1] for p in card["pages"] if p["to"].startswith("/stocks/")]
        return " ".join(expected_figures(gw, s, list(cards_mod().WHERE)) + " " + s for s in syms) + " 52"
    return await source_of_doc_card(conn, card)


def cards_mod():
    from finlit.ask import cards
    return cards


async def source_of_doc_card(conn, card: Dict[str, Any]) -> str:
    from finlit.ask import cards
    if card["kind"] in ("define", "terms"):
        idx = cards.glossary_index()
        return " ".join(json.dumps(t, ensure_ascii=False) for t in {id(v): v for v in idx.values()}.values()
                        if f"#{t.get('id')}" in json.dumps(card["pages"]))
    link = card["pages"][0]["to"]
    slug, _, key = link.partition("#")
    view = "full" if "view=full" in slug else "quick"
    slug = slug.split("?")[0]
    row = await conn.fetchrow("SELECT s.body_html, s.answer_line FROM doc_section s JOIN doc d USING (doc_id) WHERE d.slug = $1 AND s.view = $2 "
                              "AND s.section_key = $3 AND s.is_current", slug, view, key)
    pieces = await conn.fetch("SELECT p.text, p.table_rows FROM ai_piece p JOIN doc d USING (doc_id) WHERE d.slug = $1 AND p.view = $2 AND p.section_key = $3",
                              slug, view, key)
    return " ".join([cards._plain(row["body_html"] or ""), row["answer_line"] or ""] + [p["text"] or "" for p in pieces] +
                    [" ".join(p["table_rows"] or []) for p in pieces]) if row else ""


class LiveGateway:
    """The live site's public routes, as a visitor (the same JSON the website's own routes give a member without a paid view)."""
    def __init__(self, base: str):
        import httpx
        from finlit.mcp.gateway import ToolError
        self.base, self.err = base.rstrip("/"), ToolError
        self.http = httpx.AsyncClient(base_url=self.base, timeout=40, headers={"user-agent": "finlit-cards-eval"})
        self.cache: Dict[str, Any] = {}

    async def json(self, path: str, params: Optional[Dict[str, Any]] = None, *, method: str = "GET", body: Any = None, subject: str = "That") -> Any:
        k = path + json.dumps(params or {}, sort_keys=True)
        if k not in self.cache:
            r = await self.http.request(method, path, params=params, json=body)
            if r.status_code != 200:
                raise self.err(f"{subject} answered {r.status_code}")
            self.cache[k] = r.json()
        return self.cache[k]


def expected_figures(gw: LiveGateway, sym: str, keys: List[str]) -> str:
    """The values the routes hold for these measures, formatted the house way (what the card must show)."""
    from finlit.ask import cards
    from finlit.report_format import fmt_unit
    out = []
    q = (gw.cache.get(f"/api/stocks/{sym}{{}}") or {}).get("quote") or {}
    from datetime import datetime
    from finlit.report_format import day_text, time_ist
    if q.get("asOf"):
        t = datetime.fromisoformat(q["asOf"])
        out.append(f"{day_text(t.date())}, {time_ist(t)}")
    r = (gw.cache.get(f"/api/stocks/{sym}/ratios{{}}") or {}).get("latest") or {}
    for k in keys:
        if cards.WHERE[k] == "quote":
            v = {"price": q.get("price"), "market_cap": q.get("marketCapCr"), "high52": q.get("high52"), "low52": q.get("low52")}[k]
            if isinstance(v, (int, float)):
                out.append(fmt_unit(float(v), "Cr") if k == "market_cap" else "₹" + fmt_unit(float(v)))
        else:
            x = r.get(k) or {}
            if isinstance(x.get("value"), (int, float)):
                out.append(fmt_unit(float(x["value"]), x.get("unit")) + " " + str(x.get("period") or ""))
    meta = (gw.cache.get(f"/api/stocks/{sym}/ratios{{}}") or {}).get("meta") or {}
    if meta.get("generatedAt"):
        out.append(cards._day_of(meta["generatedAt"]))
    return " ".join(out)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--show", type=int, default=0)
    a = ap.parse_args()
    import asyncpg
    from finlit.ask import cards
    from finlit.ask.qbank import bank
    conn = await asyncpg.connect(os.environ["DATABASE_URL"])
    await cards.library(conn, fresh=True)
    sets = {"bank": [(q["question"], q["intent"]) for q in bank()["questions"]],
            "learn": [(q["q"], "learn") for q in json.loads((HERE / "learn_piece_questions.json").read_text())["questions"]],
            "everyday": [(q["q"], str(q["expect"])) for q in json.loads((HERE / "ask_cards_questions.json").read_text())["questions"]]}
    result: Dict[str, Any] = {}
    shown: List[Dict[str, Any]] = []
    gw = LiveGateway(a.live) if a.live else None
    pool = await asyncpg.create_pool(os.environ["DATABASE_URL"], min_size=1, max_size=2)
    store = NoCache(pool)
    right: Dict[str, int] = {}
    wrong: Dict[str, List[str]] = {}
    for name, qs in sets.items():
        for tier, levels in (("free", ["free"]), ("paid", ["free", "paid"])):
            n = hit = bad = 0
            kinds: Dict[str, int] = {}
            by_intent: Dict[str, List[int]] = {}
            for q, intent in qs:
                n += 1
                c = await cards.card_for(store, gw, q, levels) if gw else await cards.document_card(conn, q, levels)
                by_intent.setdefault(intent, [0, 0])[1] += 1
                if name == "everyday":       # the expected card (or none): right when the kind matches
                    got = c["kind"] if c else "None"
                    right[tier] = right.get(tier, 0) + (got == intent)
                    if got != intent:
                        wrong.setdefault(tier, []).append(f"{q} -> {got} (expected {intent})")
                if c is None:
                    continue
                hit += 1
                by_intent[intent][0] += 1
                kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
                miss = calc_ok(c) if c["kind"] == "calc" else traced(c["text"], await source_of_card(conn, gw, c))
                if miss:
                    bad += 1
                if tier == "paid":
                    shown.append({"set": name, "q": q, "kind": c["kind"], "untraced": miss, "text": c["text"]})
            result[f"{name}:{tier}"] = {"questions": n, "cards": hit, "share": round(100.0 * hit / n, 1), "untracedCards": bad, "kinds": kinds,
                                        "byIntent": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_intent.items())},
                                        **({"asExpected": right.get(tier, 0), "notAsExpected": wrong.get(tier, [])} if name == "everyday" else {})}
    if a.live:
        from finlit.ask import companies as C
        names, symbols = C.index_from((await gw.json("/api/stocks/search-index")).get("rows") or [])
        prof = {}
        for s in COMPANIES:
            try:
                prof[s] = (((await gw.json(f"/api/stocks/{s}")).get("profile") or {}).get("name") or s)
            except Exception:
                prof[s] = s
        qs = []
        for i, s in enumerate(COMPANIES):
            m = COMPANIES[(i + 1) % len(COMPANIES)]
            for w in WORDINGS[i % 2::2]:
                n = re.sub(r"\s+(?:Ltd\.?|Limited)$", "", prof[s])
                qs.append(w.format(n=n, s=s, m=re.sub(r"\s+(?:Ltd\.?|Limited)$", "", prof[m])))
        n = hit = bad = 0
        for q in qs:
            n += 1
            ask = cards.figures_ask(q, names, symbols)
            if ask is None:
                shown.append({"set": "lookups", "q": q, "kind": None, "untraced": [], "text": ""})
                continue
            rows = await asyncio.gather(*[cards.company_figures(gw, s, ask.metrics) for s in ask.symbols])
            asked, ask = ask, cards.settle(ask, rows)
            if ask is None:
                shown.append({"set": "lookups", "q": q, "kind": "blank", "untraced": [], "text": f"no card: a measure asked is blank for {asked.symbols}"})
                continue
            c = cards.passes_guard(cards.figures_card(list(rows), ask))
            if c is None:
                continue
            hit += 1
            src = " ".join(expected_figures(gw, s, ask.metrics) for s in ask.symbols)
            miss = traced(c["text"], src + " " + " ".join(f"{s}" for s in ask.symbols) + " 52")
            bad += bool(miss)
            shown.append({"set": "lookups", "q": q, "kind": c["kind"], "symbols": ask.symbols, "metrics": ask.metrics, "untraced": miss, "text": c["text"]})
        result["lookups"] = {"questions": n, "cards": hit, "share": round(100.0 * hit / n, 1), "untracedCards": bad}
        await gw.http.aclose()
    await pool.close()
    await conn.close()
    print(json.dumps(result, indent=1, ensure_ascii=False))
    if a.show:
        for x in shown[: a.show]:
            print(f"\n### [{x['set']}] {x['q']}  ->  {x['kind']}" + (f"  UNTRACED {x['untraced']}" if x["untraced"] else ""))
            print(x["text"][:900])
    if a.out:
        Path(a.out).write_text(json.dumps({"result": result, "cards": shown}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
