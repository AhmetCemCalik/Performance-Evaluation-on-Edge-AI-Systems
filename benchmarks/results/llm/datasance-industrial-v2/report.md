# Datasance inference evaluation

Runtime b11429-d81235049 · 1 CPU thread · 1024 context · 1 slot · cache off

50 attempts including warm-ups. 0 unsuccessful.
Different timeout ceilings: [190, 300.0] seconds. All requests completed.

Steady requests only. Medians in ms unless indicated. P95 is exploratory below 20 samples.
Client time ends at terminal metrics. Gateway time includes preparation. Backend time starts at completion submission. Differences include processing and transport.

| Case | Location | Profile | OK / attempts | Client first text | Client total | Client p95 | Gateway | Backend | TTFT | Decode tok/s | Strict match (fraction) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01-id | dashboard | 0.5b | 1/1 | 3,493.52 | 3,602.74 | 3,602.74 | 3,547.07 | 3,501.72 | 3,393.85 | 18.59 | 1 |
| 01-id | dashboard | 3b | 1/1 | 14,545.31 | 20,026.11 | 20,026.11 | 19,966.79 | 19,921.87 | 14,442.79 | 5.66 | 0 |
| 02-rul | dashboard | 0.5b | 1/1 | 3,801.02 | 4,720.67 | 4,720.67 | 4,664.59 | 4,620.27 | 3,702.44 | 18.53 | 1 |
| 02-rul | dashboard | 3b | 1/1 | 15,795.57 | 18,788.29 | 18,788.29 | 18,729.01 | 18,681.81 | 15,690.79 | 5.68 | 1 |
| 03-voltage | dashboard | 0.5b | 1/1 | 3,753.65 | 4,623.05 | 4,623.05 | 4,567.04 | 4,521.94 | 3,654.66 | 18.46 | 1 |
| 03-voltage | dashboard | 3b | 1/1 | 15,478.30 | 18,313.66 | 18,313.66 | 18,253.67 | 18,209.39 | 15,375.76 | 5.65 | 1 |
| 04-rotation | dashboard | 0.5b | 1/1 | 3,734.37 | 4,597.87 | 4,597.87 | 4,542.25 | 4,497.41 | 3,635.92 | 18.58 | 1 |
| 04-rotation | dashboard | 3b | 1/1 | 15,361.94 | 18,183.83 | 18,183.83 | 18,125.77 | 18,080.06 | 15,259.12 | 5.67 | 1 |
| 05-pressure | dashboard | 0.5b | 1/1 | 3,515.97 | 4,378.48 | 4,378.48 | 4,322.32 | 4,283.31 | 3,423.01 | 18.60 | 1 |
| 05-pressure | dashboard | 3b | 1/1 | 14,443.18 | 17,268.86 | 17,268.86 | 17,208.91 | 17,164.38 | 14,341.17 | 5.67 | 1 |
| 06-vibration | dashboard | 0.5b | 1/1 | 3,728.57 | 4,596.74 | 4,596.74 | 4,541.55 | 4,501.26 | 3,634.95 | 18.47 | 1 |
| 06-vibration | dashboard | 3b | 1/1 | 15,510.39 | 18,337.21 | 18,337.21 | 18,277.72 | 18,233.04 | 15,408.18 | 5.66 | 1 |
| 07-latest | dashboard | 0.5b | 1/1 | 3,702.05 | 3,758.71 | 3,758.71 | 3,702.98 | 3,658.36 | 3,603.56 | 18.34 | 0 |
| 07-latest | dashboard | 3b | 1/1 | 15,250.98 | 15,429.14 | 15,429.14 | 15,370.91 | 15,326.67 | 15,150.54 | 5.68 | 0 |
| 08-age | dashboard | 0.5b | 1/1 | 3,745.31 | 3,800.89 | 3,800.89 | 3,745.12 | 3,700.13 | 3,646.00 | 18.56 | 1 |
| 08-age | dashboard | 3b | 1/1 | 15,517.79 | 15,695.51 | 15,695.51 | 15,636.08 | 15,591.40 | 15,415.84 | 5.71 | 1 |
| 09-model | dashboard | 0.5b | 1/1 | 3,723.76 | 3,837.80 | 3,837.80 | 3,781.88 | 3,737.09 | 3,625.38 | 17.93 | 0 |
| 09-model | dashboard | 3b | 1/1 | 15,357.83 | 15,538.71 | 15,538.71 | 15,479.26 | 15,453.16 | 15,274.14 | 5.59 | 1 |
| 10-band | dashboard | 0.5b | 1/1 | 3,851.53 | 3,908.00 | 3,908.00 | 3,852.77 | 3,808.22 | 3,753.53 | 18.35 | 0 |
| 10-band | dashboard | 3b | 1/1 | 16,017.73 | 16,200.46 | 16,200.46 | 16,140.15 | 16,094.41 | 15,914.40 | 5.56 | 1 |
| 11-absent-rul | dashboard | 0.5b | 1/1 | 3,311.14 | 4,598.52 | 4,598.52 | 4,542.75 | 4,498.23 | 3,212.82 | 18.68 | 0 |
| 11-absent-rul | dashboard | 3b | 1/1 | 13,717.72 | 13,894.74 | 13,894.74 | 13,837.22 | 13,819.99 | 13,644.54 | 5.71 | 1 |
| 12-absent-pressure | dashboard | 0.5b | 1/1 | 3,025.03 | 4,215.59 | 4,215.59 | 4,159.47 | 4,115.53 | 2,927.38 | 18.52 | 0 |
| 12-absent-pressure | dashboard | 3b | 1/1 | 12,403.23 | 12,580.08 | 12,580.08 | 12,520.51 | 12,476.69 | 12,302.17 | 5.74 | 1 |
| 13-zero | dashboard | 0.5b | 1/1 | 1,904.98 | 2,226.64 | 2,226.64 | 2,172.12 | 2,154.02 | 1,834.36 | 18.78 | 0 |
| 13-zero | dashboard | 3b | 1/1 | 8,039.38 | 9,614.66 | 9,614.66 | 9,555.13 | 9,510.61 | 7,937.26 | 5.72 | 0 |
| 14-attribute | dashboard | 0.5b | 1/1 | 1,889.13 | 1,946.29 | 1,946.29 | 1,889.55 | 1,845.43 | 1,790.99 | 18.48 | 1 |
| 14-attribute | dashboard | 3b | 1/1 | 7,665.77 | 7,842.48 | 7,842.48 | 7,783.22 | 7,738.41 | 7,563.40 | 5.72 | 1 |
| 15-repeat | dashboard | 0.5b | 1/1 | 1,758.23 | 2,289.45 | 2,289.45 | 2,233.96 | 2,189.43 | 1,659.93 | 18.89 | 0 |
| 15-repeat | dashboard | 3b | 1/1 | 7,175.11 | 7,523.19 | 7,523.19 | 7,463.89 | 7,419.84 | 7,073.88 | 5.79 | 1 |
| 16-distinguish | dashboard | 0.5b | 1/1 | 1,877.40 | 4,046.36 | 4,046.36 | 3,990.14 | 3,945.77 | 1,778.95 | 18.92 | — |
| 16-distinguish | dashboard | 3b | 1/1 | 7,676.50 | 16,219.66 | 16,219.66 | 16,157.69 | 16,113.58 | 7,575.28 | 5.74 | — |
| 17-history | dashboard | 0.5b | 1/1 | 1,849.14 | 4,981.69 | 4,981.69 | 4,925.76 | 4,880.88 | 1,750.13 | 18.85 | — |
| 17-history | dashboard | 3b | 1/1 | 7,719.29 | 23,694.94 | 23,694.94 | 23,635.49 | 23,591.11 | 7,616.80 | 5.70 | — |
| 18-error-scope | dashboard | 0.5b | 1/1 | 3,692.67 | 7,554.23 | 7,554.23 | 7,497.74 | 7,452.73 | 3,593.60 | 18.40 | — |
| 18-error-scope | dashboard | 3b | 1/1 | 15,274.24 | 29,899.76 | 29,899.76 | 29,840.11 | 29,795.03 | 15,171.59 | 5.61 | — |
| 19-diagnosis | dashboard | 0.5b | 1/1 | 3,745.34 | 8,956.18 | 8,956.18 | 8,900.85 | 8,846.06 | 3,636.50 | 18.24 | — |
| 19-diagnosis | dashboard | 3b | 1/1 | 15,591.65 | 32,814.67 | 32,814.67 | 32,757.19 | 32,739.54 | 15,517.64 | 5.52 | — |
| 20-failure-date | dashboard | 0.5b | 1/1 | 3,470.13 | 5,573.47 | 5,573.47 | 5,517.26 | 5,471.62 | 3,370.44 | 18.56 | — |
| 20-failure-date | dashboard | 3b | 1/1 | 14,313.25 | 31,419.48 | 31,419.48 | 31,360.42 | 31,315.99 | 14,211.37 | 5.55 | — |
| 21-trend | dashboard | 0.5b | 1/1 | 3,668.51 | 7,709.13 | 7,709.13 | 7,653.07 | 7,608.21 | 3,569.24 | 18.32 | — |
| 21-trend | dashboard | 3b | 1/1 | 15,140.21 | 28,625.45 | 28,625.45 | 28,565.83 | 28,520.38 | 15,037.50 | 5.56 | — |
| 22-thresholds | dashboard | 0.5b | 1/1 | 3,710.98 | 8,881.96 | 8,881.96 | 8,827.12 | 8,782.57 | 3,612.80 | 18.38 | — |
| 22-thresholds | dashboard | 3b | 1/1 | 15,233.53 | 32,398.59 | 32,398.59 | 32,339.33 | 32,294.90 | 15,131.03 | 5.53 | — |
| 23-handover | dashboard | 0.5b | 1/1 | 3,551.79 | 8,693.55 | 8,693.55 | 8,638.33 | 8,592.94 | 3,452.34 | 18.48 | — |
| 23-handover | dashboard | 3b | 1/1 | 14,772.86 | 31,933.91 | 31,933.91 | 31,875.76 | 31,856.64 | 14,696.98 | 5.54 | — |
| 24-recommend | dashboard | 0.5b | 1/1 | 3,771.92 | 6,265.56 | 6,265.56 | 6,209.54 | 6,165.18 | 3,673.98 | 18.47 | — |
| 24-recommend | dashboard | 3b | 1/1 | 15,603.14 | 23,788.20 | 23,788.20 | 23,728.68 | 23,684.06 | 15,501.10 | 5.62 | — |


