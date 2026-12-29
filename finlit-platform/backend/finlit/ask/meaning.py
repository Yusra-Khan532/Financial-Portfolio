"""Question-to-question meaning search for FinLit AI's general answers (29 Dec 2026, the coordinator).

Word matching finds a held row for about a third of new wordings. The bge-small int8 model the image already holds for the Global Desk
(world/embed.py) finds 79% at score >= MIN_SCORE with a gap of MIN_GAP to the next row, 98.8% of them right (the coordinator's measurement:
1,200 of asked_as.json's wordings, each asked without itself). onnxruntime costs about 120 MB and is out for the API, so this module runs the same
weights with numpy alone, from ONE flat file read through a memory map (scripts/export_meaning_model.py writes it in the image's model stage): the
33 MB are file cache the kernel may drop, and the private memory is a few MB over numpy's own (measured in tests/test_ask_meaning.py).

One question: lower case, accents off (NFD), WordPiece ([CLS] 101, [SEP] 102, at most MAX_TOKENS); word + position + token type row 0, LayerNorm
(eps 1e-12); 12 layers of 12 heads x 32: q, k, v = x @ float32(w) * scale + bias (the int8 matrix copied into one reused float32 buffer per
shape), softmax(q k^T / sqrt(32)), dense, add and norm; intermediate 1536 with exact GELU (erf by Abramowitz-Stegun 7.1.26), dense, add and norm;
the [CLS] row, unit length.

The index (scripts/build_meaning_index.py, same image stage) holds an int8 vector per text: every wording and row question of
learn/data/asked_as.json, every Learn page question (learn/data/concepts/*.json "questions"), every Glossary term and alias as "What is <term>?"
(normalize/glossary_data.json); with a hash of those files. A hash that does not match the files in this image means no index.

`await nearest(question, n)` -> [(kind, page, row question, score)], one best score per row, best first. It runs in a worker thread, one question
at a time: another question already being worked out, no files, the switch off (ASK_MEANING=0) or any error gives [] and word matching goes on.
It never raises. The model and index are loaded on the first question, not at start.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import os
import threading
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

log = logging.getLogger("finlit.ask.meaning")

MODEL_DIR = Path(os.environ.get("MEANING_MODEL_DIR", "/app/models/meaning"))
DATA_DIR = Path(__file__).resolve().parent.parent           # finlit/
SOURCES = ("learn/data/asked_as.json", "learn/data/concepts", "normalize/glossary_data.json")
MAX_TOKENS = 48
MIN_SCORE = 0.85
MIN_GAP = 0.02
SWITCH_ENV = "ASK_MEANING"
CLS, SEP, UNK = 101, 102, 100
EPS = 1e-12
ROWS_PER_STEP = 512          # index rows turned into float32 at a time when scoring (about 0.8 MB)

Row = Tuple[str, str, str, float]
KINDS = ("asked_as", "faq", "glossary")


def norm(question: str) -> str:
    """A question in one form for the pair rule: lower case, accents off, punctuation as space, and one article after a leading "what is/are"
    dropped ("What is an NPA?" and "What is NPA?" are one question). Nothing wider."""
    t = unicodedata.normalize("NFKD", (question or "").lower())
    t = "".join(ch if ch.isalnum() else " " for ch in t if unicodedata.category(ch) != "Mn")
    w = t.split()
    if len(w) > 3 and w[0] == "what" and w[1] in ("is", "are") and w[2] in ("a", "an", "the"):
        del w[2]
    return " ".join(w)


# ------------------------------------------------------------------------------------------------ files and switch
def source_hash(data_dir: Path = DATA_DIR) -> str:
    """sha256 over the index's source files (their paths under finlit/ and bytes, sorted); missing files count as empty."""
    h = hashlib.sha256()
    for rel in SOURCES:
        p = data_dir / rel
        files = sorted(p.glob("*.json")) if p.is_dir() else [p]
        for f in files:
            h.update(str(f.relative_to(data_dir)).encode() + b"\0")
            h.update(f.read_bytes() if f.is_file() else b"")
            h.update(b"\0")
    return h.hexdigest()


def available(model_dir: Optional[Path] = None) -> bool:
    """The switch is on and the model and index files are present (the hash is checked on the first question). Never loads the model."""
    d = model_dir or MODEL_DIR
    if os.environ.get(SWITCH_ENV, "1") == "0":
        return False
    return all((d / n).is_file() for n in ("weights.bin", "weights.json", "vocab.txt", "index.bin", "index.json"))


