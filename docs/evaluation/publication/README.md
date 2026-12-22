# Performance Evaluation on Edge AI Systems

[Contact sheet](contact-sheet.png) · [Captions and evidence](asset-index.md) · [Research log](../experiment-log.md) · [Numerical extracts](data/) · [Generator](../../../benchmarks/llm/publication/)

The central result is a trade-off between extraction, explanation and computational cost. The fastest controlled service used 0.5B. The strongest strict extractor was relaxed 7B. Three configurations tied at four provisional semantic passes out of nine. Each question was answered once per configuration.

## Poster selection

Use the **PDF** in Keynote or a print layout, the self-contained **SVG** for vector placement with outlined glyphs, or the **600 dpi PNG** for a raster workflow. All use white backgrounds. Figures 01, 06 and 09 also have `-transparent` variants for light surfaces. Report figures and tables are in [figures/report](figures/report/) and [tables/report](tables/report/). Each table has editable CSV.

| Placement | Recommended visual | What to say |
|---|---|---|
| Wide centre | [01 · Response time](figures/poster/01-latency.pdf) | On 128 / 32 tokens, prefill took 59.2% and 65.3% of mean end-to-end time for 0.5B and 3B. |
| Wide centre | [06 · Answer quality](figures/poster/06-quality.pdf) | Relaxed 7B hit 15/15 strict targets and passed 2/9 semantic cases. |
| Wide centre | [09 · Quality and cost](figures/poster/09-quality-cost.pdf) | Relaxed 3B and industrial 7B both passed 4/9 at median client times of 10.89 and 52.87 s. Settings differ. |
| Side | [02 · Processing speed](figures/poster/02-processing.pdf) | Median decode fell from 18.74 to 5.61 tokens/s on the matched 0.5B and 3B blocks. |
| Side | [05 · Routes](figures/poster/05-routes.pdf) | The dashboard route added about 44 and 41 ms to the observed client medians across separate runs. |
| Side | [T6 · Predictive maintenance](tables/poster/t6-predictor.pdf) | Forest MAE was 10.96 h. Zero of 10,000 ONNX comparisons differed from the forest by more than 0.01 h. |

For a systems focus, swap 09 for [03 · Resources](figures/poster/03-resources.pdf) or [04 · Token length](figures/poster/04-scaling.pdf). For a prompt focus use [08 · Instructions](figures/poster/08-instructions.pdf). [T3 · Six configurations](tables/poster/t3-industrial.pdf) fits a medium column and can replace 06 when exact costs matter. Reserve the 24-row matrix for a full report page. Use one version of each finding. The [overview](contact-sheet.png) is a navigation aid.

The wide poster masters are 8.1–9.6 inches across, the side masters 4.6–5.68 inches. At twice native width most labels are about 18–21 pt. Print a crop at the final insertion size and check the smallest notes. For a report, place dense assets at page width or use a landscape page. Model hues are teal, blue and amber in increasing size order. Phase and outcome colors have local legends. Explicit words, shapes, hatching and line styles carry the same information in grayscale.

## Reproduce offline

Run at the repository root. The existing project environment has the required packages. A fresh public rendering environment needs Python 3.9+ with `matplotlib==3.9.4` and `Pillow==11.3.0`. The reference build used Python 3.9.6 on macOS and Arial. The bundled DejaVu Sans fallback changes font metrics. PDF embeds TrueType subsets. SVG uses paths to avoid font dependencies.

```sh
.venv/bin/python -B -m benchmarks.llm.publication
.venv/bin/python -B -m unittest -v tests.llm.test_publication
```

This regenerates every visual, the contact sheet and editable tables from the included numerical extracts. Optional `--scale 1.2` scales the physical pages and fonts together, within 0.8–1.4. Change individual dimensions in the corresponding `Page` call for custom layouts. Captions and this guide are editorial sources.

**Archive owners** can rebuild the extracts as well, using the existing [benchmark environment](../../../benchmarks/llm/requirements.txt) from the project root. This path requires the ignored raw archives and checksummed captures listed in the index. It reads saved notebook output without running any cell.

```sh
.venv/bin/python -B -m benchmarks.llm.publication --audit
.venv/bin/python -B -m unittest -v tests.llm.test_publication
```

The audit verifies saved local events, schedule, pins, transfer integrity, unique deployed request IDs, workload hashes, timing identities, resource scope, strict outcomes and rubric joins. The public extracts omit prompts, generated text, identifiers for requests and machines, connection details and authentication data. Independent semantic regrading needs the original reviews.

## Count once

| Retained cohort | Attempts | Completed | First | Warm-up | Measured | Complete deployed windows |
|---|---:|---:|---:|---:|---:|---:|
| Local paired | 318 | 318 | 44 | 44 | 230 | — |
| Deployed controlled incl. revised pilots | 156 | 156 | 0 | 16 | 140 | 10/10 |
| Original industrial | 50 | 50 | 0 | 2 | 48 | 2/2 |
| Relaxed generic | 50 | 50 | 0 | 2 | 48 | 2/2 |
| Industrial instructions | 50 | 50 | 0 | 2 | 48 | 2/2 |
| **Deployed subtotal** | **306** | **306** | **0** | **22** | **284** | **16/16** |
| **Overall** | **624** | **624** | **44** | **66** | **514** | **16/16** |

