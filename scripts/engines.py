"""Server commands for one Linux GPU, host loopback and pinned local weights."""

import json
import os
import subprocess
from pathlib import Path

RADIX = "models--RadixArk--Qwen4-35B-A3B-NVFP4"
REVISION = "b5e5f103d0413640b83981af5b9cb932fd0e6d53"
BASALT = "models--jesdga--Qwen4-35B-A3B-Basalt"
PACK = "snapshots/e986e975935d96b01f491dd9f9bf4ca9dce112d5/Qwen4-35B-A3B-NVFP4.basalt"
ROOT = Path(__file__).resolve().parents[1]
BASALT_BIN = ROOT / ".cache/basalt/bin/basalt"
VLLM_BIN = ROOT / "vllm/.venv/bin/vllm"
MODEL = "qwen4-35b-a3b"
HOST = "127.0.0.1"
PORT = 18619
MTP = {
    "method": "mtp",
    "num_speculative_tokens": 3,
    "index_share_for_mtp_iteration": True,
    "draft_lm_head_quantization": "nvfp4",
}


def output(*cmd):
    return subprocess.check_output(cmd, text=True).strip()


def build(checkout):
    """Use exactly the checkout, including dirty files and its configured target directory."""
    cargo = [
        "cargo",
        "build",
        "--release",
        "--locked",
        "--features",
        "cuda",
        "-p",
        "mist_cli",
        "--bin",
        "mist",
        "--message-format=json-render-diagnostics",
    ]
    raw = subprocess.check_output(cargo, cwd=checkout, text=True)
    records = (json.loads(line) for line in raw.splitlines())
    return Path(
        next(
            r["executable"]
            for r in records
            if r.get("executable") and r["target"]["name"] == "mist"
        )
    )


def server_environment(engine):
    """Keep local Python and CUDA settings from overriding the locked dependencies."""
    # A previous development session may have set engine-specific tuning flags.
    prefixes = ("MIST_", "BASALT_", "VLLM_", "FLASHINFER_", "TRITON_", "PYTORCH_", "TORCH_")
    env = {k: v for k, v in os.environ.items() if not k.startswith(prefixes)}
    for key in (
        "PYTHONPATH",
        "PYTHONHOME",
        "VIRTUAL_ENV",
        "NVCC_PREPEND_FLAGS",
        "NVCC_APPEND_FLAGS",
        "CUDA_LAUNCH_BLOCKING",
        "CUDA_HOME",
        "CUDA_PATH",
        "CUDA_LIBRARY_PATH",
        "LD_PRELOAD",
    ):
        env.pop(key, None)
    env.update(
        HF_HUB_OFFLINE="1",
        VLLM_NO_USAGE_STATS="1",
        XDG_CACHE_HOME=str(ROOT / ".cache" / "servers" / engine),
        PYTORCH_ALLOC_CONF="pinned_max_round_threshold_mb:1024",
        PYTHONNOUSERSITE="1",
        LD_LIBRARY_PATH="/run/opengl-driver/lib",
        # FlashInfer links its profiling helpers against the host driver at startup.
        LIBRARY_PATH="/run/opengl-driver/lib",
    )
    if engine != "mist":
        # Both upstream releases use the locked NVIDIA libraries, never driver stubs.
        venv = VLLM_BIN.parents[1]
        site = venv / "lib/python3.12/site-packages/nvidia"
        cuda = site / "cu13"
        env["LD_LIBRARY_PATH"] = ":".join(
            [env["LD_LIBRARY_PATH"], *(str(p) for p in sorted(site.glob("*/lib")))]
        )
        if engine.startswith("vllm"):
            env["CUDA_HOME"] = env["CUDA_PATH"] = str(cuda)
            env["PATH"] = f"{venv}/bin:{cuda}/bin:{env['PATH']}"
    return env


def command(engine, hub, binary):
    """Use one FHS layout, driver, GPU, port and concurrency ceiling for every engine."""
    listen = ["--host", HOST, "--port", str(PORT)]
    model = str(hub / RADIX / "snapshots" / REVISION)
    if engine == "mist":
        return [
            "bench-runtime",
            str(binary),
            "serve",
            MODEL,
            "--listen",
            f"{HOST}:{PORT}",
            "--active-slots",
            "64",
            "--checkpoint-dir",
            model,
        ]
    if engine == "basalt":
        return [
            "bench-runtime",
            str(BASALT_BIN),
            "serve",
            str(hub / BASALT / PACK),
            *listen,
            "--alias",
            MODEL,
            "--max-context",
            "16384",
            "--max-running",
            "64",
            "--kv",
            "int8",
            "--ple-io",
            "ram",
            "--drafter",
            "dflash2",
        ]
    if engine not in ("vllm", "vllm-mtp"):
        raise ValueError(engine)
    spec = ["--speculative-config", json.dumps(MTP)] if engine == "vllm-mtp" else []
    return [
        "bench-runtime",
        str(VLLM_BIN),
        "serve",
        model,
        "--served-model-name",
        MODEL,
        *listen,
        "--tokenizer",
        model + "/tokenizer-compat",
        "--tokenizer-mode",
        "hf",
        "--language-model-only",
        "--max-model-len",
        "16384",
        "--max-num-seqs",
        "64",
        "--engram-config",
        '{"cpu_offload":true,"disk_offload":false}',
        *spec,
    ]
