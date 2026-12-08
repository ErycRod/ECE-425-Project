"""Backend for the EdgeVLM Lab website.

All performance numbers come straight from Lucius's perf/perf_model.py
(estimate() and phase_time()). This file only picks the inputs, calls his
functions, and sends the results to the web page. It does not change them.

Run (from the anh_web folder):
  .venv\\Scripts\\python -m uvicorn server:app --app-dir backend --port 8000
"""
import importlib.util
import os
import sys
import threading
import time
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

import data


sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(data.REPO_ROOT, "perf"))
from perf_model import estimate, phase_time
import custom_design
import verilog_gen

# settings
ALLOWED_P = [4, 8, 16]
ALLOWED_BITS = [16, 8, 4]

# LUT and DSP limits match hw/scripts/run_sweep.py
CHIP_LIMITS = {"luts": 53200, "dsps": 220, "ffs": 106400, "bram": 140}

#from perf/perf_model.py
DEFAULT_F_MHZ = 100.0
DEFAULT_BW_GBS = 1.0
DEFAULT_UTIL = 0.8
DEFAULT_OUT_TOKENS = 32

BW_MIN = 0.25
BW_MAX = 4.0
BW_STEP = 0.05

# from the hardware team's report
HW_TEAM_NOTES = [
    {"P": 16, "bits": 16, "note": "Uses all 220 DSPs; Vivado built the other 36 multipliers from LUTs and missed the 100 MHz target (94.9 MHz) (hardware team report)"},
]

# figures from docs/
FIGURES = {
    "tradeoff": "tradeoff.png",
    "dataflow": "dataflow.png",
    "architecture": "architecture.png",
}

# source files the developer view can show (read-only, fixed list, repo-relative)
SOURCES = {
    "mac_pe.v": {"path": "hw/rtl/mac_pe.v", "language": "verilog",
                 "about": "One processing element: multiply, accumulate, pass operands on."},
    "systolic_array.v": {"path": "hw/rtl/systolic_array.v", "language": "verilog",
                         "about": "The P x P grid of PEs with input skew."},
    "tb_systolic_array.v": {"path": "hw/tb/tb_systolic_array.v", "language": "verilog",
                            "about": "Self-checking testbench: random matrices, compares every output."},
    "perf_model.py": {"path": "perf/perf_model.py", "language": "python",
                      "about": "Roofline performance model behind every number on the page."},
    "systolic_model.py": {"path": "hw/model/systolic_model.py", "language": "python",
                          "about": "Cycle-by-cycle Python copy of the hardware."},
    "export_frames.py": {"path": "hw/model/export_frames.py", "language": "python",
                         "about": "Records the model cycle by cycle for the Beginner animation."},
}

app = FastAPI(title="EdgeVLM Lab backend")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# req format
class EstimateRequest(BaseModel):
    P: int
    bits: int
    bw_gbs: float = DEFAULT_BW_GBS
    f_mhz: Optional[float] = None
    util: Optional[float] = None
    out_tokens: Optional[int] = None


class SweepRequest(BaseModel):
    bw_gbs: float = DEFAULT_BW_GBS
    f_mhz: Optional[float] = None
    util: Optional[float] = None
    out_tokens: Optional[int] = None


class CustomDesignRequest(BaseModel):
    P: int
    bits: int
    bw_gbs: float = DEFAULT_BW_GBS
    f_mhz: Optional[float] = None
    util: Optional[float] = None
    out_tokens: Optional[int] = None


class BandwidthCurveRequest(BaseModel):
    P: int
    f_mhz: Optional[float] = None
    util: Optional[float] = None
    out_tokens: Optional[int] = None
    points: int = 40


# helper
def design_number(P, bits):
    """Design numbers from the project README:
              4x4  8x8  16x16
      16-bit   1    2    3
       8-bit   4    5    6
       4-bit   7    8    9
    """
    row = ALLOWED_BITS.index(bits)
    column = ALLOWED_P.index(P)
    return row * 3 + column + 1


def check_P(P):
    if P not in ALLOWED_P:
        raise HTTPException(status_code=422, detail="P must be 4, 8 or 16")


def check_bits(bits):
    if bits not in ALLOWED_BITS:
        raise HTTPException(status_code=422, detail="bits must be 16, 8 or 4")


def check_positive(name, value):
    if value is not None:
        if value <= 0:
            raise HTTPException(status_code=422, detail=name + " must be greater than 0")


def check_util(util):
    if util is not None:
        if util <= 0 or util > 1:
            raise HTTPException(status_code=422, detail="util must be between 0 and 1")


