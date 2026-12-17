# CPU benchmark protocol

## Paired Qwen2.5 0.5B and 3B comparison

Install [both verified GGUFs](llm-setup.md#choose-a-profile) and the pinned CPU runtime first.
Run in a quiet local environment with at least four logical CPUs. No pre-existing services
are needed. The driver alternates which model goes first, reaps each process before starting
the next and writes a new ignored directory under `benchmarks/results/llm/`.

```sh
python -m pip install -r benchmarks/llm/requirements.txt
python -m benchmarks.llm.compare --primary 20 --secondary 5 --warmups 1
```

The baseline uses four threads, 4,096 total context, one slot, 128 prompt tokens and a
32-token limit. It splits 20 steady waves across three process launches per model. Each launch
records its first request separately, runs warm-up waves and then measures steady inference.
Filesystem caches can be warm. Log timestamps bound the native load and initialization phase.
Process startup additionally includes checksum verification and readiness polling.

Secondary sweeps reuse the matching baseline and vary only the named factor. They cover prompts
of 128/512/1,024/2,048 tokens, limits of 32/128/256, threads of 1/2/4/8 when available and
contexts of 2,048/4,096/8,192. The concurrency block uses 1/2/4 clients with four fixed slots and
8,192 total context. The prefix block varies the final identifier of a 512-token prompt and
compares identical request sequences with KV reuse off and on. Inspect `cached_tokens` and
`prefill_tokens` to verify real reuse. Check actual output counts for early stops.

The driver saves per-request CSV/JSON, gateway events, wave checkpoints, native logs, host and
model details, per-phase comparison CSV/JSON, Markdown and PNGs. Rebuild just the report with
`python -m benchmarks.llm.report benchmarks/results/llm/RUN_DIRECTORY`. Wave RSS is measured for
the inference PID every 25 ms during HTTP activity. Inspect `validation.json` for pairing,
token count, cache behavior and metric completeness checks. The report weights average RSS
by sample count, uses sampled maxima and counts each concurrent wave once. Timing and CPU summaries use
successful requests. Timeouts are included in errors. Review short sweeps as exploratory.

## Individual experiments

Use the [local setup](llm-setup.md) and run from the repository root. No separately running
services are needed. Select either `--profile 0.5b` (default) or `--profile 3b`.
The driver owns a fresh CPU process and a real HTTP gateway for each case.
It uses random loopback ports and disables external publishing. The default experiment is A.

```sh
python -m benchmarks.llm.benchmark --experiments A B C D E F --warmups 1 --repeats 3
python -m benchmarks.llm.benchmark --experiments C --threads 1 2 4 6 --repeats 20
python -m benchmarks.llm.benchmark --experiments E --concurrency 1 2 --warmups 2 --repeats 20
```

| Case | Variable | Defaults |
|---|---|---|
| A | Complete rendered prompt tokens | `--prompts 128 512 1024` |
| B | Maximum completion tokens | `--outputs 32 128 256` |
| C | Decode and batch CPU threads together | `--threads 1 2 4` |
| D | Allocated context tokens | `--contexts 1024 2048 4096` |
| E | Simultaneous requests per wave | `--concurrency 1 2 4` |
| F | Model or quantization | Selected Q4 baseline plus explicitly supplied variants |

The baseline is 128 prompt tokens, up to 32 generated tokens, two CPU threads, one slot,
2048 context, batch 512, microbatch 256, temperature 0, top-p 1 and seed 42.
The driver uses the runtime chat template and tokenizer to adjust repeated padding. It submits
the token IDs and checks the runtime count on completion. Prompt caching and context shifting
are disabled. E holds server slots fixed at the largest requested concurrency and reserves
2048 tokens per slot for every case. Each repetition launches one wave and waits for all
responses. The bound is 16. Start with one or two on memory-constrained hosts.

Threads, batch sizes, context, slots, hardware and model changes require restarting the server.
The driver restarts between cases for comparable startup and warm-up conditions. First-wave
latency includes any first-use effects after the server's own initialization. Process launch to
readiness includes checksum verification, model loading, internal warm-up and health polling.
This is not an isolated weight-loading timer. Filesystem caches may be warm. One first wave,
then the configured warm-up waves, are kept separate from steady samples.

## Measurements

| Field | Meaning |
|---|---|
| `ttft_ms` | Monotonic time from submitting the backend completion to the first generated token ID or content. Includes backend queuing and transport. Empty metadata is ignored. |
| `first_text_ms` | First nonempty text at the gateway. Neither measurement includes browser rendering. |
| `total_latency_ms` | Submission through terminal backend frame or failure. Excludes preflight, tokenization, JSONL writes, publication and final client delivery. |
| `gateway_elapsed_ms` | Includes gateway preflight and tokenization through terminal frame or error. |
| `prompt_tokens`, `completion_tokens` | Native tokens_evaluated and tokens_predicted, with predicted_n fallback. Includes any counted EOS. Check stop_type for early stops. |
| `prefill_tokens`, `prefill_ms`, `prefill_tokens_per_second` | Native prompt_n, prompt_ms and prompt_per_second. Derived rate uses processed tokens divided by seconds. |
| `decode_ms`, `decode_tokens_per_second` | Native predicted_ms and predicted_per_second. When the rate is missing, b11429 uses (predicted_n − 1) divided by decode seconds because prompt logits supply token one. |
| `observed_stream_ms`, `observed_tokens_per_second` | Gateway first-to-last token span and subsequent received token IDs per second. Network buffering can group tokens. SSE chunks are never used as token counts. |
| `gateway_host_cpu_pct`, `gateway_host_used_bytes` | System CPU busy percentage from psutil deltas and total minus available RAM on the gateway host. Container visibility may differ. |
| `inference_cpu_pct`, `inference_rss_bytes` | Inference PID user plus system time divided by wall time, and RSS sampled at request end. 100% equals one core. Shared process measurements overlap during concurrency. RSS is not peak memory. |

All latencies are milliseconds unless marked seconds. Unsupported metrics are JSON null or
empty CSV cells. A failure before submission has no backend latency. The gateway reads
the backend independently of client writes, within the output bound. Native per-request
timings take precedence over derived rates. The server's private `/metrics` endpoint provides
aggregate counters for cross-checking. No per-request values are inferred from those counters.

## Results and repeatability

Each run creates a new ignored directory under `benchmarks/results/llm/`.

- `events.jsonl` records gateway events. `requests.csv` and `requests.json` add phase,
  case, wave, wave duration, target and request hash. Use request IDs to join.
- `summary.csv`, `summary.json` and `report.md` summarize steady waves only.
  Per-field median, nearest-rank p95 and sample counts use completed, available measurements.
  Counts and error rate retain failed and cancelled requests. Aggregate tokens/s uses
  successful completion tokens divided by summed wave wall seconds, including failures
  and gateway/client overhead. No overlapping latency sums are used.
- `run.json` records hardware, repetitions and cases that could not start. The command exits
  nonzero for failed cases or requests, including first and warm-up waves.

Run on an idle host with consistent CPU power policy, cooling and available RAM. Record image
digests or native compiler flags alongside the exported files. Compare equal request hashes
and model digests when varying hardware. Inspect actual generated lengths and cache counts.
Repeat full runs and vary case order between sessions to check thermal drift. Use at least
20 steady samples per case before interpreting tail latency. Three-sample p95 is the maximum.
Do not extrapolate laptop rates to ARM edge devices.

## Additional quantizations

Supply a trusted local GGUF and an ignored JSON file such as `tmp/q8.json` with exactly
these fields. Replace all placeholders, then run the command below. No variant is downloaded
automatically.

```json
{
  "path": "llm/models/alternative.gguf",
  "model": "REPOSITORY_ID",
  "revision": "PINNED_REVISION",
  "quantization": "Q8_0",
  "sha256": "REPLACE_WITH_64_LOWERCASE_HEX_DIGITS"
}
```

```sh
python -m benchmarks.llm.benchmark --experiments F --variant tmp/q8.json --repeats 20
```

F uses the same simple arithmetic question for each file and records exact match on the
expected integer. This catches basic regressions only. A representative reviewed set of
maintenance questions, factuality and abstention checks is needed before comparing
industrial answer quality. Verify labels and licensing independently for each model.
