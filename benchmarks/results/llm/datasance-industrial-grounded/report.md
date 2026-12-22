# Datasance inference evaluation

Runtime b11429-d81235049 · CPU threads 2 · 2048 context · 1 slot · cache off

50 attempts including warm-ups. 0 unsuccessful.

Steady requests only. Medians in ms unless indicated. P95 is exploratory below 20 samples.
Client time ends at terminal metrics. Gateway time includes preparation. Backend time starts at completion submission. Differences include processing and transport.

| Case | Location | Profile | OK / attempts | Client first text | Client total | Client p95 | Gateway | Backend | TTFT | Decode tok/s | Strict match (fraction) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01-id | dashboard | 3b | 1/1 | 19,105.72 | 27,244.26 | 27,244.26 | 27,187.43 | 27,138.38 | 19,001.41 | 7.74 | 0 |
| 01-id | dashboard | 7b | 1/1 | 46,428.52 | 46,980.98 | 46,980.98 | 46,920.84 | 46,870.88 | 46,320.75 | 3.64 | 1 |
| 02-rul | dashboard | 3b | 1/1 | 20,289.76 | 22,482.35 | 22,482.35 | 22,426.14 | 22,378.01 | 20,187.62 | 7.76 | 1 |
| 02-rul | dashboard | 7b | 1/1 | 48,527.58 | 53,215.36 | 53,215.36 | 53,154.98 | 53,106.11 | 48,419.95 | 3.63 | 1 |
| 03-voltage | dashboard | 3b | 1/1 | 20,038.68 | 22,085.63 | 22,085.63 | 22,028.08 | 22,005.77 | 19,961.95 | 7.83 | 1 |
| 03-voltage | dashboard | 7b | 1/1 | 48,140.47 | 52,529.66 | 52,529.66 | 52,469.70 | 52,432.19 | 48,045.37 | 3.65 | 1 |
| 04-rotation | dashboard | 3b | 1/1 | 20,005.03 | 22,112.20 | 22,112.20 | 22,056.31 | 22,006.51 | 19,900.98 | 7.60 | 1 |
| 04-rotation | dashboard | 7b | 1/1 | 47,827.50 | 52,299.21 | 52,299.21 | 52,240.59 | 52,183.54 | 47,713.82 | 3.58 | 1 |
| 05-pressure | dashboard | 3b | 1/1 | 19,243.22 | 21,293.69 | 21,293.69 | 21,237.08 | 21,187.78 | 19,139.34 | 7.81 | 1 |
| 05-pressure | dashboard | 7b | 1/1 | 46,188.14 | 50,581.85 | 50,581.85 | 50,522.38 | 50,467.85 | 46,075.73 | 3.64 | 1 |
| 06-vibration | dashboard | 3b | 1/1 | 20,072.83 | 22,183.93 | 22,183.93 | 22,126.21 | 22,077.61 | 19,969.37 | 7.59 | 1 |
| 06-vibration | dashboard | 7b | 1/1 | 48,067.07 | 52,531.15 | 52,531.15 | 52,471.10 | 52,421.98 | 47,959.77 | 3.59 | 1 |
| 07-latest | dashboard | 3b | 1/1 | 20,017.11 | 21,178.03 | 21,178.03 | 21,121.94 | 21,072.83 | 19,913.99 | 7.77 | 0 |
| 07-latest | dashboard | 7b | 1/1 | 47,898.17 | 48,451.07 | 48,451.07 | 48,391.08 | 48,342.34 | 47,791.58 | 3.63 | 1 |
| 08-age | dashboard | 3b | 1/1 | 20,093.62 | 28,185.64 | 28,185.64 | 28,129.25 | 28,080.62 | 19,990.35 | 7.79 | 0 |
| 08-age | dashboard | 7b | 1/1 | 48,138.92 | 59,706.91 | 59,706.91 | 59,646.68 | 59,597.85 | 48,031.75 | 3.63 | 0 |
| 09-model | dashboard | 3b | 1/1 | 20,104.37 | 23,063.77 | 23,063.77 | 23,006.58 | 22,957.85 | 20,000.84 | 7.78 | 0 |
| 09-model | dashboard | 7b | 1/1 | 47,999.93 | 59,583.19 | 59,583.19 | 59,522.71 | 59,493.42 | 47,912.26 | 3.63 | 0 |
| 10-band | dashboard | 3b | 1/1 | 20,431.50 | 20,561.16 | 20,561.16 | 20,505.36 | 20,456.74 | 20,328.85 | 7.84 | 1 |
| 10-band | dashboard | 7b | 1/1 | 48,931.88 | 49,221.24 | 49,221.24 | 49,161.25 | 49,140.64 | 48,854.55 | 3.44 | 1 |
| 11-absent-rul | dashboard | 3b | 1/1 | 18,812.44 | 26,931.08 | 26,931.08 | 26,875.09 | 26,825.59 | 18,708.51 | 7.76 | 0 |
| 11-absent-rul | dashboard | 7b | 1/1 | 45,232.56 | 59,001.10 | 59,001.10 | 58,941.42 | 58,892.21 | 45,125.52 | 3.63 | 0 |
| 12-absent-pressure | dashboard | 3b | 1/1 | 17,830.02 | 20,002.06 | 20,002.06 | 19,946.02 | 19,896.65 | 17,726.36 | 7.83 | 0 |
| 12-absent-pressure | dashboard | 7b | 1/1 | 42,968.05 | 43,244.65 | 43,244.65 | 43,185.21 | 43,135.63 | 42,860.74 | 3.65 | 1 |
| 13-zero | dashboard | 3b | 1/1 | 15,200.67 | 16,477.84 | 16,477.84 | 16,422.96 | 16,374.83 | 15,099.98 | 7.85 | 0 |
| 13-zero | dashboard | 7b | 1/1 | 36,653.50 | 38,592.66 | 38,592.66 | 38,532.40 | 38,484.13 | 36,547.20 | 3.61 | 0 |
| 14-attribute | dashboard | 3b | 1/1 | 15,050.69 | 16,841.58 | 16,841.58 | 16,785.29 | 16,744.15 | 14,955.36 | 7.83 | 0 |
| 14-attribute | dashboard | 7b | 1/1 | 36,113.49 | 36,391.60 | 36,391.60 | 36,332.68 | 36,309.33 | 36,033.34 | 3.63 | 1 |
| 15-repeat | dashboard | 3b | 1/1 | 14,489.05 | 14,746.38 | 14,746.38 | 14,690.20 | 14,642.21 | 14,387.35 | 7.87 | 1 |
| 15-repeat | dashboard | 7b | 1/1 | 34,988.43 | 40,288.34 | 40,288.34 | 40,228.83 | 40,180.97 | 34,882.71 | 3.59 | 0 |
| 16-distinguish | dashboard | 3b | 1/1 | 14,998.43 | 20,728.19 | 20,728.19 | 20,671.80 | 20,624.14 | 14,896.67 | 7.86 | — |
| 16-distinguish | dashboard | 7b | 1/1 | 36,020.68 | 46,256.22 | 46,256.22 | 46,197.90 | 46,177.49 | 35,944.32 | 3.62 | — |
| 17-history | dashboard | 3b | 1/1 | 15,083.54 | 25,326.88 | 25,326.88 | 25,269.37 | 25,221.56 | 14,980.90 | 7.81 | — |
| 17-history | dashboard | 7b | 1/1 | 36,161.01 | 69,797.03 | 69,797.03 | 69,736.20 | 69,687.23 | 36,053.86 | 3.63 | — |
| 18-error-scope | dashboard | 3b | 1/1 | 19,997.43 | 46,704.35 | 46,704.35 | 46,646.13 | 46,588.68 | 19,884.45 | 7.68 | — |
| 18-error-scope | dashboard | 7b | 1/1 | 47,953.46 | 101,243.89 | 101,243.89 | 101,183.85 | 101,135.63 | 47,847.61 | 3.58 | — |
| 19-diagnosis | dashboard | 3b | 1/1 | 20,259.36 | 52,750.30 | 52,750.30 | 52,693.82 | 52,645.48 | 20,157.13 | 7.63 | — |
| 19-diagnosis | dashboard | 7b | 1/1 | 48,463.52 | 108,310.02 | 108,310.02 | 108,249.10 | 108,199.11 | 48,354.84 | 3.58 | — |
| 20-failure-date | dashboard | 3b | 1/1 | 19,259.65 | 42,234.61 | 42,234.61 | 42,177.92 | 42,140.85 | 19,168.67 | 7.71 | — |
| 20-failure-date | dashboard | 7b | 1/1 | 46,298.26 | 71,139.91 | 71,139.91 | 71,081.26 | 71,032.95 | 46,193.90 | 3.62 | — |
| 21-trend | dashboard | 3b | 1/1 | 19,927.75 | 33,543.99 | 33,543.99 | 33,487.81 | 33,438.40 | 19,823.88 | 7.79 | — |
| 21-trend | dashboard | 7b | 1/1 | 47,477.80 | 87,127.00 | 87,127.00 | 87,066.74 | 87,018.16 | 47,371.10 | 3.61 | — |
| 22-thresholds | dashboard | 3b | 1/1 | 19,902.46 | 33,941.12 | 33,941.12 | 33,886.77 | 33,838.18 | 19,801.79 | 7.77 | — |
| 22-thresholds | dashboard | 7b | 1/1 | 47,671.40 | 83,692.35 | 83,692.35 | 83,632.06 | 83,582.84 | 47,563.95 | 3.61 | — |
| 23-handover | dashboard | 3b | 1/1 | 19,498.21 | 29,148.46 | 29,148.46 | 29,091.89 | 29,042.86 | 19,395.22 | 7.77 | — |
| 23-handover | dashboard | 7b | 1/1 | 46,785.59 | 59,792.13 | 59,792.13 | 59,732.59 | 59,683.15 | 46,677.78 | 3.61 | — |
| 24-recommend | dashboard | 3b | 1/1 | 20,166.13 | 29,997.43 | 29,997.43 | 29,942.65 | 29,893.73 | 20,063.87 | 7.73 | — |
| 24-recommend | dashboard | 7b | 1/1 | 48,416.26 | 60,603.26 | 60,603.26 | 60,543.74 | 60,494.80 | 48,309.19 | 3.61 | — |


