"""Task #814 (FinLit AI plan F6, docs/finlit-ai/NO-API.md): our own writer on free machines through the offload contract.

The runner side (world/offload/writer.py: the prompt, the pinned model, its own early checks, compute; standard library only at import and
silent), the server side (world/offload/writer_tasks.py: the signed export of the packs, the schema, every answer checked again and kept or
dropped; ask/ownwriter.py: which questions, the packs read as the Free plan sees FinLit with no outside AI, the score and the live gate), the
workflow and the Kaggle route (public logs: counts only), the job, and the anonymous most-asked counter (bank ids only)."""
import gzip
import hashlib
import io
import json
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from finlit.api import create_app
from finlit.ask import drill, ownwriter, qbank
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.world.offload import client, contract, dispatch, lint, tasks
from finlit.world.offload import writer as W
from finlit.world.offload import writer_tasks as WT
from finlit.world.offload.tasks import Rejected
from test_auth import make_admin  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401,F811  (fixtures)

KEY = "k" * 40
ROOT = Path(__file__).resolve().parents[3]
BACKEND = Path(__file__).resolve().parents[1]

CARD = {"tool": "get_company_card", "asOf": "2026-12-17", "data": {
    "symbol": "INFY", "profile": {"name": "Infosys Ltd"}, "classification": {"sector": "Information Technology"},
    "quote": {"price": 1642.3, "changePct": -0.84, "asOf": "2026-12-17"},
    "keyMetrics": [{"key": "opm", "label": "Operating margin", "value": 21.1, "unit": "%", "period": "Q2 FY27"},
                   {"key": "opm1", "label": "Operating margin", "value": 20.8, "unit": "%", "period": "Q1 FY27"},
                   {"key": "np", "label": "Net profit", "value": 7364, "unit": "Cr", "period": "Q2 FY27"}]}}
READS = [["get_company_card", {"symbol": "INFY"}, json.dumps(CARD)]]
FACTS = ["**Infosys Ltd** (INFY), Information Technology", "- Price: ₹1,642.3 (-0.84% on the day), as of 2026-12-17",
         "- Key figures: Operating margin 21.1% (Q2 FY27); Operating margin 20.8% (Q1 FY27); Net profit ₹7,364 Cr (Q2 FY27)",
         "Source: FinLit's INFY company page (finlitventures.com/stocks/INFY), as of 2026-12-17."]
PACK = {"key": "COM-07", "question": "How has Infosys's margin changed?", "facts": FACTS, "asOf": "2026-12-17"}
GOOD = ("Infosys's operating margin rose from 20.8% in Q1 FY27 to 21.1% in Q2 FY27, according to FinLit's company page. Net profit for "
        "Q2 FY27 was ₹7,364 Cr. The share price was ₹1,642.3 on 2026-12-17.")


# ------------------------------------------------------------------------------------------------ the runner side (pure)
def test_the_prompt_holds_only_the_question_and_the_packs_facts_and_switches_thinking_off():
    m = W.prompt_of(PACK)
    assert [x["role"] for x in m] == ["system", "user"] and m[1]["content"].endswith("/no_think")
    assert "How has Infosys's margin changed?" in m[1]["content"] and all(f in m[1]["content"] for f in FACTS) and "2026-12-17" in m[1]["content"]
    assert "ONLY the facts" in m[0]["content"] and "never advise" in m[0]["content"] and "overvalued" in m[0]["content"]
    assert W.clean("<think>\n\n</think>\n\n**Infosys** margin.") == "Infosys margin."
    long = "A sentence here. " * 400
    assert len(W.clean(long)) <= W.MAX_TEXT and W.clean(long).endswith(".")


