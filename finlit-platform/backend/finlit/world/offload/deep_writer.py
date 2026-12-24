"""Task #862 (FinLit AI plan A3-auto, step b): the deep report writer, the runner side (docs/finlit-ai/A3-AUTO.md).

The server sends, per queued deep report, the writer's brief (learn/autowrite/brief.py): each prose slot's brief, word range and the handles it
may use, each handle a figure of the fact file the writer cannot change. The runner (a free machine: GitHub Actions first, Kaggle second, as F6's
own-writer) writes each slot with our own open model and checks it here first: no digit outside a handle, only the slot's own handles, no markup,
no call or judgement word, inside its word range. A slot that fails is written once more with the reasons; a slot that fails again is sent back
empty with its reasons, and the server holds it (the C3 rule). The server checks every slot again with the full check
(learn/autowrite/handles.Registry.check) and the whole deep report audit before anything is kept.

The model: Qwen3 4B (Apache-2.0, the official GGUF pinned by revision and SHA-256), chosen by step b's measurement against F6's Qwen3 1.7B;
llama.cpp on Kaggle's GPU (the main route) or the Actions CPU (the fallback).

Standard library only at import (client.py imports this on every runner). Prints nothing (lint.py): never a brief, a figure or a slot's text in
a log.
"""
from __future__ import annotations

import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

TASK = "deep-writer"
PROMPT_VERSION = "a3auto-2026-12-20.1"
# The writer, chosen by step b's measurement (PR #1889, docs/finlit-ai/A3-AUTO.md): Qwen3 4B (Apache-2.0), the Qwen team's own GGUF at a pinned
# revision, 4-bit (Q4_K_M), checked against its SHA-256 before it is loaded; downloaded by the free machine, never by FinLit's server.
MODEL: Dict[str, Any] = {
    "name": "Qwen3-4B Q4_K_M (GGUF)", "licence": "Apache-2.0", "repo": "Qwen/Qwen3-4B-GGUF",
    "revision": "bc640142c66e1fdd12af0bd68f40445458f3869b", "file": "Qwen3-4B-Q4_K_M.gguf",
    "sha256": "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5", "bytes": 2497280256,
}
MODEL_NAME = f"{MODEL['repo']}@{MODEL['revision'][:12]}/{MODEL['file']}"
BUDGET_S = 170 * 60          # stop starting new docs after this (the workflow's limit is 200 minutes)
MAX_TOKENS = {"lead": 120, "short": 420, "long": 1000}     # a handle is about 10 tokens, so 450 words with their handles fit 1,000
CTX = 4096
TEMPERATURE, SEED = 0.2, 7       # F6's settings (world/offload/writer.py)
HANDLE = re.compile(r"\{\{\s*([A-Za-z0-9_.&\-/]+?)\s*(?:\|\s*([a-z]+)\s*)?\}\}")
FILTERS = {"signed", "fixed", "rose", "up", "grew", "higher", "widened", "gain", "above", "rise"}
_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)
# the site's call phrases (learn/checks.CALLS) and the judgement words (autowrite/handles.JUDGE), kept the same by a test
CALLS = (r"\b(should|must|consider|time to|good time to|investors may|you may|you can)\s+(buy|sell|hold|accumulate|exit|book profits?)\b",
         r"\b(buy|sell|accumulate)\s+(the|this|these|on|at|now|more)\b", r"(^|[.!?]\s+)(buy|sell|accumulate|avoid)\b",
         r"\b(target price|price target|upside of|downside of)\b", r"\btarget of\s*₹", r"\b(set-?up|entry (point|level|price)|break-?out|stop-?loss)\b",
         r"\b(hold|buy|sell) rating\b", r"\b(over-?valued|under-?valued|fairly valued|attractively valued)\b")
JUDGE = re.compile(r"\b(cheap(?:er|est)?|expensive|attractive(?:ly)?|undervalued|overvalued|bargain|multibagger|top picks?|must[- ]own|"
                   r"best (?:stock|share|company|bet|buy)s?|target(?:s|ed)?|recommend(?:s|ed|ation)?|"
                   # 23 Dec 2026 (the CPU dry run wrote "reasonable returns", "robust"): verdicts, not figures (STANDARD.md, no rating words);
                   # words the standard itself uses to describe (strong or weak quarters, a stable share) stay allowed
                   r"reasonabl[ey]|healthy|robust|solid|impressive(?:ly)?|stellar|remarkabl[ey]|excellent|un-?favou?rabl[ey]|favou?rabl[ey]|"
                   r"concerning|worrying|disappointing|encouraging|promising)\b", re.I)
OTHER_SITES = re.compile(r"multibagg|screener\.in|tickertape|moneycontrol|trendlyne|valueresearch", re.I)

SYSTEM = (
    "You write sections of FinLit's deep industry reports, for Indian investors who want to understand an industry. FinLit's code has already "
    "made every table and figure; you write only the connecting prose of one slot. You never type a digit. Every figure, date, count, year or "
    "percentage you use is a handle from the list, copied exactly as {{id}}, and FinLit fills it in. Use a handle only for what its meaning "
    "says. Write clear, plain English sentences that explain what the figures show and why it matters, in the brief's order. Describe what "
    "the facts show; never advise: never tell the reader to buy, sell, hold, invest, add, reduce, avoid or accumulate, never name a price "
    "target, never call anything cheap, expensive, attractive, undervalued or the best. Never add a fact that is not in the handles or the "
    "brief. Write plain text: no headings, lists, markdown or links, unless the brief asks for a title line or table rows."
)


