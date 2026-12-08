# Deploying the online demo on Render (free)

Render's free web service runs this repository's Docker image straight from GitHub, with no
credit card. Free limits: 512 MB of memory, and the service sleeps after 15 minutes without
visitors (the next visit wakes it in about a minute). The demo therefore runs without SmolVLM:
every level, chart, task and the Advanced builder work; "Ask the model" says it is off and points
to the local setup.

## One-time setup (about 15 minutes)

1. Sign up at https://render.com (the free plan; "Sign up with GitHub" is quickest).
2. Dashboard → **+ New** → **Web Service**.
3. Under **Source Code**, choose **Public Git Repository** and paste
   `https://github.com/ErycRod/ECE-425-Project`, then **Connect**.
4. Settings:
   - **Name:** `edgevlm-lab` (the site becomes `https://edgevlm-lab.onrender.com`, or with a
     suffix if the name is taken)
   - **Language:** Docker
   - **Branch:** `main`
   - **Region:** Oregon (US West)
   - **Dockerfile Path** (under Advanced): `deploy/render/Dockerfile`
   - **Docker Build Context Directory:** `.` (leave as is)
   - **Instance Type:** **Free**
5. **Deploy Web Service**. The first build takes about 5 minutes; the log ends with
   `Uvicorn running on http://0.0.0.0:10000` and the status turns **Live**.

## After pushing new commits

Open the service → **Manual Deploy** → **Deploy latest commit**.

## Before a presentation or grading

Open the site once a few minutes before: a sleeping free service takes about a minute to wake.
