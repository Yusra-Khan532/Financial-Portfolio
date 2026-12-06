# Zero-cost AI and compute for the FinLit global news "impact engine"

Scope: free ways to run (1) classification of 2,000-10,000 stories/day, (2) entity extraction plus NSE/BSE ticker linking, (3) duplicate clustering, (4) ~50 cited summaries and "how this reaches India" cards/day, (5) a yearly pass over ~2,000 annual-report PDFs, (6) Hindi translation, (7) nightly statistics, (8) optional semantic search. This replaces the earlier estimate of about $100-180/month of Claude API plus a possible server upgrade.

All pages were fetched on 2026-12-06 unless marked otherwise. Provider free tiers changed a lot in 2026; several well-known free tiers are gone (see Q1). Model names below (Gemini 3.x, Gemma 4, Qwen 3.8, embeddinggemma-2) are as the provider pages list them today.

Facts about this site, from its own repo (not web sources): the production DB container is `timescale/timescaledb:2.17.2-pg16` with `mem_limit: 640m`. The other limits are app 500m, jobs 800m, redis 320m, and four small sidecars (`finlit-platform/deploy/aws/docker-compose.aws.yml`). The GitHub repo `Yusra-Khan532/Financial-Portfolio` is **public** (GitHub API reports `"private": false`). That matters for GitHub Actions (Q3).

---

## Q1. Free LLM API tiers in 2026: exact limits and terms, and which combination covers jobs 1-6

### Takeaway
Only five sources give zero-cost, recurring, no-card LLM capacity in December 2026:
- **Google Gemini API free tier.** Flash-Lite gives about 500 requests/day, but Google trains on free-tier data and no longer publishes the limits.
- **Cloudflare Workers AI.** 10,000 neurons/day, enough for about 2,700 small-model classifications or about 98 Llama-3.3-70B impact cards.
- **Groq free plan.** About 1,000 requests/day and 200K tokens/day on gpt-oss-120b.
- **SambaNova free tier.** 20 requests/day.
- **OpenRouter `:free` models.** 50 requests/day.

Several tiers people assume are free are now gone or paid-only: GitHub Models (retired 30 July 2026), Mistral API (Free mode has no API usage), Cerebras (only a $5 credit that needs a card), Hugging Face Inference Providers (no free credits for free users), Together (no free trial), Krutrim (prepaid since September 2026), and Anthropic's startup credits (applications paused). The jobs fit within free quotas only if rules and local models handle most of the volume. The LLMs should see only batched, ambiguous items plus the top-50 cards.

### Cited Findings