def test_the_early_checks_catch_untraced_figures_judgements_and_a_reversed_direction():
    assert W.untraced(GOOD, FACTS) == [] and W.early_check(GOOD, PACK) is None
    assert W.untraced("Net profit was ₹7,500 Cr in Q2 FY27, up from the year.", FACTS) == ["7,500"]
    assert W.untraced("Infosys's margin was 21.1% in Q2 FY27 in 2026, one of 3 measures.", FACTS) == []     # years and small counts pass here
    assert W.early_check("Margin 21.1%.", PACK) == "short"
    for t in ("It is reasonably valued at these levels and the facts show 21.1%.", "This looks cheap for a company with a 21.1% margin, says FinLit.",
              "HDFC Bank may be a good buy at this time given the figures shown.", "Investors should consider the 21.1% margin before deciding anything."):
        assert W.JUDGE.search(t), t
    assert not W.JUDGE.search(GOOD) and not W.JUDGE.search("The price to earnings ratio divides the share price by earnings per share.")
    bad = "Infosys's operating margin decreased from 20.8% (Q1 FY27) to 21.1% (Q2 FY27), as FinLit's company page shows for the quarter."
    assert W.wrong_direction(bad) and W.early_check(bad, PACK) == "direction"
    assert W.wrong_direction("It went up from 3.1% to 2.9%.") and not W.wrong_direction("Sales were down from 3.1% to 2.9%.")
    assert not W.wrong_direction(GOOD) and not W.wrong_direction("The figure was updated from 2 to 1 in the risk table.")


def test_a_sentence_the_facts_do_not_hold_is_caught_even_without_a_figure():
    # measured 18 Dec 2026: these came from the pinned model on real packs, with no figure for the figure check to catch
    invented = ("Stablecoins are digital currencies that are designed to maintain a stable value. In India, stablecoins are regulated by the "
                "Securities and Exchange Board of India, which requires them to be registered as securities.")
    learn = ["From FinLit Learn:", "- Crypto assets are taxed in India; FinLit Learn's tax page lists the slab rates for shares and funds."]
    low, stated = W.unsupported(invented, learn, "What are stablecoins, and how are they regulated in the US and India?")
    assert low and stated and W.early_check(invented, {"facts": learn, "question": "What are stablecoins?"}) == "unsupported"
    assert W.unsupported(GOOD, FACTS, PACK["question"]) == ([], True)
    nothing = "The facts do not provide the current price of Bitcoin. They also do not explain why Bitcoin's price moved."
    assert W.unsupported(nothing, learn, "What is the price of Bitcoin now?") == ([], False)
    assert W.early_check(nothing + " " * 3 + "It is not in the facts at all, as the facts do not include it.", {"facts": learn}) == "says-nothing"


def test_a_question_goes_to_the_model_only_when_its_pack_holds_the_questions_subject():
    assert W.coverage("What are the three categories of AIFs, and what does each do?", ["- AIFs come in Category I, Category II and Category III."])[0] == 1.0
    c, miss = W.coverage("How is crypto taxed in India (the flat tax and TDS)?", ["- Gains on listed shares are taxed at flat rates in India; others at slab rates."])
    assert c < W.COVER and "crypto" in miss
    assert W.coverage("", FACTS) == (1.0, [])


def test_compute_writes_one_answer_a_pack_drops_what_fails_and_never_raises_for_one_pack():
    said = iter([(f"<think></think>{GOOD}", 60), ("Net profit was ₹9,999 Cr in Q2 FY27, the facts show, for Infosys this quarter.", 30),
                 RuntimeError("model fault"), ("It is reasonably valued: the margin was 21.1% in Q2 FY27 per FinLit's company page.", 40)])

    def fake(messages):
        x = next(said)
        if isinstance(x, Exception):
            raise x
        return x
    packs = [dict(PACK, key=k) for k in ("A", "B", "C", "D")]
    clock = iter(range(0, 1000)).__next__
    out = W.compute({"packs": packs, "asOf": "2026-12-17"}, writer=fake, clock=lambda: float(clock()))
    assert out["task"] == "own-writer" and out["scope"] == "full" and out["model"] == W.MODEL_ID and out["promptVersion"] == W.PROMPT_VERSION
    assert [r["key"] for r in out["rows"]] == ["A"] and out["rows"][0]["writer"] == "model" and out["rows"][0]["text"] == GOOD
    assert out["dropped"] == {"untraced": 1, "error": 1, "judges": 1} and out["packs"] == 4 and out["tokensPerSecond"] > 0
    # past the time budget no new answer is started
    out = W.compute({"packs": packs}, writer=lambda m: (GOOD, 10), budget_s=-1)
    assert out["rows"] == [] and out["dropped"] == {"time": 4}


