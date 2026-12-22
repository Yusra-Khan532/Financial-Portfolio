"""Our own model, trained on our checked text (FinLit AI plan F7, NO-API.md; task #848).

The pipeline, end to end, with no paid GPU and no paid service:

  1. data      F1's pairs (ai/pairs.py, exported as JSON lines) -> prepare(): only pairs FinLit's own checks passed, once each (by feature and input),
               scanned for member data (an e-mail, a phone number, a PAN, an Aadhaar number, an account id, first-person holdings talk: any hit
               leaves the pair out and is counted), then split so nothing leaks: whole companies are held out (by a hash of the company), and
               only pairs made after a cut-off date are scored, so the model is never tested on a company or a time it was trained on.
  2. train     scripts/f7/finetune_lora.py on a free Kaggle or Colab GPU: LoRA on Qwen3 1.7B (Apache-2.0, the family F6's runner pins), the base
               model at a pinned revision, merged and written as one file whose SHA-256 is the model's name from then on.
  3. eval      scripts/f7/generate_heldout.py writes the model's reply to every held-out input; evaluate() scores those replies and the outside
               model's replies to the same inputs with the same checks (checks(): every figure traced to the input, no advice word, no
               judgement of value, every quote found in the input) and decides per feature: go only when the own model passes at least as
               often as the outside model, on at least MIN_HELDOUT pairs.
  4. gate      register() keeps the model's SHA-256, its eval and its per-feature verdicts in ai_models (migration 320); allowed() is the only
               way a feature may use it, and says no unless that feature's verdict is go for exactly that SHA-256. Nothing serves before.

Pure functions here (tested in tests/test_own_model_848.py); the database calls are register(), allowed() and models()."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

MIN_HELDOUT = 30               # fewer held-out pairs of a feature: no verdict ("too few"), never go
HELDOUT_SHARE = 0.15           # companies held out (by hash)
CUTOFF_QUANTILE = 0.8          # the cut-off date: the date by which 80% of the pairs were made

# member data: a pair whose input or reply holds any of these is left out (counted, never kept in either set)
PII = {
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "phone": re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"),
    "pan": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    "aadhaar": re.compile(r"(?<!\d)\d{4}\s\d{4}\s\d{4}(?!\d)"),
    "uuid": re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I),
    "holdings": re.compile(r"\b(?:my|our) (?:portfolio|holdings?|watchlists?|shares|demat|sip)\b|\bI (?:hold|own|bought|sold) \d", re.I),
}
# the checks every reply passes (the same rules the outside model's replies pass)
_NUM = re.compile(r"(?<![\w.])[-+−]?(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?(?![\w])")
# judgement of value: the rules of world/offload/writer.py JUDGE (task #814, F6), kept here until that branch is merged, then one shared copy
JUDGE = re.compile(
    r"\b(?:under|over)[- ]?valued\b|\b(?:fairly|reasonably|attractively|richly|cheaply|fully|correctly) (?:valued|priced)\b"
    r"|\b(?:good|great|bad|poor|safe|smart|wise) (?:buy|investment|bet|entry|time to (?:buy|sell|invest))\b|\bworth (?:buying|investing|owning)\b"
    r"|\b(?:reasonable|attractive|cheap|expensive|bargain|fair) (?:price|valuation|level|entry)s?\b|\b(?:looks|seems|appears|is) (?:cheap|expensive|attractive)\b"
    r"|\bbargain\b|\b(?:buying|entry) opportunit(?:y|ies)\b|\b(?:you|investors|one) (?:should|may want to|might want to|could) consider\b|\brecommend", re.I)
_QUOTE = re.compile(r'"quote"\s*:\s*"((?:[^"\\]|\\.)*)"')


def _advice() -> Any:
    from ..ask.service import ADVICE
    return ADVICE


# ------------------------------------------------------------------------------------------------------------------------------------ 1. data
def pii(text: str) -> List[str]:
    """The kinds of member data found in a text. Pure: tested."""
    return [k for k, rx in PII.items() if rx.search(text or "")]


def company_of(pair: Dict[str, Any]) -> str:
    """What a pair is about, for the split: the company, else the fund, else the question, else the document. Pure: tested."""
    r = pair.get("refs") or {}
    for k in ("symbol", "fund", "qid", "link", "task"):
        if r.get(k):
            return f"{k}:{r[k]}"
    return "input:" + hashlib.sha256((pair.get("input") or "").encode()).hexdigest()[:16]


def held_out(company: str, share: float = HELDOUT_SHARE) -> bool:
    return int(hashlib.sha256(company.encode()).hexdigest()[:8], 16) % 1000 < share * 1000


def _day(s: str) -> date:
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")).date()


def prepare(pairs: Iterable[Dict[str, Any]], share: float = HELDOUT_SHARE, cutoff: Optional[date] = None) -> Dict[str, Any]:
    """F1's exported pairs -> {"train": [...], "heldout": [...], "report": {...}}. Only passed pairs; once per feature and input (the newest);
    none with member data; train = companies not held out, made by the cut-off; held-out = held-out companies, made after it. Pure: tested."""
    rep: Dict[str, Any] = {"read": 0, "notPassed": 0, "duplicates": 0, "memberData": {}, "dropped": 0, "byFeature": {}}
    newest: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for p in pairs:
        rep["read"] += 1
        if p.get("verdict") != "passed":
            rep["notPassed"] += 1
            continue
        hit = pii(p.get("input", "")) + pii(p.get("output", ""))
        if hit:
            for k in set(hit):
                rep["memberData"][k] = rep["memberData"].get(k, 0) + 1
            continue
        key = (p.get("feature", ""), hashlib.sha256((p.get("input") or "").encode()).hexdigest())
        if key in newest:
            rep["duplicates"] += 1
            if str(p.get("made", "")) <= str(newest[key].get("made", "")):
                continue
        newest[key] = p
    kept = list(newest.values())
    days = sorted(_day(p["made"]) for p in kept if p.get("made"))
    if cutoff is None and days:
        cutoff = days[min(len(days) - 1, int(len(days) * CUTOFF_QUANTILE))]
    train, held = [], []
    for p in kept:
        out = held_out(company_of(p), share)
        later = bool(cutoff and p.get("made") and _day(p["made"]) > cutoff)
        if not out and not later:
            train.append(p)
        elif out and later:
            held.append(p)
        else:
            rep["dropped"] += 1            # a held-out company before the cut-off, or a trained company after it: used by neither, so nothing leaks
    for name, rows in (("train", train), ("heldout", held)):
        for p in rows:
            f = rep["byFeature"].setdefault(p.get("feature", ""), {"train": 0, "heldout": 0})
            f[name] += 1
    rep.update(cutoff=cutoff.isoformat() if cutoff else None, train=len(train), heldout=len(held), heldOutShare=share)
    return {"train": train, "heldout": held, "report": rep}


def to_chat(pair: Dict[str, Any]) -> Dict[str, Any]:
    """One training example in the chat format the fine-tune reads. Pure: tested."""
    return {"messages": [{"role": "user", "content": pair["input"]}, {"role": "assistant", "content": pair["output"]}],
            "feature": pair.get("feature"), "refs": pair.get("refs") or {}}


def leaks(train: Sequence[Dict[str, Any]], heldout: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    """How many held-out pairs share a company or an exact input with the training set (both must be 0). Pure: tested."""
    companies = {company_of(p) for p in train}
    inputs = {hashlib.sha256((p.get("input") or "").encode()).hexdigest() for p in train}
    return {"company": sum(1 for p in heldout if company_of(p) in companies),
            "input": sum(1 for p in heldout if hashlib.sha256((p.get("input") or "").encode()).hexdigest() in inputs)}


# ------------------------------------------------------------------------------------------------------------------------------------ 3. eval
def _vals(text: str) -> List[Tuple[float, int]]:
    out = []
    for tok in _NUM.findall(text or ""):
        t = tok.replace(",", "").replace("−", "-").lstrip("+")
        try:
            out.append((float(t), len(t.split(".")[1]) if "." in t else 0))
        except ValueError:
            continue
    return out


def untraced(output: str, source: str) -> List[float]:
    """The figures of a reply that its input does not hold (at the reply's own decimals; small counts and years let through). Pure: tested."""
    have = [v for v, _ in _vals(source)]
    bad = []
    for v, dec in _vals(output):
        if dec == 0 and (0 <= v <= 10 or 1990 <= v <= 2100):
            continue
        if not any(abs(round(h, dec) - v) < 10 ** -(dec + 1) or abs(abs(round(h, dec)) - abs(v)) < 10 ** -(dec + 1) for h in have):
            bad.append(v)
    return bad


def ungrounded_quotes(output: str, source: str) -> int:
    """Quotes a JSON reply gives ("quote": "...") that are not in its input, spaces aside. Pure: tested."""
    src = " ".join((source or "").split()).lower()
    n = 0
    for q in _QUOTE.findall(output or ""):
        q = " ".join(json.loads(f'"{q}"').split()).lower()
        if q and q not in src:
            n += 1
    return n


def checks(source: str, output: str) -> Dict[str, Any]:
    """The same checks for any reply, the outside model's or ours. Pure: tested."""
    c = {"untraced": len(untraced(output, source)), "advice": bool(_advice().search(output or "")), "judgement": bool(JUDGE.search(output or "")),
         "ungroundedQuotes": ungrounded_quotes(output, source), "empty": not (output or "").strip()}
    c["pass"] = not (c["untraced"] or c["advice"] or c["judgement"] or c["ungroundedQuotes"] or c["empty"])
    return c


def evaluate(heldout: Sequence[Dict[str, Any]], own: Dict[str, str], min_n: int = MIN_HELDOUT) -> Dict[str, Any]:
    """Per feature: how often the outside model's reply and our model's reply to the same held-out input pass the checks, and the verdict.
    `own` maps an input's sha256 to our model's reply. Go only when ours passes at least as often, on at least min_n pairs. Pure: tested."""
    per: Dict[str, Dict[str, Any]] = {}
    for p in heldout:
        sha = hashlib.sha256((p.get("input") or "").encode()).hexdigest()
        f = per.setdefault(p.get("feature", ""), {"n": 0, "outsidePass": 0, "ownPass": 0, "ownMissing": 0, "fails": {}})
        f["n"] += 1
        f["outsidePass"] += checks(p["input"], p["output"])["pass"]
        mine = own.get(sha)
        if mine is None:
            f["ownMissing"] += 1
            continue
        c = checks(p["input"], mine)
        f["ownPass"] += c["pass"]
        for k in ("untraced", "advice", "judgement", "ungroundedQuotes", "empty"):
            if c[k]:
                f["fails"][k] = f["fails"].get(k, 0) + 1
    for f in per.values():
        f["outsideRate"] = round(f["outsidePass"] / f["n"], 4) if f["n"] else None
        f["ownRate"] = round(f["ownPass"] / f["n"], 4) if f["n"] else None      # a missing reply counts as a fail
        f["verdict"] = "too_few" if f["n"] < min_n else "go" if f["ownRate"] >= f["outsideRate"] else "no_go"
    return {"features": per, "rule": f"go only when our model passes the same checks at least as often as the outside model, on at least {min_n} held-out pairs"}


# ------------------------------------------------------------------------------------------------------------------------------------ 4. gate
SHA = re.compile(r"^[0-9a-f]{64}$")


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


async def register(conn: Any, manifest: Dict[str, Any], ev: Dict[str, Any]) -> Dict[str, Any]:
    """Keep a trained model's manifest and eval (ai_models). Its features may serve only where the eval says go."""
    sha = str(manifest.get("sha256") or "")
    if not SHA.match(sha):
        raise ValueError("the manifest needs the model file's SHA-256 (64 hex characters)")
    go = sorted(f for f, v in (ev.get("features") or {}).items() if v.get("verdict") == "go")
    await conn.execute(
        "INSERT INTO ai_models (sha256, name, base, manifest, eval, go_features) VALUES ($1, $2, $3, $4::jsonb, $5::jsonb, $6) "
        "ON CONFLICT (sha256) DO UPDATE SET eval = EXCLUDED.eval, go_features = EXCLUDED.go_features, evaluated_at = now()",
        sha, str(manifest.get("name") or "")[:120], str(manifest.get("base") or "")[:200], json.dumps(manifest), json.dumps(ev), go)
    return {"sha256": sha, "goFeatures": go}


async def allowed(conn: Any, feature: str, sha256: str) -> bool:
    """May this exact model (by SHA-256) serve this feature? Only when its own eval said go for it. Never raises: no answer is no."""
    try:
        if not SHA.match(sha256 or ""):
            return False
        return bool(await conn.fetchval("SELECT $2 = ANY(go_features) FROM ai_models WHERE sha256 = $1", sha256, feature))
    except Exception:
        return False


async def models(conn: Any) -> List[Dict[str, Any]]:
    rows = await conn.fetch("SELECT sha256, name, base, go_features, registered_at, evaluated_at, eval FROM ai_models ORDER BY registered_at DESC LIMIT 20")
    return [{"sha256": r["sha256"], "name": r["name"], "base": r["base"], "goFeatures": list(r["go_features"]),
             "registeredAt": r["registered_at"].isoformat(timespec="minutes"), "evaluatedAt": r["evaluated_at"].isoformat(timespec="minutes"),
             "eval": json.loads(r["eval"]) if isinstance(r["eval"], str) else r["eval"]} for r in rows]
