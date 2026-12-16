# Mist benchmarks

Measure how throughput and latency change as more clients share one GPU. Separately, score Mist’s decisions on the 111 public JevBench-Hard questions. These tests do not measure end-to-end coding performance.

The [archived study](study/METHODS.md) includes the complete [results](study/RESULTS.md), [request records](study/raw/) and [server evidence](study/environment/). In the eight-trial repeat on one RTX 5090, vLLM with multi-token prediction led Mist at 1–8 clients. Mist led both vLLM configurations at 16–64 clients. Mist with Enhanced Thinking scored 109/111 against Jev 1.13.0’s published 81/111. The inference budgets differ.

## Verify the study

Use an x86-64 Linux machine with Nix flakes enabled. From the repository root, enter the pinned shell once. Run the remaining commands there.

```bash
nix develop path:./nix
make check
```

This needs no GPU. The first check downloads locked JavaScript lint tools and two digest-checked JevBench files. It checks formatting, runs tests, verifies the archive, reconstructs the decision payloads and recomputes every table in RESULTS.md. A mismatch fails the check. The original data comes from [JevBench](https://github.com/fstandhartinger/jevbench/tree/609a664e81f46e03731600bd7bd9f1b7a61257c5).

## Prepare the GPU host

The target machine is NixOS with one idle RTX 5090, a working host NVIDIA driver, and enough host RAM for the n-gram table and serving processes. The original 30 GiB machine showed swap activity. Prefer more RAM. Keep port 18619 free. The Nix shell provides Rust, CUDA build tools and the same Linux library layout for every server. No Docker daemon is needed. Linux user namespaces must work for the Nix FHS wrapper.

```bash
make setup
```

Setup downloads missing [RadixArk](https://huggingface.co/RadixArk/Qwen4-35B-A3B-NVFP4) and [Basalt](https://huggingface.co/jesdga/Qwen4-35B-A3B-Basalt) weights to `$HF_HOME/hub` (default `~/hf_home/hub`). It verifies the model weights, generation settings and tokenizer assets, unpacks [Basalt 0.8.0](https://github.com/jesdga95/basalt/releases/tag/v0.8.0) and installs both reference engines from their lockfiles. Allow space for both model packs, Python wheels, compiled kernels, and the Mist build. Mist builds with CUDA 13.2. The vLLM wheel carries its CUDA 13.0 compiler, so the shell provides matching Nix headers and GCC 15 for runtime compilation. The pinned FlashInfer kernel wheels add about 3.5 GB to the first download. Setup compiles a small CUDA probe and builds and loads the FlashInfer profiling helper used by vLLM. On a first launch vLLM may download and compile kernels. Allow network access for setup and initial warmup. Server startup is outside client timings. Inspect logs for compilation during the workload.

The pinned vLLM build can log an “Unrecognized model” error when probing the tokenizer-only directory for model metadata. The model comes from the parent directory. Before timing, the runner checks the actual tokenizer path, drafting configuration and RAM placement in the server logs. A missing confirmation stops the run.

## Check a local change

The default checkout is `../mist`. Set `MIST` once if it lives elsewhere. Initialize its pinned CUTLASS submodule before the first build. Cargo builds the current working tree in release mode with CUDA and the committed dependency lock. Uncommitted edits are included. Keep the checkout unchanged while measuring.

```bash
export MIST="$HOME/workspace/intentee/mist"
git -C "$MIST" submodule update --init --recursive
make dev
```

Save the printed run directory. After your change, pass that directory as the baseline.

```bash
make dev BASELINE=runs/20261216T120000Z-dev
```

Each development run measures 1, 8, 32 and 64 clients, three trials each. Read `comparison.md` for throughput, first text, median and p95 request latency, and the number of changed completions. A text difference is a prompt for investigation. It does not establish a quality regression. Compare repeated runs of the same revision to estimate noise before acting on small timing changes.

```bash
make decisions
```

This runs Balanced, Balanced with Enhanced Thinking below 90% confidence, and Fast. It scores all 111 questions in each mode, counts HTTP and escalation failures as incorrect and compares each answer to the pinned Jev outcome. A failed escalation can leave a usable first choice in the API response. We retain it in the record and count the requested Enhanced Thinking decision as failed. This preserves the archived scoring rule.

## Compare servers

```bash
make compare
```

Reserve the host for the full experiment. The runner starts 16 server processes sequentially across four blocks. Each configuration appears once in each position and follows every other configuration once within a block. Each start runs the original seven loads and the eight-load repeat. Plan for hours. The same loopback client drives all servers, with a warmup, greedy decoding, two successive requests per client and exactly 128 streamed output tokens per request. A malformed stream, missing trial or mismatched prompt length invalidates the comparison.

| Configuration | Model | Drafting | N-gram placement |
| --- | --- | --- | --- |
| Local Mist | RadixArk NVFP4 | up to three tokens | mapped pinned RAM |
| vLLM | same snapshot | disabled | pinned RAM |
| vLLM + MTP | same snapshot | three tokens, NVFP4 head | pinned RAM |
| Basalt | separate NVFP4 pack | DFlash 2 | RAM |

The vLLM wheel is pinned to [3389b9afb](https://github.com/vllm-project/vllm/commit/3389b9afb6ccad8e1de3a5a759be4693b94a9bea). The archived vLLM build was f247de72b. Do not combine their measurements. The [Qwen4 recipe](https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B) documents the model-specific vLLM settings. Inspect [the exact commands](scripts/engines.py) before changing any flags. All servers allow up to 64 concurrent requests. Actual admission and KV capacity can differ. The Basalt pack, cache representation and drafter differ from Mist’s.

## Reading a run

Each invocation creates a timestamped directory under `runs/`. The manifest identifies the checkout, dirty paths, toolchain, binary and lockfile hashes. Each server directory contains the command, logs, model metadata, GPU and swap snapshots and raw requests. The comparison reports medians of per-start statistics and shows each start’s throughput. Incomplete runs retain partial evidence. Never publish only favorable blocks. Review swap, thermal state, startup logs, output differences and all configuration mismatches first. A clean checkout is needed to reproduce a source revision from its commit ID alone.

Keep the historical study immutable. For a new study, record the hypothesis, workloads, stopping rule and metric before testing. Preserve all trials, including adverse outcomes. Archive the new report separately with the exact source revision and environment. Review local paths and hardware identifiers before sharing raw logs.