def test_the_facts_only_version_needs_no_model():
    out = W.compute({"packs": [PACK, {"key": "E", "question": "q", "facts": []}], "mode": "facts", "asOf": "2026-12-17"},
                    writer=lambda m: (_ for _ in ()).throw(AssertionError("no model in the facts-only version")))
    assert out["scope"] == "reduced" and out["model"] == "facts" and [r["key"] for r in out["rows"]] == ["COM-07"]
    assert out["rows"][0]["writer"] == "facts" and out["rows"][0]["text"].startswith("**Infosys Ltd**")


def test_the_model_is_pinned_open_and_checked_before_it_is_used(tmp_path, monkeypatch):
    assert W.MODEL["licence"] == "Apache-2.0" and len(W.MODEL["revision"]) == 40 and len(W.MODEL["sha256"]) == 64 and W.MODEL["repo"].startswith("Qwen/")
    data = b"pretend model bytes"
    monkeypatch.setitem(W.MODEL, "bytes", len(data))
    monkeypatch.setitem(W.MODEL, "sha256", hashlib.sha256(data).hexdigest())
    seen = []

    class R(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def opener(req, timeout):
        seen.append(req.full_url)
        return R(data)
    p = W.fetch_model(tmp_path, opener)
    assert p.read_bytes() == data and seen == [f"https://huggingface.co/{W.MODEL['repo']}/resolve/{W.MODEL['revision']}/{W.MODEL['file']}"]
    assert W.fetch_model(tmp_path, opener) == p and len(seen) == 1                 # a matching file is used as it is
    p.unlink()
    with pytest.raises(ValueError):
        W.fetch_model(tmp_path, lambda req, timeout: R(b"tampered bytes here!"))
    assert not list(tmp_path.iterdir())                                             # nothing that failed its checksum is kept


def test_the_runner_imports_only_the_standard_library_and_prints_nothing(tmp_path):
    # a copy of exactly what the workflow's sparse checkout holds, run in isolated mode: the client and the writer load, no model library
    off = BACKEND / "finlit" / "world" / "offload"
    (tmp_path / "finlit" / "world").mkdir(parents=True)
    for f in ("finlit/__init__.py", "finlit/world/__init__.py"):
        (tmp_path / f).write_text((BACKEND / f).read_text())
    import shutil
    shutil.copytree(off, tmp_path / "finlit" / "world" / "offload", ignore=shutil.ignore_patterns("__pycache__"))
    code = "import sys; from finlit.world.offload import client; print(sorted(client.COMPUTE)); print('llama_cpp' in sys.modules)"
    got = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, '.'); " + code], cwd=tmp_path, capture_output=True, text=True)
    assert got.returncode == 0, got.stderr
    assert got.stdout.split("\n")[:2] == ["['analog-stats', 'deep-writer', 'factor-betas', 'news-sentiment', 'own-embed-learn', 'own-writer', 'world-betas']", "False"]
    assert lint.check_quiet(off / "writer.py") == []
    noisy = tmp_path / "noisy.py"
    noisy.write_text("import sys\nsys.stderr.write('x')\n")
    assert lint.check_quiet(noisy)
    assert "own-writer" in client.WORDS and client.COMPUTE["own-writer"] is W.compute


