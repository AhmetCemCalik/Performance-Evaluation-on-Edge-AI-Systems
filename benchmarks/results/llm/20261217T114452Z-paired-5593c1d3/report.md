# Qwen2.5 Instruct CPU performance comparison

Apple M5 · macOS-26.7.3-arm64-arm-64bit · 10 logical CPUs · 24.0 GiB RAM · Python 3.9.6

Started 2026-12-17T11:44:52.711323+00:00 · 36 of 36 planned launches completed. 318 requests across all phases, 0 unsuccessful, 0 timed out.

## Primary comparison

128 prompt tokens, up to 32 completion tokens, four CPU threads, 4,096 context tokens, one slot, no prompt reuse. All latency values are in ms.

| Metric (median unless labeled) | 0.5B | 3B |
| --- | ---: | ---: |
| Steady requests | 20 | 20 |
| Actual prompt tokens | 128.00 | 128.00 |
| Actual output tokens | 32.00 | 32.00 |
| Model load | 283.58 | 894.87 |
| Process to readiness | 618.96 | 1,946.35 |
| TTFT | 175.68 | 1,893.34 |
| TTFT p95 | 176.62 | 1,945.58 |
| TTFT sample SD | 7.48 | 49.48 |
| Prefill | 174.97 | 1,892.63 |
| Prefill tokens/s | 731.54 | 67.63 |
| Decode | 190.26 | 947.21 |
| Decode tokens/s | 162.94 | 32.73 |
| Observed stream tokens/s | 163.06 | 32.73 |
| Total latency | 366.01 | 2,840.75 |
| Total p95 | 370.50 | 2,913.33 |
| Total sample SD | 8.29 | 69.26 |
| Process CPU % | 413.25 | 400.11 |
| Host CPU % | 44.28 | 46.85 |
| Average RSS MiB | 759.37 | 3,908.51 |
| Peak sampled RSS MiB | 760.11 | 3,909.75 |
| Errors including timeouts | 0 | 0 |
| Timeouts | 0 | 0 |

## Trade-offs

- 3B median time to first token was 10.78× the 0.5B value.
- 3B median total latency was 7.76× the 0.5B value.
- 3B median decode throughput was 0.20× the 0.5B value.
- 3B average inference RSS was 5.15× the 0.5B value.

### 0.5B sensitivity to configuration

- Expanding the prompt from 128 to 2,048 tokens changed median TTFT from 175.68 to 5,784.20 ms (32.92×).
- Moving from one CPU thread to eight changed median decode throughput from 76.81 to 188.18 tokens/s (2.45×).
- Moving from one to four simultaneous requests changed aggregate throughput from 83.71 to 104.72 tokens/s (1.25×).
- Over that concurrency range, median request latency changed from 374.28 to 1,192.89 ms (3.19×).
- With a median 492 of 512 input tokens cached, median TTFT changed from 781.72 to 68.84 ms (-91.2%).
- At the 256-token limit the median completion was 244 tokens. Compare decode rates alongside total latency when output lengths differ.

### 3B sensitivity to configuration

- Expanding the prompt from 128 to 2,048 tokens changed median TTFT from 1,893.34 to 39,429.97 ms (20.83×).
- Moving from one CPU thread to eight changed median decode throughput from 11.32 to 42.53 tokens/s (3.76×).
- Moving from one to four simultaneous requests changed aggregate throughput from 10.70 to 12.46 tokens/s (1.16×).
- Over that concurrency range, median request latency changed from 2,984.40 to 10,234.12 ms (3.43×).
- With a median 492 of 512 input tokens cached, median TTFT changed from 8,205.90 to 330.71 ms (-96.0%).

This measures speed and memory only. It provides no evidence of a difference in answer quality. Treat results as host-specific. The 3B Qwen Research License limits use to non-commercial evaluation or research unless separately licensed.

![Performance overview](overview.png)

## First request after startup versus steady state

Each launch begins with an empty inference slot. Model loading is measured separately. The first and steady columns refer to the same generation settings.

| Model | Phase | N | TTFT | Total | Total p95 | Decode tok/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5b | first | 3 | 172.85 | 362.22 | 362.95 | 164.21 |
| 0.5b | warmup | 3 | 174.22 | 365.72 | 367.09 | 163.03 |
| 0.5b | steady | 20 | 175.68 | 366.01 | 370.50 | 162.94 |
| 3b | first | 3 | 1,856.49 | 2,790.92 | 2,834.33 | 33.18 |
| 3b | warmup | 3 | 1,882.85 | 2,821.47 | 2,838.54 | 33.03 |
| 3b | steady | 20 | 1,893.34 | 2,840.75 | 2,913.33 | 32.73 |

