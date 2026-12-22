# Publication asset index

[Overview](contact-sheet.png) · [Methods, shortlist and limitations](README.md)

PDF links below have matching SVG and 600 dpi PNG files with the same stems. Bold text is the suggested caption for both placements unless specified. All n values refer to measured requests unless otherwise stated. The cohort keys below specify source paths, settings and sampling for each caption.

## Source key

Raw paths start at `benchmarks/results/llm/` in the research archive. Each deployed stem has `.jsonl` requests and `.csv` samples under `raw/`. [Windows](data/windows.csv) maps every block to its exact stem and includes medians and resource summaries. [Requests](data/requests.csv) holds timing components and counts. [Fixed settings](data/fixed.csv) splits sweeps by actual length. Blank timing fields in mixed-length window rows deliberately avoid averaging different settings. [Outcome cells](data/quality.csv) use full case identifiers. [Local summaries](data/local.csv) cover each local setting.

All LLM experiments use Qwen2.5 Instruct Q4_K_M, CPU-only llama.cpp `b11429-d81235049`. Deployed runs were sequential with one slot, cache disabled, temperature 0, top-p 1, seed 42 and 3 s spacing. Timeouts were 190 s for 0.5B and the 3B pilot, otherwise 300 s. No timeouts occurred. Dashboard means a benchmark client inside the dashboard container using the cross-agent gateway service. Browser rendering is outside that boundary.

| Key | Authoritative files and cohort |
|---|---|
| L | `20261217T114452Z-paired-5593c1d3/{run.json,waves.jsonl,requests.json,events.jsonl}`, Apple M5 macOS arm64. 0.5B and 3B, 36 launches. Baseline 4 threads, 4096 context, 1 slot, cache off, 128 in / 32 out. Three launches contribute 7+7+6 measured requests per model. Secondary settings have five waves each. |
| C | `datasance-v2/raw/edge05` and `edge3b`, plus `gw05` and `gw3b` for gateway-local. Same 128-token prompt, 32 actual output tokens, 1 thread, 1024 context. Two warm-ups and 20 measured per route/model. Dashboard is the default here. |
| S | `datasance-v2/raw/prompt05`, `prompt3b`, `output05`, `output3b`. Same settings as C. One warm-up per sweep and five requests per added length. Separate `pilot05b` and `pilot3b` use 50/32 and two warm-ups plus five measured. |
| I | All six industrial blocks. Each has one warm-up and 24 distinct cases via dashboard, 17 replay snapshot, two masked and five synthetic. Same questions, contexts and rubrics from `industrial-v2.json`. Original 0.5B and 3B in `datasance-industrial-v2/raw/industrial{05,3b}` use 1 thread, 1024 context and strict/semantic caps of 32/96. |
| P | Four of I. `datasance-industrial-relaxed/raw/industrial{3b,7b}` and `datasance-industrial-grounded/raw/industrial{3b,7b}`. Relaxed generic and industrial instructions respectively, both 2 threads, 2048 context and 64/256 caps. No 7B C block. |
| R | The corresponding sampler CSVs and `resource-summary.json` for C, S and I. Values recalculated with [window validation](../../../benchmarks/llm/datasance.py). Use verified complete captures only. |
| Q | I with `review.json` matched to the responses. Strict checks use [remote.quality](../../../benchmarks/llm/remote.py). Original semantic outcomes come from hash-bound [evaluation.SEMANTIC](../../../benchmarks/llm/evaluation.py). P uses each folder’s final `semantic.json` joined by request ID. Human confirmation remains outstanding. |
| F | [RUL notebook](../../../rul_prediction_random_forest.ipynb), zero-based cells 47–50 and 54–57. Saved training and export checks only. |

## Figures

### 01 · Mean client latency by runtime phase

[Report](figures/report/01-latency.pdf) · [Poster](figures/poster/01-latency.pdf) · [Data](data/fixed.csv)

**Backend prompt processing accounted for most of the mean response time on both controlled models.** C, dashboard, n = 20 each. Mean prefill + decode + remaining time was 2.539 + 1.655 + 0.096 s for 0.5B and 10.628 + 5.535 + 0.101 s for 3B. Components use matched per-request times and add before rounding. The residual includes software and transport. TTFT overlaps prefill.

### 02 · Inference and token processing

[Report](figures/report/02-processing.pdf) · [Poster](figures/poster/02-processing.pdf) · [Data](data/windows.csv)

**On the same 128/32 workload, median decode time per step increased from 53.35 ms on 0.5B to 178.39 ms on 3B.** C dashboard, n = 20 each. The poster focuses on prefill, decode and step time. Report panel B adds I, n = 24 each, with varying answer lengths. Rate and time bars use request medians on separate zero-based column scales. A step excludes the initial token from prompt logits.