def test_the_workflow_and_the_kaggle_route_keep_public_logs_to_counts():
    wf = (ROOT / ".github" / "workflows" / "offload-own-writer.yml").read_text()
    assert lint.check_workflow(ROOT / ".github" / "workflows" / "offload-own-writer.yml") == [] and lint.check_all(ROOT) == []
    assert "python -m finlit.world.offload.client own-writer --runner github --skip-if-fresh-hours 20" in wf
    # the model runner is compiled for the machine that runs it, never taken from a cache another kind of machine filled ("Illegal instruction", 2 Jan 2027)
    for w in (wf, (ROOT / ".github" / "workflows" / "offload-deep-writer.yml").read_text()):
        assert "pip install -q -r finlit/world/offload/runners/writer-requirements.txt" in w and "cache: pip" not in w and "actions/cache" not in w
    assert "contents: read" in wf and "workflow_dispatch" in wf
    req = (BACKEND / "finlit" / "world" / "offload" / "runners" / "writer-requirements.txt").read_text()
    assert "llama-cpp-python==0.3.38" in req
    kag = (BACKEND / "finlit" / "world" / "offload" / "runners" / "kaggle_notebook.py").read_text()
    assert 'TASK == "own-writer"' in kag and "writer-requirements.txt" in kag and "stdout=subprocess.DEVNULL" in kag
    assert tasks.TASKS["own-writer"].workflow == "offload-own-writer.yml" and tasks.TASKS["own-writer"].job == "own-writer"


# ------------------------------------------------------------------------------------------------ the server's checks (pure)
def payload(rows, model=None, packs=None, prompt=None):
    return {"task": "own-writer", "asOf": "2026-12-17", "rows": rows, "model": model or W.MODEL_ID, "promptVersion": prompt or W.PROMPT_VERSION,
            "packs": len(rows) if packs is None else packs}


def row(key="COM-07", text=GOOD, writer="model"):
    return {"key": key, "text": text, "writer": writer, "seconds": 6.2, "tokens": 70}


def test_the_results_schema_refuses_another_model_another_run_and_bad_rows():
    rows, as_of, scope = WT.validate_own_writer(payload([row(), row("H2H-3")]), 2)
    assert scope == "full" and as_of == date(2026, 12, 17) and [r[0] for r in rows] == ["COM-07", "H2H-3"]
    assert WT.validate_own_writer(dict(payload([row(writer="facts")]), model="facts"), 1)[2] == "reduced"
    for bad, n in [(payload([row()], model="someone/else"), 1), (payload([row()], prompt="old"), 1), (payload([row()]), 5),
                   (payload([row(), row()]), 2), (payload([row(text="x" * (W.MAX_TEXT + 1))]), 1), (payload([row(text=" ")]), 1),
                   (payload([row(writer="facts")]), 1), (payload([row(key="no spaces allowed")]), 1),
                   (payload([dict(row(), seconds=-1)]), 1), (dict(payload([row()]), asOf="x"), 1), (dict(payload([row()]), rows={}), 1)]:
        with pytest.raises(Rejected):
            WT.validate_own_writer(bad, n)


def test_every_answer_is_checked_again_on_the_server_and_dropped_with_its_reason():
    assert WT.judge(GOOD, READS, "model", FACTS, PACK["question"]) == ("", {"figures": 4, "traced": 4})       # 20.8%, 21.1%, ₹7,364 Cr, ₹1,642.3
    assert WT.judge("Net profit was ₹9,100 Cr in Q2 FY27 for Infosys, as FinLit's company page shows this quarter.", READS, "model")[0] == "untraced"
    assert WT.judge("You should buy Infosys now because the operating margin was 21.1% in Q2 FY27 as the page shows.", READS, "model")[0] == "advice"
    assert WT.judge("Infosys looks cheap with an operating margin of 21.1% in Q2 FY27, according to FinLit's company page.", READS, "model")[0] == "judges"
    assert WT.judge("Infosys's operating margin fell from 20.8% in Q1 FY27 to 21.1% in Q2 FY27, as FinLit's company page shows.", READS, "model")[0] == "direction"
    assert WT.judge("Too short.", READS, "model")[0] == "short"
    assert WT.judge("Infosys's operating margin was 21.1% in Q2 FY27. Stablecoins are regulated by SEBI as registered securities everywhere.",
                    READS, "model", FACTS, PACK["question"])[0] == "unsupported"
    assert WT.judge("The facts do not include Infosys's guidance. They do not give the order book either, as of this quarter.", READS, "model",
                    FACTS, PACK["question"])[0] == "says-nothing"
    assert WT.judge("\n".join(FACTS), READS, "facts")[0] == ""
    assert WT.sources_of(FACTS + ["From FinLit Learn:", "- a piece"]) == [FACTS[3], "Source: FinLit Learn (finlitventures.com/learn)."]
    assert WT.shown("Text.", ["Source: x"]) == "Text.\n\nSource: x"


