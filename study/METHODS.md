# RTX 5090 study · 16 December 2026

## Scope

We measured short, concurrent streaming requests and separately scored typed decisions. The two tests answer different questions. Neither measures time to solve a coding task. A single machine and a single model cannot establish a general ranking of inference servers.

## Provenance

These are archived observations. The current [runner](../README.md) uses Nix and a newer vLLM build. Keep new runs in a separate directory. [RESULTS.md](RESULTS.md) is regenerated from the nine raw JSON files. The [environment](environment/) directory includes Mist’s capacity response and selected lines from each vLLM server log. The non-MTP repeat had a fresh process, recorded as vllm-plain. Logs are excerpts and show point-in-time occupancy.

## Serving setup

On 16 December 2026 we ran each server alone on the same GeForce RTX 5090 (32 GB, 540 W limit, driver 620.85.02), AMD Ryzen 5 8500G, 30 GiB usable host RAM, Linux 6.12.121. The client used Node 24.22.3 on the same machine over loopback. We used the same RadixArk/Qwen4-35B-A3B-NVFP4 snapshot, text prompts, 64-request limit, greedy decoding and 128 output tokens. Mist ran natively. vLLM ran in Docker 29.10.1 with host networking, no port forwarding and no disk offloading of the n-gram table. Its logs confirmed pinned CPU storage for the FP8 table. The server processes, tokenizer implementations, memory planners and kernels differ.

The following commands document the historical environment. The original host mounted the model repository, including the snapshot symlinks and blobs.

```bash
repo="$HOME/hf_home/hub/models--RadixArk--Qwen4-35B-A3B-NVFP4"
snapshot=snapshots/b5e5f103d0413640b83981af5b9cb932fd0e6d53
```

We built Mist at `fcbb01f2f49c87b25eeb7c2b8b5b846a9ef97ac4` with its pinned CUTLASS submodule, CUDA 13.2 and Rust 1.100.0. Run in the Mist checkout.

```bash
cargo build --release --locked --features cuda -p mist_cli --bin mist
target/release/mist serve qwen4-35b-a3b --listen 127.0.0.1:18619 \
  --checkpoint-dir "$repo/$snapshot" --active-slots 64
```

Mist uses up to three draft tokens and an NVFP4 draft head. The capacity endpoint reported mapped host embeddings, 5,415 KV pages and 2,176 guaranteed unshared tokens per slot. The 64-slot override exceeds the 33-slot interactive recommendation. These requests used at most 183 tokens each, well below either context limit. Mist chose its own context limit of 343,360 tokens. vLLM used 16,384.

We used the pinned linux/amd64 `vllm/vllm-openai:qwen4` image (vLLM `f247de72b`). Run with the final argument pair for multi-token prediction (MTP). Omit that pair to reproduce the RAM run without speculative decoding. Adjust the GPU device selector to the local Docker runtime if necessary.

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

