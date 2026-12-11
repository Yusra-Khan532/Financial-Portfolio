"""FinLit's JSON reader and writer, on Python's own json module (10 Dec 2026).

It replaces orjson, which the backend used everywhere until pip-audit (platform-security.yml) reported four advisories in every orjson release,
3.13.0 included, with no fixed release yet: PYSEC-2026-4403 (hash collisions in loads can substitute one key for another), PYSEC-2026-4404 and
PYSEC-2026-4406 (heap buffer overflows in dumps) and PYSEC-2026-4405 (use after free in loads). The standard library has none of them.

It keeps orjson's behaviour where the code relies on it, so every caller reads and writes the same bytes as before:
- dumps returns UTF-8 bytes, compact (no spaces), non-ASCII text as is;
- datetime, date and time as ISO 8601, UUID as text, an Enum as its value, a dataclass as an object of its fields;
- NaN and infinity are written as null (orjson's rule; plain json would write NaN, which is not JSON);
- OPT_SERIALIZE_NUMPY: numpy arrays and numbers as lists and numbers; OPT_NON_STR_KEYS: date, number, bool, None, UUID and Enum keys as text;
  OPT_SORT_KEYS: keys sorted; OPT_INDENT_2: two-space indent, as orjson wrote it;
- the one byte difference: a float in exponent form is written as Python writes it (1e-07, not orjson's 1e-7); it reads back as the same
  number;
- loads takes str, bytes, bytearray or memoryview; bytes that are not UTF-8, NaN or Infinity in the text and a number out of range (1e400) raise JSONDecodeError, as orjson did.

JSONDecodeError is json.JSONDecodeError (orjson's was a subclass of it, so every `except` that caught it still does)."""
from __future__ import annotations

import dataclasses
import datetime as _dt
import enum
import json
import math
import uuid
from typing import Any, Callable, Optional

__all__ = ["dumps", "loads", "JSONDecodeError", "JSONEncodeError", "OPT_INDENT_2", "OPT_NON_STR_KEYS", "OPT_SERIALIZE_NUMPY", "OPT_SORT_KEYS"]

JSONDecodeError = json.JSONDecodeError


class JSONEncodeError(TypeError):
    """A value that cannot be written as JSON (orjson's error was a TypeError too)."""


OPT_NON_STR_KEYS = 1 << 0
OPT_SERIALIZE_NUMPY = 1 << 1
OPT_SORT_KEYS = 1 << 2
OPT_INDENT_2 = 1 << 3

_MISSING = object()


def _native(o: Any) -> Any:
    """The types orjson wrote by itself, as plain JSON values; _MISSING for anything else."""
    if isinstance(o, (_dt.datetime, _dt.date, _dt.time)):
        return o.isoformat()
    if isinstance(o, uuid.UUID):
        return str(o)
    if isinstance(o, enum.Enum):
        return o.value
    if dataclasses.is_dataclass(o) and not isinstance(o, type):
        return {f.name: getattr(o, f.name) for f in dataclasses.fields(o)}
    if type(o).__module__ == "numpy" and hasattr(o, "tolist"):   # ndarray and numpy numbers (np.int64, np.float32, np.bool_)
        dtype = getattr(o, "dtype", None)
        if dtype is not None and dtype.kind == "f" and dtype.itemsize < 8:
            # float32 and float16 with their own shortest digits (0.1, not 0.10000000149011612), as orjson wrote them
            return float(str(o)) if getattr(o, "ndim", 0) == 0 else [_native(x) for x in o]
        return o.tolist()
    return _MISSING


def _default(user: Optional[Callable[[Any], Any]]) -> Callable[[Any], Any]:
    def convert(o: Any) -> Any:
        v = _native(o)
        if v is not _MISSING:
            return v
        if user is not None:
            return user(o)
        raise JSONEncodeError(f"Type is not JSON serializable: {type(o).__name__}")
    return convert


def _key(k: Any) -> Any:
    if isinstance(k, str) or k is None or isinstance(k, (bool, int, float)):
        return k                                    # json writes these itself (True as "true", None as "null", 1.5 as "1.5")
    v = _native(k)
    if v is _MISSING:
        raise JSONEncodeError(f"Dict key must be str, number, bool, None, date, UUID or Enum, not {type(k).__name__}")
    return v if isinstance(v, (str, int, float, bool)) or v is None else str(v)


def _str_keys(o: Any) -> Any:
    if isinstance(o, dict):
        return {_key(k): _str_keys(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_str_keys(v) for v in o]
    return o


def _finite(o: Any, convert: Callable[[Any], Any]) -> Any:
    """The same value with NaN and infinity as None, other types converted first so their numbers are checked too."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if o is None or isinstance(o, (str, bool, int)):
        return o
    if isinstance(o, dict):
        return {k: _finite(v, convert) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_finite(v, convert) for v in o]
    return _finite(convert(o), convert)


def dumps(obj: Any, default: Optional[Callable[[Any], Any]] = None, option: int = 0) -> bytes:
    convert = _default(default)
    sort = bool(option & OPT_SORT_KEYS)
    indent = 2 if option & OPT_INDENT_2 else None
    separators = (",", ": ") if indent else (",", ":")

    def write(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, separators=separators, indent=indent, sort_keys=sort, allow_nan=False, default=convert)

    try:
        return write(obj).encode()
    except ValueError:                              # NaN or infinity somewhere: orjson wrote null
        return write(_finite(_str_keys(obj) if option & OPT_NON_STR_KEYS else obj, convert)).encode()
    except TypeError as exc:
        if not (option & OPT_NON_STR_KEYS) or "keys must be" not in str(exc):
            raise
    fixed = _str_keys(obj)                          # a date, UUID or Enum key, only with OPT_NON_STR_KEYS
    try:
        return write(fixed).encode()
    except ValueError:
        return write(_finite(fixed, convert)).encode()


def _no_constant(name: str) -> Any:
    raise JSONDecodeError(f"{name} is not valid JSON", name, 0)


def _finite_float(text: str) -> float:
    v = float(text)
    if not math.isfinite(v):                        # 1e400: orjson refused a number out of range
        raise JSONDecodeError(f"number out of range: {text[:40]}", text, 0)
    return v


def loads(data: Any) -> Any:
    if isinstance(data, (bytes, bytearray, memoryview)):
        try:
            data = bytes(data).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise JSONDecodeError(f"str is not valid UTF-8: {exc.reason}", "", exc.start) from None
    if not isinstance(data, str):
        raise JSONDecodeError(f"Input must be bytes, bytearray, memoryview, or str, not {type(data).__name__}", "", 0)
    return json.loads(data, parse_constant=_no_constant, parse_float=_finite_float)