# ------------------------------------------------------------------------------------------------ tokenizer (BERT's, uncased)
def _is_punct(ch: str) -> bool:
    cp = ord(ch)
    if (33 <= cp <= 47) or (58 <= cp <= 64) or (91 <= cp <= 96) or (123 <= cp <= 126):
        return True
    return unicodedata.category(ch).startswith("P")


def _is_cjk(cp: int) -> bool:
    return (0x4E00 <= cp <= 0x9FFF or 0x3400 <= cp <= 0x4DBF or 0x20000 <= cp <= 0x2A6DF or 0x2A700 <= cp <= 0x2B73F
            or 0x2B740 <= cp <= 0x2B81F or 0x2B820 <= cp <= 0x2CEAF or 0xF900 <= cp <= 0xFAFF or 0x2F800 <= cp <= 0x2FA1F)


def basic_tokens(text: str) -> List[str]:
    """BertNormalizer (clean text, CJK spaced, lower case, accents off) and BertPreTokenizer (split on spaces and punctuation)."""
    out = []
    for ch in text:
        cp = ord(ch)
        if cp == 0 or cp == 0xFFFD or (unicodedata.category(ch).startswith("C") and ch not in "\t\n\r"):
            continue
        if ch in "\t\n\r" or unicodedata.category(ch) == "Zs":
            out.append(" ")
        elif _is_cjk(cp):
            out.append(f" {ch} ")
        else:
            out.append(ch)
    text = unicodedata.normalize("NFD", "".join(out).lower())
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    words: List[str] = []
    for w in text.split():
        cur = ""
        for ch in w:
            if _is_punct(ch):
                if cur:
                    words.append(cur)
                    cur = ""
                words.append(ch)
            else:
                cur += ch
        if cur:
            words.append(cur)
    return words


class Vocab:
    """WordPiece's vocabulary as one sorted fixed-width byte array and its ids (about 0.7 MB, where a dict of 30,522 strings is 3.3 MB):
    `piece in vocab` and `vocab[piece]` by binary search."""
    def __init__(self, words: Sequence[str]):
        import numpy as np
        pairs = sorted((w.encode("utf-8"), i) for i, w in enumerate(words) if w)
        width = max(len(b) for b, _ in pairs)
        self._keys = np.array([b for b, _ in pairs], dtype=f"S{width}")
        self._ids = np.array([i for _, i in pairs], dtype=np.int32)
        self._width = width

    def get(self, piece: str) -> Optional[int]:
        import numpy as np
        b = piece.encode("utf-8")
        if len(b) > self._width:
            return None
        j = int(np.searchsorted(self._keys, b))
        return int(self._ids[j]) if j < len(self._keys) and self._keys[j] == b else None

    def __contains__(self, piece: str) -> bool:
        return self.get(piece) is not None

    def __getitem__(self, piece: str) -> int:
        v = self.get(piece)
        if v is None:
            raise KeyError(piece)
        return v

    def __len__(self) -> int:
        return len(self._ids)


def wordpiece(words: Iterable[str], vocab: Any, max_chars: int = 100) -> List[int]:
    ids: List[int] = []
    for w in words:
        if len(w) > max_chars:
            ids.append(UNK)
            continue
        start, pieces = 0, []
        while start < len(w):
            end, hit = len(w), None
            while start < end:
                sub = w[start:end] if start == 0 else "##" + w[start:end]
                hit = vocab.get(sub)
                if hit is not None:
                    break
                end -= 1
            if hit is None:
                pieces = [UNK]
                break
            pieces.append(hit)
            start = end
        ids.extend(pieces)
    return ids


# ------------------------------------------------------------------------------------------------ the model
def _erf(x):
    """Abramowitz and Stegun 7.1.26 (largest error 1.5e-7), elementwise on a numpy array."""
    import numpy as np
    s = np.sign(x)
    a = np.abs(x)
    t = 1.0 / (1.0 + 0.3275911 * a)
    y = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-a * a)
    return s * y