## Controlled sweeps

Each named setting changes only that variable relative to baseline, except the concurrency and cache blocks described below. P95 uses nearest rank. SD uses the sample standard deviation. Short sweeps are exploratory.

### Backend-facing gateway latency in ms

| Case | Model | OK | TTFT | p95 | SD | Total | p95 | SD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.5b | 20 | 175.68 | 176.62 | 7.48 | 366.01 | 370.50 | 8.29 |
| baseline | 3b | 20 | 1,893.34 | 1,945.58 | 49.48 | 2,840.75 | 2,913.33 | 69.26 |
| prompt-512 | 0.5b | 5 | 762.00 | 788.41 | 13.35 | 977.86 | 1,005.57 | 13.68 |
| prompt-512 | 3b | 5 | 8,103.69 | 8,967.57 | 477.55 | 9,187.77 | 10,020.88 | 474.71 |
| prompt-1024 | 0.5b | 5 | 1,988.04 | 2,090.92 | 49.68 | 2,229.92 | 2,325.40 | 48.43 |
| prompt-1024 | 3b | 5 | 17,100.38 | 18,374.72 | 606.40 | 18,169.09 | 19,493.98 | 613.23 |
| prompt-2048 | 0.5b | 5 | 5,784.20 | 5,955.99 | 94.30 | 6,167.73 | 6,252.36 | 99.76 |
| prompt-2048 | 3b | 5 | 39,429.97 | 39,655.44 | 124.53 | 40,615.18 | 40,836.61 | 124.45 |
| output-128 | 0.5b | 5 | 176.61 | 199.75 | 10.21 | 975.78 | 998.98 | 10.61 |
| output-128 | 3b | 5 | 1,898.18 | 1,998.67 | 50.22 | 5,906.74 | 6,321.17 | 186.44 |
| output-256 | 0.5b | 5 | 174.34 | 175.85 | 0.82 | 1,752.41 | 1,772.16 | 11.15 |
| output-256 | 3b | 5 | 1,910.75 | 1,946.77 | 17.46 | 10,225.67 | 10,578.93 | 167.23 |
| threads-1 | 0.5b | 5 | 375.10 | 375.48 | 0.38 | 778.41 | 779.32 | 0.58 |
| threads-1 | 3b | 5 | 6,287.94 | 6,289.31 | 9.44 | 9,026.30 | 9,047.34 | 16.21 |
| threads-2 | 0.5b | 5 | 241.23 | 246.53 | 3.29 | 518.37 | 524.30 | 4.70 |
| threads-2 | 3b | 5 | 3,452.61 | 3,484.73 | 26.36 | 5,029.26 | 5,072.79 | 38.48 |
| threads-8 | 0.5b | 5 | 327.41 | 337.91 | 6.72 | 495.94 | 502.62 | 6.93 |
| threads-8 | 3b | 5 | 1,484.36 | 1,505.01 | 11.69 | 2,234.03 | 2,237.21 | 19.51 |
| context-2048 | 0.5b | 5 | 189.66 | 191.69 | 1.90 | 389.49 | 391.36 | 2.11 |
| context-2048 | 3b | 5 | 2,093.49 | 2,123.91 | 20.24 | 3,116.83 | 3,162.32 | 28.08 |
| context-8192 | 0.5b | 5 | 186.79 | 188.06 | 1.10 | 386.06 | 387.21 | 1.23 |
| context-8192 | 3b | 5 | 2,027.63 | 2,040.92 | 7.49 | 3,030.59 | 3,042.94 | 8.59 |
| concurrent-1 | 0.5b | 5 | 180.55 | 181.51 | 0.97 | 374.28 | 374.94 | 0.85 |
| concurrent-1 | 3b | 5 | 1,992.10 | 2,011.42 | 12.48 | 2,984.40 | 2,994.75 | 9.68 |
| concurrent-2 | 0.5b | 10 | 282.45 | 433.01 | 111.61 | 729.67 | 791.69 | 26.06 |
| concurrent-2 | 3b | 10 | 2,966.61 | 3,997.97 | 1,072.07 | 5,779.51 | 5,812.56 | 20.49 |
| concurrent-4 | 0.5b | 20 | 686.30 | 706.26 | 226.49 | 1,192.89 | 1,208.99 | 9.46 |
| concurrent-4 | 3b | 20 | 7,912.44 | 7,950.90 | 2,661.40 | 10,234.12 | 10,293.01 | 45.56 |
| prefix-fresh | 0.5b | 5 | 781.72 | 783.80 | 3.88 | 1,002.33 | 1,014.27 | 5.90 |
| prefix-fresh | 3b | 5 | 8,205.90 | 8,277.37 | 37.17 | 9,269.98 | 9,312.99 | 48.62 |
| prefix-reuse | 0.5b | 5 | 68.84 | 69.93 | 0.49 | 288.09 | 314.24 | 11.99 |
| prefix-reuse | 3b | 5 | 330.71 | 343.99 | 6.34 | 1,374.39 | 1,450.64 | 36.24 |