The [vLLM Qwen4 recipe](https://github.com/vllm-project/vllm/blob/main/recipes/models/Qwen/Qwen4-35B-A3B.yaml) documents the MTP and draft-head options. We used them to match Mist's three-token limit and draft precision. This is a comparison of specified configurations, with no claim that either is optimally tuned.

The Basalt series comes from an earlier run on the same GPU. Basalt 0.8.0 used DFlash 2, `jesdga/Qwen4-35B-A3B-Basalt` at `e986e975935d96b01f491dd9f9bf4ca9dce112d5`, file `Qwen4-35B-A3B-NVFP4.basalt`, and `--max-context 16384 --max-running 64 --kv int8 --ple-io ram`. That checkpoint, cache precision and draft method differ. We kept its original three trials for context and excluded it from the repeat.

## Timing protocol

The two client invocations below describe the historical workload. The runner now drives both automatically.

```bash
node scripts/benchmark.mjs "$engine" 18619 > results.json
node scripts/benchmark.mjs "$engine" 18619 --replicate > repeat.json
```

The client sends streaming `/v1/completions` requests with temperature zero. It checks the stream terminator, length finish reason and 128 reported output tokens. The prompts are eight Python tasks with deterministic filenames, 45–55 input tokens each. Request time runs from the client request to the end of the stream. First text measures the first nonempty text chunk the client sees, which can include buffering.

- The original protocol warms up with one request per client before each of seven loads (1, 2, 4, 8, 16, 32, 64). Three timed trials follow at each load. Each client sends two sequential requests. All clients start together. That gives 762 timed requests per configuration. We reconstructed the previous workload from its documented template. The prompt token counts matched the archived results in every position.
- After examining the original protocol we designed a sensitivity check. We added 44 clients because we observed 44 running and 20 queued in the 64-client vLLM test without MTP. We used fresh filenames, warmed all eight loads first and timed eight blocks of eight loads (2,736 requests per configuration). Each load appeared once in each position. Every ordered pair of distinct loads occurred once as adjacent loads within a block. This balances load order within a server. Whole server runs were sequential.
- Throughput is total reported output tokens divided by elapsed time until the last response, including queueing and the final drain. We report the median trial rate. Request latency and time to first text use medians over all timed requests at the given load. The client records completion hashes in the repeat to check byte equality. Different output text can change speculative acceptance rates. This workload does not grade the generated code.
- Comparisons use whole trials, paired by workload and trial ID. A request shares the GPU with the other requests in its trial. Treating every request as an independent replication would overstate precision. Trial ranges describe these runs only. The benchmark does not estimate variability across hosts, workloads, software versions or independent server restarts.

## Repeat results

These are median total output tokens per second over eight trials at each load. The last two columns compare Mist with the vLLM configuration having higher median throughput at that load. The range uses the same comparator for all eight trial pairs at that load. It is the observed minimum and maximum, not a confidence interval. The site chart uses the initial three-trial protocol so the original Basalt series has matching workloads.

| Clients | Mist | vLLM | vLLM + MTP | Difference in medians | Range of paired differences |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 295.5 | 163.2 | 385.8 | -23.4% | -27.1% to -19.2% |
| 2 | 467.6 | 283.5 | 623.9 | -25.1% | -27.4% to -23.4% |
| 4 | 732.3 | 523.2 | 1,056.9 | -30.7% | -32.8% to -29.1% |
| 8 | 1,052.1 | 912.3 | 1,334.0 | -21.1% | -24.2% to -17.5% |
| 16 | 2,112.7 | 1,594.6 | 1,348.3 | +32.5% | +30.6% to +34.1% |
| 32 | 3,406.3 | 2,665.3 | 1,400.6 | +27.8% | +24.6% to +30.9% |
| 44 | 3,948.7 | 3,099.6 | 1,412.4 | +27.4% | +24.5% to +31.3% |
| 64 | 4,820.7 | 3,030.5 | 1,411.8 | +59.1% | +56.8% to +61.6% |

We ran vLLM without MTP first, then Mist (initial timing, decisions, repeat), then vLLM with MTP (initial timing and repeat), and finally a fresh vLLM process without MTP for the repeat. The initial runs and repeat agreed on which server configuration led at every shared level. The order of server starts was not randomized. Differences between runs can include warm caches, JIT compilation and thermal effects. We saw host swap activity, especially at model startup. We confirmed the vLLM table stayed in pinned host memory and did not assume all process memory stayed resident.

At 64 clients, Mist reported 64 admitted generations. We observed 44 running and 20 waiting on vLLM without MTP, and six running and 58 waiting with MTP. With MTP, vLLM reported less memory for the KV cache (2.66 GiB vs 5.69 GiB in the initial non-MTP run). The configured concurrency limit alone does not establish how many requests execute at once. The endpoint timings include these software and memory tradeoffs. The 32-client comparison with non-MTP vLLM is below its observed 44-client concurrency, which helps separate that result from queueing at 64.

Input lengths matched for every timed request. Mist and vLLM used the same tokenizer-compat assets. The SHA-256 digest of tokenizer.json was `acfb8b5f1aefe5b6705cb33f4bd82e0525efcd6c26658f26a15397696983262e`. We checked lengths, not internal token IDs. Of 2,736 generated texts in the repeat, 94 matched byte for byte between Mist and vLLM without MTP and 83 between Mist and vLLM with MTP. The two vLLM settings matched on 79. These are exact string matches, not quality scores. An early token difference can change the rest of the generated text. No generated text was executed.

During a later cache inspection, two optional files in the local snapshot had broken symlinks (`model.safetensors.index.json` and `tiktoken.model`). We cannot establish when those links broke. All eleven weight shards and the separate tokenizer-compat assets were present. The new setup checks their digests. A fresh download can include both additional files.

## Decision accuracy

We joined the [pinned Jev 1.13.0 outcomes](https://github.com/fstandhartinger/jevbench/blob/609a664e81f46e03731600bd7bd9f1b7a61257c5/results/v1.2/jevbench-v1.2-per-task.json) to the [public hard questions](https://github.com/fstandhartinger/jevbench/blob/609a664e81f46e03731600bd7bd9f1b7a61257c5/datasets/public/hard.jsonl) by ID. The 111 public IDs matched exactly. Jev scored 81/111 on those questions. The published full hard tier also includes 109 held-out or imported questions. We have no Mist result for those questions and did not rerun Jev. This is a public-subset accuracy comparison, separate from the official composite score.

The Mist build and checkpoint were the same as in the throughput test. We used the pinned Rust dataset loader and sent only the model, mode, state, question instructions, options, and, for Enhanced Thinking, the threshold. Neither the answer key nor the author's rationale went into a request. Each question counted once. One batch contained up to eight questions sent as separate HTTP requests in dataset order.

| Mode | Correct | Accuracy | Mist alone correct | Jev alone correct | Exact paired p | Adjusted p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast | 85/111 | 76.6% | 13 | 9 | 0.5235 | 1.0000 |
| Balanced | 90/111 | 81.1% | 15 | 6 | 0.0784 | 0.2351 |
| Enhanced Thinking | 109/111 | 98.2% | 29 | 1 | 5.77 × 10⁻⁸ | 1.73 × 10⁻⁷ |

Fast scores the options in one order. Balanced combines the original and reversed orders. In this test, Enhanced Thinking used Balanced scores. Below 0.90 confidence, Mist sent the original evidence, question and options to the same loaded Qwen4 checkpoint with high reasoning effort. Qwen4 generated reasoning tokens before choosing an answer, with a limit of 4,096 generated tokens. This uses the model’s existing reasoning ability and requires no additional weights. We scored the revised answer when requested. All 43 direct answers were correct. Of 68 requests below threshold, 21 changed from wrong to right, 45 kept their correct answer, one changed from right to wrong and one returned HTTP 500 (`escalated_option_label_invalid`, `hard-opus-b-multi_hop-03`). The error counted as wrong with no retry. Fast was measured once. Repeating Balanced and Enhanced Thinking reproduced every recorded final choice and the failure. Repeated answers to the same questions did not increase the sample size.

We used two-sided exact McNemar tests on discordant pairs and a Bonferroni correction across the three comparisons with Jev. These exploratory tests assume independent question pairs. The public questions share themes and authoring processes, and the threshold was already in use before this audit. The small p-value for Enhanced Thinking describes the observed asymmetry under those assumptions. It cannot rule out selection effects, benchmark exposure or differences in inference cost. Fast and Balanced alone do not establish superiority at the 5% level. Assess generalization with new hidden questions and fixed inference budgets before making any broader claim.

## Mist runtime check

We made four additional server starts in the order native, container, container, native. We ran the same Mist binary (SHA-256 `85d9fbb3e6f84d2fe7dd4678a6f18c2f958a45d5d445562da499afdf7431a22e`) on the same host with the same model, slot count, loopback client and greedy requests. The container used host networking, no CPU quota, a 2 GiB shared-memory allocation, unlimited memlock, read-only weights and a CUDA 13.4.3 runtime. The image ID was `sha256:87a659d882c5204a71807d061708aa9d8a925c9a1fc3d0afef08d10bd3a02d4c`.

We used the original timing protocol at 1, 8, 32 and 64 clients, recording text hashes. The table reports median tokens per second within each start and exact text matches against the first start. The [runtime records](control/) include host swap counters and endpoint GPU snapshots with the GPU UUID removed. This small, nonrandom experiment checks for a large runtime effect on Mist in one environment. It cannot establish equivalence, isolate a small effect, or estimate overhead on the other engines. It predates the new Nix runner and is excluded from all headline measurements.

## Reproduction and verification

Run `make verify` in the [locked Nix shell](../README.md). The verifier checks the SHA-256 digests of the two published files, answer labels, task IDs, failures, repeated choices, timing records, token counts, and aggregate statistics. The input check compares serialized requests with a digest of the original Rust loader's payloads. We retained the observed data independently of this reconstruction.

The `i` field in decision-repeat.json is the zero-based row in the pinned dataset. Each successful row contains the first choice, probabilities and the optional revised choice. The `ms` field is client wall time for that request and includes any queueing. The decision-results.json file includes the initial Balanced and Enhanced Thinking trials and the published Jev outcomes. Only decision-repeat.json includes Fast.

Each timing file stores one row per trial. Requests appear in client order, two per client. Per-request input and output are reported token counts. Trial ms runs until the last response. First text excludes empty stream chunks. The p95 is the nearest-rank request latency within a load. Rate and time summaries use rounded raw timings. Display rounding can differ by one unit in the last decimal.
