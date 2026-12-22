"""FinLit AI plan F6 (task #814, docs/finlit-ai/NO-API.md): our own writer, the runner side of the offloaded task `own-writer`.

The server builds, each night, one data pack per question (the most-asked questions of the team's bank and the head-to-head prompt set): the
question in the bank's own words and the lines of FinLit's own public data that bear on it (company cards, FinLit Learn pieces), each with its
source and date. Never a member's data. The runner (GitHub Actions first, a Kaggle notebook second; client.py) fetches the packs through the
signed export, writes one short answer per pack with a small open model on the free machine's CPU, and posts the answers back through the signed
results route. The server then checks every answer again (every figure traced to the pack, B4; the advice check) and keeps it or drops it
(world/offload/writer_tasks.py). Nothing is served to members until the drill scores the kept answers at least equal to outside mode.

The model: Qwen3 1.7B (Apache-2.0), the official GGUF of the Qwen team at a pinned revision, 8-bit (Q8_0; the official repository publishes no
4-bit file, and a third party's quantisation is not used), checked against its SHA-256 before it is loaded. It is downloaded by the free machine
from Hugging Face, never by FinLit's server (the 2 GB server never loads it). llama.cpp runs it (llama-cpp-python, MIT), on CPU, 4 threads.

Standard library only at import (client.py imports this on every runner): the model library is imported inside compute(), and only for a model
run. Prints nothing: the client prints counts (lint.py checks this file too). Never a prompt, a fact or an answer in a log.
"""
from __future__ import annotations

import hashlib
import os
import re
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

TASK = "own-writer"
PROMPT_VERSION = "f6-2026-12-18.1"
MODEL: Dict[str, Any] = {
    "name": "Qwen3-1.7B Q8_0 (GGUF)", "licence": "Apache-2.0", "repo": "Qwen/Qwen3-1.7B-GGUF",
    "revision": "90862c4b9d2787eaed51d12237eafdfe7c5f6077", "file": "Qwen3-1.7B-Q8_0.gguf",
    "sha256": "061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a", "bytes": 1834426016,
}
MODEL_ID = f"{MODEL['repo']}@{MODEL['revision'][:12]}/{MODEL['file']}"
MODEL_DIR_ENV = "OFFLOAD_MODEL_DIR"
MAX_TOKENS = 260               # an answer of 3 to 6 sentences; Qwen3's thinking is switched off (/no_think)
CTX = 4096
TEMPERATURE = 0.2
SEED = 7
BUDGET_S = 150 * 60            # the run stops starting new answers after this (the workflow's limit is 200 minutes)
MAX_TEXT = 2400                # characters kept of one answer (the server refuses longer)
MIN_WORDS = 12

SYSTEM = (
    "You write short answers for FinLit, an Indian investment research website. Use ONLY the facts given with the question. "
    "Copy every number exactly as the facts write it, with its unit and its period or date. Never write a number that is not in the facts, "
    "never work out a new number, and never guess. Describe what the facts show; never advise: never tell the reader to buy, sell, hold, "
    "invest, add, reduce, avoid or accumulate, never name a price target, and never call anything the best or a multibagger. "
    "Never judge a price or a valuation: never call it cheap, expensive, attractive, reasonable, fair, overvalued or undervalued, and never say "
    "whether something is a good buy or a good investment. "
    "If the facts do not answer the question, say plainly which part they do not cover, then say what they do show. "
    "Write 3 to 6 plain sentences in English: no headings, no lists, no links, no greeting."
)

_NUM = re.compile(r"(?<![\w.])[-+−]?(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?(?![\w])")
# Task #814: stricter than the site's advice check (ask/service.ADVICE), for a small model's drift into judging value; the server runs both
JUDGE = re.compile(
    r"\b(?:under|over)[- ]?valued\b|\b(?:fairly|reasonably|attractively|richly|cheaply|fully|correctly) (?:valued|priced)\b"
    r"|\b(?:good|great|bad|poor|safe|smart|wise) (?:buy|investment|bet|entry|time to (?:buy|sell|invest))\b|\bworth (?:buying|investing|owning)\b"
    r"|\b(?:reasonable|attractive|cheap|expensive|bargain|fair) (?:price|valuation|level|entry)s?\b|\b(?:looks|seems|appears|is) (?:cheap|expensive|attractive)\b"
    r"|\bbargain\b|\b(?:buying|entry) opportunit(?:y|ies)\b|\b(?:you|investors|one) (?:should|may want to|might want to|could) consider\b"
    r"|\brecommend", re.I)