def kind_of(slot: Dict[str, Any]) -> str:
    sid = slot.get("id") or ""
    if sid.endswith(".lead"):
        return "lead"
    hi = (slot.get("words") or [0, 300])[1]
    return "long" if hi > 150 else "short"


def prompt_of(doc: Dict[str, Any], slot: Dict[str, Any], why: Optional[List[str]] = None) -> List[Dict[str, str]]:
    lo, hi = (slot.get("words") or [0, 300])[:2]
    lines = "\n".join(f"{{{{{h['id']}}}}} = {h['text']}  ({h['means']})" for h in slot.get("handles") or [])
    # what every slot of the doc shares comes first (the system text, the rules, the report), so llama.cpp reuses its evaluated prefix
    system = f"{SYSTEM}\n\nRules: {doc.get('rules') or ''}\n\nReport: {doc.get('title')} ({doc.get('level')}), figures as of {doc.get('as_of')}."
    user = (f"Slot: {slot.get('id')}\nWhat to write: {slot.get('brief')}\n"
            f"Length: {lo} to {hi} words.\n\nHandles you may use (write the part in braces exactly):\n{lines}")
    if why:
        user += ("\n\nYour last answer could not be used: " + "; ".join(why[:6]) + ". Write it again and fix these: put every figure as a handle "
                 "from the list, never a digit.")
    return [{"role": "system", "content": system}, {"role": "user", "content": user + "\n\n/no_think"}]


def clean(text: str) -> str:
    t = _THINK.sub("", text or "").replace("<think>", "").replace("</think>", "")
    t = re.sub(r"\*\*|__|^#+\s*|^\s*[-*•]\s+", "", t, flags=re.M)
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


# ------------------------------------------------------------------------------------------------ figures the model copied: bound to handles
# a figure as a writer may write it: an optional sign and ₹, the number, an optional unit (the handle texts are "₹4,31,287 Cr", "22.2×", "19.8%")
FIG = re.compile(r"(?<![\w.{])([−\-+]?)(₹\s?)?(\d[\d,]*(?:\.\d+)?)(\s?(?:%|×|x\b|times\b|crore\b|Cr\b))?(?:\s(?:Cr|crore)\b)?")
UNIT = {"%": "%", "×": "x", "x": "x", "times": "x", "cr": "cr", "crore": "cr", "": ""}
GROUP_WORDS = re.compile(r"\b(median|combined|together|overall|total|all|average|industry|sector|sub-industry|macro sector|group|companies|"
                         r"makers|banks|lenders|firms|players|peers|largest|five|ten)\b", re.I)
UP = re.compile(r"\b(rose|risen|rise|rises|grew|grow|grows|growth of|increased|increase of|up|higher|gained|gain of|climbed|jumped|widened|"
                r"improved|expanded)\W+(?:\w+\W+){0,3}$", re.I)
DOWN = re.compile(r"\b(fell|fall|falls|fallen|declined|decline of|decreased|decrease of|down|lower|dropped|drop of|slipped|narrowed|shrank|"
                  r"contracted|lost)\W+(?:\w+\W+){0,3}$", re.I)


def _key(num: str, unit: str) -> Tuple[str, str]:
    n = num.replace(",", "")
    if "." in n:
        n = n.rstrip("0").rstrip(".")
    return n, UNIT.get((unit or "").strip().lower(), "")


def _handle_keys(slot: Dict[str, Any]) -> Dict[Tuple[str, str], List[Dict[str, Any]]]:
    out: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for h in slot.get("handles") or []:
        m = FIG.fullmatch(h["text"].strip()) or FIG.match(h["text"].strip())
        if not m or m.group(0).strip() != h["text"].strip():
            continue
        unit = "cr" if (m.group(2) or "").strip() == "₹" or "Cr" in h["text"] else (m.group(4) or "")
        out.setdefault(_key(m.group(3), unit), []).append(h)
    return out


def _subject(hid: str) -> str:
    p = hid.split(".")
    return p[1] if p[0] in ("c", "r", "k") and len(p) >= 3 else ""        # k.: a company's own KPI (task #887)


def _names(slot: Dict[str, Any]) -> Dict[str, str]:
    """{symbol: the company's name as the slot's handles write it}."""
    return {h["id"].split(".")[1]: h["text"] for h in slot.get("handles") or [] if h["id"].startswith("c.") and h["id"].endswith(".name")}


def _named(sentence: str, names: Dict[str, str]) -> set:
    low = HANDLE.sub(" ", sentence).lower()          # a name in the words, never inside a handle's id ({{k.HDFCBANK.gnpa}} names no one)
    out = {s for s, nm in names.items() if nm and (nm.lower() in low or (len(nm.split()[0]) >= 4 and nm.split()[0].lower() in low))}
    out |= {_subject(m.group(1)) for m in HANDLE.finditer(sentence) if m.group(1).endswith(".name")}
    return {x for x in out if x}