### Native medians and client throughput

| Case | Model | Prompt | Cached | Output | Prefill ms | Prefill tok/s | Decode ms | Decode tok/s | Aggregate tok/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.5b | 128.00 | 0.00 | 32.00 | 174.97 | 731.54 | 190.26 | 162.94 | 86.02 |
| baseline | 3b | 128.00 | 0.00 | 32.00 | 1,892.63 | 67.63 | 947.21 | 32.73 | 11.29 |
| prompt-512 | 0.5b | 512 | 0 | 32 | 761.16 | 672.65 | 216.66 | 143.08 | 32.28 |
| prompt-512 | 3b | 512 | 0 | 32 | 8,102.60 | 63.19 | 1,083.92 | 28.60 | 3.39 |
| prompt-1024 | 0.5b | 1024 | 0 | 32 | 1,987.22 | 515.29 | 237.94 | 130.29 | 14.16 |
| prompt-1024 | 3b | 1024 | 0 | 32 | 17,099.53 | 59.88 | 1,079.84 | 28.71 | 1.74 |
| prompt-2048 | 0.5b | 2048 | 0 | 32 | 5,783.31 | 354.12 | 282.89 | 109.58 | 5.21 |
| prompt-2048 | 3b | 2048 | 0 | 32 | 39,428.93 | 51.94 | 1,184.10 | 26.18 | 0.79 |
| output-128 | 0.5b | 128 | 0 | 128 | 175.91 | 727.62 | 798.19 | 159.11 | 129.54 |
| output-128 | 3b | 128 | 0 | 128 | 1,897.47 | 67.46 | 4,014.03 | 31.64 | 21.33 |
| output-256 | 0.5b | 128 | 0 | 244 | 173.57 | 737.45 | 1,578.67 | 153.93 | 138.50 |
| output-256 | 3b | 128 | 0 | 256 | 1,909.86 | 67.02 | 8,310.12 | 30.69 | 24.84 |
| threads-1 | 0.5b | 128 | 0 | 32 | 374.48 | 341.80 | 403.60 | 76.81 | 40.73 |
| threads-1 | 3b | 128 | 0 | 32 | 6,287.23 | 20.36 | 2,738.34 | 11.32 | 3.54 |
| threads-2 | 0.5b | 128 | 0 | 32 | 240.62 | 531.97 | 277.64 | 111.66 | 60.76 |
| threads-2 | 3b | 128 | 0 | 32 | 3,451.96 | 37.08 | 1,576.55 | 19.66 | 6.35 |
| threads-8 | 0.5b | 128 | 0 | 32 | 326.44 | 392.11 | 164.74 | 188.18 | 62.94 |
| threads-8 | 3b | 128 | 0 | 32 | 1,483.36 | 86.29 | 728.83 | 42.53 | 14.31 |
| context-2048 | 0.5b | 128 | 0 | 32 | 188.86 | 677.74 | 199.62 | 155.29 | 80.56 |
| context-2048 | 3b | 128 | 0 | 32 | 2,092.64 | 61.17 | 1,023.25 | 30.30 | 10.20 |
| context-8192 | 0.5b | 128 | 0 | 32 | 186.02 | 688.09 | 198.89 | 155.86 | 81.18 |
| context-8192 | 3b | 128 | 0 | 32 | 2,026.85 | 63.15 | 1,001.86 | 30.94 | 10.53 |
| concurrent-1 | 0.5b | 128 | 0 | 32 | 179.84 | 711.76 | 193.61 | 160.11 | 83.71 |
| concurrent-1 | 3b | 128 | 0 | 32 | 1,991.36 | 64.28 | 986.72 | 31.42 | 10.70 |
| concurrent-2 | 0.5b | 128.00 | 0.00 | 32.00 | 191.96 | 667.36 | 449.30 | 71.93 | 84.73 |
| concurrent-2 | 3b | 128.00 | 0.00 | 32.00 | 1,996.05 | 64.15 | 2,815.17 | 12.57 | 11.02 |
| concurrent-4 | 0.5b | 128.00 | 0.00 | 32.00 | 509.17 | 251.39 | 506.52 | 61.20 | 104.72 |
| concurrent-4 | 3b | 128.00 | 0.00 | 32.00 | 5,984.64 | 21.39 | 2,336.29 | 13.27 | 12.46 |
| prefix-fresh | 0.5b | 512 | 0 | 32 | 780.85 | 655.69 | 218.84 | 141.66 | 31.59 |
| prefix-fresh | 3b | 512 | 0 | 32 | 8,205.00 | 62.40 | 1,030.45 | 30.08 | 3.45 |
| prefix-reuse | 0.5b | 512 | 492 | 32 | 67.97 | 294.24 | 219.14 | 141.46 | 106.28 |
| prefix-reuse | 3b | 512 | 492 | 32 | 329.94 | 60.62 | 1,036.36 | 29.91 | 22.94 |

