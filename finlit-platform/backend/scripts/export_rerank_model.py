"""Task #800 (FinLit AI plan F4 = B5, docs/finlit-ai/NO-API.md row 3): FinLit's own re-ranker for the document search, made into an int8 ONNX file
at image build time (finlit-platform/Dockerfile, the model stage), so the server needs neither PyTorch nor a model download, as with bge-small.

Model: cross-encoder/ms-marco-MiniLM-L6-v2 (22M parameters, Apache-2.0), a cross-encoder trained on MS MARCO passage ranking: it reads the question
and one passage together and gives a relevance score. Its repository ships an ONNX export; this script downloads it and the tokenizer at a pinned
revision (a rebuild never changes the model under the ranking) and quantises the weights to int8 with onnxruntime (about 23 MB).

Usage: python export_rerank_model.py OUT_DIR
Writes OUT_DIR/model.onnx (int8), OUT_DIR/tokenizer.json and OUT_DIR/meta.json (model, revision, version tag)."""

from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

MODEL_ID = "cross-encoder/ms-marco-MiniLM-L6-v2"
REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
VERSION = "ms-marco-MiniLM-L6-v2-int8-v1"
BASE = f"https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/"
UA = "FinLit/1.0 (+https://finlitventures.com; image build)"


def fetch(name: str, dst: Path) -> None:
    req = urllib.request.Request(BASE + name, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r, dst.open("wb") as f:  # nosec B310 - a fixed https address on huggingface.co
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)


def main(out: str) -> None:
    from onnxruntime.quantization import QuantType, quantize_dynamic

    dst = Path(out)
    dst.mkdir(parents=True, exist_ok=True)
    fp32 = dst / "model.fp32.onnx"
    fetch("onnx/model.onnx", fp32)
    fetch("tokenizer.json", dst / "tokenizer.json")
    quantize_dynamic(str(fp32), str(dst / "model.onnx"), weight_type=QuantType.QInt8)
    fp32.unlink()
    (dst / "meta.json").write_text(json.dumps({"model": MODEL_ID, "revision": REVISION, "version": VERSION, "licence": "Apache-2.0", "maxTokens": 512}))
    print("exported", VERSION, (dst / "model.onnx").stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "models/rerank")
