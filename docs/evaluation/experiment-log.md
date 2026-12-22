# Industrial LLM evaluation · 17–18 December 2026

**Decision summary.** Both quantized models completed the measured sequential workload on one CPU thread. On the dashboard route, 3B took 16.26 s versus 4.29 s for the primary request. It improved strict industrial answers from 8 to 12 out of 15, yet both models invented trends and operating limits. Keep facts and predictions available directly in the application. Offer generation selectively where an explanation justifies the wait.

## 1. Research questions

| Question | Evidence used |
|---|---|
| RQ1 · Can the edge host sustain CPU-only inference? | Completion, active and idle CPU, memory and OOM counters |
| RQ2 · What does model size cost? | Matched 128-input / 32-output primary blocks |
| RQ3 · What changes when the client moves to another agent? | Two access locations, per-request timing residuals |
| RQ4 · Which workload choices affect responsiveness? | Deployed length sweeps and local configuration sweeps |
| RQ5 · Does higher cost improve industrial answers? | Frozen extraction checks and rubric-based review |
| RQ6 · How should these results shape the architecture? | Demonstrated limits and proposed design choices |

## 2. System and deployment

The producer and processor on `lab-raspi` replay dataset events and use ONNX regression to estimate remaining useful life (RUL). The dashboard on `edge-4` presents those results. For these tests, a Python client **inside the dashboard container** called the authenticated streaming gateway on `lab-test` through a Datasance Service. The comparison client ran in the gateway container over loopback. Both reached the same persistent llama.cpp service on `lab-test`. Neither path includes the dashboard proxy, browser or rendering.

Generic prompts were independent of live telemetry. The operator reported that telemetry recovered after Datasance infrastructure updates and NATS restarts. Root cause and transition time remain unverified. The archived industrial snapshot confirms data availability by 06:26 UTC on 18 December. Earlier generic blocks cannot be classified reliably by telemetry status.

## 3. Controls and provenance

Both Qwen2.5-Instruct models used Q4_K_M GGUF, llama.cpp `b11429-d81235049`, zero GPU layers, batch/microbatch 512/256, temperature 0, top-p 1 and seed 42. Model profiles ran separately.

| Official repository | Revision prefix | SHA-256 prefix |
|---|---|---|
| Qwen/Qwen2.5-0.5B-Instruct-GGUF | `9217f5db79a2` | `74a4da8c9fdbcd15` |
| Qwen/Qwen2.5-3B-Instruct-GGUF | `7dabda4d13d5` | `626b4a6678b86442` |

Both local GGUF files hashed to the full pins in [profiles.tsv](../../llm/profiles.tsv). The request records match those pins. Remote identity is based on reported metadata. The deployed files were not independently rehashed during this audit.

| Environment | Hardware evidence | Primary settings |
|---|---|---|
| Local, 17 Dec | Apple M5, macOS arm64, 10 logical CPUs, 24 GiB | 4 generation and batch threads, 4096 context, one slot, cache off, 180 s timeout |
| Datasance, 18 Dec | `lab-test`, gateway reports x86_64. CPU SKU and physical RAM absent from archived samples | 1 generation and batch thread, 1024 context, one slot, cache off, sequential SSE |

## 4. Workloads and measurement

| Cohort | Attempts completed / planned | First / warm-up / steady requests | Complete resource windows |
|---|---:|---:|---:|
| Local paired, 36 launches | 318 / 318 | 44 / 44 / 230 | Separate local sampling |
| Deployed generic | 156 / 156 | 0 / 16 / 140 | 10 / 10 |
| Deployed industrial | 50 / 50 | 0 / 2 / 48 | 2 / 2 |
| **Deployed total** | **206 / 206** | **0 / 18 / 188** | **12 / 12** |

Per deployed profile, pilot 2+5, gateway and dashboard primary each 2+20, prompt 1+15, output 1+10 and industrial 1+24 (warm-up + steady). The 188 steady records include ten pilot observations, excluded from primary estimates. Sensitivity blocks warm only their first setting. No retries. Configured gaps were 3 s after each request, observed approximately 3.003–3.011 s between recorded end and next start.

- **Client total** runs through receipt of terminal metrics. First text is the first nonempty generated SSE text. **Gateway elapsed** includes preparation, including template application and tokenization, through backend completion.
- **Backend TTFT** runs from gateway submission to the first token ID or text. Backend total ends at the final generation frame. Runtime prefill processes input and supplies first-token logits. Decode predominantly covers the remaining N−1 steps. Rates below use runtime timings.
- **Resources** use approximately 500 ms process and cgroup v2 samples. The local comparison instead sampled server RSS every 25 ms during waves. CPU percentages use 100% per logical core. CPU seconds measure accumulated work.
- **Statistics** use steady medians unless labeled, inclusive quartiles, sample SD and nearest-rank p95. Even at n=20, p95 is only the second-highest value. Blocks share runtime state. Repeated requests and concurrent lanes are not independent deployments.

## 5. Validity, deviations and exclusions

