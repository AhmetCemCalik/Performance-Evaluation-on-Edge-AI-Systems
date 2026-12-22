# Historical LLM deployments

These operator notes preserve earlier comparisons and first-install drafts. For the submitted system use the [final deployment guide](../rul-deployment/README.md). Never overwrite existing release tags or apply experimental settings to the shared deployment.

## Industrial comparison on lab-test · operator only

Use this section for **existing** services. The original first-install guide follows below.
Run 3B first, then replace it with 7B. Confirm spare RAM and two available CPU threads,
parent/container limits, swap and disk space before switching. For 7B allow at least
4.68 GB just for the two files plus staging space. Confirm registry ID 3, both files
mounted together, UID 10001 read access, and authorization for the gateway to use
`rul-dashboard-llm/api-key`. Clear any stale inline key or command override securely.
Keep the existing Service and routes unchanged.

From the repository root, build and publish both updated registries of model pins once.

```sh
docker buildx build --platform linux/amd64,linux/arm64 -f docker/llama.Dockerfile -t accalik/industrial-llama:b11429-3 --push .
docker buildx build --platform linux/amd64,linux/arm64 -f docker/llm-gateway.Dockerfile -t accalik/industrial-llm-gateway:0.3.0 --push .
potctl deploy -n pot-demo -f rul-deployment/experiments/qwen25-7b-q4km.yaml
```

The 3B Model is already registered. Wait for the 7B artifact before selecting 7B.
Drain requests and use stop-before-start replacement on the existing identities.
Check that the old process has exited and only the selected model is mounted.
Run the two deployment commands separately, waiting for runtime health before the gateway.

```sh
P=3b  # later repeat with P=7b
potctl deploy -n pot-demo -f "rul-deployment/experiments/llama-$P-relaxed.yaml"
potctl deploy -n pot-demo -f "rul-deployment/experiments/llm-gateway-$P-relaxed.yaml"
potctl get microservices -n pot-demo
```