def pick_util(util):
    if util is None:
        return DEFAULT_UTIL
    else:
        return util


def pick_out_tokens(out_tokens):
    if out_tokens is None:
        return DEFAULT_OUT_TOKENS
    else:
        return out_tokens


def pick_clock(f_mhz_override, results, row):
    """Clock to use: user's value first, then real Fmax from results.json, then 100 MHz."""
    if f_mhz_override is not None:
        return f_mhz_override, "user"

    if results["available"] and row is not None:
        if row.get("fmax_mhz") is not None:
            return row["fmax_mhz"], "results.json (Fmax)"

    return DEFAULT_F_MHZ, "default (perf_model.py)"


def get_resources(row):
    """This design's row from results.json, or all n/a if we don't have it."""
    keys = ["luts", "ffs", "dsps", "bram", "wns_ns", "fmax_mhz", "power_w", "fits_zynq7020"]
    resources = {}
    for key in keys:
        if row is None:
            resources[key] = None
        else:
            resources[key] = row.get(key)
    return resources


def get_hw_team_note(P, bits):
    for item in HW_TEAM_NOTES:
        if item["P"] == P and item["bits"] == bits:
            return item["note"]
    return None


def get_phases(profile, P, bits, f_mhz, bw_gbs, util):
    """Time and bound for each phase, from Lucius's phase_time().
    The inputs are prepared the same way estimate() prepares them."""
    f_hz = f_mhz * 1e6
    bw_Bps = bw_gbs * 1e9
    wbytes = bits / 8
    vision = profile["vision"]
    lm = profile["lm"]
    prompt = profile["prefill_tokens"]

    t_vision, bound_vision = phase_time(vision["macs"], vision["params"] * wbytes, P, f_hz, bw_Bps, util)
    t_prefill, bound_prefill = phase_time(lm["params"] * prompt, lm["params"] * wbytes, P, f_hz, bw_Bps, util)
    t_decode, bound_decode = phase_time(lm["params"], lm["params"] * wbytes, P, f_hz, bw_Bps, util)

    phases = {
        "vision": {"time_s": t_vision, "bound": bound_vision},
        "prefill": {"time_s": t_prefill, "bound": bound_prefill},
        "decode": {"time_s": t_decode, "bound": bound_decode},
    }
    return phases


def flags():
    results = data.load_results()
    profile_info = data.load_profile()
    accuracy = data.load_accuracy()
    return {
        "results_available": results["available"],
        "results_placeholder": not results["available"],
        "results_source": results["source"],
        "profile_placeholder": profile_info["placeholder"],
        "profile_source": profile_info["source"],
        "profile_note": profile_info["note"],
        "accuracy_pending": accuracy["pending"],
        "accuracy_source": accuracy["source"],
        "model_file_found": os.path.exists(data.VLM_PATH) and not MODEL_DISABLED,
        "model_disabled": MODEL_DISABLED,
    }


def run_one_design(P, bits, bw_gbs, f_mhz_override, util, out_tokens):
    """Everything the page needs for one design."""
    profile_info = data.load_profile()
    profile = profile_info["profile"]
    results = data.load_results()
    row = data.find_result_row(results, P, bits)

    f_mhz, f_source = pick_clock(f_mhz_override, results, row)
    resources = get_resources(row)

    # energy only when real power from results.json is there
    power_w = resources["power_w"]
    if power_w is not None:
        result = estimate(profile, P, bits, f_mhz, bw_gbs, util, out_tokens, power_w)
        energy_note = None
    else:
        result = estimate(profile, P, bits, f_mhz, bw_gbs, util, out_tokens)
        energy_note = "needs real power data (results.json)"

    result["design"] = design_number(P, bits)
    result["bw_gbs"] = bw_gbs
    result["f_mhz"] = f_mhz
    result["f_mhz_source"] = f_source
    result["util"] = util
    result["out_tokens"] = out_tokens
    result["energy_note"] = energy_note
    result["phases"] = get_phases(profile, P, bits, f_mhz, bw_gbs, util)
    result["workload"] = {
        "vision_macs": profile["vision"]["macs"],
        "vision_params": profile["vision"]["params"],
        "lm_params": profile["lm"]["params"],
        "prefill_tokens": profile["prefill_tokens"],
    }
    result["resources"] = resources
    result["hw_team_note"] = get_hw_team_note(P, bits)
    return result