### 03 · CPU cost and memory

[Report](figures/report/03-resources.pdf) · [Poster](figures/poster/03-resources.pdf) · [Data](data/windows.csv)

**Both controlled models occupied roughly one logical core, yet 3B accumulated 16.18 CPU seconds per request against 4.21 for 0.5B.** C dashboard and I with R, 20 or 24 measured per row. Active CPU is duration-weighted, cost is bracketed CPU time per request or output token, and memory is sampled peak MiB. The latter two protocols used two threads. RSS and cgroup charges are separate scopes. Token cost includes prefill and varies with response length.

### 04 · Token sensitivity

[Report](figures/report/04-scaling.pdf) · [Poster](figures/poster/04-scaling.pdf) · [Data](data/fixed.csv)

**Increasing input length delayed the first token, while increasing output length extended total response time.** C dashboard and S, 20 at the shared baseline and five per added setting per model. Points are medians. From 128 to 768 input tokens, TTFT rose from 2.54 to 15.69 s and 10.63 to 65.59 s. With 128 input tokens, 32 to 128 outputs raised client time to 9.51 and 33.57 s. The report adds decode by input and TTFT by output. Connecting lines imply no extrapolation.

### 05 · Distributed timing

[Report](figures/report/05-routes.pdf) · [Poster](figures/poster/05-routes.pdf) · [Data](data/requests.csv)

**Dashboard-route median client times were 1.03% and 0.25% above gateway-local medians for 0.5B and 3B.** C, all four blocks, n = 20 per row. Differences use unrounded client medians. Compute C−G and G−B per request before taking medians. Backend time B is shown separately. The report shows individual client-gap samples in row order, circles for gateway and squares for dashboard. Routes ran separately. Neither gap identifies transport alone.

### 06 · Strict and semantic outcomes

[Report](figures/report/06-quality.pdf) · [Poster](figures/poster/06-quality.pdf) · [Data](data/quality.csv)

**Relaxed 7B matched every strict target but received two AI-assisted passes on the nine semantic cases.** I and Q, six configurations × 15 automatic and nine rubric cases. Filled tiles count hits. Semantic segments count Pass, Review and Fail with zero counts omitted. No configuration exceeded four passes. Caps, threads and context changed from original to relaxed. Single answers limit generalization.

### 07 · Per-question outcomes

[Report](figures/report/07-question-matrix.pdf) · [Data](data/quality.csv)

**All six configurations matched the supplied RUL and four telemetry readings. None passed the joint-trend, handover or next-check rubric.** I and Q, 144 answers. Rows 01–15 are strict and 16–24 are AI-assisted. Twelve measured completions reached their caps. Asterisks mark those stops independently of grades. Short labels retain the case order in the CSV. This detailed matrix is reserved for the report.

### 08 · Domain-specific instructions

[Report](figures/report/08-instructions.pdf) · [Poster](figures/poster/08-instructions.pdf) · [Data](data/windows.csv) · [Outcomes](data/quality.csv)

**Industrial instructions added 207 input tokens per case and reduced strict hits by five on both models. Semantic passes held at four on 3B and rose from two to four on 7B.** P, Q and R, 24 matched cases per setting. Compare counts, token and timing medians, CPU seconds per request and peak RSS. Row scales are shared across models. Completion lengths changed too. Instructions were designed after seeing these failures, so this is a development comparison.

### 09 · Quality and computational cost

[Report](figures/report/09-quality-cost.pdf) · [Poster](figures/poster/09-quality-cost.pdf) · [Data](data/windows.csv) · [Outcomes](data/quality.csv)

**Relaxed 3B and industrial 7B each received four semantic passes, at 10.89 and 52.87 s median latency respectively.** I, Q and R, 24 questions per point. The poster compares strict hits and provisional passes separately against client medians. The report adds mean CPU seconds per request, 25.58 versus 118.71 for this pair. Unresolved reviews are omitted from the pass numerator. Each point represents a configuration, with differing lengths and settings.

### 10 · Local threads and concurrency

[Report](figures/report/10-local.pdf) · [Data](data/local.csv)

**On Apple M5, four concurrent clients raised aggregate 0.5B throughput from 83.7 to 104.7 tokens/s while median backend time rose from 0.37 to 1.19 s.** L. Thread sweep at 1, 2, 4 and 8 threads uses 20 baseline and five other requests per setting. Concurrency uses 4 threads, 4 slots sharing 8192 tokens, five waves of 1, 2 or 4 requests. Individual time and decode are medians. Aggregate rate divides total output by summed wave durations. Peak RSS uses 25 ms sampling. Local and edge conditions differ.

