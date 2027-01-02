# AWS image: website + research API + site backend + job supervisor. Build from finlit-platform/.
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
ARG GIT_COMMIT=unknown
# The type check (tsc) runs in CI on every change; the server only bundles. Running both in one process, on a small server, ran Node out of
# memory (exit code 134) and stopped every deploy since 12 Nov. The heap ceiling below is a limit, not a reservation.
RUN NODE_OPTIONS=--max-old-space-size=2048 VITE_BASE=/ APP_VERSION=$GIT_COMMIT npx vite build
# Source maps stay on the build machine: they carry the unminified code and its comments (task #79: the Stress Lab engine was readable through them).
RUN find dist -name '*.map' -delete && ! find dist -name '*.map' | grep -q .
# S6 (task #666): a Brotli copy of each script and style sheet, sent to browsers that take br (backend/finlit/web.py precompressed): the home page's
# first download is 369 KB instead of 450 KB with gzip. About 30 s of one core at build time; a failure only leaves the files without copies.
RUN node scripts/precompress.mjs dist/assets || echo "precompress failed; the build files go out as before"

# Task #365: the news-sentiment model, exported once here to an int8 ONNX file (about 83 MB) so the server needs no PyTorch. The model revision is
# pinned in the script; this stage's tools never reach the final image.
FROM python:3.13-slim AS sentiment
ENV PIP_NO_CACHE_DIR=1
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.5.1 \
 && pip install numpy==2.5.4 "onnx==1.23.2" onnxruntime==1.20.1 transformers==4.46.3 tokenizers==0.20.3
COPY backend/scripts/export_sentiment_model.py /tmp/export_sentiment_model.py
# A failed export (the model host down, a network fault) must never stop a deploy: the image then ships without the model, the nightly
# news-sentiment job scores nothing (finlit/sentiment.py returns None) and the next build tries again.
RUN mkdir -p /models/sentiment && (python /tmp/export_sentiment_model.py /models/sentiment || (echo "sentiment model export failed; shipping without it" && rm -f /models/sentiment/*))
# Global Desk Part 4 (task #587, D55): the headline-embedding model of the story clustering (bge-small, int8 ONNX, about 34 MB), made the same
# way and just as fail-soft: without it the world-cluster job uses its first two steps only (finlit/world/embed.py returns None).
COPY backend/scripts/export_embed_model.py /tmp/export_embed_model.py
RUN mkdir -p /models/embed && (python /tmp/export_embed_model.py /models/embed || (echo "embedding model export failed; shipping without it" && rm -f /models/embed/*))
# 29 Dec 2026 (FinLit AI, the coordinator): the same bge-small weights written once as ONE flat file for the research API's question-meaning search
# (finlit/ask/meaning.py reads it with numpy through a memory map; onnxruntime is not in the API), and the index of FinLit's own questions built
# from the repository's files with that same numpy model. Just as fail-soft: without them meaning.available() is False and word matching goes on.
# The export has its own step BEFORE the questions are copied in, so a change to a Learn page or the Glossary rebuilds only the index (seconds),
# never the weights file.
COPY backend/scripts/export_meaning_model.py /tmp/
RUN mkdir -p /models/meaning && (python /tmp/export_meaning_model.py /models/embed /models/meaning \
    || (echo "meaning model export failed; shipping without it" && rm -f /models/meaning/*))
COPY backend/scripts/build_meaning_index.py /tmp/
COPY backend/finlit/__init__.py /tmp/fl/finlit/__init__.py
COPY backend/finlit/ask/__init__.py backend/finlit/ask/meaning.py /tmp/fl/finlit/ask/
COPY backend/finlit/learn/data /tmp/fl/finlit/learn/data
COPY backend/finlit/normalize/glossary_data.json /tmp/fl/finlit/normalize/glossary_data.json
RUN if test -f /models/meaning/weights.bin; then (python /tmp/build_meaning_index.py /tmp/fl/finlit /models/meaning \
    || (echo "meaning index failed; shipping without the model and index" && rm -f /models/meaning/*)); else echo "no meaning model; no index"; fi
# Task #800 (FinLit AI F4 = B5): FinLit's own document re-ranker (cross-encoder/ms-marco-MiniLM-L6-v2, Apache-2.0, int8 ONNX, about 23 MB), made
# the same way and just as fail-soft: without it the search keeps its fused order in local mode (finlit/ask/ownrank.py returns None).
COPY backend/scripts/export_rerank_model.py /tmp/export_rerank_model.py
RUN mkdir -p /models/rerank && (python /tmp/export_rerank_model.py /models/rerank || (echo "re-ranker model export failed; shipping without it" && rm -f /models/rerank/*))

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
# Two separate Python environments: the research API and the site backend pin different framework versions.
COPY backend/requirements.txt .
RUN pip install -r requirements.txt
COPY site-api/backend/requirements.txt /tmp/site-requirements.txt
RUN python -m venv /opt/site-venv && /opt/site-venv/bin/pip install -r /tmp/site-requirements.txt
# 2 Jan 2027: the disk of the server. Every release stored about 437 MB (packed) that it did not need to: a `chown -R finlit /app` at the end wrote a
# second copy of everything under /app (218 MB), and the models below (118 MB) came after the code, so each release stored them again although they
# had not changed. Now every COPY sets its owner itself, and what changes least comes first. Keep both: no recursive chown of /app, models before code.
RUN useradd --create-home finlit && mkdir -p models tests site-api && chown finlit /app requirements.txt models tests site-api
COPY --chown=finlit:root --from=sentiment /models/sentiment ./models/sentiment
COPY --chown=finlit:root --from=sentiment /models/embed ./models/embed
COPY --chown=finlit:root --from=sentiment /models/rerank ./models/rerank
COPY --chown=finlit:root --from=sentiment /models/meaning ./models/meaning
COPY --chown=finlit:root backend/tests/fixtures ./tests/fixtures
COPY --chown=finlit:root backend/finlit_technicals ./finlit_technicals
COPY --chown=finlit:root backend/scripts ./scripts
COPY --chown=finlit:root site-api/backend ./site-api/backend
COPY --chown=finlit:root backend/finlit ./finlit
# task #791: the checked per-industry files of unlisted companies (A12a writes them, the `unlisted` job loads them; finlit/unlisted/files.py)
COPY --chown=finlit:root docs/learn-deep/unlisted ./finlit/unlisted/files
COPY --chown=finlit:root --from=web /web/dist ./web
COPY --chown=finlit:root deploy/start.sh deploy/scheduler.sh deploy/jobs.sh ./
RUN chmod +x start.sh scheduler.sh jobs.sh
# task #326: the scores export folder; a new named volume mounted here takes this owner, so the job (user finlit) can write it
RUN mkdir -p /data/exports/scores && chown -R finlit /data/exports
# task #682: the website's old build files; a new named volume mounted here takes this owner (finlit/asset_archive.py)
RUN mkdir -p /data/asset-archive && chown finlit /data/asset-archive
USER finlit
ARG GIT_COMMIT=unknown
ENV FRONTEND_DIST=/app/web APP_VERSION=$GIT_COMMIT
EXPOSE 8000
CMD ["./start.sh"]
