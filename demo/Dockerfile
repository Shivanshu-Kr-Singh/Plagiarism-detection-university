# syntax=docker/dockerfile:1
#
# Public read-only demo in ONE container: React site + FastAPI + MariaDB + the ML model,
# pre-loaded with the 50-student demo class. Build from the repository root:
#
#   docker build -f demo/Dockerfile -t plagiarism-demo .
#   docker run --rm -p 7860:7860 plagiarism-demo        # http://localhost:7860
#
# It listens on port 7860 (the Hugging Face Spaces default) and runs as a non-root user (uid 1000).
# Data lives inside the container and is reloaded from demo/snapshot on every start.

# ---- 1. Build the website ----------------------------------------------------
FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# Empty API URL = same host as the page. REACT_APP_DEMO adds the one-click sign-in.
ENV REACT_APP_API_URL="" REACT_APP_DEMO=true CI=false
RUN npm run build


# ---- 2. Python dependencies and the sentence model -----------------------------
FROM python:3.12-slim-bookworm AS python
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 HF_HOME=/opt/hf
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /build
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu
COPY backend/requirements.txt backend/requirements-base.txt ./
RUN pip install -r requirements.txt
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"


# ---- 3. Runtime ----------------------------------------------------------------
FROM python:3.12-slim-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends mariadb-server \
 && rm -rf /var/lib/apt/lists/* \
 && useradd -m -u 1000 user

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    HF_HOME=/opt/hf HF_HUB_OFFLINE=1 \
    DEMO_MODE=true FRONTEND_DIR=/app/web \
    UPLOAD_DIR=/app/data/uploads REPORTS_DIR=/app/data/reports \
    PORT=7860

COPY --from=python /opt/venv /opt/venv
COPY --from=python /opt/hf /opt/hf
COPY --from=web /web/build /app/web
COPY backend/ /app/backend/
COPY demo/snapshot/demo_db.sql /app/demo/demo_db.sql
COPY demo/snapshot/uploads/ /app/data/uploads/
COPY demo/entrypoint.sh /app/demo/entrypoint.sh
RUN mkdir -p /app/data/reports && chown -R user:user /app && chmod +x /app/demo/entrypoint.sh

USER user
WORKDIR /app/backend
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:7860/health', timeout=4).status == 200 else 1)"
CMD ["/app/demo/entrypoint.sh"]