# ------------------------------------------------------------------------------------------------ which questions; the gate (pure)
def test_the_questions_are_the_most_asked_then_the_head_to_head_set_then_the_widest_asked_and_never_advice_or_refusals():
    bank = [{"id": "A-1", "question": "What is Infosys's margin?", "intent": "FACT", "asked_by": ["RI"]},
            {"id": "A-2", "question": "Should I buy HDFC Bank now?", "intent": "ADV", "asked_by": ["RI", "FM", "EC"]},
            {"id": "A-3", "question": "How can I hide my income from tax?", "intent": "HOW", "asked_by": ["RI"]},
            {"id": "A-4", "question": "What is a P/E ratio?", "intent": "DEF", "asked_by": ["RI", "FM", "EC", "JR"]},
            {"id": "A-5", "question": "What moved the Nifty this week?", "intent": "NEWS", "asked_by": []}]
    got = ownwriter.choose(bank, {"A-5": 9, "A-2": 50, "A-3": 40, "A-1": 2}, ["A-4", "A-2"], [{"key": "H2H-1", "question": "Compare TCS and Infosys margins.", "source": "h2h"}])
    assert [(q["key"], q["source"], q["asked"]) for q in got] == [("A-5", "asked", 9), ("A-1", "asked", 2), ("A-4", "h2h", 0), ("H2H-1", "h2h", 0)]
    assert len(ownwriter.choose(bank, {}, [], [], limit=1)) == 1
    real = ownwriter.choose(list(qbank.bank()["questions"]), {}, *ownwriter.h2h_set())
    assert len(real) == ownwriter.MAX_PACKS and not [q for q in real if qbank.refusal_of(q["question"])]
    adv = {str(r["id"]) for r in qbank.bank()["questions"] if r.get("intent") == "ADV"}
    assert not adv & {q["key"] for q in real} and any(q["source"] == "h2h" for q in real)


def test_nothing_goes_live_before_fourteen_days_at_least_equal_to_outside_mode():
    today = date(2026, 12, 31)
    good = [{"day": today - timedelta(days=i), "overlap": 30, "own": 81.0, "outside": 80.0} for i in range(14)]
    assert ownwriter.ready_from(good, today) == {"ready": True, "daysPassed": 14, "daysNeeded": 14, "minOverlap": 20}
    assert not ownwriter.ready_from(good[:13], today)["ready"]
    worse = [dict(r) for r in good]
    worse[3]["own"] = 79.9
    assert ownwriter.ready_from(worse, today)["daysPassed"] == 13
    thin = [dict(r) for r in good]
    thin[0]["overlap"] = 5
    assert not ownwriter.ready_from(thin, today)["ready"]


def test_the_job_is_registered_light_with_its_limit_and_command():
    job = next(j for j in build_jobs({}) if j.name == "own-writer")
    assert job.args == ("own-writer", "--max-minutes", "15") and job.cls == "light" and job.interval_min == 30 and job.max_runtime_min == 25
    assert LIMIT_POLICY["own-writer"].startswith("deadline:")
    from finlit import worker
    a = worker.build_parser().parse_args(["own-writer", "--max-minutes", "15", "--force", "packs"])
    assert a.cmd == "own-writer" and a.force == "packs"
    assert "ownwriter.count_hit(store.redis, label" in (BACKEND / "finlit" / "ask" / "api.py").read_text()


