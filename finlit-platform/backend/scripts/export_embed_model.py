"""Global Desk Part 4 (task #587, D55): the small sentence-embedding model the story clustering uses as its third step, made into an int8 ONNX
file at image build time (finlit-platform/Dockerfile, the model stage), so the server needs neither PyTorch nor a model download.

Model: BAAI/bge-small-en-v1.5 (33M parameters, 384 dimensions). Its own repository ships an ONNX export, so this script only
downloads that file and the tokenizer at a pinned revision (a rebuild never changes the model under the clusters), then quantises the weights to
int8 with onnxruntime (about 34 MB instead of 133 MB). Headlines only, at most 64 tokens each: about 120 MB while embedding a batch of 32.

Usage: python export_embed_model.py OUT_DIR
Writes OUT_DIR/model.onnx (int8), OUT_DIR/tokenizer.json and OUT_DIR/meta.json (model, revision, version tag, dimensions)."""

from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

MODEL_ID = "BAAI/bge-small-en-v1.5"
REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
VERSION = "bge-small-en-v1.5-int8-v1"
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
    (dst / "meta.json").write_text(json.dumps({"model": MODEL_ID, "revision": REVISION, "version": VERSION, "dims": 384,
                                               "pooling": "cls", "normalised": True}))
    print("exported", VERSION, (dst / "model.onnx").stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "models/embed")
