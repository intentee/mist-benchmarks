# Mist benchmarks

[Results](study/RESULTS.md) · [Methods](study/METHODS.md) · [Raw data](study/raw/) · [Server logs](study/environment/)

**Short completions on one RTX 5090.** Across eight trials per load, vLLM with multi-token prediction (MTP) led Mist at 1–8 clients. Mist led both vLLM configurations at 16–64. We did not measure coding ability.

**Public JevBench-Hard.** Mist with Enhanced Thinking scored 109/111. Jev 1.13.0’s published score was 81/111. Inference budgets differed.

## Verify the study

Run from the repo root on x86-64 Linux with Nix flakes enabled. No GPU required.

```bash
nix develop path:./nix
make check
```

`make check` fetches pinned lint tools and two [JevBench files](https://github.com/fstandhartinger/jevbench/tree/609a664e81f46e03731600bd7bd9f1b7a61257c5), runs lint, formatting checks and tests, then verifies checksums, reconstructed requests and every results table.

## Prepare the GPU host

Use NixOS with one idle RTX 5090, NVIDIA drivers, user namespaces and port 18619 free. Our 30 GiB host used swap. Prefer more RAM.

Continue in the Nix shell.

```bash
make setup
export MIST=../mist  # Change the path for another checkout.
git -C "$MIST" submodule update --init --recursive
```

Stay online through the first warmup. Allow disk space for two model packs, wheels, kernels and the Mist build.

<details>
<summary>Downloads and troubleshooting</summary>

Nix provides Rust, CUDA and a common Linux filesystem layout without Docker. Setup downloads and verifies [RadixArk](https://huggingface.co/RadixArk/Qwen4-35B-A3B-NVFP4) and [Basalt](https://huggingface.co/jesdga/Qwen4-35B-A3B-Basalt) weights, generation settings and tokenizer files in `$HF_HOME/hub` (default `~/hf_home/hub`). It installs [Basalt 0.8.0](https://github.com/jesdga95/basalt/releases/tag/v0.8.0) and vLLM from lockfiles.

Mist uses CUDA 13.2. vLLM uses its CUDA 13.0 compiler with Nix headers and GCC 15. Setup tests CUDA compilation and loads the FlashInfer profiling helper. FlashInfer wheels add about 3.5 GB. Timings exclude startup, including initial kernel downloads and compilation.

vLLM may report “Unrecognized model” in the tokenizer directory. The model lives one level up. The runner stops unless logs confirm the tokenizer, drafting mode and RAM placement.

</details>

## Run benchmarks

| Command | Workload |
| --- | --- |
| `make dev` | 1, 8, 32 and 64 clients, three trials each |
| `make decisions` | 111 questions per mode. Enhanced Thinking revisits Balanced answers below 90% confidence. [Scoring rules](study/METHODS.md#decision-accuracy) |
| `make compare` | Four configurations, four starts each, both [protocols](study/METHODS.md#timing-protocol) per start. Reserve several hours. |

### Check a local change

Cargo builds your working tree (default `../mist`) with CUDA, locked dependencies and uncommitted edits. Keep it unchanged during each release build and run.

```bash
make dev
# Edit Mist, then pass the first run’s directory.
make dev BASELINE=runs/20261216T120000Z-dev
```

Repeat an unchanged build to estimate timing noise. Review changed completions before judging quality.

### Compare servers

The [runner](scripts/engines.py) uses vLLM [3389b9afb](https://github.com/vllm-project/vllm/commit/3389b9afb6ccad8e1de3a5a759be4693b94a9bea). Keep these measurements separate from the archived `f247de72b` runs.

| Server | Weights | Drafting | N-gram table |
| --- | --- | --- | --- |
| Mist | RadixArk NVFP4 | Up to 3 tokens | Mapped pinned RAM |
| vLLM | Same snapshot | Off | Pinned RAM |
| vLLM + MTP | Same snapshot | 3 tokens, NVFP4 head | Pinned RAM |
| Basalt | Separate NVFP4 pack | DFlash 2 | RAM |

Each server allows 64 concurrent requests. Active requests and KV cache capacity vary. Basalt uses INT8 KV. See [vLLM settings](https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B).

Across four sequential blocks, each configuration occupies every position once and follows every other configuration once. All share a loopback client, warmup and greedy decoding. Each client streams two consecutive 128-token replies. Invalid streams, missing trials or unequal prompt lengths invalidate the comparison.

## Reading a run

Open `runs/<timestamp>-<mode>/comparison.md` for decision scores or throughput, time to first text, median and p95 latency. Timing reports show individual rates and medians across starts. Baseline comparisons count changed completions.

`run.json` records the commit, modified paths, toolchain and hashes of binaries and lockfiles. Server directories retain commands, logs, model metadata, GPU and swap snapshots, and raw requests, including partial runs.

Before testing, define the hypothesis, workload, metric and stopping rule. Archive all trials separately with the environment and clean revision. Review swap, temperatures, compilation, settings and outputs. Redact local paths and hardware IDs before sharing logs.