# ------------------------------------------------------------------------------------------------ with the database
@pytest.fixture
async def oapp(store, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OFFLOAD_SECRET", KEY)
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with store.pool.acquire() as conn:
            for t in ("own_writer_packs", "own_answers", "own_writer_scores", "offload_runs"):
                await conn.execute(f"DELETE FROM {t}")
        yield app


async def put_packs(store, packs):
    async with store.pool.acquire() as conn:
        for p in packs:
            await conn.execute("INSERT INTO own_writer_packs (key, question, source, asked, facts, reads, facts_hash, cover, as_of) "
                               "VALUES ($1, $2, 'asked', 3, $3::jsonb, $4::jsonb, $5, $6, $7)", p["key"], p["question"], json.dumps(p["facts"]),
                               json.dumps(READS), ownwriter.facts_hash(p["facts"]), p.get("cover", 1.0), date(2026, 12, 17))


async def post(c, body, run, task="own-writer"):
    raw = gzip.compress(json.dumps(body).encode())
    h = contract.results_headers(KEY.encode(), task, run, raw)
    return await c.post(f"/api/world/offload/results/{task}", content=raw, headers={**h, "Content-Type": "application/json", "Content-Encoding": "gzip"})


@pytest.mark.asyncio
async def test_a_night_with_no_packs_is_recorded_as_skipped_never_as_empty_results(oapp):
    # 20 Dec 2026 (for #814): the backup schedule ran before the server's own-writer job had read any packs; the export held none and asOf null,
    # the empty "ok" was refused ("asOf must be a date") and the job showed failed. Now the export says there is nothing and the run is skipped.
    run = "github-8140009-1"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=oapp), base_url="http://test") as c:
        q = contract.export_query(KEY.encode(), "own-writer", run, int(time.time()) + 600)
        export = json.loads(gzip.decompress((await c.get(f"/api/world/offload/export/own-writer?{q}")).content))
        assert export["packs"] == [] and export["asOf"] is None and export["nothing"] == "no packs to write"
        got = (await post(c, {"task": "own-writer", "runId": run, "runner": "github", "status": "skipped", "error": export["nothing"]}, run)).json()
        assert got["status"] == "recorded" and got["outcome"] == "skipped"
        empty = dict(W.compute(export, writer=lambda m: ("x", 1)), runId="github-8140010-1", runner="github", status="ok")
        q2 = contract.export_query(KEY.encode(), "own-writer", "github-8140010-1", int(time.time()) + 600)
        await c.get(f"/api/world/offload/export/own-writer?{q2}")
        assert (await post(c, empty, "github-8140010-1")).status_code == 422          # an empty "ok" is still never taken as tonight's results
    async with oapp.state.store.pool.acquire() as conn:
        st = await conn.fetchrow("SELECT status, error FROM offload_runs WHERE run_id = $1", run)
        fresh = await conn.fetchval("SELECT count(*) FROM offload_runs WHERE task = 'own-writer' AND status = 'ok'")
    assert st["status"] == "skipped" and st["error"] == "no packs to write" and fresh == 0     # nothing reads as fresh, so the real run still writes