**Google Gemini API (AI Studio key, free tier)**
- Google moved the Gemini docs to aistudio.google.com. The rate-limits page **no longer lists free-tier RPM/RPD for the main Gemini text models**. It says limits "can be viewed in Google AI Studio", that free-tier qualification is "Active project or free trial; some projects need verification", and that "Rate limits are more restricted for experimental and preview models." — [Gemini rate limits](https://aistudio.google.com/docs/rate-limits)
- Free-tier models listed as "Free of charge" for input and output: Gemini 3.8 Flash, Gemini 3.6 Flash, Gemini 3 Flash Preview, Gemini 3.5 Flash-Lite, Gemini 3.1 Flash-Lite, Gemini 2.5 Flash-Lite, Gemini Embedding 2, Gemini Embedding (`gemini-embedding-001`) and Gemma 4. Gemini 3.1 Pro Preview is "Not available" on the free tier. — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- On every free model, "Used to improve our products" is **"Yes" on the Free Tier and "No" on Paid**. — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- Grounding with Google Search is "Not available" on the free tier for Gemini 3.x models ("Can be tested in Google AI Studio"). Gemini 2.5 Flash-Lite shows "Free of charge, up to 500 RPD (limit shared with Flash RPD)" for grounding. — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- Measured free-tier quotas, read from `quotaValue` in 429 responses on a new no-billing project on 2026-09-02:

  | Models | RPM | RPD |
  |---|---|---|
  | gemini-3.7/3.6/3.5-flash, gemini-3-flash-preview | 5 | 20 |
  | gemini-3.5-flash-lite, gemini-3.1-flash-lite | 15 | 500 |
  | gemini-embedding-2 | 100 | 1,000 |

  Quotas are per project, not per key, and daily limits reset at midnight Pacific. Google "removed the free-tier RPM/RPD tables" and says the limits are not guaranteed. gemini-2.5-pro, gemini-2.5-flash and gemini-2.5-flash-lite return 404 "no longer available to new users". Third-party source: [aiplug.work](https://aiplug.work/en/blog/gemini-free-tier-limits). This conflicts with the pricing page above, which still lists 2.5 Flash-Lite as free. Older pages quoting "1,500 RPD" describe the 2.5-era tier and are outdated, per a [search summary of several blogs](https://www.aifreeapi.com/en/posts/gemini-api-rate-limits-per-tier).
- Terms, "Effective March 23, 2026":
  - Unpaid Services: "Google uses the content you submit to the Services and any generated responses to provide, improve, and develop"; "human reviewers may read, annotate, and process your API input and output"; "Do not submit sensitive, confidential, or personal information to the Unpaid Services."
  - "You may use only Paid Services when making API Clients available to users in the European Economic Area" (also covers Switzerland and the UK).
  - "You must be 18 years of age or older"; the service "is for developers building with Google AI models for professional or business purposes".
  - Source: [Gemini API Additional Terms](https://aistudio.google.com/docs/terms)
- "Google AI Studio usage is free of charge in all available regions." — [Gemini pricing](https://aistudio.google.com/docs/pricing)

**Cloudflare Workers AI (free on the Workers Free plan)**
- "Workers AI is included in both the Free and Paid Workers plans". "Our free allocation allows anyone to use a total of 10,000 Neurons per day at no charge." On Workers Free, overage is "N/A - Upgrade to Workers Paid". "All limits reset daily at 00:00 UTC." "If you exceed any one of the above limits, further operations will fail with an error." Paid overage is $0.011 per 1,000 neurons. — [Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)
- Neurons per million tokens (input / output) — [Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/):

  | Model | Neurons/M input | Neurons/M output |
  |---|---|---|
  | Llama 3.2 1B | 2,457 | 18,252 |
  | Llama 3.2 3B | 4,625 | 30,475 |
  | Qwen3 30B A3B FP8 (`@cf/qwen/qwen3-30b-a3b-fp8`) | 4,625 | 30,475 |
  | Gemma 4 26B A4B (`@cf/google/gemma-4-26b-a4b-it`) | 9,091 | 27,273 |
  | gpt-oss-20b | 18,182 | 27,273 |
  | Llama 3.1 8B | 25,608 | 75,147 |
  | Llama 4 Scout 17B | 24,545 | 77,273 |
  | Llama 3.3 70B fp8-fast | 26,668 | 204,805 |
  | gpt-oss-120b | 31,818 | 68,182 |
  | Mistral Small 3.1 24B | 31,876 | 50,488 |
  | Gemma 3 12B | 31,371 | 50,560 |
  | Qwen 3.8 27B | 40,909 | 290,909 |
  | QwQ 32B | 60,000 | 90,909 |

- Embeddings (input only, neurons per M tokens): bge-small-en-v1.5 1,841; bge-base 6,058; bge-large 18,582; bge-m3 1,075; qwen3-embedding-0.6b 1,075; embeddinggemma-2 154. Translation: `@cf/meta/m2m100-1.2b` costs 31,050 neurons per M input and per M output tokens. — [Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)
- Rate limits: text generation 300 RPM (20 RPM for paid-only models), embeddings 3,000 RPM (bge-large 1,500), translation 720 RPM. — [Workers AI limits](https://developers.cloudflare.com/workers-ai/platform/limits/)

**Groq**
- The official page has "Free Plan Limits" and "Developer Plan Limits" tabs. The only table shown is introduced as "the base limits for the Developer plan":

  | Model | RPM | RPD | TPM | TPD |
  |---|---|---|---|---|
  | openai/gpt-oss-120b, openai/gpt-oss-20b, qwen/qwen3.8-27b | 30 | 1K | 8K | 200K |
  | whisper-large-v3 | 20 | 2K | – | – |

  "Rate limits apply at the organization level". Free-plan numbers are shown only at console.groq.com/settings/limits. — [Groq rate limits](https://console.groq.com/docs/rate-limits)
- A third-party free-tier table dated 27 March 2026 — [Grizzly Peak Software](https://www.grizzlypeaksoftware.com/articles/p/groq-api-free-tier-limits-in-2026-what-you-actually-get-uwysd6mb):

  | Model | RPM | RPD | TPM | TPD |
  |---|---|---|---|---|
  | llama-3.1-8b-instant | 30 | 14,400 | 6K | 500K |
  | llama-3.3-70b-versatile | 30 | 1,000 | 12K | 100K |
  | gpt-oss-120b, gpt-oss-20b | 30 | 1,000 | 8K | 200K |
  | qwen3-32b | 60 | 1,000 | 6K | 500K |
  | kimi-k2 | 60 | 1,000 | 10K | 300K |

  The December 2026 official table no longer lists the llama-3.x models. Its gpt-oss numbers are identical to the third-party "free" numbers, so the tab labelling is ambiguous.
- Data: "By default, Groq does not retain customer data for inference requests". It "may temporarily log inputs and outputs" for up to 30 days, and "All customers may enable Zero Data Retention (ZDR)". The page does not address training. — [Groq Your Data](https://console.groq.com/docs/your-data)

**SambaNova Cloud**
- "Free Tier: Applied when there is no payment method linked with your account". Free limits: `gpt-oss-120b` and `gemma-4-31B-it`, each **20 RPM, 20 RPD, 200,000 TPD**. — [SambaNova rate limits](https://docs.sambanova.ai/docs/en/models/rate-limits)

**OpenRouter `:free` models**
- "20 requests per minute" for free variants. 50 requests/day if fewer than 10 credits have ever been purchased, 1,000/day after buying at least 10. Free models "are usually not suitable for production use." — [OpenRouter limits](https://openrouter.ai/docs/api-reference/limits); [OpenRouter FAQ](https://openrouter.ai/docs/faq)
- Training: "There are separate settings for paid and free models". If you opt out, "OpenRouter will not route to providers that train." — [OpenRouter provider logging](https://openrouter.ai/docs/guides/privacy/provider-logging)

**Cohere (trial key)**
- Chat models, including Command A and **Command A Translate**: 20 req/min. Embed: 2,000 inputs/min. Rerank: 10 req/min. "Trial keys … are limited to 1,000 API calls a month." The page does not say whether trial keys may be used commercially. — [Cohere rate limits](https://docs.cohere.com/docs/rate-limits)

**NVIDIA build.nvidia.com (API catalog trial)**
- An NVIDIA forum staff reply says build.nvidia.com "no longer uses a credit-based system and has been replaced by rate limits for trial usage"; limits vary per model and are not published. Many users cite **40 RPM** as the default. An older reply described 1,000 credits at signup (up to 5,000). These are forum sources, not official terms. — [NVIDIA forum: Is NIM free](https://forums.developer.nvidia.com/t/is-nim-free/369368); [NVIDIA forum: API credits](https://forums.developer.nvidia.com/t/api-credits-for-build-nvidia-com/306633)

**Gone, paid-only, or one-time (checked 2026-12-06)**

| Provider | Status | Source |
|---|---|---|
| GitHub Models | "As of July 30, 2026, GitHub Models has been fully retired." | [GitHub Docs](https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models) |
| Mistral La Plateforme | "**Free mode** includes a monthly allowance for trying Vibe and Studio, but no API usage." Free-mode keys return HTTP 402 (code 2314). An October 2026 third-party post says a free API tier "still exists", so the official docs and that blog conflict. Free-mode data may be used for training unless the user opts out. | [Mistral docs](https://docs.mistral.ai/deployment/laplateforme/tier/); [AIFreeAPI](https://www.aifreeapi.com/en/posts/mistral-api-free-tier); [PricingSaaS](https://pricingsaas.com/news/article/mistral-removed-pro-s-bundled-api-credits) |
| Hugging Face Inference Providers | Free users: "None" monthly credits (credits must be bought). PRO: $2.00/month. | [HF pricing](https://huggingface.co/docs/inference-providers/pricing) |
| Cerebras | Free Trial table: gpt-oss-120b 5 RPM / 1M TPD; qwen-3.8-27b 300 RPM. But access now needs "a valid payment method to receive a one-time $5 promotional credit", which "expires 30 days after activation". Third-party reports say the permanent free tier ended 21 July 2026. | [Cerebras rate limits](https://inference-docs.cerebras.ai/support/rate-limits); [Cerebras pricing](https://www.cerebras.ai/pricing) |
| Together AI | Support article (updated 1 June 2026): Together "does not currently offer free trials". | [Together support](https://support.together.ai/articles/1862638756-changes-to-free-tier-and-billing-july-2025) |
| Fireworks | About $1 one-time signup credit, per third-party sources only. | [Apidog](https://apidog.com/blog/together-fireworks-groq-free-tiers/) |
| Krutrim (Ola) | Notice: from 1 September 2026 developers move to prepaid credits. No current free offer for new API developers found. | [Krutrim notice](https://maps.olakrutrim.com/pricing/update-2026) |
| Sarvam AI | "₹100 worth of free credits for every verified user on signup", one-time, never expire. Translate costs ₹2.00 per 1,000 characters, so ₹100 buys about 50,000 characters. Sarvam 105B chat: ₹10/M input, ₹25/M output tokens. | [Sarvam pricing docs](https://docs.sarvam.ai/api-reference-docs/getting-started/pricing) |
| Anthropic Claude for Startups | "Our current cohort is now full, and we're not accepting new applications right now". VC-partner credits up to $100K. Third-party reports say the $1,000 credit offer of 6 October 2026 was paused days later. | [Claude Startups](https://www.claude.com/programs/startups); [Towards AI](https://pub.towardsai.net/anthropic-paused-its-1-000-startup-credit-here-is-what-is-left-01c04221c2e3) |

### Inferences

**Workers AI: what 10,000 neurons/day buys** (arithmetic from the neuron table above)

Classification at about 400 input + 60 output tokens per story:

| Model | Neurons/story | Stories/day |
|---|---|---|
| Llama 3.2 1B | ~2.1 | ~4,800 |
| Qwen3-30B-A3B or Llama 3.2 3B | ~3.7 | ~2,700 |
| Gemma 4 26B A4B | ~5.3 | ~1,900 |
| gpt-oss-20b | ~8.9 | ~1,120 |
| Llama 3.1 8B | ~14.8 | ~680 |
| gpt-oss-120b | ~16.8 | ~590 |

Impact cards at about 1,500 input + 300 output tokens:

| Model | Neurons/card | Neurons for 50 cards | Max cards/day |
|---|---|---|---|
| Llama 3.3 70B | ~101 | ~5,070 | ~98 |
| gpt-oss-120b | ~68 | ~3,410 | ~146 |
| Gemma 4 26B A4B | ~22 | ~1,090 | ~458 |

Other uses:
- Embeddings for 10,000 stories × 100 tokens (1M tokens): bge-m3 or qwen3-embedding about 1,075 neurons; bge-small 1,841; embeddinggemma-2 about 154.
- m2m100 Hindi translation of 50 cards at about 600 tokens in+out: about 930 neurons.

The allowance is one shared pool per account per day, so plan a budget such as: embeddings ~1,100 + translation ~950 + cards with Gemma 4 ~1,100, leaving about 6,800 for classifying hard cases.

**Gemini free tier.** The binding limit is RPD, not tokens, so batch several stories into one request.
- Flash-Lite at 500 RPD and 15 RPM: 25 stories per call covers 10,000 stories in about 400 calls and about 27+ minutes of wall time. That leaves about 100 calls/day spare.
- Flash at 20 RPD: enough only for top-story cards batched 3-5 per call (about 60-100 cards/day).
- Because Google publishes no numbers and the limits are "not guaranteed", every caller must read 429/`quotaValue` and fall back automatically.
- Free-tier data is used for training and human review. That is acceptable for public news and public annual reports. It is not acceptable for user chat text, so the assistant stays on paid Claude.
- The EEA/UK/Switzerland "only Paid Services" clause is a residual risk if EEA visitors use a live free-tier feature. Pre-generated, stored cards are lower risk, but the terms do not draw that line explicitly.

**Groq.** About 200K TPD on gpt-oss-120b is roughly 100 cards of about 1,900 tokens/day, but 8K TPM means only about 4 cards per minute. It suits the nightly top-50 card batch well. Under the March-2026 numbers, llama-3.1-8b-instant (14,400 RPD) would be a strong bulk classifier, but the December 2026 docs no longer list it.

**Suggested zero-cost chain:**

| Job | Primary | Fallbacks |
|---|---|---|
| 1. Bulk classification | Rules + local model, then Gemini Flash-Lite in batches | Workers AI Qwen3-30B-A3B; Groq gpt-oss-20b |
| 4. Cards | Groq gpt-oss-120b | Gemini Flash in batches; Workers AI Gemma 4 26B / Llama 3.3 70B; SambaNova (20 RPD); OpenRouter `:free` (50 RPD) |
| 5. Annual-report extraction | Gemini Flash-Lite over several days (see Q3) | Kaggle or GitHub Actions with an open model |
| 6. Hindi | See Q4 | See Q4 |

No single free provider is reliable alone. With at least three independent providers and a cache of generated cards, the site can live with any one provider being cut. Several free tiers were cut in 2026 without notice.

### Gaps
- Gemini official free-tier RPM/TPM/RPD per model is no longer published. Numbers come from a third-party measurement (2 September 2026), and Flash-Lite TPM (about 250K in some blogs) is unverified. Gemma 4 free-tier rate limits on the Gemini API were not found. Whether 2.5 Flash-Lite still works for new keys is contradictory.
- Groq's free-plan table is not visible in the public docs (only the in-console limits page shows it), so the free numbers are third-party (March 2026). Groq's training policy is not stated on the data page.
- NVIDIA trial terms (commercial or production use allowed?) were not found in an official source. Cohere trial commercial-use terms are not stated on the rate-limits page.
- Whether creating several Google Cloud projects to multiply Gemini free quota is allowed was not checked in the Gemini terms. Colab explicitly forbids multiple accounts to get around limits (Q3), so treat multi-project quota stacking as a policy risk.

---

## Q2. Running open models without paying: what fits in a few hundred MB on CPU, and can Postgres replace a vector store?

### Takeaway
Everything except long-form writing can run on CPU for free with small, permissively licensed tools:
- spaCy (about 10k words/sec on CPU for `lg`)
- GLiNER small v2.1 (Apache-2.0, 166M parameters)
- bge-small / MiniLM ONNX embeddings
- fastText language ID (917 kB)
- MinHash LSH via datasketch (under 1 ms per query)
- Postgres `pg_trgm` plus full-text search (FTS)

There are two traps. First, the t3.small runs in T3 **Unlimited** mode by default, so sustained ML load can quietly create surplus-CPU charges ($0.05/vCPU-hour). Second, the current `timescale/timescaledb` image has no documented pgvector. Postgres FTS + trigram can replace a vector store for dedup and keyword search; pgvector is only needed for true semantic search.

### Cited Findings
- **spaCy speed and accuracy:** en_core_web_lg runs at **10,014 words/sec on CPU**; en_core_web_trf at 684 words/sec. NER on OntoNotes 5.0 dev: lg 85.5, trf 89.8 (sm/md not listed). — [spaCy facts & figures](https://spacy.io/usage/facts-figures)
- **GLiNER licences:** gliner_small-v2.1 has **166M parameters**, is English, licence **apache-2.0**. v2 and v2.1 models (small/medium/large, multi-v2.1) are apache-2.0. **v0/v1 models (gliner_base, gliner_multi, *-v1) are cc-by-nc-4.0**, so they must not be used commercially. — [urchade/gliner_small-v2.1](https://huggingface.co/urchade/gliner_small-v2.1)
- **GLiNER ONNX:** GLiNER has an ONNX export with an INT8 `quantize` option. — [GLiNER ONNX docs](https://urchade.github.io/GLiNER/convert_to_onnx.html)
- **GLiNER CPU latency:** a community INT8 build of GLiNER small (131.9 MB) measured **512 ms mean latency per short text** on one Intel CPU. Other edge builds were 375 and 236 ms. It is a single-text, unstandardized benchmark. — [Tazner GLiNER small int8 card](https://huggingface.co/Tazner/Gliner-small-edge-wo-int8-emb4)
- **bge-small CPU throughput:** no official FastEmbed CPU benchmark exists. Third-party figures are about 26 embeddings/sec on CPU with BGE-small ([markaicode](https://markaicode.com/vs/fastembed-vs-hugging-face/)) and about 20 sentences/sec (10 × 256 sentences in 125.8 s, CPU unspecified; [Infinity benchmark](https://michaelfeil.github.io/infinity/0.0.75/benchmarking)). Both are unverified.
- **Sentence-Transformers CPU backends:** "OpenVINO INT8 performs best on the local i7-13700K". The quantization presets (arm64, avx2, avx512, avx512_vnni) gave "roughly equivalent speedups". Advice: test on your own hardware; use `openvino-qint8` if a small accuracy loss is acceptable, otherwise `onnx` on non-Intel CPUs. — [SBERT efficiency docs](https://sbert.net/docs/sentence_transformer/usage/efficiency.html)
- **fastText language ID:** 176 languages; `lid.176.ftz` is **917 kB** (`lid.176.bin` 126 MB). Licence CC BY-SA 3.0. — [fastText language identification](https://fasttext.cc/docs/en/language-identification.html)
- **datasketch MinHash LSH:** threshold and `num_perm` are fixed at creation. At num_perm=128, threshold 0.7 maps to (b=14, r=9) and 0.5 to (25, 5). Near-duplicate benchmark: queries take about 0.03 ms or less, over 100× faster than a linear scan, with precision and recall of 0.92-1.0. There are Redis and Cassandra backends, and `query` returns unranked candidates, so verify them against exact Jaccard. — [datasketch LSH docs](https://ekzhu.com/datasketch/lsh.html)
- **pg_trgm** is a trusted contrib extension that ships with PostgreSQL (`CREATE EXTENSION pg_trgm`). It provides `similarity()`, `word_similarity()`, the `%` operator (default threshold **0.3**) and `<->` distance for KNN ordering. GIN/GiST trigram indexes speed up similarity, `LIKE/ILIKE` and regex; nearest-neighbour search is GiST-only. — [PostgreSQL 16 pg_trgm](https://www.postgresql.org/docs/16/pgtrgm.html)
- **pgvector:** builds for "Postgres 13+". The Docker image is `pgvector/pgvector:pg16`. `halfvec` storage is `2 * dimensions + 8` bytes. HNSW needs more memory than IVFFlat, and builds are much faster "when the graph fits into `maintenance_work_mem`". Give the container `--shm-size` at least `maintenance_work_mem` for parallel builds. — [pgvector GitHub](https://github.com/pgvector/pgvector)
- **Timescale image:** the `timescale/timescaledb` README lists no extensions beyond TimescaleDB and says the image is based on the official Postgres image. It does not mention pgvector. — [timescaledb-docker](https://github.com/timescale/timescaledb-docker). Search results suggest pgvector ships in the `timescaledb-ha` image and in custom builds, but this is not confirmed. — [search summary](https://www.tigerdata.com/blog/deploying-timescaledb-vector-search-cloudnativepg-kubernetes-operator)
- **T3 billing:** "T9g, T8i, T4g, T3a, and T3 instances … launch in Unlimited mode by default". If average CPU over 24 h "exceeds the baseline, the instance is billed for the additional usage at a flat additional rate per vCPU-hour". The example table gives **$0.05 per vCPU-hour** (us-east-1 Linux). Switching to `standard` mode is possible at any time. — [AWS EC2 Unlimited mode](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances-unlimited-mode-concepts.html)

### Inferences

**Fit on the t3.small** (2 vCPU; jobs container 800 MB):

| Component | Load estimate | Where to run |
|---|---|---|
| fastText lid (about 1 MB) | Trivial | On the server |
| datasketch MinHash on title + lede shingles | Trivial | On the server |
| spaCy `en_core_web_sm` or `md` | 10,000 stories × ~60 words = 600k words, about 1-2 minutes of CPU (scaled from the `lg` benchmark) | On the server |
| bge-small / all-MiniLM ONNX int8 | About 7-10 minutes/day for 10k titles at ~20-26/sec | On the server, or offload |
| GLiNER small | About 0.25-0.5 s/text, so 10k stories is about 40-80 CPU-minutes/day | Not on the server; Q3 offload |

At 10k stories the GLiNER load would push the t3.small over its CPU baseline and, in Unlimited mode, create charges. The zero-cost rule: switch the instance to `standard` credit mode, which throttles instead of billing, or keep heavy ML off this box. The t3.small baseline is not quoted on the page fetched (see Gaps).

**Where the DB stands without pgvector:**
- `pg_trgm` covers fuzzy company-name to ticker matching (`word_similarity` against an alias table) and near-duplicate titles (`%` with a raised threshold such as 0.6).
- Postgres FTS (`tsvector` + GIN) covers keyword search. Together they replace a vector store for dedup and lookup.
- True "semantic" search ("stories like this one") needs embeddings. To get pgvector, either rebuild the DB image as `FROM timescale/timescaledb:2.17.2-pg16` plus a pgvector build, or switch to `timescaledb-ha`. First check `SELECT name FROM pg_available_extensions WHERE name IN ('vector','vectorscale');`.

**Vector storage math:** `halfvec(384)` is 776 bytes per row. 90 days × 10,000 stories is about 0.7 GB before index, too much for a DB container capped at 640 MB RAM. Embed only cluster representatives (about 1-2k/day), which is about 70-140 MB over 90 days, or keep vectors outside the main DB (Q3: Neon, Vectorize).

**Two-stage dedup:** MinHash/SimHash for exact-ish duplicates, then cosine ≥ about 0.85 on bge-small within a 48-72 h window for paraphrases. This handles job 3 with no LLM.

### Gaps
- No controlled CPU benchmark (2-vCPU Xeon, short news text) was found for GLiNER small ONNX or bge-small ONNX int8. Figures are third-party and hardware-unspecified; a 30-minute local benchmark is needed.
- The t3.small baseline CPU % per vCPU was not quoted on the page fetched (the AWS example is t3.large at 30%). Check the AWS credit table.
- Whether `timescale/timescaledb:2.17.2-pg16` includes pgvector was not confirmed. Run the SQL above.
- spaCy sm/md NER accuracy and CPU speed are not on the facts page (only lg/trf).

---

## Q3. Free compute beyond the server (Oracle, Google Cloud, Azure, GitHub Actions, Cloudflare, Supabase/Neon, Hugging Face Spaces, Kaggle/Colab)

### Takeaway
The strongest free compute for this site is **GitHub Actions**, because the repo is public. Standard runners are free with unlimited minutes on 4 vCPU / 16 GB machines. But GitHub's terms limit Actions to work "related to the production, testing, deployment, or publication of the software project" and forbid use "as part of a serverless application". Scheduled workflows also turn off after 60 days of no repo activity. So use it for batch jobs (yearly annual-report extraction, nightly stats, GLiNER and embedding backfills) with care, not as a live service.

Oracle Always Free was **halved on 15 June 2026** to 2 OCPU / 12 GB. Hugging Face Gradio/Docker Spaces now need a paid plan. Google Cloud's free e2-micro is US-only. Cloudflare's free D1/R2/Queues/Vectorize/Workers AI and Neon's free Postgres with pgvector are usable side stores. Kaggle (about 30 GPU-hours/week) suits the yearly PDF batch.

### Cited Findings

**Oracle Cloud Always Free**
- Ampere A1: "the first 1,500 OCPU hours and 9,000 GB hours per month for free … equivalent to **2 OCPUs and 12 GB of memory**". Two AMD E2.1.Micro VMs (1/8 OCPU, 1 GB each). 200 GB block storage total. Object Storage 20 GB (Always-Free-only state). Two Autonomous DBs (1 OCPU, 20 GB each). "10 TB per month of outbound data". "You must create the Always Free compute instances in your home region." — [Oracle Always Free Resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)
- Reclamation rule, quoted: instances are idle if over 7 days "CPU utilization for the 95th percentile is less than 20%", "Network utilization is less than 20%", "Memory utilization is less than 20% (applies to A1 shapes only)". "Out of host capacity" errors indicate "a temporary lack of Always Free shapes in your home region". — [Oracle Always Free Resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)
- The reduction from 4 OCPU / 24 GB (3,000 OCPU-h / 18,000 GB-h) took effect **15 June 2026** "with no public announcement". Over-limit instances are shut down until resized. Some pay-as-you-go users were reportedly told by support that the old allowance still applies; there is no public clarification. — [InfoQ, July 2026](https://www.infoq.com/news/2026/07/oracle-cloud-free-tier-limits/); [Linuxiac](https://linuxiac.com/oracle-quietly-cuts-free-tier-ampere-a1-resources-in-half/)
- Oracle lists India West (Mumbai) and India South (Hyderabad) as live commercial regions. Whether either can be an Always Free home region with A1 capacity was not confirmed. — [Oracle India regions](https://www.oracle.com/in/cloud/public-cloud-regions/)

**Google Cloud free tier**
- Compute Engine: one e2-micro per month only in us-west1, us-central1, us-east1. 30 GB-months standard PD. 1 GB egress from North America. **No India region.** — [GCP free features](https://docs.cloud.google.com/free/docs/free-cloud-features)
- Cloud Run: 2M requests, 180,000 vCPU-seconds, 360,000 GB-seconds per month. Cloud Run functions: 2M invocations, 200,000 GHz-s, 400,000 GB-s, 5 GB egress. BigQuery: 1 TiB queries and 10 GiB storage per month. New accounts get "$300 Welcome credit to spend over 90 days". — [GCP free features](https://docs.cloud.google.com/free/docs/free-cloud-features)

**GitHub Actions**
- "Standard GitHub-hosted runners in public repositories" are free and do not draw from included usage. GitHub Free private repos get an included amount "expressed as a monetary amount" ($12/month at $0.006/min for Linux 2-core, about 2,000 minutes), 500 MB artifact storage and 10 GB cache per repo. — [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
- Standard Linux x64 runner: **public repo 4 CPU / 16 GB RAM / 14 GB SSD**; private repo 2 CPU / 8 GB / 14 GB. — [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- Prohibited uses include "any activity that places a burden on our servers … (for example, don't use Actions as a content delivery network or as part of a serverless application)". Also prohibited: "If using GitHub-hosted runners, any other activity unrelated to the production, testing, deployment, or publication of the software project". — [GitHub Additional Product Terms](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features)
- "In a public repository, scheduled workflows are automatically disabled when no repository activity has occurred in 60 days." — [GitHub Docs: disable workflows](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows)

**Cloudflare free (Workers Free plan)**

| Product | Free limits |
|---|---|
| Workers | 100,000 requests/day; 10 ms CPU per invocation |
| D1 | 5M rows read/day; 100k rows written/day; 5 GB; 10 DBs |
| R2 | 10 GB-month; 1M Class A and 10M Class B ops/month |
| KV | 100k reads/day; 1k writes/day; 1 GB |
| Queues | 10,000 ops/day; 24 h retention |

Source: [Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/)

- Vectorize is on the Free plan: 30M queried dimensions/month, 5M stored dimensions, 100 indexes. That is about **13,020 vectors at 384 dimensions**. The Workers pricing page says Vectorize is paid-only, contradicting the Vectorize pricing page. — [Vectorize pricing](https://developers.cloudflare.com/vectorize/platform/pricing/); [Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/)

**Hosted Postgres**
- Supabase Free: 500 MB DB per project, 2 active projects, "paused after 1 week of inactivity", shared CPU / 500 MB RAM, 5 GB egress. pgvector is not stated on the pricing page. — [Supabase pricing](https://supabase.com/pricing)
- Neon Free: 1 GB storage per project (20 GB across projects), 100 CU-hours per project per month, up to 100 projects. Compute "suspends after 5 min". 5 GB egress per project. Extensions "pgvector, PostGIS, TimescaleDB, and more" are on all plans. — [Neon pricing](https://neon.com/pricing)

**Hugging Face Spaces**
- "Static Spaces are free for everyone. Gradio and Docker Spaces run on compute and **require a paid plan to create**". "Free personal accounts in good standing can still host up to 2 Gradio Spaces running on ZeroGPU." CPU Basic is 2 vCPU / 16 GB, listed as FREE. Free hardware sleeps when unused. — [HF Spaces overview](https://huggingface.co/docs/hub/spaces-overview)

**Kaggle and Colab (free GPU)**
- Kaggle: about **30 GPU hours/week** per third-party guides, with conflicting reset times. GPU sessions are 12 h (some sources say 9 h); T4 ×2 and P100. One uncorroborated claim says P100 was retired on 15 September 2026. When the quota runs out you lose GPU access but are not billed. — [aicreditmart 2026 guide](https://aicreditmart.com/ai-credits-providers/kaggle-free-gpu-tpu-30-hours-week-access-guide-2026/); [Notre Dame course note](https://www3.nd.edu/~dchiang/teaching/nlp/2023/kaggle.html); [AIMultiple](https://research.aimultiple.com/free-cloud-gpu)
- Colab free: "notebooks can run for at most 12 hours"; GPU types "vary over time".
  - Prohibited on all managed runtimes: "web services not related to interactive compute", "Using multiple accounts to get around access or usage limits", and others.
  - Also prohibited on free runtimes without compute units: SSH or remote desktop, "Bypassing the notebook UI", and "Running distributed computing workers".
  - The FAQ does not address commercial use.
  - Source: [Colab FAQ](https://research.google.com/colaboratory/faq.html)

**Azure**
- The Azure AI Translator F0 free tier is in Q4. The Azure free-account VM terms were not researched (gap).

### Inferences

**Suggested placement:**
- **GitHub Actions** (public repo, 4 vCPU / 16 GB, free minutes): nightly rolling betas and analogs (job 7), backfill embeddings and GLiNER entity passes (jobs 2 and 8), the yearly annual-report run with a CPU model, and IndicTrans2 batch translation. Push results to the DB over an authenticated endpoint. Keep a commit cadence (for example a weekly data-snapshot commit) so cron is not auto-disabled.
  - ToS risk: "unrelated to … the software project" is a judgement call. Jobs that build the site's own published data are arguably "publication of the software project", but the CI provider can disagree. Do not run anything always-on or request-serving there.
  - The repo is public, so never commit secrets or raw paid-licensed data; keep API keys in encrypted Actions secrets.
- **Kaggle T4 ×2** for job 5. Pre-extract the 2-5 relevant pages per report (Q5), then run an open 7-14B instruct model. That is about 10,000 pages, well within one or two weekly quotas.
- **Gemini Flash-Lite free (500 RPD)** is a simpler alternative for job 5: about 2,000 reports at 1-2 calls each over 4-8 days. The data is public, so the free-tier training clause is acceptable.
- **Oracle A1** (2 OCPU / 12 GB) could host GLiNER, embeddings and IndicTrans2 as an always-on helper. Risks: home-region-only, out-of-capacity errors, the idle-reclaim rule (CPU p95 < 20%, network < 20%, memory < 20% over 7 days), the silent halving in June 2026, and the need to sign up (card verification is commonly required, not verified here). Treat it as optional, not load-bearing.
- **Cloudflare Workers AI and Vectorize** work as a free "edge" helper, but Vectorize's about 13k vectors × 384 dimensions only fits the top-stories archive.
- **Neon Free** (1 GB, pgvector) can be the semantic-search store if the main DB stays without pgvector. 1 GB fits about 1M `halfvec(384)` rows before indexes.
- **Ruled out:** Hugging Face CPU Spaces (now paid to create), the Google Cloud e2-micro (US-only, 1 GB RAM, egress only 1 GB/month), and Supabase (pauses after a week; 500 MB).

### Gaps
- No official Kaggle docs page rendered (JS), so the quota, session length and P100 status are third-party and conflicting. Kaggle and Colab terms on commercial use of outputs were not found.
- Azure free account (12-month VM, $200 credit) terms and whether a card is needed were not fetched. Oracle and Google Cloud signup card verification was not verified.
- The GitHub Actions maximum job duration (commonly 6 h) was not on the fetched page.
- Whether Mumbai or Hyderabad have Always Free A1 capacity after June 2026 is unknown.

---

## Q4. Indian-language translation for free (Bhashini, IndicTrans2, Sarvam, others)

### Takeaway
For about 50 cards/day (about 50k characters/day), the cleanest free options are:
1. **IndicTrans2 distilled**: MIT-licensed code and weights, about 0.2-0.3B parameters, CTranslate2 checkpoints. Run it in GitHub Actions or on the jobs container in a small window.
2. **Azure Translator F0**: 2M characters/month free, which covers about 60k characters/day. It needs an Azure account.
3. **Cloudflare Workers AI m2m100**: about 930 neurons/day for 50 cards.

Bhashini is free to register, but commercial use reportedly needs written approval. Sarvam's ₹100 is one-time, about one day of cards.

### Cited Findings
- **IndicTrans2 licence and sizes:** code MIT; "Model checkpoints | MIT". Base 1B for En-Indic, Indic-En and Indic-Indic; distilled 200M (En-Indic, Indic-En) and 320M (Indic-Indic). CTranslate2 directories are included and are "provided only for efficient inference". Training data licences vary (CC0, and CC-BY-4.0 for BPCC-Human and IN22). — [AI4Bharat/IndicTrans2](https://github.com/AI4Bharat/IndicTrans2)
- **IndicTrans2 model card:** `indictrans2-en-indic-dist-200M` lists "License: mit", 0.3B parameters (F32), Hindi via `hin_Deva`, CPU fallback in the example code (GPU with flash_attn recommended), and 7 quantized variants in the model tree. — [HF model card](https://huggingface.co/ai4bharat/indictrans2-en-indic-dist-200M)
- **IndicTrans2 paper:** "the first model to support all 22 [scheduled] languages", "surpassing existing models on multiple existing and new benchmarks". — [arXiv 2305.16307](https://arxiv.org/abs/2305.16307)
- **Azure Translator F0:** "2 million characters of any combination of standard translation and custom translation training free per month". It also covers language detection, dictionary and transliteration. — [Azure Translator pricing](https://azure.microsoft.com/en-us/pricing/details/translator/)
- **Cloudflare m2m100-1.2b:** 31,050 neurons per M input and per M output tokens, inside the 10k neurons/day free pool; translation limit 720 RPM. — [Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/); [Workers AI limits](https://developers.cloudflare.com/workers-ai/platform/limits/)
- **Sarvam:** ₹100 one-time credits; Translate ₹2.00 per 1,000 characters; text translation 60 req/min on pay-as-you-go. — [Sarvam pricing docs](https://docs.sarvam.ai/api-reference-docs/getting-started/pricing). The marketing page claims ₹1,000 in credits, which conflicts with the docs. — [sarvam.ai/api-pricing](https://sarvam.ai/api-pricing)
- **Cohere** trial lists "Command A Translate" at 20 req/min, within 1,000 calls/month. — [Cohere rate limits](https://docs.cohere.com/docs/rate-limits)
- **Bhashini** (third-party guides, not primary): access is via registration and approval (keys appear on the dashboard after review); the pipeline endpoint is `dhruva-api.bhashini.gov.in`. Per a guide citing Bhashini's Terms of Use, "unauthorised commercial use is prohibited unless prior written approval is obtained". A developer write-up warns about production dependence on proof-of-concept terms. — [ProductGrowth guide](https://productgrowth.in/insights/ai-ml/bhashini-api-integration-guide-indian-languages/); [DEV Community](https://dev.to/mr_manushukla/22-scheduled-languages-one-app-what-indic-localization-actually-costs-to-ship-in-2026-12ag)

### Inferences
- **Recommended Hindi chain:**
  1. IndicTrans2 En-Indic distilled 200M via CTranslate2 int8, run in the hourly/nightly GitHub Actions batch (free) or in the jobs container (about 300 MB of int8 weights, estimated). Translating 50 cards × about 8 sentences is light.
  2. Fallback 1: Workers AI m2m100.
  3. Fallback 2: an LLM translation through Gemini Flash-Lite free, batched.
  4. Optional: Azure F0 if an Azure account exists.
- **Quality controls:** freeze a glossary of financial terms (repo rate, crude, rupee, current account deficit) and keep numbers and tickers untranslated. A rule check confirms every digit string in English appears in the Hindi output.
- **Bhashini:** apply, because it is free and Indian-government-backed, but do not make it load-bearing until DIBD gives written commercial approval.

### Gaps
- No primary Bhashini Terms of Use text or startup-access policy was retrieved (the official site is JS-heavy). The "first 10,000 requests free" and "₹50 lakh grants" claims are unverified.
- No measured CPU speed for IndicTrans2 CT2 int8 on 2 vCPU was found. No head-to-head en→hi quality numbers (chrF++) between IndicTrans2, m2m100, Azure and Gemini were retrieved. The paper's section 7.6 has the scores.
- Whether an Azure account (needed for F0) can be opened without a card was not checked.

---

## Q5. Accuracy and quality: free small/open models vs Claude, and how to avoid compromising quality

### Takeaway
Benchmarks consistently show that **fine-tuned small encoders match or beat zero-shot LLMs** on financial NER and classification. Zero-shot LLMs lag, over-tag, or fail to produce labels. A "rules → small fine-tuned model → big free LLM only for ambiguous and top stories" cascade can therefore match a Claude-everywhere design on jobs 1-3 and keep LLM-quality writing for job 4. The catch: it needs a labelled seed set and human-curated driver rules.

### Cited Findings
- **FiNER-ORD:** fine-tuned PLMs outperform zero-shot LLMs across all entity categories; weighted F1 about 0.69 for fine-tuned BERT-base vs about 0.67 for zero-shot GPT-4o (from the paper, via search summary). — [FiNER-ORD, arXiv 2302.11157](https://arxiv.org/pdf/2302.11157)
- **Lu et al. 2025:** "fine-tuned language models surpass generic LLMs in zero-shot direct prompting". Generic LLMs improve with diverse prompting, and LLaMA 3.1 "often over-tags words that merely imply a named entity". — [Financial NER: How Far Can LLM Go?, arXiv 2501.02237](https://arxiv.org/pdf/2501.02237)
- **"Zero is Not Hero Yet":** on a financial NER task, fine-tuned RoBERTa reached about 0.97 F1 vs about 0.85 for zero-shot ChatGPT-3.5, which failed to output labels for about 18% of samples. This is older (2023) and with older models. — [arXiv 2305.16633](https://arxiv.org/pdf/2305.16633)
- **FinBERT2 (2025):** fine-tuned discriminative models beat other (Fin)BERT variants by 0.4%-3.3% and "leading LLMs by 9.7%-12.3% on average" across five financial classification tasks. — [arXiv 2506.06335](https://arxiv.org/pdf/2506.06335)
- **EFSA (2024), event-level financial sentiment and event classification:** zero-shot LLMs did poorly and few-shot demonstrations helped most; fine-tuned E2E-BERT scored 73.77 vs zero-shot ChatGPT 58.47 on one task. — [arXiv 2404.08681](https://arxiv.org/pdf/2404.08681)
- **spaCy NER accuracy** (OntoNotes): lg 85.5 vs transformer 89.8, a 4.3-point gap for 15× the CPU cost (10,014 vs 684 WPS). — [spaCy facts & figures](https://spacy.io/usage/facts-figures)

### Inferences

**Quality-preserving cascade per job:**

1. **Event-type and driver classification.**
   - Layer A: human-curated driver rules (keyword and regex lexicons per driver: crude, rupee, Fed, monsoon, tariffs, etc.) plus source-section priors. They are deterministic and auditable.
   - Layer B: a small classifier, logistic regression or kNN on bge-small embeddings, trained on a few thousand labelled stories. These labels can come once from the existing Claude/Gemini plus human review, then free Gemini/Groq, then human spot checks. The benchmarks above suggest a fine-tuned small model ≥ zero-shot LLM.
   - Layer C: only low-confidence items go to batched Gemini Flash-Lite or Workers AI Qwen3-30B-A3B with a fixed label set and JSON schema.
2. **Entity and ticker linking.**
   - Gazetteer first: the NSE/BSE master with aliases, ISIN, former names; a country list; a commodity list. Use exact matching plus `pg_trgm` `word_similarity`.
   - spaCy sm/md ORG/GPE, plus GLiNER small v2.1 (Apache) offline for custom labels (commodity, policy body).
   - The LLM only adjudicates ambiguous links, such as "Tata" or "Reliance".
   - Lu et al.'s over-tagging finding argues for never letting an LLM add tickers that are not in the gazetteer.
3. **Clustering.** Deterministic MinHash plus embedding cosine; no LLM needed.
4. **Cards (top 50).**
   - Retrieval-grounded prompt: give the model only the cluster's source texts with numbered citations, and require each sentence to end with a [n] citation.
   - Post-checks in code: every number in the card appears in a cited source; every ticker is in the gazetteer; the impact chain uses only curated driver→sector→ticker rules.
   - Generate with Groq gpt-oss-120b. If the checks fail, regenerate with a second provider (Gemini Flash or Workers AI Gemma 4 / Llama 3.3 70B). After two failures, publish the fact-only template card with no LLM prose.
5. **Annual-report facts.**
   - Rules first: locate pages via keywords ("segment information", "geographical", "foreign exchange earnings and outgo", "imports", "exports") with PyMuPDF/pdfplumber, and parse tables.
   - The LLM only turns 2-5 located pages into a JSON schema with page-number citations.
   - Human-review outliers, such as an export share above 100% or a large year-on-year jump.
   - Domain note, not re-verified in this pass: Indian annual reports carry a Board's-report disclosure of foreign exchange earnings and outgo, and Ind AS 108 geographic segment data. These give rule-extractable anchors.
6. **Hindi.** See Q4 and the numeric-consistency check.

**Where free is genuinely weaker than Claude:** long-form causal "how this reaches India" reasoning and nuanced hedging. Mitigate by making the causal chain come from curated rules and data (betas and analogs from job 7). The LLM then writes prose around a fixed skeleton instead of inventing the chain.

### Gaps
- No 2025-2026 benchmark was found that directly compares Claude (any version) with Gemini Flash-Lite, gpt-oss-120b, Qwen3-30B-A3B or Gemma 4 on financial event classification or entity linking to exchange tickers. The cited papers use GPT-4o, ChatGPT-3.5 and LLaMA 3.1, so the results are directional only.
- No benchmark was found on Indian-market ticker linking (NSE/BSE) for any model. The accuracy of the cascade must be measured on an in-house labelled set (suggest 500 stories and 100 annual reports as a gold set).
- Several benchmark numbers come from search-result summaries of the papers rather than full-text reads; verify against the PDFs before quoting publicly.
