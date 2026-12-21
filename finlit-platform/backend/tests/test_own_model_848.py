"""FinLit AI plan F7 (task #848): training data without leaks or member data, the same checks for both models, and the serving gate."""
import json
import subprocess
import sys

import pytest

from finlit.ai import own_model as M
from test_integration import store  # noqa: F401  (fixture)


def pair(feature, symbol, made, inp, out, verdict="passed"):
    return {"feature": feature, "made": made, "verdict": verdict, "refs": {"symbol": symbol}, "input": inp, "output": out, "grade": {}}


def corpus():
    rows = []
    for i in range(200):
        sym = f"CO{i % 40}"
        rows.append(pair("doc-articles", sym, f"2027-01-{1 + i % 28:02d}T10:00:00", f"Pages of {sym} filing {i}: revenue 1,234 crore", f"Revenue was 1,234 crore ({i})"))
    rows.append(pair("doc-articles", "CO1", "2027-01-05T10:00:00", "Pages of CO1 filing 1: revenue 1,234 crore", "older copy"))          # same input
    rows.append(pair("doc-articles", "CO2", "2027-01-05T10:00:00", "x", "y", verdict="failed"))
    rows.append(pair("doc-articles", "CO3", "2027-01-05T10:00:00", "write to me at a.b@example.com", "ok"))
    rows.append(pair("ask-qbank", None, "2027-01-05T10:00:00", "my portfolio holds TCS, what now?", "ok"))
    return rows


def test_prepare_keeps_passed_pairs_once_leaves_out_member_data_and_never_leaks():
    got = M.prepare(corpus())
    r = got["report"]
    assert r["read"] == 204 and r["notPassed"] == 1 and r["duplicates"] == 1 and r["memberData"] == {"email": 1, "holdings": 1}
    assert got["train"] and got["heldout"] and M.leaks(got["train"], got["heldout"]) == {"company": 0, "input": 0}
    assert all(p["made"][:10] <= r["cutoff"] for p in got["train"]) and all(p["made"][:10] > r["cutoff"] for p in got["heldout"])
    assert r["train"] + r["heldout"] + r["dropped"] == 200          # every kept pair is in exactly one place
    chat = M.to_chat(got["train"][0])
    assert [m["role"] for m in chat["messages"]] == ["user", "assistant"] and chat["feature"] == "doc-articles"


def test_member_data_is_found():
    assert M.pii("call me on +91 98765 43210") == ["phone"] and M.pii("PAN ABCDE1234F") == ["pan"] and M.pii("1234 5678 9012") == ["aadhaar"]
    assert M.pii("Revenue 1,234 crore in Q2 FY27, up 12.5%") == []


def test_the_same_checks_for_any_reply():
    src = 'Revenue was Rs 4,820 crore. "Deposits grew 15.1% year on year"'
    assert M.checks(src, "Revenue was Rs 4,820 crore in Q2.")["pass"]
    assert M.checks(src, "Revenue was Rs 5,000 crore.")["untraced"] == 1
    assert M.checks(src, "The stock looks cheap at this valuation.")["judgement"]
    assert M.checks(src, "You should buy the stock now.")["advice"]
    assert M.checks(src, '{"points": [{"quote": "Deposits grew 15.1% year on year"}]}')["pass"]
    assert M.checks(src, '{"points": [{"quote": "Deposits fell sharply"}]}')["ungroundedQuotes"] == 1
    assert not M.checks(src, "  ")["pass"]


def test_go_only_when_ours_passes_at_least_as_often_on_enough_pairs():
    import hashlib
    held = [pair("doc-kpis", f"S{i}", "2027-02-01T00:00:00", f"input {i}: value 7,700", "value 7,700") for i in range(40)]
    sha = lambda p: hashlib.sha256(p["input"].encode()).hexdigest()  # noqa: E731
    good = {sha(p): "value 7,700" for p in held}
    assert M.evaluate(held, good)["features"]["doc-kpis"]["verdict"] == "go"
    worse = dict(good)
    worse[sha(held[0])] = "value 9,999"
    ev = M.evaluate(held, worse)["features"]["doc-kpis"]
    assert ev["verdict"] == "no_go" and ev["fails"] == {"untraced": 1}
    missing = {k: v for k, v in good.items() if k != sha(held[1])}
    assert M.evaluate(held, missing)["features"]["doc-kpis"]["verdict"] == "no_go"       # an unanswered input is a fail
    assert M.evaluate(held[:10], good)["features"]["doc-kpis"]["verdict"] == "too_few"


def test_the_scripts_prepare_and_evaluate_end_to_end(tmp_path):
    src = tmp_path / "pairs.jsonl"
    src.write_text("".join(json.dumps(p) + "\n" for p in corpus()))
    out = tmp_path / "data"
    r = subprocess.run([sys.executable, "scripts/f7/prepare_data.py", str(src), str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    rep = json.loads((out / "data.json").read_text())
    assert rep["leaks"] == {"company": 0, "input": 0} and len(rep["files"]["train"]) == 64
    held = [json.loads(x) for x in (out / "heldout.jsonl").read_text().splitlines()]
    import hashlib
    own = tmp_path / "own.jsonl"
    own.write_text("".join(json.dumps({"sha": hashlib.sha256(p["input"].encode()).hexdigest(), "output": p["output"]}) + "\n" for p in held))
    r = subprocess.run([sys.executable, "scripts/f7/evaluate.py", str(out), str(own), str(tmp_path / "eval.json"), "--min-n", "1"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads((tmp_path / "eval.json").read_text())["features"]["doc-articles"]["verdict"] == "go"
    bad = subprocess.run([sys.executable, "scripts/f7/finetune_lora.py", str(out), str(tmp_path / "m"), "--revision", "main"], capture_output=True, text=True)
    assert bad.returncode == 2 and "40-character commit" in bad.stderr           # an unpinned base is refused before anything is loaded


@pytest.mark.integration
async def test_a_model_serves_only_the_features_its_eval_says_go_for(store):  # noqa: F811
    sha = "a" * 64
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ai_models WHERE sha256 = $1", sha)
        try:
            with pytest.raises(ValueError):
                await M.register(conn, {"sha256": "not-a-sha"}, {})
            got = await M.register(conn, {"sha256": sha, "name": "t848", "base": "Qwen/Qwen3-1.7B@" + "0" * 40},
                                   {"features": {"doc-kpis": {"verdict": "go"}, "doc-articles": {"verdict": "no_go"}, "router": {"verdict": "too_few"}}})
            assert got["goFeatures"] == ["doc-kpis"]
            assert await M.allowed(conn, "doc-kpis", sha) and not await M.allowed(conn, "doc-articles", sha)
            assert not await M.allowed(conn, "doc-kpis", "b" * 64) and not await M.allowed(conn, "doc-kpis", "bad")
            assert (await M.models(conn))[0]["sha256"] == sha
        finally:
            await conn.execute("DELETE FROM ai_models WHERE sha256 = $1", sha)     # the test database only