# A label number the slot's handles name in words ("held by the ten largest"): the model writes "the top 10 companies hold {{g.top10}}", a
# label, not a figure of its own (23 Dec 2026, the CPU dry run: 4 of its first 9 slots held for it). It is written as the handle's word.
NUM_WORDS = {"2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine", "10": "ten",
             "12": "twelve", "15": "fifteen", "20": "twenty", "25": "twenty-five", "50": "fifty", "100": "hundred"}
RANK_WORDS = r"largest|biggest|smallest|top|bottom"
STOP = frozenset("a an the of in on to and or its it is was by for at as from with over under a year's company's group's".split()) - {"group's"}


def label_words(slot: Dict[str, Any]) -> Dict[str, str]:
    """{digit: word} for the numbers the slot's handles name as labels ("the five largest", "top ten"). Pure: tested."""
    means = " ".join(str(h.get("means") or "") for h in slot.get("handles") or []).lower()
    return {d: w for d, w in NUM_WORDS.items() if re.search(rf"\b(?:{RANK_WORDS})\s+{w}\b|\b{w}\s+(?:{RANK_WORDS})\b", means)}


def labels_in_words(text: str, slot: Dict[str, Any]) -> str:
    lw = label_words(slot)
    if not lw:
        return text
    text = re.sub(rf"\b({RANK_WORDS})\s+(\d+)\b", lambda m: f"{m.group(1)} {lw[m.group(2)]}" if m.group(2) in lw else m.group(0), text)
    return re.sub(rf"\b(\d+)\s+({RANK_WORDS})\b", lambda m: f"{lw[m.group(1)]} {m.group(2)}" if m.group(1) in lw else m.group(0), text)


def _terms(s: str) -> set:
    return {w for w in re.findall(r"[a-z][a-z'\-]*", (s or "").lower()) if len(w) > 2 and w not in STOP}


def by_meaning(sentence: str, cands: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Handles that share one value, narrowed to the one whose meaning's own words (those the others' meanings lack) the sentence uses;
    all of them when none or more than one does. Pure: tested."""
    said = _terms(HANDLE.sub(" ", sentence))
    own = []
    for h in cands:
        others = set().union(*[_terms(o.get("means") or "") for o in cands if o is not h])
        own.append(len((_terms(h.get("means") or "") - others) & said))
    best = max(own) if own else 0
    hits = [h for h, n in zip(cands, own) if n == best]
    return hits if best > 0 and len(hits) == 1 else cands


def bind(text: str, slot: Dict[str, Any]) -> Tuple[str, List[str]]:
    """The model's text with every figure it copied from its handle list put back as that handle; a figure that is no handle's, or that two
    handles share with nothing in the sentence to tell them apart, stays and is reported (the slot is then written again or held)."""
    text = labels_in_words(text or "", slot)
    keys = _handle_keys(slot)
    names = _names(slot)
    problems: List[str] = []
    out = []
    for sent in re.findall(r"(?:[^.!?]|[.!?](?=\d))+(?:[.!?]+|$)", text or "") or [text or ""]:
        named = _named(sent, names)
        pieces, last = [], 0
        for m in FIG.finditer(sent):
            if HANDLE.search(sent[max(0, m.start() - 2):m.end() + 2]) and "{" in sent[max(0, m.start() - 2):m.start()]:
                continue
            sign, rupee, num, unit = m.group(1), m.group(2), m.group(3), m.group(4) or ""
            unit = "cr" if rupee or re.search(r"Cr|crore", m.group(0)) else unit
            cands = keys.get(_key(num, unit)) or []
            if len(cands) > 1:
                mine = [h for h in cands if _subject(h["id"]) in named] or \
                       ([h for h in cands if not _subject(h["id"])] if not named or GROUP_WORDS.search(sent) else [])
                cands = mine if mine else cands
            if len(cands) > 1:
                cands = by_meaning(sent, cands)        # the sentence's own words settle it ("of the group's value", "one-year return")
            if len(cands) > 1 and all(h["id"].startswith("p.") for h in cands):
                cands = cands[:1]                  # the same figure of the team's pack in two places (a label, no live mark): either is the pack's
            if len({(h["id"]) for h in cands}) != 1:
                if cands:
                    problems.append(f"{m.group(0).strip()!r} could be any of {', '.join(h['id'] for h in cands[:3])}: name whose it is or use the handle")
                continue
            h = cands[0]
            flt = ""
            if sign in ("-", "−", "+") and h.get("sign"):
                if (sign == "+") != (h["sign"] == "+"):
                    problems.append(f"{m.group(0).strip()!r} has the wrong sign")
                    continue
                flt = "|signed"
            pieces.append(sent[last:m.start()] + "{{" + h["id"] + flt + "}}")
            last = m.end()
        pieces.append(sent[last:])
        out.append("".join(pieces))
    return "".join(out), problems


WORDS = {"rose": ("rose", "fell"), "up": ("up", "down"), "grew": ("grew", "fell"), "higher": ("higher", "lower"), "widened": ("widened", "narrowed"),
         "gain": ("gain", "loss"), "above": ("above", "below"), "rise": ("rise", "fall")}


def _word(m: "re.Match[str]", sign: Dict[str, Optional[str]]) -> str:
    w = WORDS.get(m.group(2) or "")
    sg = sign.get(m.group(1))
    return (w[0] if sg == "+" else w[1]) if w and sg else " x "


def attribution(text: str, slot: Dict[str, Any]) -> List[str]:
    """A company's figure only in a sentence about that company (or right after one), a group figure in a sentence about one company only with
    a word that says it is the group's (median, combined, industry ...), and the words before a change agreeing with its sign."""
    names = _names(slot)
    sign = {h["id"]: h.get("sign") for h in slot.get("handles") or []}
    out: List[str] = []
    prev: set = set()
    for sent in re.findall(r"(?:[^.!?]|[.!?](?=\d)|[.](?=[A-Za-z0-9_&-]+[.|}]))+(?:[.!?]+|$)", text or ""):
        named = _named(sent, names) or prev
        for m in HANDLE.finditer(sent):
            hid = m.group(1)
            subj = _subject(hid)
            if hid.endswith(".name"):
                continue
            if subj and named and subj not in named:
                out.append(f"{{{{{hid}}}}} is {names.get(subj, subj)}'s figure, in a sentence about {', '.join(sorted(names.get(x, x) for x in named))}")
            elif not subj and hid.split(".")[0] in ("g", "q", "s") and len(_named(sent, names)) == 1 and not GROUP_WORDS.search(sent):
                out.append(f"{{{{{hid}}}}} is the group's figure, in a sentence about one company")
            sg = sign.get(hid)
            if sg and m.group(2) not in ("signed",) and m.group(2) not in ("rose", "up", "grew", "higher", "widened", "gain", "above", "rise"):
                before = HANDLE.sub(lambda x: _word(x, sign), sent[:m.start()])     # a word handle reads as the word it will be
                if (UP.search(before) and sg == "−") or (DOWN.search(before) and sg == "+"):
                    out.append(f"the words before {{{{{hid}}}}} say the wrong direction (it {'rose' if sg == '+' else 'fell'})")
        prev = _named(sent, names) or prev
    return out


