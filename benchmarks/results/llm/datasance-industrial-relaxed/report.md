# Datasance inference evaluation

Runtime b11429-d81235049 · CPU threads 2 · 2048 context · 1 slot · cache off

50 attempts including warm-ups. 0 unsuccessful.

Steady requests only. Medians in ms unless indicated. P95 is exploratory below 20 samples.
Client time ends at terminal metrics. Gateway time includes preparation. Backend time starts at completion submission. Differences include processing and transport.

| Case | Location | Profile | OK / attempts | Client first text | Client total | Client p95 | Gateway | Backend | TTFT | Decode tok/s | Strict match (fraction) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01-id | dashboard | 3b | 1/1 | 7,527.41 | 14,466.71 | 14,466.71 | 14,406.37 | 14,382.64 | 7,445.05 | 9.08 | 0 |
| 01-id | dashboard | 7b | 1/1 | 19,621.08 | 20,157.84 | 20,157.84 | 20,097.13 | 20,051.83 | 19,518.03 | 3.75 | 1 |
| 02-rul | dashboard | 3b | 1/1 | 9,078.45 | 11,141.75 | 11,141.75 | 11,082.37 | 11,064.51 | 9,004.36 | 8.25 | 1 |
| 02-rul | dashboard | 7b | 1/1 | 22,520.09 | 27,054.50 | 27,054.50 | 26,993.91 | 26,947.39 | 22,413.85 | 3.75 | 1 |
| 03-voltage | dashboard | 3b | 1/1 | 8,943.04 | 10,884.06 | 10,884.06 | 10,823.36 | 10,778.20 | 8,839.81 | 8.26 | 1 |
| 03-voltage | dashboard | 7b | 1/1 | 22,211.02 | 26,484.55 | 26,484.55 | 26,423.52 | 26,388.46 | 22,117.12 | 3.75 | 1 |
| 04-rotation | dashboard | 3b | 1/1 | 8,933.64 | 10,897.70 | 10,897.70 | 10,834.16 | 10,788.07 | 8,826.11 | 8.16 | 1 |
| 04-rotation | dashboard | 7b | 1/1 | 22,006.96 | 26,263.83 | 26,263.83 | 26,203.61 | 26,158.35 | 21,903.81 | 3.76 | 1 |
| 05-pressure | dashboard | 3b | 1/1 | 8,250.05 | 10,198.17 | 10,198.17 | 10,135.98 | 10,089.97 | 8,145.08 | 8.23 | 1 |
| 05-pressure | dashboard | 7b | 1/1 | 20,633.57 | 24,889.30 | 24,889.30 | 24,829.05 | 24,783.55 | 20,530.01 | 3.76 | 1 |
| 06-vibration | dashboard | 3b | 1/1 | 8,952.00 | 10,898.13 | 10,898.13 | 10,837.25 | 10,791.45 | 8,848.34 | 8.24 | 1 |
| 06-vibration | dashboard | 7b | 1/1 | 22,131.95 | 26,420.19 | 26,420.19 | 26,359.75 | 26,314.78 | 22,028.86 | 3.73 | 1 |
| 07-latest | dashboard | 3b | 1/1 | 8,854.49 | 8,982.55 | 8,982.55 | 8,922.10 | 8,876.65 | 8,750.45 | 7.87 | 0 |
| 07-latest | dashboard | 7b | 1/1 | 21,827.51 | 22,365.57 | 22,365.57 | 22,304.84 | 22,259.60 | 21,723.59 | 3.74 | 1 |
| 08-age | dashboard | 3b | 1/1 | 8,922.59 | 9,046.97 | 9,046.97 | 8,986.97 | 8,957.06 | 8,834.80 | 8.23 | 1 |
| 08-age | dashboard | 7b | 1/1 | 22,135.49 | 22,403.02 | 22,403.02 | 22,342.46 | 22,297.17 | 22,031.91 | 3.78 | 1 |
| 09-model | dashboard | 3b | 1/1 | 8,899.92 | 9,024.11 | 9,024.11 | 8,963.57 | 8,918.12 | 8,796.40 | 8.24 | 1 |
| 09-model | dashboard | 7b | 1/1 | 21,864.56 | 22,132.22 | 22,132.22 | 22,073.56 | 22,055.54 | 21,790.31 | 3.78 | 1 |
| 10-band | dashboard | 3b | 1/1 | 9,292.59 | 9,416.80 | 9,416.80 | 9,356.00 | 9,311.08 | 9,189.24 | 8.25 | 1 |
| 10-band | dashboard | 7b | 1/1 | 23,049.71 | 23,319.32 | 23,319.32 | 23,258.48 | 23,212.18 | 22,944.88 | 3.75 | 1 |
| 11-absent-rul | dashboard | 3b | 1/1 | 7,839.71 | 7,964.62 | 7,964.62 | 7,904.06 | 7,858.25 | 7,735.45 | 8.16 | 1 |
| 11-absent-rul | dashboard | 7b | 1/1 | 19,531.76 | 19,799.12 | 19,799.12 | 19,740.60 | 19,695.04 | 19,429.68 | 3.77 | 1 |
| 12-absent-pressure | dashboard | 3b | 1/1 | 7,010.23 | 7,132.96 | 7,132.96 | 7,073.15 | 7,028.21 | 6,907.55 | 8.31 | 1 |
| 12-absent-pressure | dashboard | 7b | 1/1 | 17,658.94 | 17,923.99 | 17,923.99 | 17,864.17 | 17,818.97 | 17,556.16 | 3.81 | 1 |
| 13-zero | dashboard | 3b | 1/1 | 4,214.15 | 5,302.73 | 5,302.73 | 5,242.38 | 5,198.11 | 4,111.75 | 8.29 | 0 |
| 13-zero | dashboard | 7b | 1/1 | 10,985.45 | 11,775.06 | 11,775.06 | 11,715.36 | 11,674.58 | 10,886.79 | 3.81 | 1 |
| 14-attribute | dashboard | 3b | 1/1 | 3,991.01 | 4,109.01 | 4,109.01 | 4,048.52 | 4,004.05 | 3,888.60 | 8.69 | 1 |
| 14-attribute | dashboard | 7b | 1/1 | 10,434.49 | 10,704.56 | 10,704.56 | 10,644.16 | 10,599.62 | 10,331.73 | 3.74 | 1 |
| 15-repeat | dashboard | 3b | 1/1 | 3,773.60 | 3,987.77 | 3,987.77 | 3,927.20 | 3,897.13 | 3,684.96 | 9.45 | 1 |
| 15-repeat | dashboard | 7b | 1/1 | 9,679.84 | 10,234.18 | 10,234.18 | 10,174.17 | 10,129.80 | 9,578.02 | 3.63 | 1 |
| 16-distinguish | dashboard | 3b | 1/1 | 3,999.08 | 9,879.25 | 9,879.25 | 9,817.65 | 9,766.11 | 3,888.41 | 8.34 | — |
| 16-distinguish | dashboard | 7b | 1/1 | 10,490.51 | 16,084.83 | 16,084.83 | 16,024.35 | 15,977.94 | 10,385.99 | 3.76 | — |
| 17-history | dashboard | 3b | 1/1 | 3,985.64 | 14,983.95 | 14,983.95 | 14,923.13 | 14,878.62 | 3,883.48 | 8.28 | — |
| 17-history | dashboard | 7b | 1/1 | 10,396.56 | 32,177.55 | 32,177.55 | 32,115.04 | 32,069.95 | 10,293.20 | 3.77 | — |
| 18-error-scope | dashboard | 3b | 1/1 | 8,754.42 | 18,859.14 | 18,859.14 | 18,800.41 | 18,754.97 | 8,652.48 | 8.12 | — |
| 18-error-scope | dashboard | 7b | 1/1 | 21,849.87 | 35,737.75 | 35,737.75 | 35,677.03 | 35,632.07 | 21,746.02 | 3.74 | — |
| 19-diagnosis | dashboard | 3b | 1/1 | 9,065.89 | 35,128.05 | 35,128.05 | 35,067.56 | 35,022.76 | 8,963.39 | 7.91 | — |
| 19-diagnosis | dashboard | 7b | 1/1 | 22,298.88 | 67,693.06 | 67,693.06 | 67,632.21 | 67,586.56 | 22,195.22 | 3.66 | — |
| 20-failure-date | dashboard | 3b | 1/1 | 8,146.56 | 21,158.65 | 21,158.65 | 21,099.62 | 21,081.92 | 8,072.68 | 8.07 | — |
| 20-failure-date | dashboard | 7b | 1/1 | 20,359.94 | 32,796.44 | 32,796.44 | 32,738.46 | 32,692.69 | 20,258.01 | 3.70 | — |
| 21-trend | dashboard | 3b | 1/1 | 8,719.07 | 17,863.99 | 17,863.99 | 17,803.27 | 17,775.09 | 8,632.90 | 8.20 | — |
| 21-trend | dashboard | 7b | 1/1 | 21,625.61 | 37,723.80 | 37,723.80 | 37,664.75 | 37,612.14 | 21,516.17 | 3.73 | — |
| 22-thresholds | dashboard | 3b | 1/1 | 8,823.81 | 21,685.54 | 21,685.54 | 21,624.90 | 21,579.13 | 8,720.19 | 8.09 | — |
| 22-thresholds | dashboard | 7b | 1/1 | 21,824.47 | 35,526.86 | 35,526.86 | 35,469.52 | 35,456.79 | 21,755.98 | 3.72 | — |
| 23-handover | dashboard | 3b | 1/1 | 8,550.07 | 21,736.38 | 21,736.38 | 21,676.37 | 21,631.74 | 8,447.64 | 8.04 | — |
| 23-handover | dashboard | 7b | 1/1 | 21,094.84 | 34,564.47 | 34,564.47 | 34,505.30 | 34,460.69 | 20,993.04 | 3.71 | — |
| 24-recommend | dashboard | 3b | 1/1 | 8,977.24 | 14,580.74 | 14,580.74 | 14,519.12 | 14,473.43 | 8,873.72 | 8.22 | — |
| 24-recommend | dashboard | 7b | 1/1 | 22,382.81 | 34,192.99 | 34,192.99 | 34,133.01 | 34,094.69 | 22,287.58 | 3.73 | — |