def test_the_client_reports_an_export_with_nothing_to_compute_as_skipped(monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(client, "fetch_export", lambda base, key, task, rid, sleep=None: {"task": "own-writer", "packs": [], "asOf": None, "nothing": "no packs to write"})
    monkeypatch.setattr(client, "post", lambda base, key, task, rid, payload, sleep=None: sent.append(payload) or {"status": "recorded"})
    assert client.run("own-writer", "github", None, 20, env={"OFFLOAD_SECRET": KEY}) == 0
    assert [p["status"] for p in sent] == ["skipped"] and sent[0]["error"] == "no packs to write"
    assert capsys.readouterr().out.strip().endswith("skipped nothing=1")                     # counts only in the public log


@pytest.mark.asyncio
async def test_signed_export_to_checked_answers_end_to_end(oapp):
    store = oapp.state.store
    await put_packs(store, [PACK, dict(PACK, key="COM-08"), dict(PACK, key="COM-09"), dict(PACK, key="OFF-1", cover=0.4)])
    run = "github-8140001-1"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=oapp), base_url="http://test") as c:
        q = contract.export_query(KEY.encode(), "own-writer", run, int(time.time()) + 600)
        r = await c.get(f"/api/world/offload/export/own-writer?{q}")
        assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
        export = json.loads(gzip.decompress(r.content))
        assert export["mode"] == "model" and export["promptVersion"] == W.PROMPT_VERSION and len(export["packs"]) == 3   # OFF-1 fails the subject check
        assert set(export["packs"][0]) == {"key", "question", "facts", "asOf"}          # the reads and every other column stay on the server
        said = iter([GOOD, "Infosys's operating margin fell from 20.8% in Q1 FY27 to 21.1% in Q2 FY27, as FinLit's company page shows here.",
                     "Infosys looks cheap with an operating margin of 21.1% in Q2 FY27, according to FinLit's company page this quarter."])
        out = W.compute(export, writer=lambda m: (next(said), 50))
        assert len(out["rows"]) == 1 and out["dropped"] == {"direction": 1, "judges": 1}     # the runner drops two before sending
        out["rows"].append(dict(row("COM-09", "Infosys looks cheap with an operating margin of 21.1% in Q2 FY27, according to FinLit's company page.")))
        out.update(runId=run, runner="github", status="ok", computeSeconds=3.1)
        got = (await post(c, out, run)).json()
        assert got["status"] == "stored" and got["rows"] == 2 and got["scope"] == "full"
        assert (await post(c, out, run)).json()["status"] == "duplicate"
    async with store.pool.acquire() as conn:
        ans = {r["key"]: dict(r) for r in await conn.fetch("SELECT * FROM own_answers")}
    assert ans["COM-07"]["status"] == "kept" and ans["COM-07"]["traced"] == ans["COM-07"]["figures"] == 4 and ans["COM-07"]["model"] == W.MODEL_ID
    assert json.loads(ans["COM-07"]["sources"]) == [FACTS[3]]
    assert ans["COM-09"]["status"] == "dropped" and ans["COM-09"]["reason"] == "judges"          # a runner that skipped its checks is caught here
    shown = await ownwriter.kept(store.pool)
    assert list(shown) == ["COM-07"] and shown["COM-07"].endswith(FACTS[3])
    async with store.pool.acquire() as conn:
        s = await WT.summary_own_writer(conn)
    assert s["kept"] == 1 and s["dropped"] == {"judges": 1} and s["packs"] == 4 and s["toWrite"] == 3 and s["live"]["ready"] is False and s["writer"] == "model"


@pytest.mark.asyncio
async def test_the_servers_fallback_stores_the_facts_only_version_without_a_model(oapp, monkeypatch):
    store = oapp.state.store
    await put_packs(store, [PACK, dict(PACK, key="OFF-1", cover=0.4)])
    monkeypatch.setattr(W, "load", lambda *a, **k: (_ for _ in ()).throw(AssertionError("the server never loads the model")))
    got = await dispatch.fallback(store, tasks.TASKS["own-writer"], datetime.now(timezone.utc), "test")
    assert got["status"] == "stored" and got["rows"] == 2              # the facts-only version covers every pack
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT DISTINCT a.writer, a.status, a.model, o.scope FROM own_answers a JOIN offload_runs o USING (run_id)")
    assert dict(r) == {"writer": "facts", "status": "kept", "model": "facts", "scope": "reduced"}
    assert await ownwriter.kept(store.pool) == {}                       # facts-only rows never count as the own writer's answers


@pytest.mark.asyncio
async def test_the_drill_scores_kept_answers_against_outside_mode_and_records_the_day(oapp):
    store = oapp.state.store
    bank = {str(r["id"]): r for r in qbank.bank()["questions"]}
    bid = next(k for k, r in bank.items() if r.get("intent") == "FACT" and writable_row(r))
    await put_packs(store, [dict(PACK, key=bid)])
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO own_answers (key, question, run_id, writer, model, text, status, facts_hash, sources, as_of) "
                           "VALUES ($1, 'q', 'github-1-1', 'model', $2, $3, 'kept', 'h', $4::jsonb, $5)", bid, W.MODEL_ID, GOOD, json.dumps([FACTS[3]]),
                           date(2026, 12, 17))
    today = date.today()
    rec = await drill.own_writer_score(store, today)
    assert rec["answers"] == 1 and rec["overlap"] == 0 and rec["kept"] == 1 and rec["live"]["ready"] is False   # no outside answer to compare yet
    async with store.pool.acquire() as conn:
        s = await conn.fetchrow("SELECT * FROM own_writer_scores WHERE day = $1", today)
    assert s["answers"] == 1 and s["own"] is None and s["kept"] == 1