# a claim that ranks: "the highest P/E", "the largest by value", "the lowest margin"
TOP = re.compile(r"\b(highest|largest|biggest|most|top|best-performing|fastest|strongest|leads?|leading)\b", re.I)
BOTTOM = re.compile(r"\b(lowest|smallest|least|weakest|slowest|worst)\b", re.I)


def _value(h: Dict[str, Any]) -> Optional[float]:
    m = FIG.search(h.get("text") or "")
    if not m:
        return None
    v = float(m.group(3).replace(",", ""))
    neg = (m.group(1) in ("-", "−")) or (h.get("text") or "").startswith("−") or h.get("sign") == "−"
    return -v if neg else v


def superlatives(text: str, slot: Dict[str, Any]) -> List[str]:
    """A sentence that calls a company's figure the highest (or the lowest) holds the slot unless it is, among every company of that figure the
    slot was offered (the brief's own list: the companies the table shows). Measured 20 Dec 2026: the writer called Maruti Suzuki's P/E of 31.6x
    the highest beside TVS Motor's 53.9x, and its one-year return of -16.8% the highest."""
    by_field: Dict[str, Dict[str, float]] = {}
    for h in slot.get("handles") or []:
        p = h["id"].split(".")
        if p[0] in ("c", "r") and len(p) >= 3 and not h["id"].endswith(".name"):
            v = _value(h)
            if v is not None:
                by_field.setdefault(".".join(p[2:]), {})[p[1]] = v
    names = _names(slot)
    out: List[str] = []
    sentences = re.findall(r"(?:[^.!?]|[.!?](?=\d)|[.](?=[A-Za-z0-9_&-]+[.|}]))+(?:[.!?]+|$)", text or "")
    clauses = [c for sent in sentences for c in re.split(r";|\bwhile\b|\bwhereas\b|\bbut\b|\bfollowed by\b|\bthen\b|\band\b(?=\s+[A-Za-z&{])", sent)]
    for sent in clauses:
        words_only = re.sub(r"\b(second|third|fourth|fifth|next|among the)\s+(highest|largest|biggest|lowest|smallest)\b", " ",
                            HANDLE.sub(" ", sent), flags=re.I)
        up, down = TOP.search(words_only), BOTTOM.search(words_only)
        if not (up or down) or (up and down):
            continue
        for m in HANDLE.finditer(sent):
            p = m.group(1).split(".")
            if p[0] not in ("c", "r") or len(p) < 3 or m.group(1).endswith(".name"):
                continue
            field, sym = ".".join(p[2:]), p[1]
            vals = by_field.get(field) or {}
            if sym not in vals or len(vals) < 2:
                continue
            best = max(vals, key=vals.get) if up else min(vals, key=vals.get)
            if vals[sym] != vals[best]:
                out.append(f"calls {names.get(sym, sym)}'s {field} the {'highest' if up else 'lowest'}, but {names.get(best, best)}'s is "
                           f"{'higher' if up else 'lower'}")
    return out


MORE = re.compile(r"\b(higher|greater|more|larger|bigger|faster|stronger|above|ahead of|exceeds?|exceeded|outpac\w*|wider|better)\b", re.I)
LESS = re.compile(r"\b(lower|less|smaller|slower|weaker|below|behind|trails?|trailed|narrower|worse)\b", re.I)
RISE = re.compile(r"\b(rose|risen|rises|grew|increased|climbed|jumped|widened|improved|expanded|up)\b", re.I)
FALL = re.compile(r"\b(fell|fallen|falls|declined|decreased|dropped|slipped|narrowed|shrank|contracted|down)\b", re.I)


