"""Populate the exact Hugging Face snapshots and verify model payloads before measurement."""

import hashlib
import os
import subprocess
from pathlib import Path

from engines import BASALT, PACK, RADIX, REVISION

HUB = Path(os.environ.get("HF_HOME", "~/hf_home")).expanduser().resolve() / "hub"
PACK_SHA = "09bc931b1a7b8e2544fcc2b9d8c567f72e778fd4b4cbad0d7c21f7a74e3d07c0"


def download(repo, revision, files):
    snapshot = HUB / repo / "snapshots" / revision
    if not all((snapshot / path).is_file() for path in files):
        remote = repo.removeprefix("models--").replace("--", "/")
        patterns = files if repo == BASALT else []
        subprocess.run(
            ["hf", "download", remote, *patterns, "--revision", revision, "--cache-dir", HUB],
            check=True,
        )
    return snapshot


def check(path, expected):
    print("Checking", path.name, flush=True)
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Unexpected digest for {path}")


if __name__ == "__main__":
    weights = Path(__file__).with_name("weights.sha256").read_text().splitlines()
    files = [line.split()[1] for line in weights]
    folder = download(RADIX, REVISION, files)
    for line in weights:
        expected, name = line.split()
        check(folder / name, expected)
    _, revision, name = PACK.split("/")
    check(download(BASALT, revision, [name]) / name, PACK_SHA)