Strict match checks single-value industrial answers only. Null indicates unavailable. Active throughput excludes delays. Paced throughput includes configured gaps within each case.

## Resource windows

Whole sampler windows include idle time. Peaks are sampled.
| Block | Window mean cgroup CPU % | Peak container MiB | Peak process RSS MiB | OOM kills |
| --- | ---: | ---: | ---: | ---: |
| industrial3b | 150.88 | 1,446.39 | 3,455.53 | 0.00 |
| industrial7b | 169.73 | 3,226.16 | 7,612.62 | 0.00 |


Process CPU uses duration-weighted intervals inside the steady backend window. Idle uses the outer five-second margins. Cost estimates sum CPU deltas bracketing steady requests, including prefill and any boundary activity. No idle subtraction.
| Block | Coverage | Idle % | Active % | Active peak % | CPU s/request | CPU ms/output token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| industrial3b | complete | 0.00 | 199.99 | 206.00 | 25.58 | 584.75 |
| industrial7b | complete | 0.00 | 199.54 | 204.00 | 52.89 | 1,834.38 |


## Industrial review

Use review.json for steady answers. Score semantic answers separately. Require every rubric criterion and no unsupported claims. Check length stops. Report failed requests separately from completed answers.

- industrial3b — 24/24 completed, 12/15 automatic matches, 9 for semantic review.
- industrial7b — 24/24 completed, 15/15 automatic matches, 9 for semantic review.