### Resources and reliability

| Case | Model | CPU % | Host % | Avg MiB | Peak MiB | Load ms | Failed | Timeouts | N | Error rate | Timeout rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.5b | 413.25 | 44.28 | 759.37 | 760.11 | 283.58 | 0 | 0 | 20 | 0.00 | 0.00 |
| baseline | 3b | 400.11 | 46.85 | 3,908.51 | 3,909.75 | 894.87 | 0 | 0 | 20 | 0.00 | 0.00 |
| prompt-512 | 0.5b | 419.25 | 50.87 | 769.62 | 769.92 | 287.13 | 0 | 0 | 5 | 0.00 | 0.00 |
| prompt-512 | 3b | 399.54 | 46.86 | 3,925.16 | 3,929.61 | 867.66 | 0 | 0 | 5 | 0.00 | 0.00 |
| prompt-1024 | 0.5b | 416.37 | 47.48 | 771.80 | 771.88 | 290.98 | 0 | 0 | 5 | 0.00 | 0.00 |
| prompt-1024 | 3b | 399.66 | 44.55 | 3,894.21 | 3,930.41 | 913.19 | 0 | 0 | 5 | 0.00 | 0.00 |
| prompt-2048 | 0.5b | 409.99 | 48.47 | 770.14 | 770.27 | 286.76 | 0 | 0 | 5 | 0.00 | 0.00 |
| prompt-2048 | 3b | 399.59 | 46.20 | 3,928.20 | 3,928.25 | 845.08 | 0 | 0 | 5 | 0.00 | 0.00 |
| output-128 | 0.5b | 404.53 | 45.31 | 758.36 | 758.64 | 288.04 | 0 | 0 | 5 | 0.00 | 0.00 |
| output-128 | 3b | 400.11 | 43.66 | 3,908.38 | 3,908.42 | 912.41 | 0 | 0 | 5 | 0.00 | 0.00 |
| output-256 | 0.5b | 402.76 | 44.95 | 759.16 | 759.61 | 289.96 | 0 | 0 | 5 | 0.00 | 0.00 |
| output-256 | 3b | 399.82 | 47.66 | 3,908.74 | 3,908.78 | 870.44 | 0 | 0 | 5 | 0.00 | 0.00 |
| threads-1 | 0.5b | 100.12 | 15.30 | 758.75 | 758.94 | 312.26 | 0 | 0 | 5 | 0.00 | 0.00 |
| threads-1 | 3b | 100.01 | 16.47 | 3,908.37 | 3,908.42 | 1,137.20 | 0 | 0 | 5 | 0.00 | 0.00 |
| threads-2 | 0.5b | 203.56 | 28.24 | 758.92 | 758.94 | 292.44 | 0 | 0 | 5 | 0.00 | 0.00 |
| threads-2 | 3b | 200.06 | 25.54 | 3,906.13 | 3,906.16 | 948.97 | 0 | 0 | 5 | 0.00 | 0.00 |
| threads-8 | 0.5b | 804.44 | 84.82 | 758.41 | 759.45 | 285.34 | 0 | 0 | 5 | 0.00 | 0.00 |
| threads-8 | 3b | 797.61 | 83.18 | 3,907.48 | 3,907.48 | 858.44 | 0 | 0 | 5 | 0.00 | 0.00 |
| context-2048 | 0.5b | 410.24 | 47.01 | 734.45 | 734.50 | 304.47 | 0 | 0 | 5 | 0.00 | 0.00 |
| context-2048 | 3b | 400.10 | 44.73 | 3,835.20 | 3,835.20 | 901.20 | 0 | 0 | 5 | 0.00 | 0.00 |
| context-8192 | 0.5b | 412.11 | 45.57 | 806.90 | 806.97 | 290.89 | 0 | 0 | 5 | 0.00 | 0.00 |
| context-8192 | 3b | 400.54 | 44.50 | 4,051.45 | 4,051.45 | 883.55 | 0 | 0 | 5 | 0.00 | 0.00 |
| concurrent-1 | 0.5b | 412.53 | 45.80 | 808.66 | 808.73 | 298.29 | 0 | 0 | 5 | 0.00 | 0.00 |
| concurrent-1 | 3b | 399.96 | 45.01 | 4,056.10 | 4,056.11 | 876.98 | 0 | 0 | 5 | 0.00 | 0.00 |
| concurrent-2 | 0.5b | 413.06 | 45.72 | 811.25 | 811.41 | 293.37 | 0 | 0 | 10 | 0.00 | 0.00 |
| concurrent-2 | 3b | 400.10 | 44.74 | 4,055.15 | 4,055.17 | 878.33 | 0 | 0 | 10 | 0.00 | 0.00 |
| concurrent-4 | 0.5b | 416.05 | 46.96 | 826.51 | 826.86 | 291.85 | 0 | 0 | 20 | 0.00 | 0.00 |
| concurrent-4 | 3b | 400.25 | 45.67 | 4,078.63 | 4,078.70 | 875.94 | 0 | 0 | 20 | 0.00 | 0.00 |
| prefix-fresh | 0.5b | 418.77 | 46.40 | 768.55 | 768.83 | 292.39 | 0 | 0 | 5 | 0.00 | 0.00 |
| prefix-fresh | 3b | 399.68 | 47.68 | 3,927.33 | 3,927.44 | 864.76 | 0 | 0 | 5 | 0.00 | 0.00 |
| prefix-reuse | 0.5b | 396.70 | 51.72 | 770.08 | 770.12 | 289.05 | 0 | 0 | 5 | 0.00 | 0.00 |
| prefix-reuse | 3b | 399.84 | 49.63 | 3,926.81 | 3,926.81 | 859.38 | 0 | 0 | 5 | 0.00 | 0.00 |