Strict match checks single-value industrial answers only. Null indicates unavailable. Active throughput excludes delays. Paced throughput includes configured gaps within each case.

## Resource windows

Whole sampler windows include idle time. Peaks are sampled.
| Block | Window mean cgroup CPU % | Peak container MiB | Peak process RSS MiB | OOM kills |
| --- | ---: | ---: | ---: | ---: |
| industrial3b | 91.20 | 1,452.02 | 3,460.37 | 0.00 |
| industrial7b | 165.20 | 3,245.27 | 7,631.02 | 0.00 |


Process CPU uses duration-weighted intervals inside the steady backend window. Idle uses the outer five-second margins. Cost estimates sum CPU deltas bracketing steady requests, including prefill and any boundary activity. No idle subtraction.
| Block | Coverage | Idle % | Active % | Active peak % | CPU s/request | CPU ms/output token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| industrial3b | complete | 0.00 | 199.95 | 206.00 | 53.11 | 854.84 |
| industrial7b | complete | 0.00 | 199.48 | 206.00 | 118.71 | 2,208.60 |


## Industrial review

Use review.json for steady answers. Score semantic answers separately. Require every rubric criterion and no unsupported claims. Check length stops. Report failed requests separately from completed answers.

- industrial3b — 24/24 completed, 7/15 automatic matches, 9 for semantic review.
- industrial7b — 24/24 completed, 10/15 automatic matches, 9 for semantic review.
