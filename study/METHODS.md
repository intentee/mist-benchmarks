# RTX 5090 study · 16 December 2026

[Results](RESULTS.md) · [Raw data](raw/) · [Server logs](environment/) · [Verify the study](#reproduction-and-verification)

## Scope

We measured short completions and decision accuracy on one model and GPU. These results cannot establish coding performance or a general server ranking.

## Provenance

The [current Nix runner](../README.md) uses a newer vLLM build. Keep its measurements separate. The commands below document the archived runs.

## Serving setup

Each server ran alone. The Node 24.22.3 client ran on the same host over loopback.

| Component | Configuration |
| --- | --- |
| GPU | GeForce RTX 5090, 32 GB, 540 W limit, driver 620.85.02 |
| Host | Ryzen 5 8500G, 30 GiB usable RAM, Linux 6.12.121 |
| Mist and vLLM | Same RadixArk Qwen4-35B-A3B NVFP4 snapshot, prompts and 64-request limit |
| Mist | Native, mapped host embeddings, 343,360-token context |
| vLLM | Docker 29.10.1, host networking, no port forwarding, pinned FP8 n-gram table in RAM, 16,384-token context |

Requests used at most 183 tokens. Tokenizer implementations, memory planners and kernels differed. Other settings may perform better.

```bash
repo="$HOME/hf_home/hub/models--RadixArk--Qwen4-35B-A3B-NVFP4"
snapshot=snapshots/b5e5f103d0413640b83981af5b9cb932fd0e6d53
```

### Mist

We built `fcbb01f2f49c87b25eeb7c2b8b5b846a9ef97ac4` with pinned CUTLASS, CUDA 13.2 and Rust 1.100.0.

```bash
cargo build --release --locked --features cuda -p mist_cli --bin mist
target/release/mist serve qwen4-35b-a3b --listen 127.0.0.1:18619 \
  --checkpoint-dir "$repo/$snapshot" --active-slots 64
```

Mist drafted up to three tokens with an NVFP4 head. We set 64 slots, above the interactive recommendation of 33. [Capacity](environment/mist-capacity.json) was 5,415 KV pages and 2,176 guaranteed unshared tokens per slot.

### vLLM

We used `vllm/vllm-openai:qwen4` (linux/amd64, `f247de72b`) with the full snapshot, symlinks and blobs mounted read-only. The final flag enables [multi-token prediction (MTP)](https://github.com/vllm-project/vllm/blob/main/recipes/models/Qwen/Qwen4-35B-A3B.yaml) with Mist’s draft length and precision. We omitted it for plain vLLM. GPU selectors vary by Docker runtime.

```bash
docker run --rm --device nvidia.com/gpu=all --network host --shm-size=2g \
  --ulimit memlock=-1:-1 -v "$repo:/repo:ro" -v "$PWD/cache:/root/.cache" \
  -e HF_HUB_OFFLINE=1 -e VLLM_NO_USAGE_STATS=1 \
  -e PYTORCH_ALLOC_CONF=pinned_max_round_threshold_mb:1024 \
  vllm/vllm-openai@sha256:5db74326d369be645e368454e81e0fd46e5bc0b383996254838bd776ebcd88ae \
  "/repo/$snapshot" --served-model-name qwen4-35b-a3b --host 127.0.0.1 --port 18619 \
  --tokenizer "/repo/$snapshot/tokenizer-compat" --tokenizer-mode hf --language-model-only \
  --max-model-len 16384 --max-num-seqs 64 \
  --engram-config '{"cpu_offload":true,"disk_offload":false}' \
  --speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true,"draft_lm_head_quantization":"nvfp4"}'
```

### Basalt

The original comparison includes three earlier Basalt 0.8.0 trials on the same GPU. The repeat excludes Basalt. Its weights, DFlash 2 drafter and INT8 cache differ from Mist’s.

- `jesdga/Qwen4-35B-A3B-Basalt` at `e986e975935d96b01f491dd9f9bf4ca9dce112d5`, file `Qwen4-35B-A3B-NVFP4.basalt`
- `--max-context 16384 --max-running 64 --kv int8 --ple-io ram`

## Timing protocol

The current runner automates both historical client commands.

```bash
node scripts/benchmark.mjs "$engine" 18619 > results.json
node scripts/benchmark.mjs "$engine" 18619 --replicate > repeat.json
```

All clients started together. Each sent two sequential requests to `/v1/completions` at temperature zero. Eight Python tasks used deterministic filenames and 45–55 input tokens. We required 128 streamed output tokens, a `length` finish reason and a stream terminator.

| Protocol | Concurrent clients | Warmup | Trials per load | Timed requests per server |
| --- | --- | --- | ---: | ---: |
| [Original](RESULTS.md#streaming-completions--original) | 1, 2, 4, 8, 16, 32, 64 | One request per client before each load | 3 | 762 |
| [Repeat](RESULTS.md#streaming-completions--repeat) | Same loads plus 44 | All loads first | 8 | 2,736 |

We reconstructed the original prompts from the documented template. Every prompt length matched the archive. The homepage uses these trials for comparability with Basalt.

After observing 44 active requests on plain vLLM, we added that load and used fresh filenames. Across eight blocks, each load occupied every position once and followed every other load once. This balanced load order within servers.

### Metrics

- **Throughput** is total output tokens divided by time to the last response, including queueing. We report the median trial rate.
- **Latency** runs from request to stream end. First text measures the first nonempty chunk, including buffering. We pool requests by load for medians and nearest-rank p95 latency.
- **Paired range** gives the smallest and largest trial differences against whichever vLLM configuration had higher median throughput at that load. We paired trials by workload and ID because requests share the GPU. We did not compute confidence intervals.

## Repeat results

The [repeat](RESULTS.md#streaming-completions--repeat) and original agreed on the leader at each shared load. vLLM with MTP led Mist at 1–8 clients. Mist led both vLLM configurations at 16–64.

Server order was fixed. Plain vLLM ran first, then Mist (original, decisions, repeat), then vLLM with MTP (both protocols), then a fresh plain vLLM process (`vllm-plain`) for the repeat. Caches, JIT compilation and temperature may affect comparisons. We saw swap activity, especially at startup. Logs confirmed vLLM’s pinned table. Other memory could have swapped.

### Concurrency at 64 clients

[Server records](environment/) show snapshots. Actual concurrency varied despite identical limits.

| Server | Active | Queued | KV cache |
| --- | ---: | ---: | ---: |
| Mist | 64 | 0 | 5,415 pages |
| Plain vLLM | 44 | 20 | 5.69 GiB (original) |
| vLLM + MTP | 6 | 58 | 2.66 GiB |

Timings include queueing. Mist also led at 32 clients, below the 44 active requests observed on plain vLLM. We did not estimate variation across hosts, workloads, software versions or independent restarts.

### Inputs and outputs

Mist and vLLM shared `tokenizer-compat/tokenizer.json` (SHA-256 `acfb8b5f1aefe5b6705cb33f4bd82e0525efcd6c26658f26a15397696983262e`). We verified input lengths only. Internal token IDs may differ.

The [repeat](RESULTS.md#streaming-completions--repeat) compares output hashes for byte equality. Early differences can change later tokens and draft acceptance. We neither ran nor graded generated code.

A later inspection found broken symlinks for `model.safetensors.index.json` and `tiktoken.model`. When they broke is unknown. All eleven shards and tokenizer-compat assets were present. Setup now verifies their hashes. Fresh downloads may include both optional files.

## Decision accuracy

We matched all 111 [public questions](https://github.com/fstandhartinger/jevbench/blob/609a664e81f46e03731600bd7bd9f1b7a61257c5/datasets/public/hard.jsonl) by ID to [Jev 1.13.0’s published outcomes](https://github.com/fstandhartinger/jevbench/blob/609a664e81f46e03731600bd7bd9f1b7a61257c5/results/v1.2/jevbench-v1.2-per-task.json) (81 correct). We did not rerun Jev. [Public accuracy](RESULTS.md#public-jevbench-hard) excludes 109 held-out or imported questions and differs from the official composite score.

We reused Mist’s throughput build and checkpoint. We used the pinned Rust loader and sent one request per question in dataset order, up to eight concurrently. Requests contained only model, mode, state, instructions, options and any confidence threshold. Answer keys and rationales stayed out.

- **Fast** scores one option order.
- **Balanced** combines the original and reversed orders.
- **Enhanced Thinking** starts with Balanced. Below 90% confidence, Mist reuses the loaded Qwen4 weights to reconsider the original evidence, question and options at high reasoning effort (up to 4,096 generated tokens). We score the revised choice. HTTP and escalation failures count as wrong without retry, even when the API returns the initial choice.

Enhanced Thinking triggered on 68 of 111 questions. Fast ran once. Repeating Balanced and Enhanced Thinking reproduced every final choice and the same HTTP 500 (`escalated_option_label_invalid`, `hard-opus-b-multi_hop-03`). Each question counts once per mode.

### Statistical limits

“Only Mist” and “Only Jev” count questions that just one system answered correctly. We used two-sided exact McNemar tests on these disagreements and Bonferroni adjustment for three comparisons with Jev. Only Enhanced Thinking met the 5% threshold.

These exploratory tests assume independent question pairs. Shared themes and authorship may violate that assumption. The confidence threshold predates this audit. Selection, benchmark exposure and unequal inference costs remain possible explanations. Broader claims require fresh hidden questions and matched budgets.

## Mist runtime check

We ran [four starts](RESULTS.md#mist-runtime-check) in a fixed order (native, container, container, native). We held the host, binary, model, slots, loopback client and greedy requests constant. We restricted the original protocol to 1, 8, 32 and 64 clients.

- Mist SHA-256 `85d9fbb3e6f84d2fe7dd4678a6f18c2f958a45d5d445562da499afdf7431a22e`
- Image `sha256:87a659d882c5204a71807d061708aa9d8a925c9a1fc3d0afef08d10bd3a02d4c`
- CUDA 13.4.3, host networking, unrestricted CPU and memlock, 2 GiB shared memory, read-only weights

[Records](control/) include swap counters and endpoint GPU snapshots with UUIDs removed. We excluded this pre-Nix check from the headline results. It tested for large effects on Mist. It cannot establish equivalence, isolate small effects or quantify overhead for other engines.

## Reproduction and verification

Run `make verify` in the [Nix shell](../README.md#verify-the-study). It checks both published files and archived records by SHA-256, matches reconstructed requests to the Rust payload digest, verifies IDs, labels, failures and repeated choices, then recomputes [results](RESULTS.md) from nine raw files and four controls.

- `decision-results.json` contains initial Balanced and Enhanced Thinking trials plus published Jev outcomes.
- `decision-repeat.json` adds Fast. Each `i` indexes the dataset from zero. Successful rows record probabilities, initial choice and optional revision.
- Timing files group two requests per client in client order within each trial. Input and output counts come from the server. Request `ms` records client wall time including queueing. Trial `ms` ends at the last response. Rounded timings can shift the last displayed digit.
