"""The question-meaning index for FinLit AI (finlit/ask/meaning.py, 29 Dec 2026, the coordinator), built in the image's model stage right after
scripts/export_meaning_model.py, from the repository's own files and with the same numpy model the API runs (so the vectors are the API's own).

Texts (meaning.index_texts): every wording and row question of learn/data/asked_as.json, every Learn page question, every Glossary term and alias
as "What is <term>?". Each unit vector is kept as int8 (x 127, rounded); about 3.5 MB for 9,000 texts, read through a memory map. index.json
holds the rows (kind, page, row question), which row each vector belongs to, the model's id and the hash of the source files: at its first
question the API checks both against its own files and model, and a mismatch means no index (word matching goes on).

Usage: python build_meaning_index.py FINLIT_DIR MODEL_DIR   (MODEL_DIR holds weights.bin; index.bin and index.json are written there)"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path


def build(finlit_dir: str, model_dir: str) -> dict:
    import numpy as np
    here = Path(finlit_dir).resolve()
    sys.path.insert(0, str(here.parent))
    from finlit.ask import meaning

    folder = Path(model_dir)
    model = meaning.Model(folder)
    texts = meaning.index_texts(here)
    rows, row_of, vec_row, forms = [], {}, [], []
    out = np.empty((len(texts), model.hidden), dtype=np.int8)
    t0 = time.monotonic()
    for i, (kind, page, row, text) in enumerate(texts):
        key = (kind, page, row)
        if key not in row_of:
            row_of[key] = len(rows)
            rows.append(list(key))
            forms.append({meaning.norm(row)})
        vec_row.append(row_of[key])
        if kind == "glossary":
            forms[row_of[key]].add(meaning.norm(text))          # a term's aliases are its own question too (the pair rule in accept)
        out[i] = np.clip(np.rint(model.embed(text) * 127.0), -127, 127).astype(np.int8)
    (folder / "index.bin").write_bytes(out.tobytes())
    info = {"model_id": model.id, "source_hash": meaning.source_hash(here), "dims": model.hidden, "rows": rows, "vectors_row": vec_row,
            "forms": [sorted(f) for f in forms],
            "texts": len(texts), "seconds": round(time.monotonic() - t0, 1)}
    (folder / "index.json").write_text(json.dumps(info))
    return info


if __name__ == "__main__":
    i = build(sys.argv[1], sys.argv[2])
    print("meaning index built:", i["texts"], "texts,", len(i["rows"]), "rows,", i["seconds"], "s")