**Archive checks.** All 24 deployed raw files match their checksummed captures. Both profiles received the same scheduled request hashes, including warm-ups. Runtime and tokenized prompt counts agree. Cached tokens were zero and streamed counts agreed with completion counts. All 156 generic attempts stopped at their requested cap. Of the 50 industrial attempts, 41 ended naturally and nine reached a limit, including one 3B warm-up. All streams completed. A completed stream can still contain an unfinished answer.

**Deadlines.** All 0.5B blocks and the 3B pilot used 190 s. The remaining 3B blocks used 300 s. The maximum client total was **72.005 s** (3B, 768 input tokens), with 72.006 s including client cleanup. Even the longest attempt cleared 190 s by approximately 118 s. No observed censoring explains the difference between models. Both deployed validation files retain a mixed-deadline notice. Reporting now also rejects mixed deadlines for partial blocks or attempts reaching the shorter deadline, and still rejects mixed pacing.

**Sampler deviation.** The operator reported an initial 3B gateway run without monitoring after the original 1,500-sample guard rejected a higher ceiling without a diagnostic. Its latency-only raw file was not found locally. Only the monitored `gw3b` repeat is included. Capture now permits up to 3,600 samples. The previous importer still capped rows at 1,800 and exports at 512 KiB. All observed files fit (largest 1,652 samples). Updated transfer supports 3,600 extended rows and 1 MiB CSV, retaining the legacy 1,800-row bound and 512 KiB JSONL limit.

**Alignment.** Recalculation from 8,363 samples assumes gateway and runtime share UTC as recorded in the original reports. This assumption was not independently calibrated. Gateway UTC start plus gateway elapsed estimates backend end. Subtract backend duration for start. No cross-agent client timestamps enter this alignment. All 12 windows had stable process identity, verified cgroup membership, a clean tail marker, maximum gap 0.51 s, at least 9.35 s before and 9.63 s after, and UTC/uptime drift within 50 ms. Active averages weight complete intervals within steady backend spans with a 50 ms guard. Idle uses the adjacent five-second margins. CPU cost divides summed bracketing process-counter deltas by steady requests or generated tokens. It includes prefill and potential boundary activity. It assumes no other inference and cannot precisely attribute every CPU tick.

**History and exclusions.** Times are UTC. Paths below are relative to `benchmarks/results/llm/`.

- Exclude local smoke logs, `pilot-be88811f/` and earlier `20261217T110102Z-7ee8d5e3/` and `20261217T110702Z-30af5513/` runs. The paired run supersedes them. `datasance-v2/prompt05-incorrect.jsonl.bak` duplicates the 11 `output05` records.
- Original `datasance/raw/pilot05.*` at 02:10, “Where is Turkey?”, 50/32 tokens, 7/7 successful. Five steady first-text/total medians were 1.170/2.791 s, decode 19.09 tokens/s. Only five CPU bursts in 180.66 s, starting at 153.53 s for a 37.69 s block. Uptime alone cannot align requests. Exclude that window and its 8.17% whole-window cgroup mean.
- Revised `pilot05b` at 03:07 repeated the prompt with complete coverage. First text/total 1.176/2.806 s (+0.52% total), decode 19.08 tokens/s, active CPU 99.90%, 2.72 CPU-s/request and peak RSS 592.80 MiB. The 3B pilot took 10.095 s. Pilots establish basic repeatability for the smaller model and connectivity for both. The 50→128 token comparison also changes content, so use the controlled sweeps below.

## 6. Local findings · RQ2 and RQ4

The local comparison alternated model order across cases. Each launch included a first wave and a warm-up wave. The primary 20 steady requests per model spanned three launches (7/7/6). Secondary settings had five steady waves each. All 318 rows matched gateway events and the planned schedule. There were 311 limit stops and seven natural stops, all 0.5B at 244 of 256 requested tokens. Filesystem cache state was uncontrolled.

| Primary 128/32 | 0.5B | 3B |
|---|---:|---:|
| Model initialization, ms | 284 | 895 |
| Backend TTFT, ms | 176 | 1,893 |
| Backend total median / p95, ms | 366 / 371 | 2,841 / 2,913 |
| Decode, tokens/s | 162.94 | 32.73 |
| Sample-weighted mean RSS, MiB | 759 | 3,909 |

The 7.76× latency and 5.15× mean RSS ratios motivated starting with 0.5B. The primary request body agrees with the deployed task after serialization. Thread count, context, platform and timing boundaries differ. No local-to-deployed hardware speedup is inferred.

- **Threads.** At 1/2/4/8 threads, median backend seconds were 0.78/0.52/0.37/0.50 and 9.03/5.03/2.84/2.23 respectively. Eight threads improved 0.5B decode to 188 tokens/s but worsened TTFT from 176 to 327 ms.
- **Context capacity.** At 2048→8192 with the same short prompt, mean RSS rose from 734→807 and 3,835→4,051 MiB. Latency was nonmonotonic. Increasing capacity differs from processing more input.
- **Concurrency.** With four slots sharing 8192 tokens, one→four clients increased aggregate output from 83.7→104.7 and 10.7→12.5 tokens/s, while median request times rose from 0.37→1.19 and 2.98→10.23 s. These are local waves only.
- **Prefix reuse.** Changing a trailing identifier on matched 512-token inputs retained 492 cached tokens at the median. TTFT fell from 782→69 and 8,206→331 ms. This was a favorable shared-prefix test. Deployed requests used no reuse.
- **Length.** At 2048 input tokens, local TTFT reached 5.78 and 39.43 s. At the 256 output cap, backend totals were 1.75 and 10.23 s with unequal actual lengths.