def run_custom_design(P, bits, bw_gbs, f_mhz_override, util, out_tokens):
    """Same shape as run_one_design(), for any P from 2 to 32. The hardware numbers come
    from custom_design.estimate_hardware(): real Vivado numbers when the design was
    synthesized, otherwise estimated from the 9 synthesized designs."""
    profile_info = data.load_profile()
    profile = profile_info["profile"]
    results = data.load_results()
    hardware = custom_design.estimate_hardware(P, bits, results["rows"], CHIP_LIMITS)

    if f_mhz_override is not None:
        f_mhz = f_mhz_override
        f_source = "user"
    elif hardware is not None:
        f_mhz = hardware["fmax_mhz"]
        if hardware["estimated"]:
            f_source = "estimated Fmax"
        else:
            f_source = "results.json (Fmax)"
    else:
        f_mhz = DEFAULT_F_MHZ
        f_source = "default (perf_model.py)"

    if hardware is not None and hardware["power_w"] is not None:
        result = estimate(profile, P, bits, f_mhz, bw_gbs, util, out_tokens, hardware["power_w"])
        energy_note = None
    else:
        result = estimate(profile, P, bits, f_mhz, bw_gbs, util, out_tokens)
        energy_note = "needs real power data (results.json)"

    design = None
    if P in ALLOWED_P:
        design = design_number(P, bits)

    result["design"] = design
    result["custom"] = True
    result["bw_gbs"] = bw_gbs
    result["f_mhz"] = f_mhz
    result["f_mhz_source"] = f_source
    result["util"] = util
    result["out_tokens"] = out_tokens
    result["energy_note"] = energy_note
    result["phases"] = get_phases(profile, P, bits, f_mhz, bw_gbs, util)
    result["workload"] = {
        "vision_macs": profile["vision"]["macs"],
        "vision_params": profile["vision"]["params"],
        "lm_params": profile["lm"]["params"],
        "prefill_tokens": profile["prefill_tokens"],
    }
    result["resources"] = hardware
    result["hw_team_note"] = None
    return result


# model (Eryc's eryc_model/vlm.py, loaded the first time someone asks)
# Everything that depends on Eryc's code is in load_model() and call_model()
# (and data.VLM_PATH). If his file, function name or arguments end up
# different, only change those.
_model = {"path": None, "module": None}
# one load at a time: the deployed site preloads in a background thread while a question may arrive
_model_lock = threading.Lock()


def load_model():
    """Load Eryc's model file once. Returns (module, message); module is None if it can't be used."""
    with _model_lock:
        return _load_model_locked()


# The free online demo (deploy/render) has 512 MB of memory, too little for SmolVLM, so it
# sets EDGEVLM_NO_MODEL=1: everything else works, and "Ask the model" explains why it is off.
MODEL_DISABLED = os.environ.get("EDGEVLM_NO_MODEL") == "1"
MODEL_DISABLED_MESSAGE = ("The online demo runs without the model so it fits on free hosting. "
                          "Run the site on your own computer to ask SmolVLM (see the README).")


