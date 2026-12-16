"""Run an isolated, named experiment. Never write into the archived study."""

import argparse
import hashlib
import json
import os
import signal
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import urlopen

from compare import compare
from engines import (
    BASALT,
    BASALT_BIN,
    HOST,
    MODEL,
    PACK,
    PORT,
    RADIX,
    REVISION,
    VLLM_BIN,
    build,
    command,
    output,
    server_environment,
)
from weights import HUB

ROOT = Path(__file__).resolve().parents[1]
ENGINES = ["mist", "basalt", "vllm", "vllm-mtp"]
BASE = f"http://{HOST}:{PORT}"


def order(block):
    # Four blocks balance startup position and every ordered pair of neighbors.
    return [ENGINES[(i + block) % 4] for i in (0, 1, 3, 2)]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def snapshot():
    counters = dict(line.split() for line in Path("/proc/vmstat").read_text().splitlines())
    return {
        "utc": datetime.now(UTC).isoformat(),
        "gpu": output(
            "nvidia-smi",
            "--format=csv",
            "--query-gpu=name,uuid,driver_version,power.limit,temperature.gpu,"
            "clocks.sm,memory.used,utilization.gpu",
        ),
        "swap_pages": {k: int(counters[k]) for k in ("pswpin", "pswpout")},
    }


def idle():
    with socket.socket() as test:
        if test.connect_ex((HOST, PORT)) == 0:
            raise RuntimeError(f"Port {PORT} already in use")
    if output("nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"):
        raise RuntimeError("Other GPU compute processes active")


def stop_server(proc):
    """Stop our dedicated process group even if the launcher exits before its workers."""
    deadline = time.monotonic() + 45
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        while time.monotonic() < deadline:
            proc.poll()  # Reap the group leader so it cannot keep the group alive.
            os.killpg(proc.pid, 0)
            time.sleep(0.25)
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait()


def wait_for_shutdown():
    # The FHS wrapper may exit while its workers still hold the socket or GPU.
    deadline = time.monotonic() + 90
    while True:
        try:
            idle()
            return
        except RuntimeError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)


def wait_ready(proc, engine, folder):
    deadline = time.monotonic() + 1200
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"{engine} exited. Check {folder}/server.log")
        try:
            with urlopen(BASE + "/v1/models", timeout=5) as response:
                models = json.load(response)
            if MODEL.lower() in [m["id"].lower() for m in models["data"]]:
                write(folder / "models.json", models)
                break
        except OSError:
            pass
        time.sleep(2)
    else:
        raise TimeoutError(f"{engine} failed readiness check")
    if engine == "mist":
        with urlopen(BASE + "/v1/capacity", timeout=10) as response:
            capacity = json.load(response)
        write(folder / "capacity.json", capacity)
        if (
            capacity["active_slots"] != 64
            or capacity["embedding_placement"] != "mapped_pinned_host"
        ):
            raise RuntimeError("Unexpected Mist slots or embeddings")
    if engine.startswith("vllm"):
        validate_vllm(engine, (folder / "server.log").read_text())


def validate_vllm(engine, logs):
    """Check what the pinned vLLM build actually loaded before issuing requests."""
    if "FlashInfer kernels are disabled" in logs:
        raise RuntimeError("vLLM disabled FlashInfer. Check CUDA tools and ninja")
    if "weight_device=cpu, pinned=True" not in logs or "disk_offload=False" not in logs:
        raise RuntimeError("Unconfirmed vLLM host table placement")
    if not any(
        "loading tokenizer with fastokens" in line and "/tokenizer-compat/tokenizer.json" in line
        for line in logs.splitlines()
    ):
        raise RuntimeError("Unconfirmed vLLM tokenizer")
    if engine == "vllm-mtp":
        if (
            "speculative_config=SpeculativeConfig(method='mtp'" not in logs
            or "num_spec_tokens=3)" not in logs
        ):
            raise RuntimeError("Unconfirmed three-token MTP")
    elif "speculative_config=None," not in logs:
        raise RuntimeError("Unconfirmed non-speculative vLLM configuration")


@contextmanager
def serve(engine, hub, folder, binary):
    idle()
    cmd = command(engine, hub, binary)
    env = server_environment(engine)
    write(folder / "command.json", cmd)
    print("Starting", engine, "in", folder, flush=True)
    with (folder / "server.log").open("w") as log:
        proc = subprocess.Popen(
            cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, env=env
        )
        try:
            wait_ready(proc, engine, folder)
            yield
            if engine == "basalt":
                logs = (folder / "server.log").read_text()
                expected = "ctx=16384 kv=int8 ple-io=ram drafter=dflash2 max-running=64"
                if expected not in logs:
                    raise RuntimeError("Unexpected Basalt launch configuration")
        finally:
            stop_server(proc)
            wait_for_shutdown()