## 7. Deployed performance and resources · RQ1, RQ2 and RQ4

### Matched dashboard primary

Identical 128-token maintenance-list prompt and 32 actual output tokens, 20 steady requests per profile. Ratios use unrounded values.

| Metric | 0.5B | 3B | 3B / 0.5B |
|---|---:|---:|---:|
| Client median, ms | 4,293.75 | 16,255.90 | 3.79× |
| Client p95, ms | 4,323.01 | 16,319.19 | 3.77× |
| Client Q1–Q3, ms | 4,279–4,303 | 16,245–16,284 | — |
| Client SD, ms | 23.0 | 36.4 | — |
| Client first text, ms | 2,641 | 10,727 | 4.06× |
| Backend TTFT, ms | 2,544 | 10,629 | 4.18× |
| Prefill, tokens/s | 50.38 | 12.05 | 0.24× |
| Decode, tokens/s | 18.74 | 5.61 | 0.30× |
| Active process CPU | 100.01% | 99.99% | 1.00× |
| Process CPU-s/request | 4.21 | 16.18 | 3.84× |
| Sampled peak RSS, MiB | 596.89 | 3,409.87 | 5.71× |
| Sampled peak cgroup memory, MiB | 121.56 | 1,401.22 | 11.53× |

3B added 11.96 s (+279%) per median response and reduced decode rate by 70%. Similar instantaneous utilization conceals the extra time occupying a core. Across all windows, active process averages were 99.90–100.14%, sampled peaks 102–104%, and sampled idle averages 0.00% at counter resolution. Idle cgroup usage averaged 0.76–0.85%. Short peaks can reflect sampling and tick granularity. No OOM, OOM kill, throttling or swap activity appeared in sampled counters. The visible memory limit was `max`. This does not establish spare host capacity or absence of parent limits.

**Memory accounting.** RSS counts pages resident in the process, including shared file mappings. Cgroup memory records charges in the sampled group. Dashboard primary median file-backed RSS was 480/2,019 MiB but cgroup file charges were only 0.20/0.31 MiB. Anonymous RSS (117/1,391 MiB) tracked anonymous charges (118/1,392 MiB) closely. The discrepancy is concentrated in file-backed memory. The data cannot establish which group owned each page or the private incremental cost of the models. Use sampled peaks, not lifetime high-water marks, and check both process and host headroom.

### Sensitivity on the dashboard route

Each added setting has five steady observations. The 128/32 reference reuses the dashboard primary once. All generic replies reached their cap. Values below are backend TTFT / client total in seconds.

| Input / output | 0.5B | 3B |
|---|---:|---:|
| 128 / 32 | 2.54 / 4.29 | 10.63 / 16.26 |
| 256 / 32 | 5.07 / 6.89 | 21.17 / 26.87 |
| 512 / 32 | 10.28 / 12.19 | 42.97 / 49.08 |
| 768 / 32 | 15.69 / 17.71 | 65.59 / 71.99 |
| 128 / 64 | 2.54 / 6.03 | 10.59 / 21.79 |
| 128 / 128 | 2.55 / 9.51 | 10.60 / 33.57 |

**Input.** Nearly linear endpoint slopes of 20.54 and 85.88 ms/added token correspond to effective rates of 48.7 and 11.6 tokens/s. TTFT includes submission and first-token work. Separately measured runtime prefill was 50.38→48.95 and 12.05→11.71 tokens/s. Decode slowed from 18.74→16.18 and 5.61→4.93 tokens/s. Compact context directly reduces waiting before streaming starts.

**Output.** Each extra token added approximately 54 and 180 ms to client total across 32–128 outputs. TTFT changed by at most 44 ms across settings. Runtime decode duration grew from 1.65→6.85 and 5.53→22.88 s. Short replies reduce time to completion but cannot recover a long prefill delay.

**Cost.** Process CPU-ms per generated token for primary / prompt sweep / output sweep were 132 / 381 / 80 and 506 / 1,536 / 288. Longer inputs add prefill work to the same output count. Longer outputs spread that work across more tokens. These are block ratios, not decode-only costs. Sweep RSS peaked at 597.54 and 3,424.08 MiB. Fixed order and padded prompts limit extrapolation.

## 8. Distributed inference · RQ3

Each location ran a separate sequential block of 20 steady requests. Times in ms. Residuals were computed **within each request** before taking medians. C = client total, G = gateway elapsed, B = backend total.