def _unit(text: str) -> str:
    return "%" if "%" in text else "x" if "×" in text else "cr" if "Cr" in text else ""


def comparisons(text: str, slot: Dict[str, Any]) -> List[str]:
    """A clause that compares two figures must agree with them (the coordinator, 20 Dec 2026; 1.7B wrote "a higher return on equity of 12.3%"
    beside 19.8%): "X of {{a}}, higher than Y's {{b}}" holds the slot unless a > b (lower, less, slower ... unless a < b); "from {{a}} to {{b}}"
    after rose, grew, widened ... unless b > a (fell, narrowed ... unless b < a). Only two figures of the same unit in one clause are compared."""
    byid = {h["id"]: h for h in slot.get("handles") or []}
    out: List[str] = []
    sentences = re.findall(r"(?:[^.!?]|[.!?](?=\d)|[.](?=[A-Za-z0-9_&-]+[.|}]))+(?:[.!?]+|$)", text or "")
    def field(hid: str) -> str:
        p = hid.split(".")
        return ".".join(p[2:]) if p[0] in ("c", "r") and len(p) >= 3 else ""

    for sent in sentences:
        seen: List[Dict[str, Any]] = []                  # figures of the earlier clauses of this sentence
        for clause in re.split(r";|\bwhile\b|\bwhereas\b|\bbut\b|\bfollowed by\b", sent):
            hs = [(m, byid.get(m.group(1))) for m in HANDLE.finditer(clause) if m.group(1) in byid and not m.group(2)]
            if not re.search(r"\bthan\b", clause):
                # "A earns 19.8% while B has a higher return on equity of 12.3% and a lower P/E of 31.6x": each figure with a comparing word
                # right before it is compared with the same figure of another company earlier in the sentence
                last = 0
                for m, h in hs:
                    lead = HANDLE.sub(" ", clause[last:m.start()])
                    last = m.end()
                    if not h or _value(h) is None or not field(h["id"]):
                        continue
                    prev = [x for x in seen if field(x["id"]) == field(h["id"]) and x["id"].split(".")[1] != h["id"].split(".")[1]]
                    if not prev:
                        continue
                    a, b = _value(h), _value(prev[-1])
                    if MORE.search(lead) and not LESS.search(lead) and not a > b:
                        out.append(f"calls {h['text']} higher than {prev[-1]['text']}")
                    elif LESS.search(lead) and not MORE.search(lead) and not a < b:
                        out.append(f"calls {h['text']} lower than {prev[-1]['text']}")
            seen += [h for m, h in hs if h and _value(h) is not None]
            hs = [(m, h) for m, h in hs if _value(h) is not None and not h["id"].endswith(".name")]
            if len(hs) != 2 or _unit(hs[0][1]["text"]) != _unit(hs[1][1]["text"]):
                continue
            (m1, h1), (m2, h2) = hs
            a, b = _value(h1), _value(h2)
            between = HANDLE.sub(" ", clause[m1.end():m2.start()])
            before = HANDLE.sub(" ", clause[:m1.start()])
            fromto = re.search(r"\bfrom\s*$", before) and re.fullmatch(r"\s*(?:a year earlier\s*|the quarter before\s*|,\s*)?to\s*", between)
            if fromto:
                if RISE.search(before) and not b > a:
                    out.append(f"says it rose from {h1['text']} to {h2['text']}")
                elif FALL.search(before) and not b < a:
                    out.append(f"says it fell from {h1['text']} to {h2['text']}")
                continue
            if not re.search(r"\bthan\b|\bagainst\b|\bcompared with\b|\bversus\b|\bvs\b", between + " " + before, re.I):
                continue
            words_ = between + " " + before
            if MORE.search(words_) and not LESS.search(words_) and not a > b:
                out.append(f"calls {h1['text']} higher than {h2['text']}")
            elif LESS.search(words_) and not MORE.search(words_) and not a < b:
                out.append(f"calls {h1['text']} lower than {h2['text']}")
    return out


def capitalise(text: str) -> str:
    """Sentences start with a capital (the 4B model wrote all in lower case)."""
    return re.sub(r"(^|[.!?]\s+|\n\s*)([a-z])", lambda m: m.group(1) + m.group(2).upper(), text or "")


def words(text: str) -> int:
    return len(HANDLE.sub("x", text or "").split())


# words with a digit that are names, not figures (STANDARD.md uses them): "2/3-wheelers", "52-week high"
NAME_DIGITS = re.compile(r"\b2/3-wheelers?\b|\b52-week\b|\bFY\d\d\b", re.I)
YEAR = re.compile(r"\b(?:19|20)\d\d\b")


def bare_figures(text: str, label_texts: List[str]) -> List[str]:
    """The tokens with a digit that are not inside a handle, not a name with a digit, and not a year (or FY label) one of the slot's handles
    already writes: what the writer typed as a figure of its own. Shared with the server's check (autowrite/handles.Registry.check)."""
    years = {y for t in label_texts for y in YEAR.findall(t)} | {f.upper() for t in label_texts for f in re.findall(r"\bFY\d\d\b", t, re.I)}
    bare = NAME_DIGITS.sub(lambda m: m.group(0) if m.group(0).upper().startswith("FY") else " ", HANDLE.sub(" ", text or ""))
    out = []
    for tok in re.findall(r"\S*\d\S*", bare):
        core = tok.strip(".,;:()'\"")
        if YEAR.fullmatch(core) and core in years or core.upper() in years:
            continue
        out.append(tok)
    return out


