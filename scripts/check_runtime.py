"""Fail setup if the reference servers would start without their CUDA tools."""

import subprocess

from engines import BASALT_BIN, VLLM_BIN, server_environment


def check(engine, *args):
    subprocess.run(["bench-runtime", *args], env=server_environment(engine), check=True)


if __name__ == "__main__":
    check("basalt", BASALT_BIN, "--version")
    check("vllm", "nvcc", "--version")
    check("vllm", "ninja", "--version")
    # Compiler version checks alone miss incompatible C++ and glibc headers.
    check("vllm", "nvcc", "-arch=sm_120", "-x", "cu", "-c", "/dev/null", "-o", "/dev/null")
    check("vllm", VLLM_BIN, "--version")
    check(
        "vllm",
        VLLM_BIN.with_name("python"),
        "-c",
        """
import torch
from vllm.utils.flashinfer import has_flashinfer
from flashinfer.tllm_utils import get_trtllm_utils_module
if not torch.cuda.is_available() or not has_flashinfer():
    raise RuntimeError("The benchmark requires CUDA and FlashInfer")
get_trtllm_utils_module()
print("Reference runtime ready on", torch.cuda.get_device_name())
""",
    )
