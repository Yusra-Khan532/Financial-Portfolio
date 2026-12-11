"""finlit/jsonx.py, the standard-library JSON that replaced orjson (pip-audit: PYSEC-2026-4403 to 4406, no fixed orjson release).
These tests hold the bytes the code wrote with orjson, so caches, stored rows and API answers read and write exactly as before. When orjson is
installed (a developer machine), the last test also compares the two on the same values."""
import dataclasses
import datetime as dt
import enum
import importlib.util
import math
import pathlib
import uuid

import numpy as np
import pytest

from finlit import jsonx

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Colour(enum.Enum):
    GREEN = "green"


@dataclasses.dataclass
class Point:
    x: int
    when: dt.date


def test_dumps_is_compact_utf8_bytes_with_text_as_is():
    out = jsonx.dumps({"a": 1, "b": [1.5, None, True], "name": "Rs ₹ 1,000 · नमस्ते"})
    assert isinstance(out, bytes)
    assert out == '{"a":1,"b":[1.5,null,true],"name":"Rs ₹ 1,000 · नमस्ते"}'.encode()


def test_dates_uuid_enum_and_dataclass_are_written_as_orjson_wrote_them():
    u = uuid.UUID("12345678-1234-5678-1234-567812345678")
    value = {"d": dt.date(2026, 12, 10), "t": dt.datetime(2026, 12, 10, 9, 15, 0, tzinfo=dt.timezone.utc),
             "naive": dt.datetime(2026, 12, 10, 9, 15, 0, 123456), "time": dt.time(9, 15), "u": u, "c": Colour.GREEN, "p": Point(1, dt.date(2026, 1, 2))}
    assert jsonx.loads(jsonx.dumps(value)) == {"d": "2026-12-10", "t": "2026-12-10T09:15:00+00:00", "naive": "2026-12-10T09:15:00.123456",
                                               "time": "09:15:00", "u": str(u), "c": "green", "p": {"x": 1, "when": "2026-01-02"}}


def test_nan_and_infinity_are_null_as_with_orjson_never_the_invalid_NaN():
    out = jsonx.dumps({"a": float("nan"), "b": [float("inf"), -float("inf"), 1.0], "c": np.float64("nan")})
    assert out == b'{"a":null,"b":[null,null,1.0],"c":null}'


def test_numpy_arrays_and_numbers():
    out = jsonx.dumps({"arr": np.array([1, 2, 3]), "f": np.float32(0.5), "i": np.int64(7), "b": np.bool_(True), "m": np.array([[1.5, np.nan]])},
                      option=jsonx.OPT_SERIALIZE_NUMPY)
    assert jsonx.loads(out) == {"arr": [1, 2, 3], "f": 0.5, "i": 7, "b": True, "m": [[1.5, None]]}


def test_numpy_float32_keeps_its_own_short_digits():
    out = jsonx.dumps({"s": np.float32(0.1), "a": np.array([0.1, 0.25], dtype=np.float32), "h": np.float16(0.5), "m": np.array([[0.1], [np.nan]], dtype=np.float32)},
                      option=jsonx.OPT_SERIALIZE_NUMPY)
    assert out == b'{"s":0.1,"a":[0.1,0.25],"h":0.5,"m":[[0.1],[null]]}'


def test_non_str_keys_and_sorted_keys():
    out = jsonx.dumps({dt.date(2026, 12, 10): 1, 2: "two", None: 0, True: "t"}, option=jsonx.OPT_NON_STR_KEYS)
    assert jsonx.loads(out) == {"2026-12-10": 1, "2": "two", "null": 0, "true": "t"}
    assert jsonx.dumps({"b": 1, "a": {"d": 2, "c": 3}}, option=jsonx.OPT_SORT_KEYS) == b'{"a":{"c":3,"d":2},"b":1}'
    both = jsonx.dumps({dt.date(2026, 1, 1): float("nan")}, option=jsonx.OPT_NON_STR_KEYS | jsonx.OPT_SERIALIZE_NUMPY)
    assert both == b'{"2026-01-01":null}'


def test_indent_2_as_orjson_wrote_it():
    assert jsonx.dumps({"a": [1, {"b": None}], "c": {}}, option=jsonx.OPT_INDENT_2) == b'{\n  "a": [\n    1,\n    {\n      "b": null\n    }\n  ],\n  "c": {}\n}'