def measure(engine, protocol, folder):
    print(engine, protocol, flush=True)
    path = folder / (protocol + ".json")
    label = engine.split("-")[0]
    if protocol == "decisions":
        client = ["scripts/decisions.mjs", "inputs/hard.jsonl"]
    else:
        flag = {"repeat": "--replicate", "quick": "--quick", "original": "original"}[protocol]
        client = ["scripts/benchmark.mjs", label, str(PORT), flag]
    before = snapshot()
    with path.with_suffix(".partial").open("x") as out:
        subprocess.run(["node", *client], stdout=out, check=True, cwd=ROOT)
    after = snapshot()
    write(folder / (protocol + "-conditions.json"), {"before": before, "after": after})
    if before["swap_pages"] != after["swap_pages"]:
        print("WARNING: host swap activity during", protocol, file=sys.stderr)
    path.with_suffix(".partial").rename(path)


def run(mode, checkout, hub, baseline):
    engines = [e for b in range(4) for e in order(b)] if mode == "compare" else ["mist"]
    snapshot_path = hub / RADIX / "snapshots" / REVISION
    tokenizer = snapshot_path / "tokenizer-compat/tokenizer.json"
    if digest(tokenizer) != "acfb8b5f1aefe5b6705cb33f4bd82e0525efcd6c26658f26a15397696983262e":
        raise RuntimeError("Tokenizer digest mismatch")
    if "basalt" in engines and not (hub / BASALT / PACK).is_file():
        raise FileNotFoundError(hub / BASALT / PACK)
    idle()
    if len(output("nvidia-smi", "--query-gpu=uuid", "--format=csv,noheader").splitlines()) != 1:
        raise RuntimeError("This protocol requires one visible GPU")
    dest = ROOT / "runs" / (datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + mode)
    dest.mkdir(parents=True)
    print("Run directory", dest, flush=True)
    if mode == "compare" and not all(p.is_file() for p in (BASALT_BIN, VLLM_BIN)):
        raise RuntimeError("Run make setup to install the pinned reference engines")
    source = {
        "commit": output("git", "-C", checkout, "rev-parse", "HEAD"),
        "status": output("git", "-C", checkout, "status", "--porcelain"),
        "submodules": output("git", "-C", checkout, "submodule", "status"),
    }
    binary = build(checkout)
    manifest = {
        "mode": mode,
        "engines": engines,
        "mist_sha256": digest(binary),
        "source": source,
        "nix_sha256": digest(ROOT / "nix/flake.lock"),
        "shell_sha256": digest(ROOT / "nix/flake.nix"),
        "vllm_sha256": digest(ROOT / "vllm/uv.lock"),
        "launcher_sha256": digest(ROOT / "scripts/engines.py"),
        "runner_sha256": digest(ROOT / "scripts/run.py"),
        "rust": output("rustc", "--version"),
        "cuda": output("nvcc", "--version"),
        "python": sys.version,
        "node": output("node", "--version"),
        "kernel": os.uname().release,
        "client_sha256": digest(ROOT / "scripts/benchmark.mjs"),
        "decisions_sha256": digest(ROOT / "scripts/decisions.mjs"),
        "initial": snapshot(),
    }
    write(dest / "run.json", manifest)
    protocols = {"compare": ["original", "repeat"], "decisions": ["decisions"], "dev": ["quick"]}
    for index, engine in enumerate(engines):
        if digest(binary) != manifest["mist_sha256"]:
            raise RuntimeError("Mist binary changed during run")
        folder = dest / f"{index + 1}-{engine}"
        folder.mkdir()
        with serve(engine, hub, folder, binary):
            for protocol in protocols[mode]:
                measure(engine, protocol, folder)
    if mode == "decisions":
        report = (
            output(
                sys.executable,
                ROOT / "scripts/report.py",
                "--decisions",
                dest / "1-mist/decisions.json",
            )
            + "\n"
        )
    else:
        report = compare(dest, baseline)
    (dest / "comparison.md").write_text(report)
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["dev", "decisions", "compare"])
    mode = parser.parse_args().mode
    mist = Path(os.environ["MIST"]).expanduser().resolve()
    baseline = os.environ.get("BASELINE")
    if baseline and mode != "dev":
        parser.error("BASELINE is only valid for development runs")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    run(mode, mist, HUB, Path(baseline) if baseline else None)