def writable_row(r):
    return ownwriter.writable(r)


@pytest.mark.asyncio
async def test_the_most_asked_counter_keeps_the_bank_id_only(oapp):
    redis = oapp.state.store.redis
    today = date(2026, 12, 18)
    await redis.delete(*(ownwriter.HITS_KEY.format(day=(today - timedelta(days=i)).isoformat()) for i in range(3)))
    label = qbank.classify("What is the global growth outlook for 2027?")
    await ownwriter.count_hit(redis, label, today)
    await ownwriter.count_hit(redis, label, today - timedelta(days=1))
    refused = qbank.classify("How do I hide my income from the tax department?")
    refused.refusal = refused.refusal or "tax_evasion"
    await ownwriter.count_hit(redis, refused, today)
    raw = await redis.hgetall(ownwriter.HITS_KEY.format(day=today.isoformat()))
    assert {(k.decode() if isinstance(k, bytes) else k) for k in raw} == {label.nearest[0]}          # one bank id; never the words
    assert await ownwriter.hits(redis, today) == {label.nearest[0]: 2}
    assert 0 < await redis.ttl(ownwriter.HITS_KEY.format(day=today.isoformat())) <= ownwriter.HITS_KEEP_DAYS * 86400


@pytest.mark.asyncio
async def test_packs_are_read_as_the_free_plan_with_no_outside_ai_and_replace_last_nights(ingested, monkeypatch):  # noqa: F811
    from finlit import ai_modes
    app = create_app(make_settings(), store=ingested)
    async with app.router.lifespan_context(app):
        await make_admin(app, "own-writer-814@example.com")
        ctx = await ownwriter.free_view(ingested.pool)
        assert ctx.plan_key == "free" and ctx.extra.get("view_as") == "free"
        async with ingested.pool.acquire() as conn:
            await conn.execute("DELETE FROM own_writer_packs")
        await put_packs(ingested, [dict(PACK, key="OLD-1")])
        monkeypatch.setattr(ownwriter, "choose", lambda *a, **k: [
            {"key": "COM-77", "question": "What are Reliance Industries' price and key figures?", "source": "asked", "asked": 4},
            {"key": "COM-78", "question": "zzqx", "source": "bank", "asked": 0}])
        before = sum(ai_modes.blocked.values())
        res = await ownwriter.build_packs(app.state.settings, ingested, limit=5)
        assert res["status"] == "ok" and res["packs"] == 1 and res["noData"] == 1 and res["peakMb"] > 0 and res["toWrite"] in (0, 1), res
        assert sum(ai_modes.blocked.values()) == before                     # nothing tried an outside AI host
        async with ingested.pool.acquire() as conn:
            rows = [dict(r) for r in await conn.fetch("SELECT * FROM own_writer_packs")]
        assert [r["key"] for r in rows] == ["COM-77"]                       # last night's packs replaced in one go
        facts = json.loads(rows[0]["facts"]) if isinstance(rows[0]["facts"], str) else rows[0]["facts"]
        assert any("RELIANCE" in x for x in facts) and rows[0]["named"] == ["RELIANCE"] and rows[0]["source"] == "asked"
        assert abs(rows[0]["cover"] - W.coverage(rows[0]["question"], facts)[0]) < 1e-3
        reads = json.loads(rows[0]["reads"]) if isinstance(rows[0]["reads"], str) else rows[0]["reads"]
        assert reads and {r[0] for r in reads} <= {"get_company_card", "search_documents"}   # public company data and Learn only
        # outside the NIGHT window the job reads no pack; it still runs the dispatcher (which waits for the night)
        noon = datetime(2026, 12, 18, 6, 30, tzinfo=timezone.utc)
        async with ingested.pool.acquire() as conn:
            await conn.execute("UPDATE own_writer_packs SET built_at = $1", noon - timedelta(hours=30))
        got = await ownwriter.run(app.state.settings, ingested, now=noon)
        assert got["packs"]["status"] == "waiting" and got["offload"]["action"] == "wait" and got["status"] == "ok"
