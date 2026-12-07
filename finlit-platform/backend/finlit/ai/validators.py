"""The checks every AI answer passes before the router accepts it (Part 23, docs/WORLD.md). A failure sends the call once to the next provider,
then to the facts-only result (router.py).

  * schema: the answer is JSON and fits the caller's JSON schema (the subset below: type, required, properties, additionalProperties, items, enum,
    minItems / maxItems, minLength / maxLength, minimum / maximum);
  * entities: every entity id the model chose was on the candidate list the dictionary offered for this text (`only_candidates`);
  * numbers: every number the text states matches one of the given facts (from FinLit's database) at the precision written;
  * expected values: fields fixed by FinLit's own rules (the sign or direction a driver rule gives) must come back unchanged;
  * wording: every string passes finlit.wording.problems (describe, never advise).

`only_candidates` is written here because Part 2's dictionary (`world/matcher.py`, PR #1307) is not on main yet. It has the same contract as
Part 2's `matcher.only_candidates(chosen, result)`: it keeps the ids that were offered and returns the rest second. It also takes Part 2's match
result (anything with `candidate_ids`), so when Part 2 merges, its version replaces this one and callers pass the matcher's result unchanged.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import orjson

from .. import wording


def only_candidates(chosen: Iterable[str], candidates: Any) -> Tuple[List[str], List[str]]:
    """Of the entity ids a model chose, keep those on the candidate list (once each, in order) and return the rest second, to be logged.
    `candidates` is a list of ids or Part 2's match result (its `candidate_ids`)."""
    allowed = set(getattr(candidates, "candidate_ids", candidates) or ())
    keep: List[str] = []
    dropped: List[str] = []
    for c in chosen:
        (keep if c in allowed and c not in keep else dropped).append(c)
    return keep, dropped


@dataclass
class Spec:
    schema: Optional[Dict[str, Any]] = None
    candidates: Any = None                              # entity ids offered (or Part 2's match result); None = no entity check
    entity_keys: Tuple[str, ...] = ("entities",)        # where in the answer entity ids are (any depth)
    facts: Optional[Mapping[str, Any]] = None           # the numbers the text may state; None = no number check
    expect: Optional[Mapping[str, Any]] = None          # top-level fields that must come back exactly so (direction from the driver rule)
    wording: bool = True


@dataclass
class Checked:
    data: Any = None
    problems: List[str] = field(default_factory=list)
    dropped: List[str] = field(default_factory=list)


# ------------------------------------------------------------------------------------------------ JSON
_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.S)


def parse(text: str) -> Any:
    """The JSON in an answer: as given, without a code fence, or from the first { or [ to the last } or ]. Raises ValueError."""
    t = (text or "").strip()
    m = _FENCE.match(t)
    if m:
        t = m.group(1)
    try:
        return orjson.loads(t)
    except orjson.JSONDecodeError:
        pass
    for a, b in (("{", "}"), ("[", "]")):
        i, j = t.find(a), t.rfind(b)
        if 0 <= i < j:
            try:
                return orjson.loads(t[i:j + 1])
            except orjson.JSONDecodeError:
                continue
    raise ValueError("the answer is not JSON")


_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool}


def _is(v: Any, t: str) -> bool:
    if t == "null":
        return v is None
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))
    return isinstance(v, _TYPES.get(t, object))


def schema_problems(v: Any, s: Mapping[str, Any], path: str = "$") -> List[str]:
    out: List[str] = []
    t = s.get("type")
    if t is not None:
        types = t if isinstance(t, list) else [t]
        if not any(_is(v, x) for x in types):
            return [f"{path}: expected {' or '.join(types)}"]
    if "enum" in s and v not in s["enum"]:
        out.append(f"{path}: {v!r} is not one of {s['enum']}")
    if isinstance(v, str):
        if len(v) < s.get("minLength", 0):
            out.append(f"{path}: shorter than {s['minLength']}")
        if "maxLength" in s and len(v) > s["maxLength"]:
            out.append(f"{path}: longer than {s['maxLength']}")
    if _is(v, "number"):
        if "minimum" in s and v < s["minimum"]:
            out.append(f"{path}: below {s['minimum']}")
        if "maximum" in s and v > s["maximum"]:
            out.append(f"{path}: above {s['maximum']}")
    if isinstance(v, dict):
        props = s.get("properties") or {}
        for k in s.get("required") or []:
            if k not in v:
                out.append(f"{path}.{k}: missing")
        if s.get("additionalProperties") is False:
            out += [f"{path}.{k}: not expected" for k in v if k not in props]
        for k, sub in props.items():
            if k in v:
                out += schema_problems(v[k], sub, f"{path}.{k}")
    if isinstance(v, list):
        if len(v) < s.get("minItems", 0):
            out.append(f"{path}: fewer than {s['minItems']} items")
        if "maxItems" in s and len(v) > s["maxItems"]:
            out.append(f"{path}: more than {s['maxItems']} items")
        if isinstance(s.get("items"), dict):
            for n, x in enumerate(v):
                out += schema_problems(x, s["items"], f"{path}[{n}]")
    return out