_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)


# ------------------------------------------------------------------------------------------------ the prompt
def prompt_of(pack: Dict[str, Any]) -> List[Dict[str, str]]:
    facts = "\n".join(str(x) for x in (pack.get("facts") or []))
    as_of = pack.get("asOf") or ""
    user = (f"Question: {str(pack.get('question') or '').strip()}\n\n"
            f"Facts (FinLit's own data{', as of ' + as_of if as_of else ''}):\n{facts}\n\n/no_think")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def clean(text: str) -> str:
    """The model's text without an empty thinking block, markdown emphasis or surrounding space; cut to MAX_TEXT at a sentence end."""
    t = _THINK.sub("", text or "").replace("<think>", "").replace("</think>", "")
    t = re.sub(r"\*\*|__|^#+\s*", "", t, flags=re.M).strip()
    if len(t) > MAX_TEXT:
        cut = t[:MAX_TEXT]
        end = max(cut.rfind(". "), cut.rfind(".\n"))
        t = cut[:end + 1] if end > 0 else cut
    return t


# ------------------------------------------------------------------------------------------------ the runner's own early check
def _val(tok: str) -> Tuple[float, int]:
    t = tok.replace(",", "").replace("−", "-").lstrip("+")
    return float(t), (len(t.split(".")[1]) if "." in t else 0)


def numbers(text: str) -> List[str]:
    return _NUM.findall(text or "")


def untraced(text: str, facts: Sequence[str]) -> List[str]:
    """The numbers of an answer that no fact holds (at the answer's own decimals). Small counts (0 to 10) and years are let through; the server
    runs the full figure check (ask/figcheck.py) on every answer anyway. Pure: tested."""
    have: List[float] = []
    for line in facts:
        for tok in numbers(str(line)):
            try:
                have.append(_val(tok)[0])
            except ValueError:
                continue
    out = []
    for tok in numbers(text):
        try:
            v, dec = _val(tok)
        except ValueError:
            continue
        if dec == 0 and (0 <= v <= 10 or 1990 <= v <= 2100):
            continue
        if not any(abs(round(h, dec) - v) < 10 ** -(dec + 1) or abs(abs(round(h, dec)) - abs(v)) < 10 ** -(dec + 1) for h in have):
            out.append(tok)
    return out


_UP = r"(?:increas|rise|risen|rising|rose|grew|grow|improv|climb|gain|expand|widen|jump|up(?=\s))"
_DOWN = r"(?:decreas|declin|fell|fall|drop|slip|shrank|shrink|narrow|contract|lower|eased|easing|eases|down(?=\s)|dip)"
_MOVE = re.compile(r"\b(" + _UP + r"|" + _DOWN + r")\w*\s+(?:\w+\s+){0,3}?from\s+(?:₹\s?)?([-−]?[\d,]+(?:\.\d+)?)(?:(?!\.\s)[^\n]){0,40}?\bto\s+(?:₹\s?)?([-−]?[\d,]+(?:\.\d+)?)", re.I)


def wrong_direction(text: str) -> List[str]:
    """"rose from A to B" with B below A, or "fell from A to B" with B above A: a small model's commonest slip, which a figure check cannot see
    (both figures are traced). Pure: tested."""
    out = []
    for m in _MOVE.finditer(text or ""):
        try:
            a, b = _val(m.group(2))[0], _val(m.group(3))[0]
        except ValueError:
            continue
        up = re.match(_UP.replace("(?=\\s)", ""), m.group(1), re.I) is not None
        if (up and b < a) or (not up and b > a):
            out.append(m.group(0)[:60])
    return out


# Task #814: the grounding check. A figure check cannot see a claim without a number (measured 18 Dec 2026 on 30 packs: "stablecoins are
# regulated by SEBI as securities", rules for peer-to-peer lenders, none of it in the pack). Every sentence that states something must take at
# least SUPPORT of its content words from the pack's facts or the question; a sentence that says what the facts do not hold is let through,
# but an answer made only of those says nothing the data rung does not show better. Calibrated on those 30: invented sentences scored 0.00 to
# 0.47, grounded ones 0.62 and above.
SUPPORT = 0.6
_STOP = frozenset("""the and that this with from have has had were was are for not but its their there these those which what when where who whom
how than then them they into onto over under about above below after before between during each every other some such only also more most less
many much very just both either neither does did doing done being been will would could should may might must can cannot shall facts fact
provide provided include includes including mention mentions mentioned show shows shown state states stated specific specifically data
information details detail available given explicitly however while although based according like same different various several certain
your yours""".split())
_WORD = re.compile(r"[a-z][a-z0-9'-]{3,}")
_ABSENT = re.compile(r"\b(?:do|does|did) not (?:include|provide|specify|mention|state|give|show|list|cover|contain|hold|say|explain|describe|report|discuss)|\bnot (?:provided|included|"
                     r"specified|mentioned|stated|given|available|listed|covered)|\bno (?:specific |exact |direct )?(?:figure|data|number|detail|information|"
                     r"mention|breakdown|list)s?\b|\b(?:is|are) not (?:in|part of) the facts\b", re.I)