def _load_model_locked():
    if MODEL_DISABLED:
        return None, MODEL_DISABLED_MESSAGE
    path = data.VLM_PATH
    if not os.path.exists(path):
        return None, "Model not connected yet (waiting for eryc_model/vlm.py)"

    # already loaded, reuse it
    if _model["path"] == path and _model["module"] is not None:
        return _model["module"], None

    try:
        spec = importlib.util.spec_from_file_location("eryc_vlm", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception as error:
        return None, "Could not load eryc_model/vlm.py: " + str(error)

    _model["path"] = path
    _model["module"] = module
    return module, None


def call_model(module, image_bytes, question):
    """Ask Eryc's model. Change this if his function has a different name or arguments."""
    return module.answer(image_bytes, question)


def answer(image_bytes, question):
    """Answer a question about an image with Eryc's model, and time it."""
    module, message = load_model()
    if module is None:
        return {"connected": False, "answer": None, "message": message, "time_s": None}

    start = time.perf_counter()
    try:
        text = call_model(module, image_bytes, question)
    except Exception as error:
        return {"connected": True, "answer": None, "message": "Model error: " + str(error), "time_s": None}
    time_s = time.perf_counter() - start

    return {"connected": True, "answer": str(text).strip(), "message": None, "time_s": time_s}


# endpoints
@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/config")
def config():
    designs = []
    for bits in ALLOWED_BITS:
        for P in ALLOWED_P:
            designs.append({"design": design_number(P, bits), "P": P, "bits": bits})

    return {
        "chip": "Zynq-7020 (xc7z020clg484-1)",
        "chip_limits": CHIP_LIMITS,
        "allowed_P": ALLOWED_P,
        "allowed_bits": ALLOWED_BITS,
        "bandwidth": {"min": BW_MIN, "max": BW_MAX, "step": BW_STEP, "default": DEFAULT_BW_GBS},
        "defaults": {"f_mhz": DEFAULT_F_MHZ, "util": DEFAULT_UTIL, "out_tokens": DEFAULT_OUT_TOKENS},
        "designs": designs,
        "hw_team_notes": HW_TEAM_NOTES,
        "figures": list(FIGURES.keys()),
        "sources": list(SOURCES.keys()),
        "flags": flags(),
    }


@app.post("/api/estimate")
def estimate_one(request: EstimateRequest):
    check_P(request.P)
    check_bits(request.bits)
    check_positive("bw_gbs", request.bw_gbs)
    check_positive("f_mhz", request.f_mhz)
    check_positive("out_tokens", request.out_tokens)
    check_util(request.util)

    result = run_one_design(request.P, request.bits, request.bw_gbs, request.f_mhz,
                            pick_util(request.util), pick_out_tokens(request.out_tokens))
    result["flags"] = flags()
    return result


@app.post("/api/sweep")
def sweep(request: SweepRequest):
    check_positive("bw_gbs", request.bw_gbs)
    check_positive("f_mhz", request.f_mhz)
    check_positive("out_tokens", request.out_tokens)
    check_util(request.util)

    util = pick_util(request.util)
    out_tokens = pick_out_tokens(request.out_tokens)

    designs = []
    for bits in ALLOWED_BITS:
        for P in ALLOWED_P:
            result = run_one_design(P, bits, request.bw_gbs, request.f_mhz, util, out_tokens)
            designs.append(result)

    return {"bw_gbs": request.bw_gbs, "designs": designs, "flags": flags()}


@app.post("/api/bandwidth_curve")
def bandwidth_curve(request: BandwidthCurveRequest):
    check_P(request.P)
    check_positive("f_mhz", request.f_mhz)
    check_positive("out_tokens", request.out_tokens)
    check_util(request.util)
    if request.points < 2 or request.points > 200:
        raise HTTPException(status_code=422, detail="points must be between 2 and 200")

    util = pick_util(request.util)
    out_tokens = pick_out_tokens(request.out_tokens)
    profile = data.load_profile()["profile"]
    results = data.load_results()

    # bandwidth values from BW_MIN to BW_MAX
    bandwidths = []
    step = (BW_MAX - BW_MIN) / (request.points - 1)
    for i in range(request.points):
        bandwidths.append(round(BW_MIN + i * step, 4))

    lines = {}
    for bits in ALLOWED_BITS:
        row = data.find_result_row(results, request.P, bits)
        f_mhz, f_source = pick_clock(request.f_mhz, results, row)

        line = []
        for bw in bandwidths:
            result = estimate(profile, request.P, bits, f_mhz, bw, util, out_tokens)
            line.append({
                "bw_gbs": bw,
                "tokens_per_s": result["tokens_per_s"],
                "decode_bound": result["decode_bound"],
            })
        lines[str(bits)] = {"f_mhz": f_mhz, "f_mhz_source": f_source, "points": line}

    return {"P": request.P, "lines": lines, "flags": flags()}


# Advanced level: build any P x P design, rank it against the 9 synthesized ones,
# explain the result, and generate its Verilog and build commands.
@app.post("/api/custom_design")
def custom_design_endpoint(request: CustomDesignRequest):
    if request.P < custom_design.MIN_P or request.P > custom_design.MAX_P:
        raise HTTPException(status_code=422, detail="P must be between " + str(custom_design.MIN_P)
                            + " and " + str(custom_design.MAX_P))
    check_bits(request.bits)
    check_positive("bw_gbs", request.bw_gbs)
    check_positive("f_mhz", request.f_mhz)
    check_positive("out_tokens", request.out_tokens)
    check_util(request.util)

    results = data.load_results()
    if not results["available"]:
        raise HTTPException(status_code=409, detail="needs results.json (the Vivado sweep) to estimate hardware")

    util = pick_util(request.util)
    out_tokens = pick_out_tokens(request.out_tokens)
    custom = run_custom_design(request.P, request.bits, request.bw_gbs, request.f_mhz, util, out_tokens)

    # the 9 synthesized designs at the same bandwidth (their own real clocks) to compare against
    designs = []
    for bits in ALLOWED_BITS:
        for P in ALLOWED_P:
            designs.append(run_one_design(P, bits, request.bw_gbs, None, util, out_tokens))

    ranking = custom_design.rank_design(custom, designs)
    accuracy = accuracy_data()
    res = custom["resources"]
    sheet = [
        "Estimated on the Zynq-7020: {:,} LUTs, {} DSPs, {:.1f} MHz, {:.3f} W ({})".format(
            int(res["luts"]), int(res["dsps"]), res["fmax_mhz"], res["power_w"],
            "estimated" if res["estimated"] else "Vivado"),
        "Predicted for SmolVLM-256M at {:.2f} GB/s: first word {:.1f} s, {:.1f} words/s".format(
            request.bw_gbs, custom["ttft_s"], custom["tokens_per_s"]),
    ]
    return {
        "design": custom,
        "designs": designs,
        "ranking": ranking,
        "explanations": custom_design.explain(custom, ranking, CHIP_LIMITS, accuracy),
        "accuracy": custom_design.accuracy_summary(request.bits, accuracy),
        "verilog": {
            "file_name": verilog_gen.file_name(request.P, request.bits),
            "text": verilog_gen.make_top(request.P, request.bits, sheet),
        },
        "commands": verilog_gen.commands(request.P, request.bits),
        "limits": {"min_P": custom_design.MIN_P, "max_P": custom_design.MAX_P},
    }


def accuracy_data():
    """eryc_model/accuracy.json, or None while it doesn't exist yet."""
    accuracy = data.load_accuracy()
    if accuracy["pending"]:
        return None
    return accuracy["data"]


# how well the hardware estimates predict designs they weren't fitted on
@app.get("/api/custom_design/validation")
def custom_design_validation():
    results = data.load_results()
    if not results["available"]:
        raise HTTPException(status_code=409, detail="needs results.json (the Vivado sweep)")
    check = custom_design.leave_one_out(results["rows"])
    # sizes synthesized only to test the estimates (hw/scripts/check_estimate.py), if any
    check["new_size_checks"] = []
    if os.path.exists(data.ESTIMATE_CHECKS_PATH):
        check["new_size_checks"] = data.read_json_file(data.ESTIMATE_CHECKS_PATH)
    return check


@app.get("/api/accuracy")
def accuracy():
    return data.load_accuracy()


# not async: the model can take a while, so FastAPI runs this in a separate thread
@app.post("/api/ask")
def ask(question: str = Form(""), image: Optional[UploadFile] = File(None)):
    if image is None:
        raise HTTPException(status_code=422, detail="Please choose an image")
    question = question.strip()
    if question == "":
        raise HTTPException(status_code=422, detail="Please type a question")

    image_bytes = image.file.read()
    if len(image_bytes) == 0:
        raise HTTPException(status_code=422, detail="The image file is empty")
    return answer(image_bytes, question)


@app.get("/api/figures/{name}")
def figure(name: str):
    if name not in FIGURES:
        raise HTTPException(status_code=404, detail="unknown figure")

    path = os.path.join(data.DOCS_DIR, FIGURES[name])
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="figure file not found in docs/")
    return FileResponse(path, media_type="image/png")