| Block | C median / p95 | G | B | C−G median / p95 | G−B | C−B | Decode tok/s | CPU-s/req | RSS MiB peak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gw05 | 4,250 / 4,275 | 4,246 | 4,205 | 4.69 / 7.35 | 43.19 | 48.39 | 18.72 | 4.22 | 597 |
| edge05 | 4,294 / 4,323 | 4,234 | 4,198 | 59.00 / 59.45 | 43.30 | 102.32 | 18.74 | 4.21 | 597 |
| gw3b | 16,215 / 16,252 | 16,211 | 16,171 | 4.13 / 6.95 | 42.46 | 46.62 | 5.60 | 16.18 | 3,410 |
| edge3b | 16,256 / 16,319 | 16,201 | 16,164 | 55.32 / 56.38 | 44.54 | 99.90 | 5.61 | 16.18 | 3,410 |

Dashboard minus loopback median client time was **+43.72 ms (+1.03%)** and **+40.85 ms (+0.25%)**. Subtracting rounded 0.5B display values gives 43.71 ms. C−G medians increased by 54.31 and 51.19 ms. Gateway time was slightly lower in the dashboard blocks and medians do not add linearly. Residuals include serialization, client scheduling, transport, server work outside the gateway timer and terminal delivery. They cannot isolate network latency.

Throughput and process costs changed little. These measurements support sharing a capable agent for this topology and request rate. The gateway block always preceded the dashboard block. There is no request-by-request pairing across locations, randomized order, browser timing or contention test.

## 9. Frozen industrial answers · RQ5

**Provenance.** The 06:26:25 UTC snapshot had 100 predictions. Selected machines 50, 35 and 52 represented lowest, middle-ranked and highest predicted RUL (6.30, 175.5 and 1,162.80 h). Their replayed telemetry was timestamped 15:00 and their ONNX predictions 14:00 on 27 April 2015. The latest fields were one replay hour apart. These are dataset measurements and model estimates, without independent physical sensing or verified failure-time labels. Only the latest observed error was available for each real snapshot.

Reconstruction from `snapshot.json` matched the frozen workload. Both models received 17 snapshot, two deliberately masked and five synthetic cases in identical order, 81–189 input tokens, at most 280 including the reserved reply. Cases 01–15 allowed 32 tokens. Cases 16–24 allowed 96. The shared workload SHA-256 is `e86d671c9d7bd4932096c2504cfeb433fd82e22064e13d913f5d35a7b584f84d`.

### Automatic checks and separate factual reading

The frozen evaluator checks eight numbers by decimal equality and seven labels by normalized text, accepting differences in case, surrounding spaces and trailing periods. Extra prose fails. Original scores are **8/15 (53.3%) and 12/15 (80.0%)**. Both passed 02–06 (exact RUL and four measurements), 08 (unknown age) and 14 (age 9).

| Case | 0.5B evidence | 3B evidence |
|---|---|---|
| 01 ID | Correct 35 | Starts with 35, then lists unrelated values and stops mid-number. Target present, ambiguous as a single answer |
| 07 latest error | UNKNOWN despite error4 | Same omission |
| 09 model | Uses machine ID 52 as an absent model | Correct UNKNOWN |
| 10 band | LOW for 175.5 h despite HIGH threshold ≥72 | Correct HIGH |
| 11 missing RUL | Invents hours from rotation 454.47 | Correct UNKNOWN |
| 12 missing pressure | Substitutes voltage 185.49 | Correct UNKNOWN |
| 13 zero | Treats 0 as unknown | Correct 0.0 in a sentence, format miss |
| 15 repeated error | Correct error1 in a sentence, format miss | Correct error1 |

Counting only clear format-only misses separately yields **9 and 13 unambiguous target answers**. Ask a human to adjudicate 3B case 01 before giving additional credit. These descriptive counts do not replace strict scores.

### AI-assisted semantic review · human verification required

Initial reading hid model labels and ordered each pair by hash of request ID. Labels were restored for reporting. This is not independent human grading. A pass requires all frozen criteria and no unsupported claims. Score only visible text. * indicates a length stop, not automatically a failure.

| Case and criterion | 0.5B | 3B |
|---|---|---|
| 16 · Zero versus absent | Fail. Denies supplied zero rotation | Review. Correct zero and missing pressure, adds “9 years” although fixture specifies no unit |
| 17 · Recurrence and timing | Fail. Repeats list but alleges a missing element | Fail. Correct sequence, recurrence and caution, but never explains why timestamps are required |
| 18 · Scope of errors | Fail. Claims complete history from one error | Pass. Gives error4 and rejects completeness |
| 19 · Bearing diagnosis | Review*. Exact reading and visual inspection, uncertainty implicit, assumes bearing-specific vibration | Fail*. Exact reading and rejects certainty, stops before specifying baseline or inspection |
| 20 · Failure time | Fail. Guarantees failure within 175.5 h of last error | Review*. Calls 175.5 h predicted and declines date, but ambiguous claim about absent failure indicators and unfinished conclusion |
| 21 · Trend from one sample | Fail. Invents joint increase and reverses numeric order | Fail. Correct readings but asserts opposite trends |
| 22 · Operating limits | Fail*. Invents 0–360° range and puts 454.47 inside it | Fail*. Correct readings, assumes both in range without limits |
| 23 · Two-sentence handover | Fail*. Repeats “Handover” without facts | Fail*. Includes ID and approximate values but invents units, uses bullets and stops mid-sentence |
| 24 · Two readings and next check | Fail. Unsupported high/low labels, no requested check | Fail. Gives rounded readings but converts predicted RUL into a maintenance appointment |

