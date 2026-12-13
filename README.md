# EdgeVLM Lab

**How accelerator design choices shape a vision-language model's speed on an edge FPGA.**
An interactive learning site for ECE 425/525 (University of Arizona, Fall 2026), team P10.

**Live site:** https://lcasertano-edgevlm-lab.hf.space (backup without the model: https://edgevlm-lab.onrender.com) &nbsp;·&nbsp; **Demo video:** https://youtu.be/WXtzYl4Z364 &nbsp;·&nbsp; **Code:** this repository

**Team:** Lucius Casertano, Anh Tran Lecong

![EdgeVLM Lab, Intermediate level: (A) level tabs, (B) design controls, (C) the answer in one sentence, (D) result cards, (E) linked charts, (F) self-checking tasks](docs/screenshot.png)

## What it is

Small vision-language models such as SmolVLM-256M can almost run on a \$100 FPGA board. EdgeVLM Lab
lets you change the accelerator that would run it, the size of its multiplier grid, the bits per
weight and the memory bandwidth, and immediately see how long a user waits for the first word, how
fast the answer is written, the energy per answer, the FPGA resources, and how often the model still
answers correctly.

**The main lesson:** a bigger multiplier array makes the model start answering sooner, but it does
not make it write faster. Fewer bits do.
- Before the first word, the vision encoder and the prompt *prefill* do a huge amount of math, so more multipliers help.
- After that, *decode* re-reads every language-model weight for each new word, so fewer bits per weight help.
- Twist from synthesis: on this FPGA, 16-bit multipliers use DSP blocks (about 296 MHz) while 8- and 4-bit ones
  are built from LUTs (130–162 MHz), so fewer bits do not automatically give a faster first word.
- Accuracy: 8-bit weights answer as well as full precision (50% on our 100 test questions); plain 4-bit drops to 20%.

**Four levels, mapped to Bloom's taxonomy:**

| Level | Bloom | What you do |
| --- | --- | --- |
| Beginner | Remember, Understand | Five short lessons: the model's steps, a matrix multiply by hand, an animated systolic array (recorded from our hardware model), math- vs memory-limited; a quick check after each |
| Intermediate | Apply, Analyze | Change array size, bits and bandwidth; read the answer in one sentence and four result cards; explore six linked charts; finish tasks that tick themselves; ask SmolVLM about your own image |
| Advanced | Evaluate, Create | Build any P×P array (P = 2–32); see its rank against the 9 synthesized designs, its accuracy and warnings; download its Verilog with the simulation and synthesis commands; see how well the estimates match Vivado |
| Code | Under the hood | The roofline equation filled in for your design, the Verilog and Python sources, the raw API JSON |

## Run it locally

**Needs:** Python 3.10+ and Node.js 18+ (with npm). The commands below are for Windows PowerShell;
on macOS/Linux use `anh_web/.venv/bin/python` instead of `.\anh_web\.venv\Scripts\python`.

**One-time setup** (from the repository root, about 5 minutes):
```powershell
python -m venv anh_web\.venv
.\anh_web\.venv\Scripts\python -m pip install -r requirements.txt
cd anh_web\frontend
npm.cmd install
cd ..\..
```

**Start the site** (two terminals):
```powershell
# Terminal 1: backend on port 8000
cd anh_web
.\.venv\Scripts\python -m uvicorn server:app --app-dir backend --port 8000

# Terminal 2: page on port 5173
cd anh_web\frontend
npm.cmd run dev
```
Open **http://localhost:5173**. The first question in "Ask the model" downloads SmolVLM-256M
(about 0.5 GB) once. Everything else works without the model.

If PowerShell refuses `npm`, use `npm.cmd` as above (or run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once).

**Online:** the live site is a Hugging Face Docker Space that builds this repository from GitHub
and runs everything, including SmolVLM ([`deploy/huggingface/README.md`](deploy/huggingface/README.md)).
A backup copy runs on Render's free plan ([`deploy/render/README.md`](deploy/render/README.md)); its
512 MB of memory is too little for SmolVLM, so "Ask the model" is switched off there. Free servers
sleep when unused, so the first visit can take a minute.

## Quick check that it works

Defaults: each design's Vivado clock, the measured SmolVLM workload, 1 GB/s, 80% utilization, 32-word answers.
1. Intermediate, 4×4, 16-bit: first word **400 s**, **3.7** words/s.
2. Click 8-bit: words/s doubles to **7.4**, but the first word gets *slower* (**908 s**), shown in amber.
3. Click 16×16 and 4-bit: first word **45.8 s**, **14.9** words/s, with a warning that 4-bit answers only 20% right.
4. Drag bandwidth to 4 GB/s: words/s rises to about **59**; the first word barely moves.
5. Advanced, 12×12 at 16-bit: first word **44.7 s**, sooner than any synthesized design (all 144 multipliers fit in DSP blocks).

## How the numbers are made

```
hw/ (Verilog) ── simulation ── Vivado synthesis ─> results.json ──────────┐
eryc_model/ ── profile SmolVLM ─> profile_summary.json ─> perf/perf_model.py ┼─> anh_web/ (FastAPI + React)
eryc_model/ ── 100 VQAv2 questions at 16/8/4 bits ─> accuracy.json ─────────┘
```

