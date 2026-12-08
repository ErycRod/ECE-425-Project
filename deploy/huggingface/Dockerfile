# EdgeVLM Lab on a Hugging Face Space (Docker, free CPU).
#
# This file is the only thing the Space needs: it downloads the latest code from GitHub,
# builds the page, and runs the FastAPI backend, which serves the page and /api on port 7860.
# To pick up new GitHub commits, open the Space's Settings and click "Factory rebuild".

# ---- 1. get the code and build the page (Node) ----
FROM node:20-slim AS page
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
ARG REPO=https://github.com/ErycRod/ECE-425-Project.git
ARG BRANCH=main
# changes whenever main gets a new commit, so a rebuild never reuses an old copy of the code
ADD https://api.github.com/repos/ErycRod/ECE-425-Project/git/refs/heads/main /tmp/latest-commit.json
RUN git clone --depth 1 --branch ${BRANCH} ${REPO} /src
WORKDIR /src/anh_web/frontend
RUN npm ci && npm run build && rm -rf node_modules

# ---- 2. the server (Python) ----
FROM python:3.11-slim
# Spaces run the app as user 1000
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    HF_HOME=/home/user/.cache/huggingface \
    EDGEVLM_PRELOAD_MODEL=1 \
    PYTHONUNBUFFERED=1
WORKDIR /home/user/app

# CPU-only PyTorch (much smaller than the default GPU build), then the rest
RUN pip install --no-cache-dir --user torch --index-url https://download.pytorch.org/whl/cpu
COPY --from=page --chown=user /src/deploy/huggingface/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --user -r /tmp/requirements.txt

# the code, the data files (results.json, accuracy.json, ...) and the built page
COPY --from=page --chown=user /src /home/user/app

EXPOSE 7860
CMD ["python", "-m", "uvicorn", "server:app", "--app-dir", "anh_web/backend", "--host", "0.0.0.0", "--port", "7860"]
