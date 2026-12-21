"""Task #862 (A3-auto, step b): measure the deep report writer on a set of fact files, on a free machine (never on FinLit's server).

    python scripts/deep_writer_measure.py --model <file.gguf> --out <dir> <facts.json> [<facts.json> ...] [--threads 4] [--slots N]

For each fact file: builds the code-filled skeleton and the writer's brief (learn/autowrite), writes every prose slot with the model on this
machine's CPU (world/offload/deep_writer.compute: the runner's own check, one retry), assembles the report (a slot that fails is held), and
runs the whole deep report audit on it. Writes <dir>/<doc_id>.written.json (the report), <dir>/<doc_id>.prose.json (each slot's text or its
reasons) and prints one JSON line per doc and a summary: slots passing first time, after the retry, held (and why, counted), words of prose,
the audit's errors by kind, untraced figures (must be 0), aspects covered, seconds, tokens a second and the peak memory of this process.
Nothing is sent anywhere.
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import resource
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.learn import aspects                          # noqa: E402
from finlit.learn.autowrite import brief, handles, sections   # noqa: E402
from finlit.world.offload import deep_writer               # noqa: E402

SEED, TEMPERATURE, CTX = 7, 0.2, 4096                      # F6's settings (world/offload/writer.py on #1818)


def _audit():
    spec = importlib.util.spec_from_file_location("deep_report_audit", Path(__file__).with_name("deep_report_audit.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def loader(path: str, threads: int):
    from llama_cpp import Llama
    llm = Llama(model_path=path, n_ctx=CTX, n_threads=threads, seed=SEED, verbose=False)

    def write(messages, max_tokens):
        got = llm.create_chat_completion(messages=messages, temperature=TEMPERATURE, top_p=0.8, max_tokens=max_tokens, seed=SEED)
        return str(got["choices"][0]["message"].get("content") or ""), int((got.get("usage") or {}).get("completion_tokens") or 0)
    return write


def kind(e: str) -> str:
    return e.split(":")[0].split("(")[0].strip()[:40]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("facts", nargs="+")
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--slots", type=int, default=0, help="write only the first N slots of each doc (a quick look)")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    au = _audit()
    t0 = time.monotonic()
    write = loader(a.model, a.threads)
    load_s = round(time.monotonic() - t0, 1)
    total = collections.Counter()
    held_why = collections.Counter()
    for fp in a.facts:
        facts = json.loads(Path(fp).read_text(encoding="utf-8"))
        reg = handles.Registry(facts)
        rep = sections.skeleton(facts, reg)
        b = brief.doc_brief(rep, reg, facts)
        if a.slots:
            b["slots"] = b["slots"][:a.slots]
        got = deep_writer.compute({"docs": [b], "model": Path(a.model).name}, writer=write)
        res = got["docs"][0]
        prose = dict(res["slots"])
        doc, held = sections.assemble(rep, reg, prose, check=brief.server_check({x["id"]: x for x in b["slots"]}))
        server_held = {k: v for k, v in held.items() if k in prose}           # passed on the runner, refused by the server's full check
        (out / f"{rep.doc_id}.written.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (out / f"{rep.doc_id}.prose.json").write_text(json.dumps({"slots": prose, "held": res["held"], "server_held": server_held},
                                                                 ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp = out / f"{rep.doc_id}.written.json"
        facts_path = Path(fp)
        errors, warns, stats = au.run(tmp, facts_path)
        untraced = [e for e in errors if "not in the fact file" in e]
        level = (facts.get("group") or {}).get("level") or "industry"
        _e, cov = aspects.check(doc, level, (facts.get("group") or {}).get("industry") or facts.get("industry"))
        for why in res["held"].values():
            for w in why:
                held_why[kind(w)] += 1
        line = {"doc_id": rep.doc_id, "level": level, "slots": len(b["slots"]), "first_try": res["first_try"], "retried": res["retried"],
                "held_runner": len(res["held"]), "held_server": len(server_held), "prose_words": stats["prose_words"], "tables": stats["tables"],
                "audit_errors": len(errors), "audit_kinds": dict(collections.Counter(kind(e) for e in errors).most_common(6)),
                "untraced": len(untraced), "aspects": f"{cov['covered']} of {cov['applicable']}", "seconds": res["seconds"],
                "tokens": res["tokens"], "tokens_per_s": got.get("tokensPerSecond")}
        print(json.dumps(line), flush=True)
        for k in ("slots", "first_try", "retried", "held_runner", "held_server", "untraced", "audit_errors", "tokens"):
            total[k] += line[k]
        total["seconds"] += res["seconds"]
        total["docs"] += 1
        total["audit_pass"] += int(not errors)
    total["load_s"] = load_s
    total["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    print(json.dumps({"summary": dict(total), "held_why": dict(held_why.most_common(10))}), flush=True)


if __name__ == "__main__":
    main()