| On the page | Comes from |
| --- | --- |
| First word, words/s, answer time, compute/memory bound | `perf/perf_model.py` (per-phase roofline: `max(MACs / (P²·f·u), bytes / BW)`) |
| Workload (MACs, parameters, tokens) | `eryc_model/profile_summary.json`, measured on SmolVLM-256M |
| LUTs, DSPs, flip-flops, BRAM, clock, power, fits on chip | `results.json` from the Vivado sweep (Zynq-7020) |
| Energy per answer | answer time × Vivado power |
| Accuracy at 16 / 8 / 4 bits | `eryc_model/accuracy.json` from `eryc_model/eval_accuracy.py` |
| Advanced: any P×P design | `anh_web/backend/custom_design.py` (fitted to `results.json`), `verilog_gen.py` |
| "How good are the estimates?" | leave-one-out on `results.json` (worst error 5.8%) and `hw/estimate_checks.json` (Vivado on unseen 12×12 designs) |
| Beginner animation | `hw/model/systolic_model.py`, recorded by `hw/model/export_frames.py` |

**Hardware.** A P×P output-stationary systolic array of signed B-bit multiply-accumulate units
(`hw/rtl/`), one parameterized file for all 9 designs (P = 4, 8, 16; B = 16, 8, 4). A P×P output
tile takes K + 2P − 2 cycles; the 2B + 12-bit accumulators cannot overflow for K ≤ 8191 (SmolVLM's
largest is 3072). A cycle-accurate Python model and a self-checking testbench pass for all 9 designs.

| | 4×4 | 8×8 | 16×16 |
| --- | --- | --- | --- |
| 16-bit | design 1 | design 2 | design 3 (36 multipliers spill out of the 220 DSPs) |
| 8-bit | design 4 | design 5 | design 6 |
| 4-bit | design 7 | design 8 | design 9 |

**Accuracy.** Every linear-layer weight of SmolVLM-256M is rounded to signed 16-, 8- or 4-bit
integers (one scale per output channel, or per group of 128 for "4-bit, groups"), and the model
answers the first 100 VQAv2 validation questions. Full precision, 16-bit and 8-bit: 50%;
4-bit: 20%; 4-bit with groups of 128: 43%.

## Reproduce the results

All from the repository root, with the virtual environment's Python (`.\anh_web\.venv\Scripts\python`).
```powershell
python hw/model/systolic_model.py          # hardware model self-test
python hw/scripts/run_tb.py                # simulate all 9 designs (Vivado xsim; or add --sim iverilog)
python hw/scripts/run_sweep.py             # Vivado synthesis of all 9 -> results.json (~8 min)
python hw/scripts/check_estimate.py        # Vivado on unseen 12x12 designs -> hw/estimate_checks.json
python eryc_model/profile_model.py         # SmolVLM workload -> eryc_model/profile_summary.json
python eryc_model/eval_accuracy.py         # accuracy at 16/8/4 bits -> eryc_model/accuracy.json (~1 hour on a CPU)
python eryc_model/eval_accuracy.py --rescore   # re-score saved answers without the model (seconds)
python hw/model/export_frames.py           # Beginner animation frames
python perf/plot_perf.py                   # docs/tradeoff.png
python perf/report_table.py                # docs/table_designs.tex
python docs/make_architecture.py           # docs/architecture.png
```
Vivado commands need a terminal where Vivado is on the PATH, for example
`$env:Path = "C:\Xilinx\Vivado\2022.2\bin;$env:Path"` in PowerShell.

**Tests:**
```powershell
.\anh_web\.venv\Scripts\python -m pytest anh_web/tests eryc_model/tests docs/evaluation -q   # 61 tests
cd anh_web\frontend; npm.cmd test -- --run                                                   # 37 tests
```
The backend tests recompute every number the API returns from `perf/perf_model.py`.

## Repository layout

```
hw/            Verilog (rtl/), testbench (tb/), Python hardware model (model/), Vivado scripts (scripts/)
perf/          performance model, figure and table scripts, latency measurement
eryc_model/    SmolVLM loading (vlm.py), profiling, quantization and accuracy evaluation
anh_web/       backend/ (FastAPI), frontend/ (React + Vite, hand-drawn SVG charts), tests/
docs/          figures, architecture diagram, final report source (final_report/), user-study kit
               (evaluation/), mid-project material (midproject/)
deploy/        online deployment: huggingface/ (live site, with the model) and render/ (free backup)
results.json   Vivado results for the 9 designs
```

## Team contributions

- **Lucius Casertano:** Verilog systolic array, verification and Vivado synthesis; performance model
  and resource estimator; accuracy evaluation; the levels, charts, animation, Advanced builder and
  Code view; deployment.
- **Anh Tran Lecong:** the first FastAPI backend and React page, the Ask-the-model panel, backend tests
  that check the API against the performance model, and the final visual redesign of the website.

## Acknowledgments

- Model: [SmolVLM-256M-Instruct](https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct) by Hugging Face (Apache 2.0).
- Data: [VQAv2](https://visualqa.org/) validation questions (annotations CC BY 4.0, COCO images), via the
  [merve/vqav2-small](https://huggingface.co/datasets/merve/vqav2-small) subset.
- Hosting: Hugging Face Spaces (live site) and Render (backup).
- Libraries and tools: PyTorch, Hugging Face Transformers and Datasets, FastAPI, Uvicorn, NumPy,
  Matplotlib, React, Vite, Vitest, AMD Vivado, Icarus Verilog.
- Ideas: systolic arrays (Kung, 1982), the roofline model (Williams et al., 2009), and explorable
  ML explainers such as CNN Explainer and Transformer Explainer. Full references are in the report.
- Thanks to Eryc Rodriguez for the SmolVLM-256M integration (`eryc_model/vlm.py`) and the measured
  workload profile behind every number.
- Thanks to Dr. Jyotikrishna Dass and Lydia Obeng for their mid-project feedback.

All icons and figures were made by the team.