def _stem(w: str) -> str:
    w = w.strip("'-").replace("'s", "")
    for suf, to in (("ies", "y"), ("ied", "y"), ("ings", ""), ("ing", ""), ("es", ""), ("ed", ""), ("s", ""), ("ly", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)] + to
    return w


def content_words(text: str) -> List[str]:
    return [_stem(w) for w in _WORD.findall((text or "").lower()) if w not in _STOP]


def sentences(text: str) -> List[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", text or "") if x.strip()]


def unsupported(text: str, facts: Sequence[str], question: str = "") -> Tuple[List[str], bool]:
    """(the sentences that state something the pack does not hold, whether any sentence states something at all). Pure: tested."""
    have = set(content_words("\n".join(str(x) for x in facts) + " " + (question or "")))
    low, stated = [], False
    for sent in sentences(text):
        ws = content_words(sent)
        if not ws or _ABSENT.search(sent):
            continue
        stated = True
        missing = sum(w not in have for w in ws)
        if missing >= 2 and (len(ws) - missing) / len(ws) < SUPPORT:      # one unmatched word in a short sentence is not a claim
            low.append(sent[:80])
    return low, stated


# The subject check, on the server before a pack is sent (ask/ownwriter.pack_of): a question goes to the writer only when its pack's facts hold at
# least COVER of the question's own distinctive words. Measured on the same 30 packs: the answers that moved a fact onto the wrong subject
# ("crypto is taxed at slab rates", from a line on shares) all came from packs that did not hold the question's subject word.
COVER = 0.75
GENERIC = frozenset(content_words(
    "compare compared comparison which latest quarter quarters show calculation compute calculate explain mean means work works year years last "
    "over between rise rose fall fell more than percentage points saw india indian companies company now current today why move moved does what "
    "each give build three four five list name main key how much many against across recent recently change changed"))


def coverage(question: str, facts: Sequence[str]) -> Tuple[float, List[str]]:
    """(share of the question's distinctive words the facts hold, the words missing). Pure: tested."""
    have = set(content_words("\n".join(str(x) for x in facts)))
    qw = [w for w in dict.fromkeys(content_words(question)) if w not in GENERIC]
    miss = [w for w in qw if w not in have]
    return (1.0 - len(miss) / len(qw) if qw else 1.0), miss


def early_check(text: str, pack: Dict[str, Any]) -> Optional[str]:
    """None when the answer may be sent; else why it is dropped here (the server would drop it too)."""
    if len(text.split()) < MIN_WORDS:
        return "short"
    if untraced(text, pack.get("facts") or []):
        return "untraced"
    if JUDGE.search(text):
        return "judges"
    if wrong_direction(text):
        return "direction"
    low, stated = unsupported(text, pack.get("facts") or [], str(pack.get("question") or ""))
    if low:
        return "unsupported"
    if not stated:
        return "says-nothing"
    return None


# ------------------------------------------------------------------------------------------------ the model
def model_dir(env: Optional[Dict[str, str]] = None) -> Path:
    env = os.environ if env is None else env
    return Path(env.get(MODEL_DIR_ENV) or Path.home() / ".cache" / "finlit-writer")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch_model(where: Optional[Path] = None, opener: Callable[..., Any] = urllib.request.urlopen) -> Path:
    """The pinned model file, downloaded once into `where` and checked against its SHA-256; a file that does not match is removed and fetched again
    (it is a download, never FinLit data). Raises ValueError when the download does not match."""
    where = where or model_dir()
    where.mkdir(parents=True, exist_ok=True)
    path = where / MODEL["file"]
    if path.exists() and path.stat().st_size == MODEL["bytes"] and _sha256(path) == MODEL["sha256"]:
        return path
    url = f"https://huggingface.co/{MODEL['repo']}/resolve/{MODEL['revision']}/{MODEL['file']}"
    part = path.with_suffix(".part")
    req = urllib.request.Request(url, headers={"User-Agent": "FinLit-offload/1"})
    with opener(req, timeout=120) as r, part.open("wb") as f:          # nosec B310 - a fixed https address
        while True:
            block = r.read(1 << 20)
            if not block:
                break
            f.write(block)
    if part.stat().st_size != MODEL["bytes"] or _sha256(part) != MODEL["sha256"]:
        part.unlink()
        raise ValueError("the model download does not match its pinned checksum")
    part.replace(path)
    return path


def load(path: Path, threads: Optional[int] = None) -> Callable[[List[Dict[str, str]]], Tuple[str, int]]:
    """A writer: messages -> (text, tokens). llama-cpp-python, quiet (verbose off), seeded."""
    from llama_cpp import Llama          # only on a runner that writes (writer-requirements.txt)
    llm = Llama(model_path=str(path), n_ctx=CTX, n_threads=threads or max(1, os.cpu_count() or 1), seed=SEED, verbose=False)

    def write(messages: List[Dict[str, str]]) -> Tuple[str, int]:
        got = llm.create_chat_completion(messages=messages, temperature=TEMPERATURE, top_p=0.8, max_tokens=MAX_TOKENS, seed=SEED)
        return str(got["choices"][0]["message"].get("content") or ""), int((got.get("usage") or {}).get("completion_tokens") or 0)
    return write


# ------------------------------------------------------------------------------------------------ the facts-only version (the server's fallback)
def facts_answer(pack: Dict[str, Any]) -> str:
    """No model: the pack's own lines, as the answer ladder's data rung shows them. The server's reduced run (dispatch.fallback) writes these, so
    the ledger never waits on a runner; they are marked writer "facts" and never count as the own writer's answers."""
    return "\n".join(str(x) for x in (pack.get("facts") or []) if str(x).strip())[:MAX_TEXT]


# ------------------------------------------------------------------------------------------------ compute (client.COMPUTE)
def compute(export: Dict[str, Any], writer: Optional[Callable[[List[Dict[str, str]]], Tuple[str, int]]] = None,
            clock: Callable[[], float] = time.monotonic, budget_s: Optional[float] = None) -> Dict[str, Any]:
    """The export's packs in, one answer per pack out: {"task", "asOf", "scope", "rows": [{"key", "text", "writer", "seconds", "tokens"}],
    "packs", "dropped": {reason: n}, "model", "promptVersion", "loadSeconds", "tokensPerSecond"}. `writer` is injected by the tests."""
    packs = [p for p in (export.get("packs") or []) if isinstance(p, dict) and p.get("key")]
    facts_only = export.get("mode") == "facts"
    out: Dict[str, Any] = {"task": TASK, "asOf": export.get("asOf"), "scope": "reduced" if facts_only else "full", "packs": len(packs),
                           "promptVersion": PROMPT_VERSION, "model": "facts" if facts_only else MODEL_ID}
    rows: List[Dict[str, Any]] = []
    dropped: Dict[str, int] = {}
    if facts_only:
        out.update(rows=[{"key": p["key"], "text": facts_answer(p), "writer": "facts", "seconds": 0.0, "tokens": 0} for p in packs if facts_answer(p)],
                   dropped={})
        return out
    t0 = clock()
    if writer is None:
        writer = load(fetch_model())
    out["loadSeconds"] = round(clock() - t0, 2)
    budget = BUDGET_S if budget_s is None else budget_s
    start, toks, gen_s = clock(), 0, 0.0
    for p in packs:
        if clock() - start > budget:
            dropped["time"] = dropped.get("time", 0) + 1
            continue
        t1 = clock()
        try:
            raw, n = writer(prompt_of(p))
        except Exception:        # noqa: BLE001 - one pack that fails is dropped; the run goes on
            dropped["error"] = dropped.get("error", 0) + 1
            continue
        took = clock() - t1
        text = clean(raw)
        why = early_check(text, p)
        if why:
            dropped[why] = dropped.get(why, 0) + 1
            continue
        toks, gen_s = toks + n, gen_s + took
        rows.append({"key": p["key"], "text": text, "writer": "model", "seconds": round(took, 2), "tokens": n})
    out.update(rows=rows, dropped=dropped, tokensPerSecond=round(toks / gen_s, 2) if gen_s > 0 else None)
    return out