To roll back, restore the previous matched 3B runtime and gateway configuration
with secure secret injection. Keep the shared Service. See the
[industrial block commands](llm-benchmarking.md#relaxed-industrial-blocks).

## Original standalone installation

Only the authorized operator may perform these steps. Neither draft has been tested against
Datasance. Keep these services independent of the producer, processor, ONNX and dashboard.
Do not apply the whole deployment directory.

## Model selection and compatibility

The two drafts follow the v3 Microservice, application, image, env and service-account
patterns of the existing manifests. The private volume, route, broker provisioning, agent
and registry placeholders still require operator confirmation. The drafts select `0.5b`.
For an authorized evaluation of `3b`, change `LLM_PROFILE` on both new services, mount the
corresponding [verified file](llm-setup.md#choose-a-profile) under `/models`, and remove stale
`LLM_MODEL_PATH`, digest or label overrides. The model filename is selected automatically.
Do not use the 3B weights commercially without a separate license. Keep only the selected
artifact on the deployment volume. Both images must include the same profile registry.

Keep prompt caching disabled for shared or sensitive workloads. Check target RAM and thermal
headroom with the actual planned context and concurrency. Try the larger profile on a separate
test host first with at least 6 GiB of available RAM. The local M5 baseline used about
3.8 GiB RSS for 3B inference alone. This planning margin needs verification on the target.
During a manual switch, drain the new gateway, replace the LLM process, verify
health and then start the matching gateway. The gateway returns 503 on a profile mismatch.

## Local image verification

Use the repository root as build context. Dockerfile-specific allowlists exclude weights,
datasets and unrelated files. The server uses the [official CPU image](https://github.com/ggml-org/llama.cpp/blob/b11429/docs/docker.md)
and a validation wrapper. Both images run as numeric non-root users. Confirm the versioned
manifest and architecture before publishing. Retain the resolved digests with the experiment.

```sh
docker buildx imagetools inspect ghcr.io/ggml-org/llama.cpp:server-b11429
docker build -f docker/llama.Dockerfile -t industrial-llama:b11429-2 .
docker build -f docker/llm-gateway.Dockerfile -t industrial-llm-gateway:0.2.0 .
export LLM_PROFILE=0.5b
docker network create llm-private
docker run -d --name local-llama --network llm-private -e LLM_PROFILE \
  --mount "type=bind,src=$PWD/llm/models,dst=/models,readonly" industrial-llama:b11429-2
export LLM_API_KEY="$(openssl rand -hex 32)"
docker run -d --name local-llm-gateway --network llm-private -e LLM_PROFILE \
  -p 127.0.0.1:18080:18080 -e LLM_API_KEY \
  -e LLM_BACKEND=http://local-llama:18081 industrial-llm-gateway:0.2.0
docker logs --tail 30 local-llama
docker logs --tail 30 local-llm-gateway
curl -fsS http://127.0.0.1:18080/health
curl -N -H "Authorization: Bearer $LLM_API_KEY" -H 'Content-Type: application/json' \
  -d '{"prompt":"Explain the term prefill."}' http://127.0.0.1:18080/generate
```

Use the local test key only for this disposable run. The server has no published port.
Only trusted services may join this network. Default container logs are ephemeral. If needed,
copy `/data/events.jsonl` to an ignored local results directory before removing the test
containers. Remove only these local test resources.

```sh
docker stop local-llm-gateway local-llama
docker rm local-llm-gateway local-llama
docker network rm llm-private
unset LLM_API_KEY LLM_PROFILE
```

## Manual image publication

After successful local checks, use a private registry namespace you control and an authorized
multi-platform buildx builder. These two commands publish images. Substitute the actual
namespace in the export before running them.

```sh
export REGISTRY=registry.example.com/your-namespace
docker buildx build --platform linux/arm64,linux/amd64 -f docker/llama.Dockerfile \
  -t "$REGISTRY/industrial-llama:b11429-2" --push .
docker buildx build --platform linux/arm64,linux/amd64 -f docker/llm-gateway.Dockerfile \
  -t "$REGISTRY/industrial-llm-gateway:0.2.0" --push .
```

If the builder lacks multi-platform support, use a native build for each required architecture
with distinct tags and set each manifest image accordingly. Inspect the published architectures
and pin approved immutable image digests wherever supported.

## Operator checklist

1. Review only [llama.yaml](../rul-deployment/experiments/llama.yaml) and
   [llm-gateway.yaml](../rul-deployment/experiments/llm-gateway.yaml). Replace all `REVIEW-` and
   `REGISTRY` values. Confirm the application, private registry selection, role, agent,
   architecture keys, volume mapping, schedule and private networking in your EdgeOps version.
   The existing manifests show both registry styles. Confirm which is appropriate.
2. Check CPU and RAM headroom first. Prefer a spare node. On a shared Raspberry Pi start with
   one CPU thread, one slot and 1024–2048 context. Allow about 1.5–2 GiB free for inference,
   256–512 MiB for the gateway and additional OS headroom. Check storage for the 469 MiB GGUF,
   images and logs. Verify cooling, swap activity and telemetry lag under normal production
   load before adding concurrency. Stop the new workload if replay or ONNX latency regresses.
3. Provision the separate private read-only volume `industrial-llama-gguf`. Verify its contents
   against the [SHA-256](llm-setup.md), filename, owner and readability by UID 10001.
   Confirm the adapter accepts the drafted volume name and scope. No existing service volume
   should be reused. Provide an independent writable metrics location for UID 10002 if
   persistence across replacements is required. The draft leaves that mapping to the operator.
4. Create only `industrial-llama`. The expected image entrypoint is
   `/bin/sh /app/server.sh`, which executes the CPU server. The raw HTTP endpoint on 18081
   is unauthenticated. Permit access solely from the gateway over a trusted private network.
   The draft has no published ports. Configure a verified private route or service discovery
   mapping separately. If isolation is unavailable, do not expose the service.
   Inspect startup logs for the model name, thread count, slot capacity and listening address.
   Verify GET `/health`, `/props` and `/metrics` from the authorized private network.
5. Provision a dedicated bearer secret through your approved secret mechanism as
   `LLM_API_KEY`. Keep it out of YAML, Git, build arguments, browser scripts and logs.
   Create only `industrial-llm-gateway` with entrypoint `python -m llm.gateway`. Set
   `LLM_BACKEND` to the verified private server origin. Match `LLM_THREADS`, `LLM_CONTEXT`
   and `LLM_SLOTS` at both ends. Label the inference host using `LLM_HARDWARE`.
   Leave `LLM_PID` unset for separate containers. Keep port 18080 private, use authenticated
   TLS ingress if needed, disable proxy buffering for SSE and set an appropriate timeout.
6. For each new service inspect the **effective** container entrypoint, command, image digest,
   environment names, identity and mounts in the operator UI. Compare with
   `docker image inspect IMAGE --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'`.
   A YAML PATCH may retain a prior commands override even when omitted or sent as an empty
   array. Clear stale overrides explicitly using the supported UI or recreate only the new
   service after preserving its configuration. Verify again after creation or restart.
7. Confirm gateway health, then use an authorized internal client with a synthetic prompt.
   Check metadata, progressive generated fragments, a completed metrics event, the matching
   JSONL request ID and resource use. Inspect the new services' log panels for health failures,
   OOM events, restarts or connection errors. Keep prompts and authorization headers out of
   diagnostic logging.
8. Enable NATS only after review. The gateway follows the existing service-account role and
   `natsConfig.natsAccess` convention. Confirm a **new** automatically provisioned identity,
   mounted credentials path, service-account permissions and private broker URL. The draft
   credential path is an assumption. Prefer a dedicated least-privilege role if available.
   Grant publish only on `industrial.llm.metrics`. Set `LLM_NATS_ENABLED=true` only after
   these checks. Verify a single event per request ID with your authorized observer. Core NATS
   delivery is best effort. Queue overflow, connection failures or shutdown can lose events.
   Local logging continues. The model service needs no NATS or application credentials.

## Troubleshooting and rollback

| Symptom | Check |
|---|---|
| Missing or bad GGUF | Verify exact mount path, file mode, checksum and disk space. |
| OOM, swapping, thermal throttling or delayed replay | Reduce slots, context and CPU threads. Move inference to a spare node. |
| Exec format error, illegal instruction | Check arm64 versus amd64, CPU variant and image digest. |
| Health 503 | Check server startup, selected port, private routing, build and matching alias/configuration. |
| 401 or no gateway startup | Check secure key injection and bearer header without printing the key. |
| Stream arrives all at once or terminates | Use curl -N, disable proxy buffering, inspect terminal status, timeouts and context budget. |
| Unexpected timing | Check actual prompt and output lengths, EOS, queuing, cache counts, power limits and other workloads. |
| No NATS event | Check opt-in, provisioning, publish ACL, broker reachability and gateway warnings. Keep JSONL as fallback. |
| Wrong startup arguments | Review resolved commands and entrypoint after PATCH. Verify the running image tag and digest. |

To roll back, remove the new gateway route, stop the new gateway first, then stop the new
llama service through the operator UI. Retain metrics and model storage according to policy.
Remove only their new identities, routes and mounts after verifying no other consumers.
Leave the original four components, their commands, images, credentials and volumes untouched.