class Model:
    def __init__(self, folder: Path):
        import numpy as np
        self._np = np
        info = json.loads((folder / "weights.json").read_text())
        self.id = info["id"]
        self.layers, self.hidden = int(info["layers"]), int(info["hidden"])
        self.max_positions = int(info["max_positions"])
        raw = np.memmap(folder / "weights.bin", dtype=np.uint8, mode="r")
        self.a: Dict[str, Any] = {}
        self.meta = info["arrays"]
        for name, m in self.meta.items():
            dt = np.dtype(m["dtype"])
            n = int(np.prod(m["shape"])) * dt.itemsize
            self.a[name] = raw[m["offset"]:m["offset"] + n].view(dt).reshape(m["shape"])
        self.vocab = Vocab((folder / "vocab.txt").read_text(encoding="utf-8").split("\n"))
        biggest = max(int(np.prod(m["shape"])) for n, m in self.meta.items() if m["dtype"] == "int8")
        self._buf = np.empty(biggest, dtype=np.float32)      # ONE reused float32 buffer for every int8 matrix (about 2.4 MB)

    def tokens(self, text: str) -> List[int]:
        ids = wordpiece(basic_tokens(text or ""), self.vocab)[: min(MAX_TOKENS, self.max_positions) - 2]
        return [CLS] + ids + [SEP]

    def _dense(self, x, name: str):
        np = self._np
        w8 = self.a[name]
        buf = self._buf[: w8.size].reshape(w8.shape)
        np.copyto(buf, w8, casting="unsafe")
        y = x @ buf
        sc = self.meta[name].get("scale")
        y *= np.float32(sc) if sc is not None else self.a[name + ".scale"]
        y += self.a[name + ".bias"]
        return y

    def _ln(self, x, key: str):
        np = self._np
        mu = x.mean(-1, keepdims=True)
        d = x - mu
        var = (d * d).mean(-1, keepdims=True)
        return d / np.sqrt(var + EPS) * self.a[key + ".w"] + self.a[key + ".b"]

    def embed(self, text: str):
        """The unit-length [CLS] vector (float32, length hidden) of one text."""
        np = self._np
        ids = self.tokens(text)
        T, H = len(ids), self.hidden
        wm, pm = self.meta["emb.word"], self.meta["emb.position"]
        word = (self.a["emb.word"][ids].astype(np.float32) - wm["zero"]) * np.float32(wm["scale"])
        pos = (self.a["emb.position"][:T].astype(np.float32) - pm["zero"]) * np.float32(pm["scale"])
        x = self._ln(word + pos + self.a["emb.type0"], "emb.ln")
        heads, dh = 12, H // 12
        scale = np.float32(1.0 / math.sqrt(dh))
        for L in range(self.layers):
            q = self._dense(x, f"l{L}.q").reshape(T, heads, dh).transpose(1, 0, 2)
            k = self._dense(x, f"l{L}.k").reshape(T, heads, dh).transpose(1, 2, 0)
            v = self._dense(x, f"l{L}.v").reshape(T, heads, dh).transpose(1, 0, 2)
            s = (q @ k) * scale
            s -= s.max(-1, keepdims=True)
            np.exp(s, out=s)
            s /= s.sum(-1, keepdims=True)
            ctx = (s @ v).transpose(1, 0, 2).reshape(T, H)
            x = self._ln(self._dense(ctx, f"l{L}.o") + x, f"l{L}.ln1")
            h = self._dense(x, f"l{L}.i")
            h = 0.5 * h * (1.0 + _erf(h / np.float32(math.sqrt(2.0))))
            x = self._ln(self._dense(h.astype(np.float32), f"l{L}.f") + x, f"l{L}.ln2")
        cls = x[0].astype(np.float32)
        return cls / max(float(np.linalg.norm(cls)), 1e-9)