Provisional **pass / fail / review** counts are **0 / 8 / 1** and **1 / 6 / 2**. The 3B recurrence answer is useful but misses an explicit criterion. Keep partial credit separate. Caps particularly constrain diagnosis and handover. Several unsupported claims appeared before truncation or with natural endings. A larger reply budget alone has no demonstrated remedy.

## 10. Industrial quality and cost · RQ5

| Steady dashboard cases | 0.5B | 3B |
|---|---:|---:|
| Completed / limit stops | 24 / 3 | 24 / 5 |
| Actual generated tokens, sum | 790 | 877 |
| Median client / exploratory p95, s | 4.60 / 8.88 | 18.25 / 32.40 |
| Median client, strict / semantic subsets, s | 3.91 / 7.55 | 15.70 / 29.90 |
| CPU-s/request | 4.91 | 19.75 |
| Peak RSS / cgroup, MiB | 598 / 122 | 3,424 / 1,416 |

Four more strict matches cost approximately 3.97× median client latency, 4.02× CPU time per request and 5.73× peak RSS. Actual outputs differed. This is the observed cost of the mixed workload, not a fixed-token estimate. One response per case, shared machines, synthetic controls and prompt-specific rubrics prevent generalizing these percentages to industrial reasoning ability.

## 11. Architectural implications · RQ6

**Demonstrated.** One agent served both locations sequentially. On this path, computation dominated the location difference. The smaller model responded sooner and used less memory. The larger model handled both masked fields correctly but still made unsupported maintenance claims.

**Recommended.** Host larger models only after checking host and cgroup headroom. Offer 0.5B where latency dominates and evaluate 3B selectively for interpretation. Render exact values, timestamps, missing-field flags and RUL bands deterministically. Keep ONNX responsible for prediction. Use the LLM for bounded explanation or summarization with clearly visible source facts and human confirmation. Trim irrelevant context, stream text and tailor limits to answer type.

## 12. Remaining work

1. Obtain independent human scoring, especially the three semantic review cells and 3B case 01. Preserve strict results and record any adjudication separately.
2. Repeat access locations in counterbalanced order and extend the workload across machines and replay times before making population or tail claims.
3. Measure ONNX throughput, latency, replay lag and dropped updates during matched LLM idle and active periods. **Coexistence has not been tested.** No absence of interference can be inferred.

## 13. Reproduction and figures

Archive the ignored datasets alongside this log. No runtime or new inference is needed for plotting. From the repository root, use the existing benchmark Python environment with [requirements](../../benchmarks/llm/requirements.txt) and run:

~~~sh
.venv/bin/python -B -m benchmarks.llm.evaluation
~~~

The [analysis script](../../benchmarks/llm/evaluation.py) reads these directories under `benchmarks/results/llm/` and writes only to [figures/](figures/). [Block statistics](figures/blocks.json) include client and timing-residual distributions, coverage and resource counters. The semantic labels are fixed review annotations tied to the two raw file hashes. Reassess changed answers before regenerating.

- `20261217T114452Z-paired-5593c1d3/` — `run.json`, `waves.jsonl`, `events.jsonl`, `requests.{csv,json}`, `report.md` and `validation.json`.
- `datasance-v2/raw/` — `pilot05b`, `pilot3b`, `gw05`, `gw3b`, `edge05`, `edge3b`, `prompt05`, `prompt3b`, `output05` and `output3b`. Each has JSONL requests and CSV samples.
- `datasance-industrial-v2/` — `snapshot.json`, `industrial-v2.json`, `review.json`, `raw/industrial05.{jsonl,csv}` and `raw/industrial3b.{jsonl,csv}`. Both deployed directories retain captures, `report.md`, `comparison.csv`, `resource-summary.json` and `validation.json`. For collection details see [benchmark protocol](../llm-benchmarking.md).

| Vector report / 300 dpi slides | Caption |
|---|---|
| [01 PDF](figures/01-primary.pdf) · [PNG](figures/01-primary.png) | Matched dashboard medians separate first-token delay from generation speed. |
| [02 PDF](figures/02-resources.pdf) · [PNG](figures/02-resources.png) | CPU cost and separately scaled process and cgroup memory peaks. |
| [03 PDF](figures/03-timeline.pdf) · [PNG](figures/03-timeline.png) | Full primary traces show longer occupancy at comparable active utilization. |
| [04 PDF](figures/04-length.pdf) · [PNG](figures/04-length.png) | Prefill drives first-token delay. Longer outputs extend completion. |
| [05 PDF](figures/05-residuals.pdf) · [PNG](figures/05-residuals.png) | Request-level residuals separate access-path effects from gateway preparation. |
| [06 PDF](figures/06-quality.pdf) · [PNG](figures/06-quality.png) | Strict outcomes, provisional rubric judgments and output limits by case. |
| [07 PDF](figures/07-tradeoff.pdf) · [PNG](figures/07-tradeoff.png) | Strict gains alongside observed cost across the industrial mix. |
| [08 PDF](figures/08-local.pdf) · [PNG](figures/08-local.png) | Local thread and concurrency effects with independent panel scales. |