Strict match checks single-value industrial answers only. Null indicates unavailable. Active throughput excludes delays. Paced throughput includes configured gaps within each case.

## Resource windows

Whole sampler windows include idle time. Peaks are sampled.
| Block | Window mean cgroup CPU % | Peak container MiB | Peak process RSS MiB | OOM kills |
| --- | ---: | ---: | ---: | ---: |
| industrial05 | 53.21 | 122.35 | 597.54 | 0.00 |
| industrial3b | 76.83 | 1,415.96 | 3,424.08 | 0.00 |


Process CPU uses duration-weighted intervals inside the steady backend window. Idle uses the outer five-second margins. Cost estimates sum CPU deltas bracketing steady requests, including prefill and any boundary activity. No idle subtraction.
| Block | Coverage | Idle % | Active % | Active peak % | CPU s/request | CPU ms/output token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| industrial05 | complete | 0.00 | 100.06 | 102.00 | 4.91 | 149.16 |
| industrial3b | complete | 0.00 | 99.98 | 104.00 | 19.75 | 540.43 |


## Industrial review

Use review.json for steady answers. Score semantic answers separately. Require every rubric criterion and no unsupported claims. Check length stops. Report failed requests separately from completed answers.

- industrial05 — 24/24 completed, 8/15 automatic matches, 9 for semantic review.
- industrial3b — 24/24 completed, 12/15 automatic matches, 9 for semantic review.
