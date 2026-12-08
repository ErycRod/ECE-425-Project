#!/usr/bin/env python3
"""Draw the system architecture / data-flow diagram for the final report.

Run:  python docs/make_architecture.py      -> docs/architecture.png
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

INK, MUTED, LINE = "#0b0b0b", "#52514e", "#8a8984"
KIND = {"Hardware": ("#2a78d6", "#e3eefb"),
        "Model": ("#eb6834", "#fde9e0"),
        "Website": ("#1baf7a", "#ddf4ea")}

fig, ax = plt.subplots(figsize=(7.2, 3.9))
ax.set_xlim(0, 100); ax.set_ylim(0, 56); ax.axis("off")


def box(x, y, w, h, title, body, kind):
    edge, fill = KIND[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=1.2",
                                facecolor=fill, edgecolor=edge, linewidth=1.4))
    ax.text(x + w / 2, y + h - 1.4, title, ha="center", va="top", fontsize=7.2, weight="bold", color=INK)
    ax.text(x + w / 2, y + h - 4.6, body, ha="center", va="top", fontsize=6.0, color=MUTED, linespacing=1.25)


def arrow(x1, y1, x2, y2, label=None, lx=0, ly=0, rad=0.0):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=9,
                                 color=LINE, linewidth=1.1, connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, fontsize=5.8, color=MUTED,
                ha="center", va="center", style="italic")


# stage headers
stages = ["UI inputs", "API (FastAPI)", "Model + hardware math", "Visual rendering"]
for i, s in enumerate(stages):
    ax.text(3 + i * 24.5 + 9.5, 55, f"{i + 1}. {s}", ha="center", va="top", fontsize=7.4, color=INK, weight="bold")
ax.text(0.3, 50.5, "LIVE  (every control change, a few ms; questions to SmolVLM, seconds)", fontsize=6, color=MUTED, ha="left")
ax.text(0.3, 19.0, "OFFLINE  (run once, results stored as JSON)", fontsize=6, color=MUTED, ha="left")
ax.plot([0, 100], [20.6, 20.6], color="#d9d8d4", linewidth=0.8, linestyle=(0, (2, 2)))

# live row
box(1, 27, 20, 22, "React page", "4 levels: Beginner,\nIntermediate, Advanced,\nCode; controls: P, bits,\nbandwidth, custom P;\nimage + question", "Website")
box(25.5, 27, 20, 22, "FastAPI backend", "/api/estimate  /api/sweep\n/api/custom_design\n/api/accuracy\n/api/systolic_frames\n/api/source  /api/ask", "Website")
box(50, 38.5, 20, 10.5, "SmolVLM-256M", "PyTorch on CPU,\nanswers the question", "Model")
box(50, 27, 20, 10, "Roofline + estimator", "per-phase roofline; resource\nfits, ranking, Verilog", "Hardware")
box(74.5, 27, 24, 22, "Charts + readouts", "hand-drawn SVG charts,\nKPI cards, verdict,\nsystolic animation,\nVerilog + roofline views", "Website")
arrow(21.5, 38, 25, 38, "HTTP", 0, 2.4)
arrow(46, 43, 49.5, 43.5)
arrow(46, 32, 49.5, 32)
arrow(70.5, 43.5, 74, 41)
arrow(70.5, 32, 74, 34)

# offline row
box(1, 2, 20, 14.5, "Verilog systolic array", "P x P output-stationary\nB-bit MAC PEs,\none parameterized file", "Hardware")
box(25.5, 2, 20, 14.5, "Verification", "cycle-accurate Python\nmodel + self-checking\ntestbench, 9/9 pass", "Hardware")
box(50, 2, 20, 14.5, "Vivado synthesis", "9 designs + 3 unseen\n12x12 checks, Zynq-7020:\nLUT, DSP, fmax, power", "Hardware")
box(74.5, 2, 24, 14.5, "Profiling + accuracy", "per-phase MACs; 100 VQAv2\nquestions at 16/8/4-bit\nweights", "Model")
arrow(21.5, 9, 25, 9)
arrow(46, 9, 49.5, 9)
arrow(60, 17, 60, 26.5, "results.json", -5.3, -0.4)
arrow(78, 17, 70.6, 29, "profile + accuracy.json", 10.5, -1.5)

# legend
lx = 1
for name, (edge, fill) in KIND.items():
    ax.add_patch(FancyBboxPatch((lx, -3.6), 2.6, 2.0, boxstyle="round,pad=0.1,rounding_size=0.4",
                                facecolor=fill, edgecolor=edge, linewidth=1.2))
    ax.text(lx + 3.4, -2.6, name, fontsize=6.2, color=INK, va="center")
    lx += 16
ax.set_ylim(-4.5, 56)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "architecture.png")
fig.tight_layout(pad=0.3)
fig.savefig(out, dpi=300, facecolor="white")
print(f"wrote {out}")
