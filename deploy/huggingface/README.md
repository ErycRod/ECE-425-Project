# Deploying the website to a Hugging Face Space

The live site is a **Docker Space** (creating one needs a Hugging Face PRO account; CPU basic hardware is included). The Space holds only two files: `Dockerfile` (it
downloads this repository from GitHub, builds the page and starts the backend) and
`README.md` (the Space settings). Everything else stays on GitHub.

## One-time setup (about 20 minutes, most of it waiting for the build)

1. Make a free account at https://huggingface.co/join.
2. Go to https://huggingface.co/new-space:
   - **Space name:** `edgevlm-lab`
   - **License:** MIT (or leave empty)
   - **SDK:** Docker, template **Blank**
   - **Hardware:** CPU basic (free)
   - **Visibility:** Public
   - Click **Create Space**.
3. In the new Space, open **Files**, click the `README.md` it made, click **edit**, replace
   everything with the contents of `deploy/huggingface/SPACE_README.md`, and **Commit**.
4. Back in **Files**: **+ Add file → Create a new file**, name it `Dockerfile`, paste the
   contents of `deploy/huggingface/Dockerfile`, and **Commit**.
5. The Space starts building (the **Logs** button shows progress). The first build takes
   about 10 minutes: it installs PyTorch, builds the page, and on first start downloads
   SmolVLM-256M (about 0.5 GB). When the status turns **Running**, the site is at
   `https://huggingface.co/spaces/<your-username>/edgevlm-lab`
   (direct link without the Hugging Face frame:
   `https://<your-username>-edgevlm-lab.hf.space`).

## After pushing new commits to GitHub

Space **Settings → Factory rebuild**. The Dockerfile always takes the latest `main`.

## Good to know

- A free Space goes to sleep after about two days without visitors. Open it once the day
  before you present: waking it takes a minute or two.
- "Ask the model" runs SmolVLM on the Space's 2 shared CPU cores, so an answer takes
  longer than on a laptop (expect 10–30 s). Everything else answers in milliseconds.
- If the build fails, the **Logs** tab shows the error: copy the last ~30 lines.
