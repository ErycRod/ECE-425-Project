# EdgeVLM Lab online demo on Render's free web service (512 MB memory, no credit card).
#
# Render builds this from the GitHub repository with the repository root as the Docker
# context (Dockerfile path: deploy/render/Dockerfile). One container serves the built page
# and the API on Render's $PORT. SmolVLM needs more memory than the free plan has, so this
# image leaves out PyTorch and sets EDGEVLM_NO_MODEL=1; "Ask the model" works when the site
# runs locally (README).

# ---- 1. build the page (Node) ----
FROM node:20-slim AS page
WORKDIR /src/anh_web/frontend
COPY anh_web/frontend/package.json anh_web/frontend/package-lock.json ./
RUN npm ci
COPY anh_web/frontend/ ./
RUN npm run build

# ---- 2. the server (Python, no PyTorch) ----
FROM python:3.11-slim
WORKDIR /app
COPY deploy/render/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY . /app
COPY --from=page /src/anh_web/frontend/dist /app/anh_web/frontend/dist
ENV EDGEVLM_NO_MODEL=1 \
    PYTHONUNBUFFERED=1
EXPOSE 10000
CMD ["sh", "-c", "python -m uvicorn server:app --app-dir anh_web/backend --host 0.0.0.0 --port ${PORT:-10000}"]