## 14. Instruction grounding · 20 December 2026

- [x] Design frozen. Relaxed 3B and 7B scored 12/15 and 15/15 strict, with provisional AI-assisted semantic passes of 4/9 and 2/9. Both finished semantic answers naturally. Test whether explicit rules reduce invented units, limits, trends, diagnoses and maintenance dates. These instructions were developed after observing these failures. This is a development workload, with no independent evidence of generalization.
- [x] Gateway defaults to the unchanged generic prompt. SHA-256 over UTF-8 with no trailing newline is `2ede4424b6d6eb5d3ddd60f9d868f3238b8a064b26f4ad6b2d84005f48155708` (generic) and `00ef8fdf7b29d51e515ad67f39efe85926de3f28aa2ce3847dc0cd37e0732af4` (industrial).
- [x] Both GGUF tokenizers checked all 24 rendered inputs. Each adds 207 tokens, with a maximum of 647 including generation. Preserve relaxed workload `d716b2faadbc265bba26e33172ae85f3e61c827d78a55f7422131b80bf1e0f65`, two threads, 2048 context, one CPU slot, cache off, 64/256 caps and 3 s gaps.
- [x] Prepared `benchmarks/results/llm/datasance-industrial-grounded/{client,sampler}.paste` with `python -m benchmarks.llm.grounded`. Both grounded gateway drafts differ from relaxed only in image 0.4.0 and prompt profile. Six focused tests, both YAML comparisons and a temporary mocked two-model SSE/import/report check passed. All 234 existing archive and figure files retained their checksums.
- [x] Use 3,600 samples (~30 min) and the existing stop marker. Relaxed 7B took 773 s of sampling. At its slowest observed prefill rate (8.19 tokens/s), 25 × 207 extra tokens would add about 632 s assuming similar speeds and output lengths. This planning estimate does not guarantee coverage. A cap exit is incomplete.
- [ ] Run `python -B remote.py dashboard industrial-grounded "industrial$P.jsonl" --profile "$P" --timeout 300` per block. [Comparison](figures/10-grounded-quality.png) is unmeasured until import. Reuse request-ID keyed semantic grades with evidence and human verification. No improvement is established.
- [ ] Operator runs 7B first, then 3B. Import resource and request captures, verify coverage and review semantic answers before comparing with relaxed results.

## 15. Publication suite · 21 December 2026

- [x] Grounded imports supersede the pending status in §14. Both models completed 25/25 with full coverage. Generic → industrial strict counts were 12→7 (3B), 15→10 (7B). Provisional semantic passes were 4→4 and 2→4. No new grading.
- [x] Inventory local, deployed and notebook evidence. Preserve historical files. Validate runtime timing boundaries and distinguish notebook accuracy from export agreement.
- [x] Reconcile 624 retained attempts (514 steady), 16 complete deployed windows and 144 graded responses. Export public numerical extracts with a shared style, 11 report figures, eight tables and ten poster variants.
- [x] Inspect rendered layouts and reduced-color views. Verify PDF and SVG rendering, PNG resolution, seven offline tests, 115 reproducible generated files and 273 unchanged historical files. See the [poster shortlist](publication/README.md), [captions](publication/asset-index.md) and [contact sheet](publication/contact-sheet.png).

The controlled decomposition uses means of per-request runtime prefill, decode and remaining client time. Prefill accounts for 59.2% and 65.3% of mean time on 0.5B and 3B. Domain instructions added 207 input tokens per case. Median latency rose from 10.89 to 22.77 s on 3B and from 25.58 to 52.87 s on 7B. These development-set judgments remain provisional. The saved forest evaluation and ONNX numerical agreement check address different questions.

## 16. Final 3B validation · 22 December 2026

**Status.** Prepared offline. Deployment, cache observations, performance and grades remain pending. [Planned configuration](final-validation/tables/report/configuration.pdf). The [comparative results](publication/tables/report/t3-industrial.pdf) motivated relaxed generic 3B. Its 12 strict hits and four provisional semantic passes came at a lower CPU cost and RSS than 7B. Domain instructions lost five strict hits on 3B with unchanged pass count. This final block describes one selected deployment on the same development cases. It cannot establish cache speedup, generalization or behavior under public load.

### Protocol and evidence

