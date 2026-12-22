# Datasance inference evaluation

Runtime b11429-d81235049 · CPU threads 2 · 2048 context · 1 slot · cache requested

25 attempts including warm-ups. 0 unsuccessful.

Steady requests only. Medians in ms unless indicated. P95 is exploratory below 20 samples.
Client time ends at terminal metrics. Gateway time includes preparation. Backend time starts at completion submission. Differences include processing and transport.

| Case | Location | Profile | OK / attempts | Client first text | Client total | Client p95 | Gateway | Backend | TTFT | Decode tok/s | Strict match (fraction) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01-id | dashboard | 3b | 1/1 | 5,852.76 | 12,431.44 | 12,431.44 | 12,371.88 | 12,344.34 | 5,767.41 | 9.58 | 0 |
| 02-rul | dashboard | 3b | 1/1 | 6,483.23 | 8,269.67 | 8,269.67 | 8,209.96 | 8,172.24 | 6,387.78 | 9.53 | 1 |
| 03-voltage | dashboard | 3b | 1/1 | 6,587.48 | 8,525.53 | 8,525.53 | 8,465.41 | 8,419.17 | 6,483.48 | 8.27 | 1 |
| 04-rotation | dashboard | 3b | 1/1 | 6,805.82 | 8,759.74 | 8,759.74 | 8,699.24 | 8,654.11 | 6,702.92 | 8.20 | 1 |
| 05-pressure | dashboard | 3b | 1/1 | 6,108.39 | 8,047.97 | 8,047.97 | 7,989.08 | 7,944.26 | 6,006.58 | 8.26 | 1 |
| 06-vibration | dashboard | 3b | 1/1 | 6,822.17 | 8,767.89 | 8,767.89 | 8,709.01 | 8,662.54 | 6,719.44 | 8.24 | 1 |
| 07-latest | dashboard | 3b | 1/1 | 6,806.33 | 6,929.98 | 6,929.98 | 6,873.11 | 6,826.95 | 6,705.52 | 8.26 | 0 |
| 08-age | dashboard | 3b | 1/1 | 6,921.66 | 7,047.83 | 7,047.83 | 6,989.21 | 6,943.43 | 6,819.64 | 8.10 | 1 |
| 09-model | dashboard | 3b | 1/1 | 6,847.09 | 6,971.29 | 6,971.29 | 6,912.88 | 6,867.34 | 6,745.69 | 8.27 | 1 |
| 10-band | dashboard | 3b | 1/1 | 7,307.21 | 7,433.12 | 7,433.12 | 7,374.56 | 7,329.20 | 7,205.74 | 8.15 | 1 |
| 11-absent-rul | dashboard | 3b | 1/1 | 5,640.87 | 5,774.22 | 5,774.22 | 5,715.30 | 5,669.57 | 5,538.39 | 7.64 | 1 |
| 12-absent-pressure | dashboard | 3b | 1/1 | 4,928.51 | 5,051.82 | 5,051.82 | 4,993.55 | 4,948.57 | 4,827.65 | 8.29 | 1 |
| 13-zero | dashboard | 3b | 1/1 | 2,411.48 | 3,390.50 | 3,390.50 | 3,331.61 | 3,286.45 | 2,309.64 | 9.22 | 0 |
| 14-attribute | dashboard | 3b | 1/1 | 2,295.03 | 2,402.42 | 2,402.42 | 2,344.10 | 2,299.76 | 2,194.68 | 9.57 | 1 |
| 15-repeat | dashboard | 3b | 1/1 | 2,128.38 | 2,336.45 | 2,336.45 | 2,278.55 | 2,233.27 | 2,027.28 | 9.72 | 1 |
| 16-distinguish | dashboard | 3b | 1/1 | 2,231.68 | 7,789.95 | 7,789.95 | 7,731.09 | 7,685.91 | 2,129.80 | 9.36 | — |
| 17-history | dashboard | 3b | 1/1 | 2,291.99 | 10,413.49 | 10,413.49 | 10,354.90 | 10,310.03 | 2,190.72 | 8.50 | — |
| 18-error-scope | dashboard | 3b | 1/1 | 6,829.44 | 16,453.20 | 16,453.20 | 16,393.88 | 16,348.94 | 6,728.34 | 8.21 | — |
| 19-diagnosis | dashboard | 3b | 1/1 | 7,091.94 | 26,112.73 | 26,112.73 | 26,053.46 | 26,008.19 | 6,990.25 | 7.99 | — |
| 20-failure-date | dashboard | 3b | 1/1 | 6,098.82 | 17,228.03 | 17,228.03 | 17,169.30 | 17,123.48 | 5,996.47 | 8.18 | — |
| 21-trend | dashboard | 3b | 1/1 | 6,598.35 | 22,278.04 | 22,278.04 | 22,219.43 | 22,174.26 | 6,496.79 | 8.04 | — |
| 22-thresholds | dashboard | 3b | 1/1 | 6,655.60 | 16,464.56 | 16,464.56 | 16,406.25 | 16,360.89 | 6,554.18 | 8.16 | — |
| 23-handover | dashboard | 3b | 1/1 | 6,451.87 | 19,615.60 | 19,615.60 | 19,556.64 | 19,522.60 | 6,361.51 | 8.13 | — |
| 24-recommend | dashboard | 3b | 1/1 | 7,100.81 | 12,700.46 | 12,700.46 | 12,642.22 | 12,595.94 | 6,998.48 | 8.22 | — |


Strict match checks single-value industrial answers only. Null indicates unavailable. Active throughput excludes delays. Paced throughput includes configured gaps within each case.

## Slot prefix reuse

Warm-up cached tokens: 0. Completed measured requests: 24, with reuse: 24, zero reuse: 0.
Runtime input totals: 1003 cached, 2777 newly processed. Zero reuse alone cannot establish that the slot was empty. No causal speedup estimate.

## Resource windows

Whole sampler windows include idle time. Peaks are sampled.
| Block | Window mean cgroup CPU % | Peak container MiB | Peak process RSS MiB | OOM kills |
| --- | ---: | ---: | ---: | ---: |
| final3b | 127.27 | 1,441.71 | 3,450.59 | 0.00 |


Process CPU uses duration-weighted intervals inside the steady backend window. Idle uses the outer five-second margins. Cost estimates sum CPU deltas bracketing steady requests, including prefill and any boundary activity. No idle subtraction.
| Block | Coverage | Idle % | Active % | Active peak % | CPU s/request | CPU ms/output token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| final3b | complete | 0.00 | 199.97 | 206.00 | 20.74 | 503.69 |


## Industrial review

Use review.json for steady answers. Score semantic answers separately. Require every rubric criterion and no unsupported claims. Check length stops. Report failed requests separately from completed answers.

- final3b — 24/24 completed, 12/15 automatic matches, 9 for semantic review.
