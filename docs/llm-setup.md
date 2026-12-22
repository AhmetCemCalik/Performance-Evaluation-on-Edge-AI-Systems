# Standalone CPU inference

Run from the repository root. No dashboard, ONNX, NATS, credentials or plant data are needed.
The Python gateway serves SSE on loopback port 18080. A persistent llama.cpp server listens on
loopback port 18081. Only the gateway needs to access the raw server. Never expose the raw server,
including its metrics, to a public network.

## Install

Use Python 3.12 for a new environment, curl and sha256sum or shasum.
The local tests also ran with Python 3.9.6. Keep these packages separate from the existing project.

```sh
python3 -m venv llm/.venv
. llm/.venv/bin/activate
python -m pip install -r llm/requirements.txt
sh llm/download.sh
llama-server --version
```

Use [llama.cpp b11429](https://github.com/ggml-org/llama.cpp/releases/tag/b11429)
(commit prefix `d81235049`). Use the matching release binary on PATH or build with
Git, CMake, a C++ compiler and OpenSSL development headers. Use a fresh build directory.

```sh
git clone --depth 1 --branch b11429 https://github.com/ggml-org/llama.cpp.git tmp/llama-b11429
cmake -S tmp/llama-b11429 -B tmp/llama-b11429/build -DCMAKE_BUILD_TYPE=Release \
  -DLLAMA_BUILD_NUMBER=11429 -DGGML_METAL=OFF -DGGML_CUDA=OFF -DLLAMA_BUILD_TESTS=OFF
cmake --build tmp/llama-b11429/build --config Release --target llama-server -j 2
export PATH="$PWD/tmp/llama-b11429/build/bin:$PATH"
llama-server --version
```

[Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF)
is a small conversational model with an Apache-2.0 license. Retain the license and applicable
notices when redistributing it. This is an evaluation model. Validate any maintenance advice
with a qualified operator. The launcher checks the file digest before every server start.

| Property | Pinned value |
|---|---|
| Model repository | `Qwen/Qwen2.5-0.5B-Instruct-GGUF` |
| Revision | `9217f5db79a29953eb74d5343926648285ec7e67` |
| File | `llm/models/qwen2.5-0.5b-instruct-q4_k_m.gguf` |
| Size | 491,400,032 bytes, about 469 MiB |
| SHA-256 | `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db` |

### Choose a profile

The default is `0.5b`. The larger [3B Q4_K_M file](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/tree/7dabda4d13d513e3e842b20f0d435c732f172cbe)
uses the [Qwen Research License](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/blob/7dabda4d13d513e3e842b20f0d435c732f172cbe/LICENSE).
Use it only for non-commercial research or evaluation unless separately licensed by Alibaba Cloud.
Review the attribution and redistribution terms before transferring any weights.

| Property | 3B pin |
|---|---|
| Model repository | `Qwen/Qwen2.5-3B-Instruct-GGUF` |
| Revision | `7dabda4d13d513e3e842b20f0d435c732f172cbe` |
| File | `llm/models/qwen2.5-3b-instruct-q4_k_m.gguf` |
| Size | 2,104,932,768 bytes, about 1.96 GiB |
| SHA-256 | `626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d` |

The [official 7B Q4_K_M release](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF/tree/bb5d59e06d9551d752d08b292a50eb208b07ab1f)
uses two GGUF shards (4.68 GB combined, Apache-2.0). Keep both original filenames
in one directory. The launcher checks both digests and opens shard 00001.
Gateway metrics identify it by `sha256` and the second shard by `second_sha256`.
Both services and the downloader use [the same pins](../llm/profiles.tsv).
From the repository root choose the desired profile to download or verify.

```sh
LLM_PROFILE=0.5b sh llm/download.sh
LLM_PROFILE=3b sh llm/download.sh
LLM_PROFILE=7b sh llm/download.sh
```

Keep GGUF files outside images and Git. The three profiles use about 6.8 GiB together.
Allow additional space for Python, build files, images and logs. For the small model plan for
1.5–2 GiB free RAM for inference and 256–512 MiB for the gateway initially. For 3B start on
a separate host with at least 6 GiB of spare RAM and check actual RSS and swap under load.
The 3B model used about 3.8 GiB RSS on the local M5 in the four-thread baseline. GGUF
file size alone understates the working set. Leave capacity for the OS and other services.

## Run

For an automatic test, activate the environment, make sure the pinned server is on PATH and run

```sh
python -m unittest discover -s tests/llm -v
python -m tests.llm.smoke
# With the second model present
python -m tests.llm.smoke --profile 3b
```

The smoke test starts its own temporary loopback ports, verifies the model, streams a response,
cancels a second request, checks JSONL and a loopback Core NATS protocol mock, and stops its own
processes. The unit tests require no model. For interactive use start the persistent server in
one terminal and the gateway in a second terminal with the same runtime configuration.
Replace `0.5b` with `3b` or `7b` in **both** terminals to use a larger model. Stop the two local
foreground processes before switching. Remove manual model overrides when selecting a profile.

```sh
# Terminal 1
LLM_PROFILE=0.5b sh llm/server.sh
```

```sh
# Terminal 2
. llm/.venv/bin/activate
LLM_PROFILE=0.5b python -m llm.gateway
```

```sh
# Terminal 3
curl -fsS http://127.0.0.1:18080/health
curl -N -H 'Content-Type: application/json' http://127.0.0.1:18080/generate \
  -d '{"prompt":"Explain remaining useful life in one sentence.","max_tokens":64}'
curl -N -H 'Content-Type: application/json' http://127.0.0.1:18080/generate \
  -d '{"prompt":"Explain this supplied example and list unknowns.","context":{"machine_id":25,"model":"model4","age":16,"rul_hours":42.5,"telemetry":{"volt":173.6,"rotate":532.4,"pressure":108.2,"vibration":43.6},"recent_errors":["error1"]}}'
```

The second request contains synthetic inputs. Only `machine_id` is required inside optional
`context`. Missing fields are omitted. The gateway makes no machine-data queries.
Keep supplied context, predicted RUL and unverified generated explanations visually separate.
A prompt alone cannot guarantee factual responses.

A POST accepts `prompt`, optional `context`, `max_tokens` (1–2048, default 128),
`temperature` (0–2, default 0), `top_p` (0–1 exclusive of zero, default 1)
and `seed` (default 42). Invalid inputs return HTTP 422 before inference.
Read SSE events until `metrics`. The `metadata` event contains request ID, model and supplied
context. Each `generated` event has a text fragment. HTTP 200 opens the stream.
Check terminal `status` for success. Missing terminal events indicate interruption.
The local file defaults to `benchmarks/results/llm/events.jsonl`. Stop both foreground
processes with Ctrl-C.

## Configuration

| Variables | Defaults or use |
|---|---|
| `LLM_PROFILE`, `LLM_MODEL_DIR` | Both services use the same profile. Server weights default to llm/models locally and /models in Docker. |
| `LLM_CACHE_PROMPT` | Gateway only. False by default. True permits KV reuse in a shared slot. Keep disabled for confidential or multi-user traffic. |
| `LLM_THREADS`, `LLM_CONTEXT`, `LLM_SLOTS` | 2, 2048 total, 1. Set identically for both processes. Context must be divisible by 256 times slots. |
| `LLM_MODEL_PATH`, `LLM_BINARY`, `LLM_PORT`, `LLM_BIND` | Server only. Verified local file, llama-server, 18081, 127.0.0.1. |
| `LLM_SHA256` | Both processes. Use the actual trusted digest of the selected artifact. |
| `LLM_MODEL`, `LLM_REVISION`, `LLM_QUANTIZATION` | Gateway labels for alternative models. Change with the digest. |
| `LLM_BACKEND`, `LLM_TIMEOUT` | Gateway backend origin and whole operation deadline in seconds. Defaults to http://127.0.0.1:18081 and 180. |
| `LLM_GATEWAY_BIND`, `LLM_API_KEY` | Loopback by default. Non-loopback requires a private bearer key of at least 24 characters. Send it as an Authorization Bearer header. |
| `LLM_HARDWARE`, `LLM_PID` | Inference hardware label and optional local llama-server PID. Omit PID across containers or hosts. |
| `LLM_METRICS` | Writable JSONL path. Rotate or retain under a local storage policy. |
| `LLM_NATS_ENABLED` | False by default. When enabled, use dedicated `NATS_SERVER_URL` and optionally `NATS_CREDS_PATH`. |

Use one gateway process. A configured backend alias encodes the verified model hash, thread
count, context and slots. The gateway checks it along with build, health and context before
inference. The [native server API](https://github.com/ggml-org/llama.cpp/blob/b11429/tools/server/README.md)
supplies chat formatting, tokenization, completion and timing fields. See
[benchmarking](llm-benchmarking.md) and [private deployment](llm-deployment.md).