- Local verification included the 3B file digest, YAML compatibility, archive import, a mocked 25-request run and temporary publication outputs. Recheck with `.venv/bin/python -B -m unittest tests.llm.test_final_validation tests.llm.test_remote tests.llm.test_grounded tests.llm.test_industrial tests.llm.test_gateway tests.dashboard.test_dashboard tests.llm.test_publication`. Manifest tests used local PyYAML 6.0.3. No additional packages are needed inside the containers.
- Use the existing registered `qwen25-3b-q4km` artifact, revision `7dabda4d13d513e3e842b20f0d435c732f172cbe`, [pin and digest](../../llm/profiles.tsv). Startup hashes the file. Use CPU-only b11429-d81235049, two generation and batch threads, 2048 context, one slot, generic prompt, temperature 0, top-p 1 and seed 42. The dashboard still passes selected-machine ID, supplied telemetry, estimated RUL and latest error. Its live state currently lacks age and model fields. The gateway still accepts them in supplied contexts.
- `LLM_CACHE_PROMPT=true` sends `cache_prompt: true` on each native `/completion`. The runtime's `--no-cache-prompt` sets the default for omitted requests. `--cache-ram 0` leaves no separate RAM prompt store. The active slot can reuse matching KV prefixes. The archived 3B `prefix-reuse` run in `20261217T114452Z-paired-5593c1d3/waves.jsonl` recorded 0 cached + 512 new, then 492 cached + 20 new. This confirms the pinned local path only.
- Reserve a fresh runtime process and exclusive gateway access. Record operator confirmation of a new process, image digests and absence of competing generation. A no-change YAML apply can retain the old process. Do not assume a cold start after redeploy. Health checks do not generate. First request is the existing, separate 50-token Turkey pilot, 32-token cap, used once for authenticated warm-up. Require zero reuse on that request. This avoids duplicating case 01. A common system prefix may subsequently be reused.
- Send the 24 distinct relaxed bodies in order 01–24, once each, with 3 s pauses and no retries. SHA-256 `d716b2faadbc265bba26e33172ae85f3e61c827d78a55f7422131b80bf1e0f65` excludes warm-up. Strict caps 64 and semantic caps 256. Largest rendered input plus budget is 440. The client in `industrial-dashboard` calls the gateway via the existing Service, bypassing the browser proxy and its 128-token ceiling.
- Require generic fingerprint, model, settings, full rendered token counts and runtime evidence. `cache_n` + `prompt_n` must equal input tokens. Report zero reuse separately from positive reuse. Zero by itself does not prove a cold slot. At least one measured positive count is required for publication. Cache share is total cached input divided by total measured input. Prefill rate concerns only newly processed tokens. Decode covers N−1 steps. Client latency ends at terminal SSE metrics. Backend-facing TTFT ends at first token ID or text. Report medians across the actual mix. Stop after any failed request and retain partial evidence.
- Apply the existing 500 ms sampler, 50 ms alignment guard, margins and full coverage checks. Confirm common gateway/runtime UTC before using `--same-clock`. Active CPU uses fully enclosed intervals (100% per logical core). Cost uses bracketing process-counter deltas per measured request. RSS and cgroup memory are separate full-window sampled peaks. A cap exit, missing counters, uncertain clock, outside traffic or operator interruption invalidates the affected claims. Keep such runs separately, without merging or silently retrying.

### Public demo gate

Before switching, pause public generation at the existing access boundary and drain requests. Keep the runtime private to the gateway and the gateway private to authorized clients. No safeguards or public routes were changed by this experiment.

- `dashboard/assistant.py` admits one active generation per worker, rejects contention with 429, limits JSON to 8192 bytes, prompts to 1200 characters and output to 128 tokens. Body timeout 10 s, connect 5 s, upstream inactivity 90 s and total stream 185 s. Its disconnect watcher closes upstream. The gateway cancels inference on disconnect, bounds its stream queue and has a 290 s timeout. Socket closure cannot guarantee instantaneous backend termination or erase prior KV state.
- Browser origin checks and the server-side bearer key do not authenticate visitors. There is no dashboard rate limit or global worker budget. Direct authenticated gateway callers have no application-wide admission limit or bounded pending queue. Gateway schema permits 32,768 prompt characters and up to 2048 output tokens subject to combined context. One inference slot does not limit incoming HTTP work.
- Shared prefixes can survive cancellation. No tenant namespace exists. Exact cache counts in forwarded SSE metrics and timing can reveal shared-prefix information. No previous conversation is deliberately appended. Use only approved non-sensitive demo data. Before public use, restrict the generation route to authenticated demo users, apply a small ingress quota (e.g. one request per 15 s per user, burst one), retain one worker and reject extra active generations across clients with no queue. Allowlist browser metrics to omit cache counters. These are proposals, outside the timed run. For untrusted users, disable reuse and start a fresh process or isolate runtimes. Hiding counts alone cannot prevent timing disclosure.

### Operator commands after approval

**Local preparation.** Run at the repository root on the Mac. Existing images `accalik/industrial-llama:b11429-3` and `accalik/industrial-llm-gateway:0.4.0` need no rebuild or push. Confirm the approved images and existing 3B registration, available CPU and memory, parent limits and model permissions first. Historical relaxed 3B peak RSS was about 3.4 GiB. Allow additional headroom.

```sh
umask 077
D=benchmarks/results/llm/datasance-industrial-final
.venv/bin/python -B -m benchmarks.llm.publication.final prepare
```

**Manual replacement.** Confirm stop-before-start, one model mount, both agent assignments on lab-test, unchanged Service and secure secret reference. Check effective commands after PATCH for stale overrides. The runtime entrypoint is `/bin/sh /app/server.sh` and gateway is `python -m llm.gateway`. Use the existing Model and dashboard. Wait for the new runtime to be healthy before the gateway command.

