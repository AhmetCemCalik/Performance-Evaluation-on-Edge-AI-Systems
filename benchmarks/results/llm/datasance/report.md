# Datasance inference evaluation

Runtime b11429-d81235049 · 1 CPU thread · 1024 context · 1 slot · cache off

7 attempts including warm-ups. 0 unsuccessful.

Steady requests only. Medians in ms unless indicated. P95 is exploratory below 20 samples.
Client time ends at terminal metrics. Gateway time includes preparation. Backend time starts at completion submission. Differences include processing and transport.

| Case | Location | Profile | OK / attempts | Client first text | Client total | Client p95 | Gateway | Backend | TTFT | Decode tok/s | Strict match (fraction) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| turkey | dashboard | 0.5b | 5/5 | 1,169.90 | 2,791.43 | 2,807.77 | 2,735.25 | 2,691.26 | 1,070.70 | 19.09 | — |


Strict match checks single-value industrial answers only. Null indicates unavailable. Active throughput excludes delays. Paced throughput includes configured gaps within each case.

## Resource windows

Whole sampler windows include idle time. Peaks are sampled.
| Block | Mean CPU % | Peak container MiB | Peak process RSS MiB | OOM kills |
| --- | ---: | ---: | ---: | ---: |
| pilot05 | 8.17 | 116.86 | 592.78 | 0.00 |

