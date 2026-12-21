# F7: our own model, trained on our checked text (task #848)

The plan step is in `NO-API.md` (F7). This is the runbook. No paid GPU, no paid service; FinLit's 2 GB server never loads a model.

## The four steps

| Step | Where it runs | Command | What it makes |
| --- | --- | --- | --- |
| 1. Data | anywhere (laptop, Kaggle) | `python scripts/f7/prepare_data.py pairs.jsonl data/` | `train.jsonl` (chat format), `heldout.jsonl`, `data.json` (counts per feature, member data found and left out, the cut-off date, both leak counts, file SHA-256s) |
| 2. Train | Kaggle (free GPU, 30 h a week) or Colab (free T4) | `pip install -r scripts/f7/requirements-train.txt` then `python scripts/f7/finetune_lora.py data/ out/ --revision <40-hex commit of Qwen/Qwen3-1.7B>` | `out/merged/` (safetensors), `out/manifest.json` (base and revision, recipe, data report, SHA-256 of every file; the model's name is the SHA-256 of `model.safetensors`) |
| 3. Eval | the same GPU, then anywhere | `python scripts/f7/generate_heldout.py data/ out/merged own.jsonl` then `python scripts/f7/evaluate.py data/ own.jsonl eval.json` | `eval.json`: per feature, n, how often the outside model's replies and ours pass the same checks, and the verdict |
| 4. Gate | FinLit's server (the team) | `python -m finlit.worker register-own-model manifest.json eval.json` | a row in `ai_models` (migration 320); `GET /api/admin/ai-costs/models` lists it |

`pairs.jsonl` is F1's export: `GET /api/admin/ai-costs/pairs/export` (administrators) or `scripts/export_training_pairs.py`.

## The rules the code holds
- **Only checked text**: pairs whose verdict is `passed` (F1). A reply the checks failed and that was then repaired counts once, as its passed reply.
- **Once each**: one pair per feature and input (the newest).
- **No member data**: e-mail addresses, phone numbers, PAN, Aadhaar numbers, account ids and first-person holdings talk are searched for in
  every input and reply; a hit leaves the pair out, and the count is in `data.json`. F1 already keeps only public-input features.
- **No leak**: whole companies are held out (by a hash of the company, 15%), and only pairs made after the cut-off date (by default the date
  by which 80% were made) are scored. Training uses the other companies, before the cut-off. Pairs on neither side are used by neither.
  `prepare_data.py` stops (exit 2) if any held-out pair shares a company or an input with the training set.
- **The base is pinned**: `finetune_lora.py` refuses a branch name such as `main`; the base's 40-character commit goes into the manifest.
- **The same checks for both models** (`finlit/ai/own_model.checks`): every figure traced to the input, no advice word (the site's own
  `ADVICE`), no judgement of value (F6's `JUDGE` rules), every quote found in the input, not empty.
- **The bar**: a feature is `go` only when our model passes at least as often as the outside model on the same held-out inputs, on at least
  30 of them; an input our model did not answer counts as a fail.
- **Never serves before it passes**: `own_model.allowed(feature, sha256)` is the only gate, and it says yes only for a feature whose verdict
  is `go`, for exactly that SHA-256. F6's runner (task #814) and F2's modes call it before using a trained model; until they do, nothing serves.

## The recipe (in `finetune_lora.py`)
LoRA r 16, alpha 32, dropout 0.05 on the attention and MLP projections; fp16; batch 1 with 16-step accumulation; learning rate 2e-4, cosine,
3% warm-up; 2 epochs; the loss on the reply only; long inputs cut from the front of the pages; seed 7. For F6's CPU runner the merged model is
converted to GGUF Q8_0 with llama.cpp's `convert_hf_to_gguf.py` at a release tag recorded in the manifest, and that file's SHA-256 is added.

## When to start
As soon as a feature has a few hundred passed pairs (`GET /api/admin/ai-costs/pairs`): with 15% of companies held out and the latest 20% of
dates scored, the held-out set needs at least 30 pairs per feature for a verdict.