[Counts](data/counts.csv) cover the retained cohort, including ten measured pilot requests kept separate from primary estimates. The local 230 measured requests span 190 waves. The original `datasance/raw/pilot05.*` had seven completed attempts but only five visible bursts and no UTC alignment. Its 8.17% whole-window CPU mean mixes idle and activity. It is excluded, as are superseded local runs, smoke checks, backups and repeated exports. See [log sections 5–6](../experiment-log.md) for exclusions. No independent sample count is implied by multiple plots of the same baseline. Zero failures in these blocks does not establish a production reliability bound.

## Measurement decisions

- For each request **C** spans client submission to terminal SSE metrics, **G** spans gateway handling including template processing to backend completion, and **B** spans backend submission to the final frame at the gateway. Backend-facing TTFT ends on the first token ID or text. Client first text requires nonempty streamed text. Neither is an extra additive phase.
- **P** and **D** come from llama.cpp `prompt_ms` and `predicted_ms`. All retained deployed requests have explicit runtime rates. We verified P × prefill rate / 1000 = input tokens and D × decode rate / 1000 = generated tokens − 1. Token one uses prompt logits. Decode ms/step is D divided by the remaining steps. A 32-token answer has 31 steps.
- For 01, compute **R = C − P − D** per request. Each observed C ≥ G ≥ B ≥ P+D. R includes C−G, G−B and B−P−D, covering software, transport, serialization, scheduling and unallocated backend time. This is an elapsed-time accounting identity, with no isolation of network time. Arithmetic means over the same requests add before rounding. For 05 take medians of within-request residuals. Differences of route medians compare separate blocks. For the architecture diagram use **gateway → dashboard client, median C−G 4.69 → 59.00 ms (0.5B), 4.13 → 55.32 ms (3B)**.
- Unless labeled, times and rates are medians of steady requests. p95 uses nearest rank, the 19th observation of 20 in sorted order. SD is sample SD. Rates are summarized per request. All comparisons are descriptive. The 3 s pauses and separate runtime blocks preclude conclusions about saturated service capacity.
- All 16 accepted process/cgroup v2 windows have stable identity, verified scope and end markers. The 17,189 samples have at least 8.51 s before and 9.63 s after each block and a 0.51 s maximum gap. Alignment assumes a common gateway and inference host UTC clock, without independent calibration. Process utilization is duration-weighted over fully enclosed steady intervals with 50 ms guards. Idle uses adjacent five-second margins and averaged 0% at process counter resolution. 100% is one logical core.
- CPU cost sums process-counter differences bracketing steady requests, divided by requests or by all their output tokens. It includes prompt work, possible boundary activity and no idle subtraction. RSS includes resident file mappings. Cgroup memory reflects pages charged to the group. File-backed mappings account for much of the observed gap. Peaks are independent sampled maxima over the complete capture, including warm-up. Do not add them or infer free RAM from either.
- Strict scoring applies the original number or label check after simple whitespace, case and trailing-period normalization. Extra commentary, units or markup can cause a miss even with a correct value. Semantic Pass, Review and Fail are provisional AI-assisted judgments. Review stays unresolved. A limit marker denotes the stop condition, independent of correctness. There is no combined accuracy. Industrial instructions were written after inspecting failures on these cases. The comparison measures development-workload behavior. Independent generalization requires held-out cases and human grading.

## Evidence limits and historical differences

The earlier 206 deployed attempts and 12 windows in the log covered the original cohort. The later 100 attempts and four windows complete this inventory. The old planning checklist predates grounded import. The archived quality matrices agree with the completed grades. The primary timing table agrees after rounding. The new decomposition uses means, so its totals differ from median-based panels. Older generic runs lack system fingerprints. Their identity follows the archived code and protocol. Grounded metadata verifies the industrial fingerprint.

The [notebook](../../../rul_prediction_random_forest.ipynb) reports **10.9566 h and 0.9830** in executed output. Adjacent prose quotes **10.8485 h and 0.9821**. Use the executed values. The project README interprets MAE as a ±11 h planning band. MAE is an average absolute error and gives no coverage guarantee. The random row split can place related machine histories on both sides. Replayed historical observations do not establish field accuracy.

The legacy [scatter image](../../../Pictures/Actual_vs_Predicted_RUL.png) lacks reconstructible row pairs. No verified archive supports RMSE, ONNX error against targets, deployed ONNX latency, sustained throughput or isolated resource use. For those figures retain time- or machine-held-out targets and both predictions with matching row IDs, preprocessing and model fingerprints. Separately record warmed batch timings, batch sizes, actual elapsed throughput and aligned server counters. A configured batch shape or replay cadence supplies no measured inference speed.