# ------------------------------------------------------------------------------------------------ the index
def index_texts(data_dir: Path = DATA_DIR) -> List[Tuple[str, str, str, str]]:
    """(kind, page, row question, text to embed) for every source text; the same list the image's index is built from."""
    out: List[Tuple[str, str, str, str]] = []
    held = set()                     # (page, question) already an asked_as row: the page's FAQ copy folds into that row (one row, one score)
    p = data_dir / "learn/data/asked_as.json"
    attached: Dict[str, List[str]] = {}
    if p.is_file():
        for page, rows in json.loads(p.read_text(encoding="utf-8")).items():
            if page == "glossary":
                attached = rows if isinstance(rows, dict) else {}
                continue                 # a Glossary term's wordings: below, once the Glossary's names are read
            for row, wordings in rows.items():
                held.add((page, row.strip().lower()))
                out.append(("asked_as", page, row, row))
                out.extend(("asked_as", page, row, w) for w in wordings if isinstance(w, str) and w.strip())
    for f in sorted((data_dir / "learn/data/concepts").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        page = d.get("doc_id") or f.stem
        for q in d.get("questions") or []:
            if isinstance(q, str) and q.strip() and (page, q.strip().lower()) not in held:
                out.append(("faq", page, q, q))
    g = data_dir / "normalize/glossary_data.json"
    named: Dict[str, str] = {}
    if g.is_file():
        for t in json.loads(g.read_text(encoding="utf-8")).get("terms") or []:
            term = (t.get("term") or "").strip()
            if not term:
                continue
            row = f"What is {term}?"
            for name in [term, *(t.get("aliases") or [])]:
                if isinstance(name, str) and name.strip():
                    out.append(("glossary", t.get("id") or term, row, f"What is {name.strip()}?"))
                    named.setdefault(" ".join(name.lower().split()), row)
    for name, wordings in attached.items():   # asked_as.json's "glossary" key (30 Dec 2026): a wording of a term, taken as written as a row's
        row = named.get(" ".join(str(name).lower().split()))        # wording is, with a row's refusals; the term's own name keeps its gate
        if row and isinstance(wordings, list):
            out.extend(("asked_as", "glossary", row, w) for w in wordings if isinstance(w, str) and w.strip())
    return out


class Index:
    def __init__(self, folder: Path):
        import numpy as np
        info = json.loads((folder / "index.json").read_text())
        self.source_hash, self.model_id = info["source_hash"], info["model_id"]
        self.rows: List[Tuple[str, str, str]] = [tuple(r) for r in info["rows"]]       # (kind, page, row question) per vector
        self.v = np.memmap(folder / "index.bin", dtype=np.int8, mode="r").reshape(len(info["vectors_row"]), int(info["dims"]))
        self.vector_row = info["vectors_row"]                                            # vector i -> rows[vector_row[i]]
        codes = {k: i for i, k in enumerate(KINDS)}
        self.vector_kind = np.array([codes.get(self.rows[r][0], -1) for r in self.vector_row], dtype=np.int8)
        forms = info.get("forms") or [[norm(r[2])] for r in self.rows]
        self.forms = {tuple(r): set(f) for r, f in zip(self.rows, forms)}               # the row's own question (and a term's aliases)


# ------------------------------------------------------------------------------------------------ the search
_lock = threading.Lock()
_state: Dict[str, Any] = {"model": None, "index": None, "failed": False}
_busy = threading.Semaphore(1)


def _load(folder: Path) -> Tuple[Optional[Model], Optional[Index]]:
    with _lock:
        if _state["failed"]:
            return None, None
        if _state["model"] is None:
            try:
                model, index = Model(folder), Index(folder)
                if index.model_id != model.id or index.source_hash != source_hash():
                    log.warning("meaning index does not match this image's model or sources; meaning search is off")
                    _state["failed"] = True
                    return None, None
                _state["model"], _state["index"] = model, index
            except Exception:
                log.exception("meaning model not loaded; meaning search is off")
                _state["failed"] = True
                return None, None
        return _state["model"], _state["index"]


def search(question: str, n: int = 5, folder: Optional[Path] = None, kinds: Optional[Iterable[str]] = None) -> List[Row]:
    """The synchronous search (one thread). [] when not available; may raise (nearest() catches). `kinds`: only rows of these kinds, filtered
    before the best n are chosen."""
    import numpy as np
    model, index = _load(folder or MODEL_DIR)
    if model is None or index is None or not (question or "").strip():
        return []
    keep = None
    if kinds is not None:
        wanted = [KINDS.index(k) for k in kinds if k in KINDS]
        keep = np.isin(index.vector_kind, wanted)
    with _threads_one():
        q = model.embed(question)
        best: Dict[int, float] = {}
        buf = np.empty((ROWS_PER_STEP, index.v.shape[1]), dtype=np.float32)
        for i in range(0, index.v.shape[0], ROWS_PER_STEP):
            part = index.v[i:i + ROWS_PER_STEP]
            b = buf[: part.shape[0]]
            np.copyto(b, part, casting="unsafe")
            scores = (b @ q) / 127.0
            if keep is not None:
                scores[~keep[i:i + part.shape[0]]] = -2.0
            for j in np.argsort(-scores)[: max(n * 4, 20)]:
                s = float(scores[j])
                if s <= -2.0:
                    break
                r = index.vector_row[i + int(j)]
                if s > best.get(r, -2.0):
                    best[r] = s
    top = sorted(best.items(), key=lambda kv: -kv[1])[:n]
    return [(*index.rows[r], round(s, 4)) for r, s in top]


class _threads_one:
    """BLAS at one thread while this work runs, where threadpoolctl is installed. The limit holds for the WHOLE process while it lasts (about
    20 ms a question): any other numpy work in the API in that moment also runs on one thread, which is harmless at that length."""
    def __enter__(self):
        try:
            from threadpoolctl import threadpool_limits
            self._cm = threadpool_limits(limits=1)
            self._cm.__enter__()
        except Exception:
            self._cm = None
        return self

    def __exit__(self, *exc):
        if self._cm is not None:
            self._cm.__exit__(*exc)
        return False


_pool: Dict[str, Any] = {}


def _executor():
    if "x" not in _pool:
        from concurrent.futures import ThreadPoolExecutor
        _pool["x"] = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ask-meaning")
    return _pool["x"]


def _turn_run(fn):
    """Run fn on the search's one thread while holding the one-at-a-time turn, which the caller has taken (_busy.acquire). The turn is
    released exactly once on every path: when fn ends, when submit() fails (raised here), or when the future is cancelled before fn starts
    (a done callback), whoever cancels it. Returns the concurrent future."""
    once = threading.Lock()
    done = [False]

    def release() -> None:
        with once:
            if not done[0]:
                done[0] = True
                _busy.release()

    def work():
        try:
            return fn()
        finally:
            release()
    try:
        fut = _executor().submit(work)
    except BaseException:
        release()
        raise
    fut.add_done_callback(lambda f: release() if f.cancelled() else None)
    return fut


async def turn_call(fn, default=None):
    """fn() on the search's one thread, its result awaited; `default` when the turn is taken (another question is worked out) or fn fails.
    A cancel is passed on; the turn is released on every path (_turn_run)."""
    try:
        if not _busy.acquire(blocking=False):
            return default
    except Exception:  # noqa: BLE001
        return default
    try:
        fut = _turn_run(fn)
    except Exception:  # noqa: BLE001
        log.exception("meaning work could not start")
        return default
    try:
        return await asyncio.wrap_future(fut)
    except asyncio.CancelledError:
        fut.cancel()                               # not started: the done callback releases the turn; running: fn releases it when it ends
        raise
    except Exception:  # noqa: BLE001
        log.exception("meaning work failed")
        return default


async def nearest(question: str, n: int = 5, kinds: Optional[Iterable[str]] = None) -> List[Row]:
    """[(kind, page, row question, score)], one best score per row, best first; only rows of `kinds` when given (filtered before the best n
    are chosen; default all kinds). [] on anything that goes wrong. Never raises (a cancel is passed on).
    The one-at-a-time turn is released by the work itself when it ends, not when the caller stops waiting: a cancelled request (a member closes
    the page, a time limit) leaves its thread running with the model's buffer, and the next question waits for it ([] meanwhile). A request
    cancelled before its thread started releases the turn at once."""
    try:
        if not available():
            return []
    except Exception:
        log.exception("meaning search failed for one question")
        return []
    kinds = list(kinds) if kinds is not None else None
    return await turn_call(lambda: search(question, n, kinds=kinds), [])


def same_meaning(a: Row, b: Row) -> bool:
    """A Glossary row and a Learn row (asked_as or faq) of one question: the same normalised question, or the term or one of its aliases that is
    the Learn row's own question. Nothing wider: two Learn rows, or two Glossary rows, are never paired."""
    if (a[0] == "glossary") == (b[0] == "glossary"):
        return False
    index = _state.get("index")
    fa = index.forms.get(tuple(a[:3])) if index is not None else None
    fb = index.forms.get(tuple(b[:3])) if index is not None else None
    fa = fa or {norm(a[2])}
    fb = fb or {norm(b[2])}
    return bool(fa & fb)


def accept(rows: Sequence[Row]) -> Optional[Row]:
    """rows[0] when its score is at least MIN_SCORE and at least MIN_GAP above the next row of ANOTHER meaning (rows of the same question in
    another kind, same_meaning, do not count against it); else None. Which of such a pair leads is the caller's choice."""
    if not rows or rows[0][3] < MIN_SCORE:
        return None
    for r in rows[1:]:
        if same_meaning(rows[0], r):
            continue
        return rows[0] if rows[0][3] - r[3] >= MIN_GAP else None
    return rows[0]
