"""F7 step 3a (task #848): our model's reply to every held-out input, on the same free GPU.

    python scripts/f7/generate_heldout.py DATA_DIR MODEL_DIR OUT.jsonl [--max-new 900] [--max-len 3072]

Reads DATA_DIR/heldout.jsonl, writes one line per pair: {"sha": <sha256 of the input>, "feature": ..., "output": <our model's reply>}.
Greedy decoding (no sampling), Qwen3's thinking off, the same cut of long inputs as the fine-tune. The outside model's replies stay in
heldout.jsonl; scripts/f7/evaluate.py scores both with the same checks.
"""
from __future__ import annotations

import argparse
import hashlib
import json


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("model")
    ap.add_argument("out")
    ap.add_argument("--max-new", type=int, default=900)
    ap.add_argument("--max-len", type=int, default=3072)
    a = ap.parse_args()
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForCausalLM.from_pretrained(a.model, torch_dtype=torch.float16, device_map="auto").eval()
    n = 0
    with open(f"{a.data}/heldout.jsonl", encoding="utf-8") as f, open(a.out, "w", encoding="utf-8") as w:
        for line in f:
            p = json.loads(line)
            ids = tok(p["input"], add_special_tokens=False)["input_ids"][-(a.max_len - 64):]
            text = tok.apply_chat_template([{"role": "user", "content": tok.decode(ids)}], tokenize=False, add_generation_prompt=True, enable_thinking=False)
            enc = tok(text, return_tensors="pt").to(model.device)
            with torch.no_grad():
                out = model.generate(**enc, max_new_tokens=a.max_new, do_sample=False)
            reply = tok.decode(out[0][enc["input_ids"].shape[1]:], skip_special_tokens=True)
            w.write(json.dumps({"sha": hashlib.sha256(p["input"].encode()).hexdigest(), "feature": p.get("feature"), "output": reply}, ensure_ascii=False) + "\n")
            n += 1
    print(json.dumps({"replies": n}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
