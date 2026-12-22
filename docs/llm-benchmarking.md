# CPU benchmark protocol

The submitted runs are archived in [the results tree](../benchmarks/results/llm/). Run new experiments only in an isolated research copy with unused output paths. Review captures and raw responses privately before staging anything. See [the project overview](../README.md) for offline verification and [the experiment log](evaluation/experiment-log.md) for the final protocol.

## Paired Qwen2.5 0.5B and 3B comparison

Install [both verified GGUFs](llm-setup.md#choose-a-profile) and the pinned CPU runtime first.
Run in a quiet local environment with at least four logical CPUs. No pre-existing services
are needed. The driver alternates which model goes first, reaps each process before starting
the next and writes a new directory under `benchmarks/results/llm/`.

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

Each run creates a new directory under `benchmarks/results/llm/`.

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

## Datasance evaluation (operator controlled)

Use the existing gateway with one thread, one slot, 1024 context, cache off and b11429.
Reserve a quiet window. The runner serializes its own requests only. Run one block
at a time and review results before continuing. No service changes are required.

### Prepare locally

From the repository root with the existing benchmark virtual environment active,
generate two shell paste blocks. Each creates a private temporary directory,
verifies the files, and enters that directory. They require a POSIX shell,
mktemp, base64, gzip, wc and sha256sum. The clients also need Python and HTTPX.

```sh
D=benchmarks/results/llm/datasance-v2
mkdir -p "$D/raw"
python -m benchmarks.llm.transfer client > "$D/client.paste"
python -m benchmarks.llm.transfer sampler > "$D/sampler.paste"
```

Use separate interactive sessions. Copy a complete paste block from the Mac
with `pbcopy < "$D/sampler.paste"` or `pbcopy < "$D/client.paste"`.
Paste into the corresponding session and wait for “Verified files” before
continuing. Keep sessions open until export. If the shell drops a large paste,
enter the opening lines, then each heredoc and checksum, then the closing lines.
Never paste a key. The client reads the existing container environment.

### Resource preflight and pilot

1. Open `potctl exec microservice inference/industrial-llama -n pot-demo`.
   Paste the sampler block. Run `sh resources.sh preflight`. Check cpu.max,
   memory headroom, previous OOM and throttling counters. Blank fields mean
   unavailable. Confirm the cgroup scope. Host-visible MemAvailable is separate.
   Missing utilities or counters should be reported, without changing the image.
2. Open `potctl exec microservice inference/industrial-dashboard -n pot-demo`.
   Paste the client block and check `python -B remote.py --help`.
3. Prepare both shells and the client command **before** starting capture.
   Check that preflight reports membership=1, a unique PID, a 19-digit unix_ns
   value and readable counters. Keep the same host clock for gateway and runtime.
   Save the preflight output separately for provenance. Use a fresh stem for each
   block. In the llama session run

```sh
B=pilot05b
sh resources.sh capture "$B.csv" 600 & sampler=$!
sleep 6
kill -0 "$sampler" && echo READY
```

4. After READY, immediately run one block in the client session.

```sh
python -B remote.py dashboard pilot pilot05b.jsonl --profile 0.5b
```

5. As soon as the client finishes (also on error), return to the same llama
   shell. Signal only the file-based sampler, then wait for the post-roll.

```sh
: > "$B.csv.stop"
wait "$sampler" && echo COMPLETE
```

Sampling is every 500 ms plus collection overhead. The sampler takes 13 tail
samples (about six seconds), then exits. The cap of 600 samples (~5 minutes)
is a safety ceiling. Capture accepts 30–3600 samples including the tail.
A cap exit or interrupted capture lacks the final marker and is incomplete.
Use the matching filename in both shells. Never run two blocks simultaneously.

The pilot uses “Where is Turkey?” twice for warm-up and five times for measurement.
The client sends bearer-authenticated POSTs to the configured LLM_GATEWAY_URL.
One request runs at a time, with three seconds between attempts, a 190-second
deadline and no retries. Authorization, busy, identity, configuration or context
errors stop the block, as do two consecutive failures. Interrupt with Ctrl+C
if necessary. Each attempt is flushed separately. Use fresh filenames each run.
If resource sampling ends early, treat coverage as partial.

### Retrieve and analyze

After completion run `sh export.sh pilot05b.jsonl` in the dashboard session
and `sh export.sh pilot05b.csv` in the runtime session. For each, copy only the
BEGIN-LLM through END-LLM lines inclusive, including the checksum. On the Mac
use the first command after copying the client output and the second after
copying the sampler output. Alternatively save each block in a plain text file.
Skip the sampler capture and CSV import if unavailable.

```sh
pbpaste > "$D/client.capture"
pbpaste > "$D/sampler.capture"
python -m benchmarks.llm.transfer import "$D/client.capture" "$D/raw/pilot05b.jsonl"
python -m benchmarks.llm.transfer import "$D/sampler.capture" "$D/raw/pilot05b.csv"
python -m benchmarks.llm.report --remote --same-clock "$D"
```

Exports are SHA-256 verified and capped at 512 KiB for JSONL and 1 MiB for CSV
before compression. Mixed deadlines require identical pacing, complete successful
blocks and every attempt below the shortest deadline. Use matching
file stems for each request block and its resource window. If interrupted, export
completed lines only. Re-run the report after each import. Check validation.json
for partial schedules and failures, then report.md, comparison.csv, requests.json
and performance.png. Resource windows include idle gaps and sampler overhead.
Resource summaries and timelines separate container usage from process RSS
and CPU. CPU 100% means one core. The lifetime peak may predate the run.
Use --same-clock only after confirming the gateway and runtime share a UTC
clock on lab-test. Omit it for unknown timing. The gateway timestamp plus
gateway_elapsed_ms estimates backend end. Subtract total_latency_ms for start.
Client wall time is not used for alignment. The sampler records Unix ns and
uptime. Stages 1/2/3 denote capture, tail and clean end. Analysis requires
at least 5 s before/after, no >1 s gaps or >50 ms wall/uptime divergence,
stable identity and a successful full request schedule. Legacy uptime-only
windows cannot be aligned.

Whole-window CPU includes idle time. Idle CPU uses complete intervals in the
outer five-second margins. Active CPU uses complete intervals inside steady
backend windows with a 50 ms guard. Costs sum counter deltas from samples
bracketing each steady window and divide by requests or actual generated
tokens. They include prefill and possible boundary work. Treat these as block
estimates under exclusive use. Do not infer exact per-request or decode-only
CPU cost. Inspect raw counters and timestamps for interference before publishing.
The preflight checks cgroup v2 membership and reports GGUF mapping RSS/PSS
if readable. File-backed RSS and cgroup file charges can differ.

### Later blocks, each separately authorized

The industrial command below describes the original v1 protocol. For the
completed frozen v2 study and offline figures see the [experiment log](evaluation/experiment-log.md).

For gateway-local measurements open
`potctl exec microservice inference/industrial-llm-gateway -n pot-demo` and
paste the client block. The gateway location uses loopback port 18080.
Run each command separately, never as an unattended list.

| Location | Command | Warm-up + measured |
|---|---|---|
| Gateway | `python -B remote.py gateway primary gw05.jsonl --profile 0.5b` | 2 + 20 |
| Dashboard | `python -B remote.py dashboard primary edge05.jsonl --profile 0.5b` | 2 + 20 |
| Dashboard | `python -B remote.py dashboard prompt prompt05.jsonl --profile 0.5b` | 1 + 15 |
| Dashboard | `python -B remote.py dashboard completion output05.jsonl --profile 0.5b` | 1 + 10 |
| Dashboard | `python -B remote.py dashboard industrial industrial05.jsonl --profile 0.5b` | 1 + 24 |

Each sensitivity block warms up its first case. Primary is 128 input / 32 output
limit. Prompt varies input to 256, 512 and 768. Completion varies the cap to 64
and 128. Industrial repeats eight structured cases three times and checks strict
single-value answers including UNKNOWN and zero. These checks do not assess
open-ended explanation quality. All requests use temperature 0, top-p 1 and
seed 42. Frozen Qwen ChatML counts include system, context and assistant prefix.
The gateway's returned counts must agree. Local rendering differences stop a block.

Keep the same bundle, case order and pacing for later comparisons. Before a manual
3B switch verify licensing, spare host RAM (project planning margin 6 GiB),
container limits, storage, swap and OOM headroom. Review both profiles, managed
model attachment and explicit GGUF path. Only after manual verification, use
`--profile 3b` with new filenames. The flag selects expectations only.
Import the resulting blocks under the same raw directory for paired tables.

## Relaxed industrial blocks

Use the [in-place switch](llm-deployment.md#industrial-comparison-on-lab-test--operator-only).
Both profiles use 2 threads, context 2048, 1 CPU slot, no cache and the same frozen
questions, contexts, grading and order. Only the caps change to 64 strict / 256 semantic.
Compare the new 3B and 7B directly. Relative to historical 3B, threads and context
also change. No new snapshot is needed.

**Mac**, repository root, activated environment. Keep this shell open.

```sh
umask 077
D=benchmarks/results/llm/datasance-industrial-relaxed
python -m benchmarks.llm.relaxed
pbcopy < "$D/client.paste"
```

Open `potctl exec microservice inference/industrial-dashboard -n pot-demo` in another terminal
and paste. After verification, run this smoke check in that **dashboard shell**.
Set P consistently in each shell. For the second run change 3b to 7b.

```sh
P=3b
python -B - "$P" <<'PY'
import asyncio, sys, time, remote as r
async def smoke():
    task = r.workload(r.RELAXED)["01-id"]
    row = dict(profile=sys.argv[1], experiment=r.RELAXED)
    async with r.gateway("dashboard", 300) as client:
        print((await client.get("/health")).raise_for_status().json())
        start = time.perf_counter()
        await r.receive(client, row, task, set(), lambda: (time.perf_counter()-start)*1000)
        assert row["status"] == "completed", row.get("error")
        print(row["model"], row["threads"], row["context"], row["completion_tokens"], row["stop_type"])
asyncio.run(smoke())
PY
```

On the Mac run `pbcopy < "$D/sampler.paste"`. Open a fresh
`potctl exec microservice inference/industrial-llama -n pot-demo` after each switch,
paste, then run in the **runtime shell**. Check membership, headroom and counters
before starting capture.

```sh
P=3b
B=industrial$P
sh resources.sh preflight
sh resources.sh capture "$B.csv" 3600 & sampler=$!
sleep 6
kill -0 "$sampler" && echo READY
```

At READY run in the **dashboard shell**. One warm-up and 24 measured requests run
sequentially. The client uses the gateway directly, bypassing the dashboard UI cap.

```sh
python -B remote.py dashboard industrial-relaxed "industrial$P.jsonl" --profile "$P" --timeout 300
```

Immediately on return, even on failure, run in the **runtime shell**.

```sh
: > "$B.csv.stop"
wait "$sampler"
sh export.sh "$B.csv"
```

Copy the marked block, then on the **Mac** run the first four commands below.
Next in the dashboard shell run `sh export.sh "industrial$P.jsonl"` and copy its
marked block before the second import. Confirm the shared gateway/runtime clock
before using `--same-clock`. A sampler cap exit (~30 minutes) means incomplete coverage.

```sh
P=3b
B=industrial$P
pbpaste > "$D/$B-sampler.capture"
python -m benchmarks.llm.transfer import "$D/$B-sampler.capture" "$D/raw/$B.csv"
# After copying the dashboard block
pbpaste > "$D/$B-client.capture"
python -m benchmarks.llm.transfer import "$D/$B-client.capture" "$D/raw/$B.jsonl"
python -m benchmarks.llm.report --remote --same-clock "$D"
python -m benchmarks.llm.relaxed
```

Review `validation.json` and `review.json` before switching. Give the AI reviewer
the nine semantic entries per profile with model and block labels hidden. Require
every frozen criterion and no unsupported claim for Pass. Use Fail for clear misses
and Review for ambiguity. Judge only visible text. Record the AI-assisted assessments
in `$D/semantic.json`, keyed by request ID, each value an object with `grade` and
a short `reason`. Rerun `python -m benchmarks.llm.relaxed` to refresh
`docs/evaluation/figures/09-relaxed-quality.{png,pdf}`. Keep these judgments
provisional until human review.
