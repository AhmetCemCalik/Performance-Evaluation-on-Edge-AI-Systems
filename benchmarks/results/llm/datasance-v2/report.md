# Datasance inference evaluation

Runtime b11429-d81235049 · 1 CPU thread · 1024 context · 1 slot · cache off

156 attempts including warm-ups. 0 unsuccessful.
Different timeout ceilings: [190, 300.0] seconds. All requests completed.

Steady requests only. Medians in ms unless indicated. P95 is exploratory below 20 samples.
Client time ends at terminal metrics. Gateway time includes preparation. Backend time starts at completion submission. Differences include processing and transport.

| Case | Location | Profile | OK / attempts | Client first text | Client total | Client p95 | Gateway | Backend | TTFT | Decode tok/s | Strict match (fraction) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| p128-o128 | dashboard | 0.5b | 5/5 | 2,648.29 | 9,505.35 | 9,563.80 | 9,446.83 | 9,400.51 | 2,546.39 | 18.53 | — |
| p128-o128 | dashboard | 3b | 5/5 | 10,691.67 | 33,573.89 | 33,626.90 | 33,520.05 | 33,477.28 | 10,596.93 | 5.55 | — |
| p128-o32 | dashboard | 0.5b | 20/20 | 2,641.47 | 4,293.75 | 4,323.01 | 4,234.39 | 4,198.45 | 2,544.39 | 18.74 | — |
| p128-o32 | dashboard | 3b | 20/20 | 10,726.80 | 16,255.90 | 16,319.19 | 16,200.95 | 16,163.87 | 10,629.12 | 5.61 | — |
| p128-o32 | gateway | 0.5b | 20/20 | 2,592.32 | 4,250.04 | 4,275.12 | 4,245.79 | 4,204.65 | 2,547.69 | 18.72 | — |
| p128-o32 | gateway | 3b | 20/20 | 10,669.15 | 16,215.05 | 16,251.82 | 16,211.03 | 16,171.19 | 10,622.21 | 5.60 | — |
| p128-o64 | dashboard | 0.5b | 5/5 | 2,651.96 | 6,027.02 | 6,045.11 | 5,968.09 | 5,914.50 | 2,542.96 | 18.68 | — |
| p128-o64 | dashboard | 3b | 5/5 | 10,686.20 | 21,786.68 | 21,841.92 | 21,731.12 | 21,694.22 | 10,585.29 | 5.67 | — |
| p256-o32 | dashboard | 0.5b | 5/5 | 5,172.22 | 6,890.41 | 6,907.93 | 6,835.13 | 6,789.46 | 5,072.43 | 18.10 | — |
| p256-o32 | dashboard | 3b | 5/5 | 21,270.74 | 26,866.93 | 26,933.85 | 26,807.36 | 26,764.54 | 21,173.18 | 5.54 | — |
| p512-o32 | dashboard | 0.5b | 5/5 | 10,366.95 | 12,190.75 | 12,216.49 | 12,136.83 | 12,090.48 | 10,277.85 | 17.04 | — |
| p512-o32 | dashboard | 3b | 5/5 | 43,060.79 | 49,084.49 | 49,146.89 | 49,022.16 | 48,992.64 | 42,970.70 | 5.15 | — |
| p768-o32 | dashboard | 0.5b | 5/5 | 15,784.52 | 17,707.76 | 17,752.23 | 17,651.38 | 17,612.99 | 15,692.02 | 16.18 | — |
| p768-o32 | dashboard | 3b | 5/5 | 65,695.19 | 71,991.94 | 72,005.46 | 71,932.15 | 71,880.26 | 65,592.76 | 4.93 | — |
| turkey | dashboard | 0.5b | 5/5 | 1,175.52 | 2,806.03 | 2,832.72 | 2,748.22 | 2,705.14 | 1,075.77 | 19.08 | — |
| turkey | dashboard | 3b | 5/5 | 4,642.11 | 10,094.53 | 10,140.20 | 10,033.05 | 9,987.92 | 4,539.14 | 5.69 | — |


Strict match checks single-value industrial answers only. Null indicates unavailable. Active throughput excludes delays. Paced throughput includes configured gaps within each case.

## Resource windows

Whole sampler windows include idle time. Peaks are sampled.
| Block | Window mean cgroup CPU % | Peak container MiB | Peak process RSS MiB | OOM kills |
| --- | ---: | ---: | ---: | ---: |
| edge05 | 44.62 | 121.56 | 596.89 | 0.00 |
| edge3b | 62.63 | 1,401.22 | 3,409.87 | 0.00 |
| gw05 | 42.80 | 121.31 | 596.89 | 0.00 |
| gw3b | 74.07 | 1,401.04 | 3,409.87 | 0.00 |
| output05 | 50.74 | 122.25 | 597.54 | 0.00 |
| output3b | 84.24 | 1,415.75 | 3,424.08 | 0.00 |
| pilot05b | 30.01 | 117.18 | 592.80 | 0.00 |
| pilot3b | 52.85 | 1,388.34 | 3,397.53 | 0.00 |
| prompt05 | 68.00 | 122.11 | 597.54 | 0.00 |
| prompt3b | 92.61 | 1,415.65 | 3,424.08 | 0.00 |


Process CPU uses duration-weighted intervals inside the steady backend window. Idle uses the outer five-second margins. Cost estimates sum CPU deltas bracketing steady requests, including prefill and any boundary activity. No idle subtraction.
| Block | Coverage | Idle % | Active % | Active peak % | CPU s/request | CPU ms/output token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| edge05 | complete | 0.00 | 100.01 | 102.00 | 4.21 | 131.67 |
| edge3b | complete | 0.00 | 99.99 | 104.00 | 16.18 | 505.67 |
| gw05 | complete | 0.00 | 100.10 | 104.00 | 4.22 | 132.00 |
| gw3b | complete | 0.00 | 99.97 | 102.00 | 16.18 | 505.62 |
| output05 | complete | 0.00 | 100.14 | 102.00 | 7.69 | 80.10 |
| output3b | complete | 0.00 | 100.02 | 104.00 | 27.61 | 287.65 |
| pilot05b | complete | 0.00 | 99.90 | 102.00 | 2.72 | 84.88 |
| pilot3b | complete | 0.00 | 100.04 | 102.00 | 10.01 | 312.75 |
| prompt05 | complete | 0.00 | 99.98 | 102.00 | 12.18 | 380.69 |
| prompt3b | complete | 0.00 | 99.98 | 102.00 | 49.16 | 1,536.29 |