def test_default_is_used_and_unknown_types_raise_a_type_error():
    class Money:
        def __init__(self, v):
            self.v = v
    assert jsonx.dumps({"m": Money(5)}, default=lambda o: o.v) == b'{"m":5}'
    assert jsonx.dumps({"m": Money(5)}, default=str).startswith(b'{"m":"<')
    with pytest.raises(TypeError):
        jsonx.dumps({"m": Money(5)})
    with pytest.raises(jsonx.JSONEncodeError):
        jsonx.dumps(object())


def test_loads_takes_text_bytes_and_memoryview_and_refuses_bad_input():
    assert jsonx.loads('{"a":1}') == jsonx.loads(b'{"a":1}') == jsonx.loads(bytearray(b'{"a":1}')) == jsonx.loads(memoryview(b'{"a":1}')) == {"a": 1}
    for bad in (b"", b"{", b'{"a":NaN}', b"Infinity", b"1e400", b'[-1e999]', b"\xff\xfe", "not json"):
        with pytest.raises(jsonx.JSONDecodeError):
            jsonx.loads(bad)
    with pytest.raises(ValueError):                 # JSONDecodeError is a ValueError, as orjson's was
        jsonx.loads(b"{")


def test_round_trip_keeps_numbers_exact():
    value = {"big": 2 ** 62, "neg": -12.75, "small": 1e-7, "pi": math.pi, "nested": [{"x": [1, [2, [3]]]}]}
    assert jsonx.loads(jsonx.dumps(value)) == value


def test_orjson_is_no_longer_a_dependency_or_imported():
    assert not any(line.strip().lower().startswith("orjson") for line in (ROOT / "requirements.txt").read_text().splitlines())
    users = [p for p in (ROOT / "finlit").rglob("*.py") if p.name != "jsonx.py" and "orjson" in p.read_text()]
    users += [p for p in (ROOT / "tests").rglob("*.py") if p.name != "test_jsonx.py" and "orjson" in p.read_text()]
    assert users == [], f"orjson is used again in {users}; use finlit/jsonx.py (orjson has open advisories with no fixed release)"


@pytest.mark.skipif(importlib.util.find_spec("orjson") is None, reason="orjson not installed (as on the server and in CI)")
def test_same_bytes_as_orjson_where_orjson_is_still_installed():
    orjson = pytest.importorskip("orjson")
    values = [{"a": 1, "b": [1.5, None, True, "₹ नमस्ते"], "c": {"d": -0.1}}, [dt.date(2026, 12, 10), dt.datetime(2026, 12, 10, 9, 15, tzinfo=dt.timezone.utc)],
              {"n": float("nan"), "i": float("inf")}, {"u": uuid.UUID(int=5), "e": Colour.GREEN, "p": Point(1, dt.date(2026, 1, 2))}, 2 ** 62, "plain"]
    for v in values:
        assert jsonx.dumps(v) == orjson.dumps(v), v
    for f in (1e-7, 1e16, 2.5e-300):   # the one byte difference: orjson writes 1e-7, Python 1e-07; both read back as the same number
        assert jsonx.loads(jsonx.dumps(f)) == orjson.loads(orjson.dumps(f)) == f
    npv = {"arr": np.array([1.5, 2.0]), "i": np.int64(3)}
    assert jsonx.dumps(npv, option=jsonx.OPT_SERIALIZE_NUMPY) == orjson.dumps(npv, option=orjson.OPT_SERIALIZE_NUMPY)
    keyed = {dt.date(2026, 1, 1): 1, 2: 2}
    assert jsonx.dumps(keyed, option=jsonx.OPT_NON_STR_KEYS) == orjson.dumps(keyed, option=orjson.OPT_NON_STR_KEYS)
    assert jsonx.dumps({"b": 1, "a": 2}, option=jsonx.OPT_SORT_KEYS) == orjson.dumps({"b": 1, "a": 2}, option=orjson.OPT_SORT_KEYS)
    nested = {"a": [1, {"b": None, "e": []}], "c": {}, "d": "x"}
    assert jsonx.dumps(nested, option=jsonx.OPT_INDENT_2) == orjson.dumps(nested, option=orjson.OPT_INDENT_2)