def unchanged(text: str, slot: Dict[str, Any]) -> List[str]:
    """"Unchanged" (flat, steady, held at ...) said of a figure and the different figure it is compared with: "margin held at {{a}} against
    {{b}}" with 23.7% and 25.8% holds the slot, so the writer tries again (#862, 24 Dec 2026, AI-CONTENT's scan of the deep reports). The
    same rule as the answer check and the server (ask/consistency.py, standard library only)."""
    from ...ask.consistency import unchanged_mismatch
    byid = {h["id"]: h for h in slot.get("handles") or []}
    shown = HANDLE.sub(lambda m: byid[m.group(1)]["text"] if m.group(1) in byid else m.group(0), text or "")
    return [f"says unchanged (flat, steady, held) of two different figures: {pair}; say how it moved" for pair in unchanged_mismatch(shown)]


def check(text: str, slot: Dict[str, Any]) -> List[str]:
    """The runner's own check of one slot (the server checks again, in full)."""
    allowed = {h["id"] for h in slot.get("handles") or []}
    out: List[str] = []
    for m in HANDLE.finditer(text or ""):
        if m.group(1) not in allowed:
            out.append(f"{{{{{m.group(1)}}}}} is not in the list")
        if m.group(2) and m.group(2) not in FILTERS:
            out.append(f"|{m.group(2)} is not a filter")
    bare = HANDLE.sub(" ", text or "")
    digits = bare_figures(text, [h["text"] for h in slot.get("handles") or []])
    if digits:
        out.append(f"digits typed outside a handle: {', '.join(repr(d) for d in digits[:4])}")
    if "{{" in bare or "}}" in bare:
        out.append("a broken handle")
    if re.search(r"<[a-zA-Z/][^>]*>", bare):
        out.append("markup")
    for pat in CALLS:
        if re.search(pat, bare, re.I):
            out.append("advice words")
            break
    if JUDGE.search(bare):
        out.append(f"a judgement word ({JUDGE.search(bare).group(0)})")
    if OTHER_SITES.search(bare):
        out.append("names another website")
    lo, hi = (slot.get("words") or [0, 10 ** 6])[:2]
    n = words(text)
    if not text.strip() and lo:
        out.append("empty")
    elif n < int(lo * 0.7):
        out.append(f"too short ({n} words, at least {lo})")
    elif n > int(hi * 1.5) + 10:
        out.append(f"too long ({n} words, at most {hi})")
    return out + own_basis(text, slot)


# a KPI each company prints on its own base (the KPI registry's comparableAcrossCompanies false: NIM, PCR, credit cost; task #887, #1962) is read
# against the company's own past only: never ranked, never set against another company's figure (the coordinator, 21 Dec 2026)
ACROSS = re.compile(r"\b(highest|lowest|largest|smallest|biggest|best|worst|top|bottom|most|least|leads?|leading|led|ranks?|ranked|ranking|"
                    r"among|peers?|rivals?|versus|vs\.?|ahead of|behind|median|average|compared with (?:the )?(?:other|rest|its peers|peers)|"
                    r"than (?:the other|other|its peers|peers|the rest)|of the (?:banks|lenders|companies|insurers|leaders))\b", re.I)


def own_basis(text: str, slot: Dict[str, Any]) -> List[str]:
    """Held: a KPI marked own basis in a sentence that ranks or compares companies, next to another company's figure of the same KPI, or in a
    sentence naming more than one company."""
    alone = {h["id"] for h in slot.get("handles") or [] if h.get("alone")}
    if not alone:
        return []
    names = _names(slot)
    out: List[str] = []
    for sent in re.findall(r"(?:[^.!?]|[.!?](?=\d)|[.](?=[A-Za-z0-9_&-]+[.|}]))+(?:[.!?]+|$)", text or ""):
        ids = [m.group(1) for m in HANDLE.finditer(sent)]
        mine = [i for i in ids if i in alone]
        if not mine:
            continue
        kpis = {i.split(".", 2)[2] for i in mine}
        same = {i.split(".")[1] for i in ids if i.startswith("k.") and i.split(".", 2)[2] in kpis}
        words_only = HANDLE.sub(" ", sent)
        why = ("it is set against another company's figure" if len(same) > 1 else
               "the sentence names more than one company" if len(_named(sent, names)) > 1 else
               f"the sentence ranks or compares companies ({ACROSS.search(words_only).group(0)})" if ACROSS.search(words_only) else "")
        if why:
            out.append(f"{{{{{mine[0]}}}}} is printed on each company's own basis and is never compared across companies: {why}")
    return out


Writer = Callable[[List[Dict[str, str]], int], Tuple[str, int]]


