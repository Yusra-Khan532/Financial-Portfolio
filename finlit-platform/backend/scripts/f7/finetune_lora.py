"""F7 step 2 (task #848): LoRA fine-tune of Qwen3 1.7B on FinLit's checked pairs, on a free GPU (Kaggle: T4 x2 or P100, 30 h a week; Colab: T4).

    pip install -r scripts/f7/requirements-train.txt
    python scripts/f7/finetune_lora.py DATA_DIR OUT_DIR --revision <40-hex commit of Qwen/Qwen3-1.7B> [--epochs 2] [--max-len 3072]

- The base: Qwen/Qwen3-1.7B (Apache-2.0), the family F6's runner pins (world/offload/writer.py on branch claude/814-own-writer: its GGUF), at
  the exact revision given. "main" is refused: a model that changes under us cannot be reproduced or audited.
- The recipe: LoRA r=16, alpha=32, dropout 0.05 on the attention and MLP projections; fp16; batch 1 with 16-step accumulation; learning rate
  2e-4, cosine, 3% warm-up; the loss on the reply only (the input's tokens are masked), so the model learns to answer, not to copy pages.
  Inputs longer than --max-len tokens are cut from the front of the pages, never the instruction. Seed 7.
- The output: the LoRA merged into the base and saved as safetensors in OUT_DIR/merged, one file model.safetensors when it fits; then
  OUT_DIR/manifest.json: the base and its revision, the data report's file SHA-256s, the recipe, and the SHA-256 of every file written. The
  model is named by the SHA-256 of model.safetensors from then on (ai/own_model.register). For F6's runner it is converted to GGUF Q8_0 with
  llama.cpp's convert_hf_to_gguf.py at a llama.cpp release tag recorded in the manifest (the command is printed); that file's SHA-256 is recorded the same way.
- Nothing here talks to FinLit's server; the files go back through the team (or the offload contract's results route, unchanged).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

BASE = "Qwen/Qwen3-1.7B"
RECIPE = {"lora": {"r": 16, "alpha": 32, "dropout": 0.05, "targets": ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]},
          "lr": 2e-4, "schedule": "cosine", "warmup": 0.03, "batch": 1, "accumulation": 16, "fp16": True, "seed": 7, "loss": "reply tokens only"}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("out")
    ap.add_argument("--revision", required=True)
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--max-len", type=int, default=3072)
    a = ap.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", a.revision):
        print("--revision must be the base model's 40-character commit, not a branch name", file=sys.stderr)
        return 2
    import torch
    from datasets import load_dataset
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments

    torch.manual_seed(RECIPE["seed"])
    tok = AutoTokenizer.from_pretrained(BASE, revision=a.revision)
    model = AutoModelForCausalLM.from_pretrained(BASE, revision=a.revision, torch_dtype=torch.float16, device_map="auto")
    lc = RECIPE["lora"]
    model = get_peft_model(model, LoraConfig(r=lc["r"], lora_alpha=lc["alpha"], lora_dropout=lc["dropout"], target_modules=lc["targets"], task_type="CAUSAL_LM"))

    def encode(ex):
        user, reply = ex["messages"][0]["content"], ex["messages"][1]["content"]
        reply_ids = tok(reply + tok.eos_token, add_special_tokens=False)["input_ids"]
        head = tok.apply_chat_template([{"role": "user", "content": "\u0000"}], tokenize=False, add_generation_prompt=True, enable_thinking=False)
        pre, post = head.split("\u0000")
        room = max(64, a.max_len - len(reply_ids) - len(tok(pre + post, add_special_tokens=False)["input_ids"]))
        user_ids = tok(user, add_special_tokens=False)["input_ids"]
        if len(user_ids) > room:            # cut the pages from the front: the instruction at the end of the input is kept
            user_ids = user_ids[-room:]
        ids = tok(pre, add_special_tokens=False)["input_ids"] + user_ids + tok(post, add_special_tokens=False)["input_ids"]
        return {"input_ids": ids + reply_ids, "labels": [-100] * len(ids) + reply_ids}

    ds = load_dataset("json", data_files=os.path.join(a.data, "train.jsonl"))["train"].map(encode, remove_columns=["messages", "feature", "refs"])

    def collate(batch):
        n = max(len(b["input_ids"]) for b in batch)
        pad = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
        return {"input_ids": torch.tensor([b["input_ids"] + [pad] * (n - len(b["input_ids"])) for b in batch]),
                "labels": torch.tensor([b["labels"] + [-100] * (n - len(b["labels"])) for b in batch]),
                "attention_mask": torch.tensor([[1] * len(b["input_ids"]) + [0] * (n - len(b["input_ids"])) for b in batch])}

    args = TrainingArguments(output_dir=os.path.join(a.out, "lora"), num_train_epochs=a.epochs, per_device_train_batch_size=RECIPE["batch"],
                             gradient_accumulation_steps=RECIPE["accumulation"], learning_rate=RECIPE["lr"], lr_scheduler_type=RECIPE["schedule"],
                             warmup_ratio=RECIPE["warmup"], fp16=RECIPE["fp16"], logging_steps=20, save_strategy="epoch", seed=RECIPE["seed"],
                             report_to=[], gradient_checkpointing=True)
    Trainer(model=model, args=args, train_dataset=ds, data_collator=collate).train()
    merged = model.merge_and_unload()
    out = os.path.join(a.out, "merged")
    merged.save_pretrained(out, safe_serialization=True, max_shard_size="8GB")
    tok.save_pretrained(out)
    with open(os.path.join(a.data, "data.json"), encoding="utf-8") as f:
        data = json.load(f)
    files = {name: sha256_file(os.path.join(out, name)) for name in sorted(os.listdir(out)) if os.path.isfile(os.path.join(out, name))}
    weights = files.get("model.safetensors") or hashlib.sha256("".join(v for k, v in sorted(files.items()) if k.endswith(".safetensors")).encode()).hexdigest()
    manifest = {"name": f"finlit-own-qwen3-1.7b-{weights[:12]}", "sha256": weights, "base": f"{BASE}@{a.revision}", "licence": "Apache-2.0",
                "recipe": {**RECIPE, "epochs": a.epochs, "maxLen": a.max_len}, "data": {k: data.get(k) for k in ("files", "train", "heldout", "cutoff", "byFeature", "leaks")},
                "files": files}
    with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    print(json.dumps({"sha256": weights, "name": manifest["name"]}))
    print("For F6's runner (GGUF Q8_0): clone llama.cpp at a release tag you record in the manifest, then "
          f"python llama.cpp/convert_hf_to_gguf.py {out} --outtype q8_0 --outfile {a.out}/model-q8_0.gguf, and add its sha256sum to the manifest.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