# Beginner animation: the systolic array recorded cycle by cycle by the hardware model
@app.get("/api/systolic_frames")
def systolic_frames():
    if not os.path.exists(data.SYSTOLIC_FRAMES_PATH):
        raise HTTPException(status_code=404,
                            detail="no recording yet: run python hw/model/export_frames.py")
    return data.read_json_file(data.SYSTOLIC_FRAMES_PATH)


# developer view: the real source files, so the page shows the code that made the numbers.
# Only names in SOURCES are allowed, so no other file on the PC can be read.
@app.get("/api/source/{name}")
def source(name: str):
    if name not in SOURCES:
        raise HTTPException(status_code=404, detail="unknown source file")

    info = SOURCES[name]
    path = os.path.join(data.REPO_ROOT, info["path"])
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="file not found: " + info["path"])

    file = open(path, "r", encoding="utf-8")
    text = file.read()
    file.close()
    return {"name": name, "path": info["path"], "language": info["language"],
            "about": info["about"], "text": text}


# Deployed site (deploy/Dockerfile): serve the built page from the same server, so the page
# and /api share one address. Mounted last so every /api route above wins. Locally the
# page still comes from `npm run dev`, and this does nothing until anh_web/frontend/dist exists.
DIST_DIR = os.environ.get("EDGEVLM_DIST", os.path.join(data.REPO_ROOT, "anh_web", "frontend", "dist"))
if os.path.isdir(DIST_DIR):
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=DIST_DIR, html=True), name="page")


# On the deployed site, start loading the model in the background as soon as the server
# starts, so the first visitor's question doesn't also wait for the download.
if os.environ.get("EDGEVLM_PRELOAD_MODEL") == "1":
    threading.Thread(target=load_model, daemon=True).start()