def fetch_model(where: Any = None, opener: Any = None) -> Any:
    """The pinned model file, downloaded once and checked against its SHA-256 (F6's way, world/offload/writer.fetch_model, for this pin); a
    download that does not match is removed and refused."""
    import hashlib
    import os
    import urllib.request
    from pathlib import Path
    where = Path(where or os.environ.get("OFFLOAD_MODEL_DIR") or Path.home() / ".cache" / "finlit-writer")
    where.mkdir(parents=True, exist_ok=True)
    path = where / MODEL["file"]

    def sha(p: Path) -> str:
        h = hashlib.sha256()
        with p.open("rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        return h.hexdigest()
    if path.exists() and path.stat().st_size == MODEL["bytes"] and sha(path) == MODEL["sha256"]:
        return path
    url = f"https://huggingface.co/{MODEL['repo']}/resolve/{MODEL['revision']}/{MODEL['file']}"
    part = path.with_suffix(".part")
    req = urllib.request.Request(url, headers={"User-Agent": "FinLit-offload/1"})
    with (opener or urllib.request.urlopen)(req, timeout=120) as r, part.open("wb") as f:     # nosec B310 - a fixed https address
        while True:
            block = r.read(1 << 20)
            if not block:
                break
            f.write(block)
    if part.stat().st_size != MODEL["bytes"] or sha(part) != MODEL["sha256"]:
        part.unlink()
        raise ValueError("the model download does not match its pinned checksum")
    part.replace(path)
    return path


# the site's rules for automated reads (the coordinator, 21 Dec 2026, 13:55 UTC): batch routes only, never a single company's on-demand route
# (the build queue allows 30 an hour per address), one call per 15 s, and stop at the first refusal (429 or 403)
PAUSE_S = 15.0
REFUSED = (403, 429)


class Refused(Exception):
    """The site refused a read: the run reads nothing more, and the docs left wait for next week's run."""


def polite(drf: Any, pause: float = PAUSE_S, sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic) -> Any:
    """scripts/deep_report_facts.py as the runner may use it, whichever version the checkout holds: every call to the site (its `get`, which
    every reader of the script goes through) one at a time at least `pause` seconds apart, one try (no quick retry), each path read once per
    run, and after a refusal (429 or 403) nothing more; single-company calls off whatever the script's default (`SINGLE_ROUTE`, and every
    financials entry point: `fetch_financials` and, since A13's #2018, `fetch_financials_all`), so the companies the batch does not hold keep
    their blank and its reason: never prepared on demand, never filled from elsewhere. The A3 sessions' script is not changed."""
    import inspect
    raw, cache, state = drf.get, {}, {"last": None, "refused": False}

    def get(base: str, path: str, tries: int = 1) -> Any:
        if state["refused"]:
            raise Refused(path)
        if path in cache:
            return cache[path]
        if state["last"] is not None and clock() - state["last"] < pause:
            sleep(pause - (clock() - state["last"]))
        state["last"] = clock()
        try:
            got = raw(base, path, tries=1)
        except Exception as exc:              # noqa: BLE001
            if getattr(exc, "code", None) in REFUSED:
                state["refused"] = True
                raise Refused(path) from exc
            raise
        cache[path] = got
        return got

    def batch_only(fin: Callable[..., Any]) -> Callable[..., Any]:
        off = "single_route" in inspect.signature(fin).parameters

        def call(base: str, symbols: List[str], prepare: List[str], *args: Any, **kw: Any) -> Any:
            if off:
                kw["single_route"] = False
            return fin(base, symbols, [], *args, **kw)
        return call

    drf.get = get
    if hasattr(drf, "SINGLE_ROUTE"):
        drf.SINGLE_ROUTE = False
    for name in ("fetch_financials", "fetch_financials_all"):
        if callable(getattr(drf, name, None)):
            setattr(drf, name, batch_only(getattr(drf, name)))
    return drf


def facts_only(export: Dict[str, Any]) -> Dict[str, Any]:
    """The server's reduced run: no model on the server, so nothing is written (the docs wait for the next run)."""
    return {"task": TASK, "promptVersion": PROMPT_VERSION, "asOf": export.get("asOf"), "docs": [], "scope": "reduced"}


def run(export: Dict[str, Any], writer: Optional["Writer"] = None, facts_of: Optional[Callable[[str], Dict[str, Any]]] = None,
        base: str = "https://finlitventures.com") -> Dict[str, Any]:
    """The runner's whole task (client.COMPUTE): for each doc the export names, its fact file from FinLit's public routes (scripts/
    deep_report_facts.py, as the A3 sessions build it), the code-filled report and the writer's brief (learn/autowrite), the prose (compute),
    and back to the server: {doc_id, mode, facts, slots, seconds, tokens} per doc. The backend package is imported here only (a full checkout on
    this runner); `writer` and `facts_of` are injected by the tests."""
    import importlib.util
    import time as _t
    from pathlib import Path
    from ...learn.autowrite import brief as B
    from ...learn.autowrite import handles as H
    from ...learn.autowrite import sections as S
    if facts_of is None:
        spec = importlib.util.spec_from_file_location("deep_report_facts", Path(__file__).resolve().parents[3] / "scripts" / "deep_report_facts.py")
        drf = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(drf)          # type: ignore[union-attr]
        polite(drf)

        def facts_of(doc_id: str) -> Dict[str, Any]:
            return drf.build(doc_id, base, 25)
    if writer is None:
        writer = load(fetch_model())
    out = {"task": TASK, "promptVersion": PROMPT_VERSION, "asOf": export.get("asOf"), "model": MODEL_NAME, "docs": [], "dropped": {}}
    start = _t.monotonic()
    for d in export.get("docs") or []:
        if _t.monotonic() - start > BUDGET_S:
            out["dropped"]["time"] = out["dropped"].get("time", 0) + 1
            continue
        try:
            facts = facts_of(d["doc_id"])
        except Refused:                       # the site refused: nothing more is read this run; the docs left wait for next week
            out["dropped"]["refused"] = out["dropped"].get("refused", 0) + 1
            continue
        except Exception:                     # noqa: BLE001 - a doc whose facts cannot be read waits for the next run
            out["dropped"]["facts"] = out["dropped"].get("facts", 0) + 1
            continue
        reg = H.Registry(facts)
        rep = S.skeleton(facts, reg, doc_id=d["doc_id"])
        got = compute({"docs": [B.doc_brief(rep, reg, facts)]}, writer=writer)
        r = (got.get("docs") or [{}])[0]
        out["docs"].append({"doc_id": d["doc_id"], "mode": d.get("mode") or "new", "facts": facts, "slots": r.get("slots") or {},
                            "held": r.get("held") or {}, "seconds": r.get("seconds") or 0.0, "tokens": r.get("tokens") or 0})
    return out


def load(path: Any, threads: Optional[int] = None) -> Writer:
    """A writer: (messages, max_tokens) -> (text, tokens), on F6's pinned model file with F6's settings (temperature, seed); the answer length
    is the slot's (a 400-word section is longer than F6's short answers)."""
    import os

    from llama_cpp import Llama          # only on a runner that writes (runners/writer-requirements.txt)
    gpu = int(os.environ.get("OFFLOAD_GPU_LAYERS") or 0)        # Kaggle's GPU: every layer on it (-1); Actions' CPU: 0
    llm = Llama(model_path=str(path), n_ctx=CTX, n_threads=threads or max(1, os.cpu_count() or 1), seed=SEED, verbose=False, n_gpu_layers=gpu)

    def write(messages: List[Dict[str, str]], max_tokens: int) -> Tuple[str, int]:
        got = llm.create_chat_completion(messages=messages, temperature=TEMPERATURE, top_p=0.8, max_tokens=max_tokens, seed=SEED)
        return str(got["choices"][0]["message"].get("content") or ""), int((got.get("usage") or {}).get("completion_tokens") or 0)
    return write


def compute(export: Dict[str, Any], writer: Optional[Writer] = None,
            clock: Callable[[], float] = time.monotonic, budget_s: Optional[float] = None, retries: int = 1) -> Dict[str, Any]:
    """The export's briefs in ({"docs": [doc brief, ...]}), the prose out: {"task", "promptVersion", "model", "docs": [{"doc_id", "slots":
    {id: text}, "held": {id: [reasons]}, "first_try": n, "retried": n, "seconds", "tokens"}], "dropped": {reason: n}, "tokensPerSecond"}.
    `writer` ((messages, max_tokens) -> (text, tokens)) is injected by the tests; on a runner it is F6's pinned model."""
    docs = [d for d in (export.get("docs") or []) if isinstance(d, dict) and d.get("doc_id")]
    out: Dict[str, Any] = {"task": TASK, "promptVersion": PROMPT_VERSION, "asOf": export.get("asOf"), "docs": [], "dropped": {}}
    t0 = clock()
    if writer is None:
        writer = load(fetch_model())         # the pinned model, fetched and checked against its SHA-256, loaded on this machine only
        out["model"] = MODEL_NAME
    else:
        out["model"] = export.get("model") or "injected"
    out["loadSeconds"] = round(clock() - t0, 2)
    budget = BUDGET_S if budget_s is None else budget_s
    start, toks, gen_s = clock(), 0, 0.0
    for d in docs:
        if clock() - start > budget:
            out["dropped"]["time"] = out["dropped"].get("time", 0) + 1
            continue
        res: Dict[str, Any] = {"doc_id": d["doc_id"], "slots": {}, "held": {}, "first_try": 0, "retried": 0, "seconds": 0.0, "tokens": 0}
        t_doc = clock()
        for slot in d.get("slots") or []:
            why: Optional[List[str]] = None
            for attempt in range(1 + retries):
                t1 = clock()
                try:
                    raw, n = writer(prompt_of(d, slot, why), MAX_TOKENS[kind_of(slot)])
                except Exception:            # noqa: BLE001 - one slot that fails is held; the run goes on
                    why = ["the writer failed"]
                    continue
                gen_s, toks, res["tokens"] = gen_s + (clock() - t1), toks + n, res["tokens"] + n
                text, bad = bind(capitalise(clean(raw)), slot)
                why = bad + check(text, slot) + attribution(text, slot) + superlatives(text, slot) + comparisons(text, slot) + unchanged(text, slot)
                if not why:
                    res["slots"][slot["id"]] = text
                    res["first_try" if attempt == 0 else "retried"] += 1
                    break
            if why:
                res["held"][slot["id"]] = why
        res["seconds"] = round(clock() - t_doc, 1)
        out["docs"].append(res)
    out["tokensPerSecond"] = round(toks / gen_s, 2) if gen_s > 0 else None
    return out