## Method and interpretation

- 20 primary steady waves across three launches per model. Each secondary case uses 5 steady waves. Each launch starts with a separate first wave and 1 warm-up wave(s).
- Matched cases alternate model order. Only one model is loaded at a time. Each uses the same rendered token budget, sampling seed 42, temperature 0, top-p 1, CPU only, batch 512 and microbatch 256. Check prompt_sha256 for identical normalized input and generation settings.
- Process-cold first requests follow llama.cpp initialization and its internal warm-up. Filesystem caches are uncontrolled. Model load uses native log timestamps between loading model and model loaded, including initialization. Startup also includes file verification, launching the server and polling for readiness.
- TTFT runs from gateway backend submission to first received token. Total ends at the terminal frame. Neither includes client rendering. Native prefill and decode use llama.cpp timings. The gateway also records first-to-last token observations.
- The concurrency block fixes four slots and 8,192 total context (2,048 per slot). Aggregate throughput is completed output tokens divided by summed wave wall time including client and gateway overhead. CPU is process-wide, 100% per logical CPU. Concurrent requests overlap and must not be summed.
- Average and peak RSS use one inference PID sampler per HTTP wave (25 ms target interval). Mean is weighted by sample count. Peaks between samples can be missed. The statistics cover inference, excluding model loading and the gateway.
- The fresh and reuse cases use matching 512-token prompts, changing a trailing identifier each wave. Fresh forces full evaluation. Reuse permits slot KV reuse. Read the native cached counts before interpreting improvements.
- Timing percentiles and SD use available successful observations. Error rate includes cancellations and timeouts. Null indicates unavailable data. Each phase has a separate row in comparison.csv. No long-run thermal controls were applied.

## Reproduction

Run from the repository root with the verified files and llama.cpp b11429.

~~~sh
python -m benchmarks.llm.compare --primary 20 --secondary 5 --warmups 1
~~~

- [Qwen/Qwen2.5-0.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) (apache-2.0) · revision `9217f5db79a29953eb74d5343926648285ec7e67` · SHA-256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`
- [Qwen/Qwen2.5-3B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/tree/7dabda4d13d513e3e842b20f0d435c732f172cbe) (qwen-research) · revision `7dabda4d13d513e3e842b20f0d435c732f172cbe` · SHA-256 `626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d`