# ------------------------------------------------------------------------------------------------ walking the answer
def _strings(v: Any, skip: Sequence[str], key: str = "") -> Iterable[str]:
    if key in skip:
        return
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for k, x in v.items():
            yield from _strings(x, skip, str(k))
    elif isinstance(v, list):
        for x in v:
            yield from _strings(x, skip, key)


def _entities(v: Any, keys: Sequence[str]) -> List[str]:
    out: List[str] = []
    if isinstance(v, dict):
        for k, x in v.items():
            if k in keys:
                out += [x] if isinstance(x, str) else [i for i in x if isinstance(i, str)] if isinstance(x, list) else []
            else:
                out += _entities(x, keys)
    elif isinstance(v, list):
        for x in v:
            out += _entities(x, keys)
    return out


# ------------------------------------------------------------------------------------------------ numbers
# A figure as written: 3.1, 78.40, 25,770, 1,23,456, -0.8. A number glued to letters (Q3, FY26, 10Y, G20, 3rd) is a label, not a figure.
NUMBER = re.compile(r"(?<![A-Za-z0-9_.,])(\d{1,3}(?:,\d{2,3})+|\d+)(?:\.(\d+))?(?![A-Za-z0-9_]|\.\d|,\d)")


def numbers_in(text: str) -> List[Tuple[float, int, str]]:
    """(value, decimals written, as written) for each figure in a text."""
    out = []
    for m in NUMBER.finditer(text or ""):
        whole, frac = m.group(1).replace(",", ""), m.group(2) or ""
        out.append((float(f"{whole}.{frac}" if frac else whole), len(frac), m.group(0)))
    return out


def _fact_values(facts: Mapping[str, Any]) -> List[float]:
    vals: List[float] = []
    for v in facts.values():
        for x in (v if isinstance(v, (list, tuple)) else [v]):
            try:
                f = float(x)
            except (TypeError, ValueError):
                for n, _, _ in numbers_in(str(x)):
                    vals.append(n)
                continue
            if math.isfinite(f):
                vals.append(abs(f))
    return vals


def number_problems(text: str, facts: Mapping[str, Any]) -> List[str]:
    """Each figure in the text that no fact gives at the precision written (3.1 matches 3.14 and 3.08; 3.10 does not match 3.14)."""
    vals = _fact_values(facts)
    out = []
    for v, d, raw in numbers_in(text):
        tol = 0.5 * 10 ** -d + 1e-9
        if not any(abs(f - v) <= tol for f in vals):
            out.append(f"the figure {raw} is not in the given facts")
    return out


# ------------------------------------------------------------------------------------------------ all checks
def check(text: str, spec: Optional[Spec] = None) -> Checked:
    spec = spec or Spec()
    try:
        data = parse(text)
    except ValueError as e:
        return Checked(problems=[str(e)])
    problems: List[str] = []
    if spec.schema:
        problems += [f"schema: {p}" for p in schema_problems(data, spec.schema)]
    dropped: List[str] = []
    if spec.candidates is not None:
        _, dropped = only_candidates(_entities(data, spec.entity_keys), spec.candidates)
        problems += [f"entity not on the candidate list: {d}" for d in dropped]
    texts = list(_strings(data, spec.entity_keys))
    if spec.facts is not None:
        for t in texts:
            problems += [f"numbers: {p}" for p in number_problems(t, spec.facts)]
    if spec.expect:
        for k, want in spec.expect.items():
            got = data.get(k) if isinstance(data, dict) else None
            if got != want:
                problems.append(f"expected {k} = {want!r} from FinLit's rule, got {got!r}")
    if spec.wording:
        for t in texts:
            problems += [f"wording: {p!r}" for p in wording.problems(t)]
    return Checked(data=data, problems=problems, dropped=dropped)