### 11 · Process CPU timeline

[Report](figures/report/11-activity.pdf) · [Data](data/trace.csv)

**The 3B workload held one core active for longer per response than 0.5B under identical pacing.** C dashboard and R. Two warm-ups and 20 measured in each trace. Counter differences over approximately 500 ms intervals, shown as steps. Guarded warm-up, measured and idle intervals are shaded. White includes boundary samples and pauses. The panels use independent elapsed axes. 100% denotes one logical core, with tick granularity allowing brief overshoot.

## Tables

### T1 · Configurations

[Report](tables/report/t1-settings.pdf) · [Data](data/t1-settings.csv)

**The controlled comparison covers 0.5B and 3B. The 7B runs answer industrial questions under expanded settings.** L, C, S and I, 514 steady requests across 32 local settings and 16 deployed blocks. Counts sum retained measurements once. Ranges describe tested combinations only. Cache reuse is limited to the local prefix test.

### T2 · Controlled performance

[Report](tables/report/t2-controlled.pdf) · [Data](data/t2-controlled.csv)

**With identical inputs and outputs, 3B took 3.79 times the median dashboard client time of 0.5B.** C, four blocks of 20. Medians and nearest-rank p95, per-request runtime rates. A 20-request p95 is sensitive to individual observations.

### T3 · Industrial comparison

[Report](tables/report/t3-industrial.pdf) · [Poster](tables/poster/t3-industrial.pdf) · [Data](data/t3-industrial.csv) · [Poster CSV](data/t3-industrial-poster.csv)

**Relaxed 7B led strict extraction at 15/15 and required 52.89 CPU seconds per request. Relaxed 3B hit 12/15 at 25.58 CPU seconds.** I, Q and R, 24 per row. Counts, request medians, mean CPU cost and independently sampled peaks. The poster retains client time, CPU work and RSS alongside the scores. Interpret outcome counts separately. Larger settings changed multiple factors.

### T4 · Paired prompt changes

[Report](tables/report/t4-prompt.pdf) · [Data](data/t4-prompt.csv)

**Median TTFT increased by 11.17 s for 3B and 25.85 s for 7B when the industrial prompt was applied.** P, Q and R, 24 matched cases per block. Signed changes subtract the relaxed aggregate from the industrial aggregate before rounding. Timing and token medians, counts, mean CPU cost and sampled maxima. These are differences of summaries on a development set.

### T5 · Deployment coverage

[Report](tables/report/t5-coverage.pdf) · [Data](data/t5-coverage.csv)

**All 16 retained edge captures passed the resource checks. No sampled OOM or OOM-kill counter increased.** R, 17,189 samples including margins and warm-ups, 284 steady requests. Counts sum within block pairs. CPU percentages are weighted within each model’s active intervals. Reported architecture is from gateway metadata. Physical host RAM, server CPU SKU and parent limits remain unknown.

### T6 · RUL prediction and ONNX export

[Report](tables/report/t6-predictor.pdf) · [Poster](tables/poster/t6-predictor.pdf) · [Data](data/t6-predictor.csv) · [Poster CSV](data/t6-predictor-poster.csv)

**The 20-tree forest achieved MAE 10.96 h and R² 0.9830 on a random test split. The maximum absolute ONNX export difference was 0.000146 h.** F, 853,548 historical rows and 42 features, 30% random row split (seed 42, inferred n = 256,065), forest seed 13. Agreement compares the first 10,000 test rows in float32 CPU ONNX Runtime against scikit-learn. Accuracy uses targets. Parity uses the original model. The split does not establish future-time accuracy. See [saved values](data/predictor.json).

### T7 · Local prefix caching

[Report](tables/report/t7-cache.pdf) · [Data](data/t7-cache.csv)

**Median local TTFT for 3B fell from 8,206 to 331 ms with 492 median reused tokens.** L, 512 in / 32 out, 4 threads, 4096 context, one slot, five requests per setting. Medians and peak RSS. This favorable shared-prefix probe concerns local execution only.

### T8 · Local capacity and length

[Report](tables/report/t8-local-lengths.pdf) · [Data](data/t8-local-lengths.csv)

**At fixed short input, increasing context capacity raised sampled peak memory. Processing more input at fixed capacity also lengthened TTFT.** L, sequential with four threads. Twenty baseline and five requests per other row. Medians except peaks. At the 256-token cap, the 0.5B median was 244 actual tokens. The longest output rows therefore have different generated lengths.