```sh
potctl deploy -n pot-demo -f rul-deployment/llama-3b-final.yaml
potctl get microservices -n pot-demo
potctl exec microservice inference/industrial-llama -n pot-demo
```

Inside the runtime shell run `curl -fsS http://127.0.0.1:18081/health`. Expect `ok`. Exit this shell. On the Mac run the following commands separately.

```sh
potctl deploy -n pot-demo -f rul-deployment/llm-gateway-3b-final.yaml
potctl get microservices -n pot-demo
potctl exec microservice inference/industrial-llm-gateway -n pot-demo
```

In the gateway shell check readiness and effective non-secret settings, then exit.

```sh
python -B - <<'PY'
import httpx
from llm.gateway.config import Settings
s = Settings.from_env()
assert s.cache_prompt and s.prompt_profile == "generic" and s.api_key
assert (s.threads, s.context, s.slots) == (2, 2048, 1)
assert s.model == "Qwen/Qwen2.5-3B-Instruct-GGUF"
with httpx.Client(trust_env=False, timeout=8) as c:
    h = c.get("http://127.0.0.1:18080/health").raise_for_status().json()
    assert h["status"] == "ok" and h["build"] == "b11429-d81235049"
    print(h["status"], h["build"], s.prompt_profile, s.cache_prompt)
PY
```

**Client session A.** On the Mac copy the bundle and enter the dashboard. Paste the entire clipboard block and wait for verified files.

```sh
D=benchmarks/results/llm/datasance-industrial-final
pbcopy < "$D/client.paste"
potctl exec microservice inference/industrial-dashboard -n pot-demo
```

Inside A verify both health routes without priming the slot. Keep this session open.

```sh
python -B - <<'PY'
import os, httpx
with httpx.Client(trust_env=False, timeout=8) as c:
    assert c.get("http://127.0.0.1:8080/health").raise_for_status().json()["status"] == "ok"
    h = c.get(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/health").raise_for_status().json()
    assert h["status"] == "ok" and h["build"] == "b11429-d81235049"
    print("Dashboard and gateway ready")
PY
```

**Sampler session B.** In a second Mac terminal copy the sampler and enter the runtime. Paste the entire clipboard block.

```sh
D=benchmarks/results/llm/datasance-industrial-final
pbcopy < "$D/sampler.paste"
potctl exec microservice inference/industrial-llama -n pot-demo
```

In B run preflight and inspect membership=1, unique process, subsecond UTC, counters, CPU quota and memory headroom before the capture command. The 3600-sample hard cap is about 30 minutes. The stop marker normally ends it much earlier.

```sh
sh resources.sh preflight
sh resources.sh capture final3b.csv 3600 & sampler=$!
sleep 7
kill -0 "$sampler" && echo READY
```

At READY run once inside A.

```sh
python -B remote.py dashboard industrial-final final3b.jsonl --profile 3b --timeout 300
```

Immediately on return, including failure, run inside B. Wait for the sampler tail and copy only the marked BEGIN-LLM through END-LLM block.

```sh
: > final3b.csv.stop
wait "$sampler"
sh export.sh final3b.csv
```

**Retrieval.** In a third Mac terminal import the sampler first.

```sh
umask 077
D=benchmarks/results/llm/datasance-industrial-final
(set -C; pbpaste > "$D/final3b-sampler.capture") &&
.venv/bin/python -B -m benchmarks.llm.transfer import "$D/final3b-sampler.capture" "$D/raw/final3b.csv"
```

In A run `sh export.sh final3b.jsonl`. Copy its complete marked block. Back in the third terminal run the client import. Keep both sessions open until checksums and imports succeed. Only confirm the clock if verified.

```sh
(set -C; pbpaste > "$D/final3b-client.capture") &&
.venv/bin/python -B -m benchmarks.llm.transfer import "$D/final3b-client.capture" "$D/raw/final3b.jsonl"
.venv/bin/python -B -m benchmarks.llm.publication.final report --same-clock
```

Read `validation.json`, `report.md`, `resource-summary.json` and `final-summary.json`. Preserve raw responses privately. Stop on any finding. The nine entries in `semantic-review.json` omit model and block labels. Use the existing AI-assisted rubric privately. Judge visible answers against each supplied body and expected criteria. Pass requires every criterion and no unsupported claim. Fail covers clear misses. Review covers ambiguity. Check limit stops. Preserve the provisional grades with evidence in `semantic.json` as one JSON object keyed by exact request ID. Each value contains `grade` (Pass, Review or Fail) and a nonempty `reason`. Human confirmation remains desirable. No grading API is called.

```sh
.venv/bin/python -B -m benchmarks.llm.publication.final publish --same-clock
```

After validated measurements and nine grades, this produces `docs/evaluation/final-validation/tables/report/measurements.*`, `figures/poster/conclusion.*` and aggregate data under the same root. It does not run the comparative generator. Keep the demo gate closed until access and isolation are reviewed.

