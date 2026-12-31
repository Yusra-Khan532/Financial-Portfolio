"""The question-meaning model for FinLit AI (finlit/ask/meaning.py, 29 Dec 2026, the coordinator): the same bge-small int8 weights as the Global
Desk's headline model (export_embed_model.py writes OUT/model.onnx), written once as ONE flat file that the research API reads with numpy from a
memory map, without onnxruntime (about 120 MB, out for the API).

Runs in the model stage of finlit-platform/Dockerfile, after export_embed_model.py, just as fail-soft (onnx is needed only here). From model.onnx:
- each MatMulInteger's int8 weight (`<b>_quantized`, zero point 0) and its scale (`<b>_scale`, one value or one per column), keyed by the node's
  place (layer, part);
- every float32 bias and LayerNorm weight;
- the word and position embeddings (uint8 with their own zero point and scale; the first MAX_POSITIONS positions are enough) and token type row 0
  (dequantised, float32);
- vocab.txt from tokenizer.json (ids in order).

Usage: python export_meaning_model.py EMBED_DIR OUT_DIR
Writes OUT_DIR/weights.bin (every array 64-byte aligned), OUT_DIR/weights.json (name -> offset, dtype, shape, scale, zero point; the source
model's sha256) and OUT_DIR/vocab.txt."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

MAX_POSITIONS = 64
PARTS = {"attention/self/query": "q", "attention/self/key": "k", "attention/self/value": "v", "attention/output/dense": "o",
         "intermediate/dense": "i", "output/dense": "f"}
BIAS = {"q": "attention.self.query", "k": "attention.self.key", "v": "attention.self.value", "o": "attention.output.dense",
        "i": "intermediate.dense", "f": "output.dense"}


def export(embed_dir: str, out_dir: str) -> dict:
    import numpy as np
    import onnx
    from onnx import numpy_helper

    src = Path(embed_dir) / "model.onnx"
    model = onnx.load(str(src))
    inits = {i.name: numpy_helper.to_array(i) for i in model.graph.initializer}
    arrays: dict = {}
    meta: dict = {}

    def put(name, arr, **extra):
        arrays[name] = np.ascontiguousarray(arr)
        meta[name] = {"dtype": str(arr.dtype), "shape": list(arr.shape), **extra}

    found = 0
    for node in model.graph.node:
        if node.op_type != "MatMulInteger":
            continue
        m = re.match(r"/encoder/layer\.(\d+)/(.+)/MatMul_quant$", node.name)
        if not m or m.group(2) not in PARTS:
            raise ValueError(f"unexpected MatMulInteger {node.name}")
        layer, part = int(m.group(1)), PARTS[m.group(2)]
        base = node.input[1][: -len("_quantized")]
        w, scale, zero = inits[node.input[1]], inits[base + "_scale"], inits[base + "_zero_point"]
        if w.dtype != np.int8 or np.any(zero != 0):
            raise ValueError(f"{node.name}: expected int8 weights with zero point 0")
        sc = scale.astype(np.float32)
        name = f"l{layer}.{part}"
        if sc.ndim == 0:
            put(name, w, scale=float(sc))
        else:
            put(name, w)
            put(name + ".scale", sc.reshape(-1))
        put(name + ".bias", inits[f"encoder.layer.{layer}.{BIAS[part]}.bias"].astype(np.float32))
        found += 1
    layers = found // 6
    if found != 6 * layers or layers == 0:
        raise ValueError(f"{found} quantised matrices: not 6 per layer")
    for layer in range(layers):
        for ln, key in (("attention.output.LayerNorm", "ln1"), ("output.LayerNorm", "ln2")):
            put(f"l{layer}.{key}.w", inits[f"encoder.layer.{layer}.{ln}.weight"].astype(np.float32))
            put(f"l{layer}.{key}.b", inits[f"encoder.layer.{layer}.{ln}.bias"].astype(np.float32))
    put("emb.ln.w", inits["embeddings.LayerNorm.weight"].astype(np.float32))
    put("emb.ln.b", inits["embeddings.LayerNorm.bias"].astype(np.float32))
    for key, n in (("word", None), ("position", MAX_POSITIONS)):
        q = inits[f"embeddings.{key}_embeddings.weight_quantized"]
        q = q if n is None else q[:n]
        put(f"emb.{key}", q, scale=float(inits[f"embeddings.{key}_embeddings.weight_scale"]),
            zero=int(inits[f"embeddings.{key}_embeddings.weight_zero_point"]))
    tq = inits["embeddings.token_type_embeddings.weight_quantized"][0].astype(np.float32)
    put("emb.type0", (tq - float(inits["embeddings.token_type_embeddings.weight_zero_point"])) * float(inits["embeddings.token_type_embeddings.weight_scale"]))

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    offset = 0
    with (out / "weights.bin").open("wb") as f:
        for name, arr in arrays.items():
            pad = (-offset) % 64
            f.write(b"\0" * pad)
            offset += pad
            meta[name]["offset"] = offset
            raw = arr.tobytes()
            f.write(raw)
            offset += len(raw)
    tok = json.loads((Path(embed_dir) / "tokenizer.json").read_text())
    vocab = tok["model"]["vocab"]
    words = [None] * len(vocab)
    for w, i in vocab.items():
        words[i] = w
    (out / "vocab.txt").write_text("\n".join(words) + "\n", encoding="utf-8")
    info = {"layers": layers, "hidden": int(arrays["emb.ln.w"].shape[0]), "max_positions": MAX_POSITIONS,
            "source_sha256": hashlib.sha256(src.read_bytes()).hexdigest(), "arrays": meta}
    info["id"] = hashlib.sha256((out / "weights.bin").read_bytes()).hexdigest()[:16]
    (out / "weights.json").write_text(json.dumps(info))
    return info


if __name__ == "__main__":
    i = export(sys.argv[1], sys.argv[2])
    print("meaning model exported:", i["layers"], "layers,", (Path(sys.argv[2]) / "weights.bin").stat().st_size, "bytes, id", i["id"])
