# Factory dashboard

The existing `inference/industrial-dashboard` runs on AMD64 `edge-4`. The application is in
`dashboard/`. Run the commands below from the repository root.

## Local preview and tests

Use Python 3.11. This preview uses local test fixtures for **both** NATS and
the gateway. It needs no credentials, model, broker or deployed service.
Only the test runner supplies the sample readings and text. They are absent
from the dashboard image.

```sh
python3 -m venv tmp/dashboard-venv
. tmp/dashboard-venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests/dashboard -t . -v
python -m tests.dashboard.preview
```

Open [the fixture dashboard](http://127.0.0.1:18731) and check for the test
label. Machine 021 changes voltage and machine 100 alternates between 24 and
72 hours. The simulated answer deliberately contains literal HTML and Unicode.

For the optional Chrome checks, leave the preview running. In another terminal
at the repository root, use Node.js 20+ and a local Chrome installation.
Set `CHROME_PATH` to the executable if outside its default macOS location.

```sh
npm install --prefix tmp/dashboard --no-package-lock --no-save --ignore-scripts playwright-core@1.55.0
NODE_PATH="$PWD/tmp/dashboard/node_modules" node tests/dashboard/browser.cjs
```

Stop the preview with Ctrl+C. To run the production application against an
**isolated local** NATS broker on port 4222, activate the same virtual environment
and run the following. Without a publisher the factory starts gray.
For an optional real local gateway, inject both LLM variables from a private
development secret manager instead of unsetting them. Use the local gateway's
HTTP origin without `/generate` and a separate development key.

```sh
unset NATS_CREDS_PATH LLM_API_KEY LLM_GATEWAY_URL
NATS_SERVER_URL=nats://127.0.0.1:4222 GROUP_ID=3 \
  python -m uvicorn dashboard.app:app --host 127.0.0.1 --port 8080 --workers 1
```

## What the dashboard shows

Core NATS subscriptions are `industrial.replay.started`, `industrial.telemetry`,
`industrial.errors` and `industrial.predictions`. One worker owns the in-memory
state, replay isolation and coalesced `/ws` snapshots (at most two updates per
second after the initial snapshot). `/api/state` supplies a snapshot and
`/health` reports dashboard status independently of inference. Core NATS has
no backlog. Restarts clear the local state and a new replay clears old readings.

The isometric map keeps one SVG instance per machine. Zone 01 contains 001–010,
through zone 10 with 091–100. `GROUP_ID` sets the initial inspection group.
Click a machine, use arrow keys, or switch to the list. Pick a zone plaque
to focus and use **All zones** or Escape to return. Selection only changes the
view. Processing continues for all 100 machines.

The processor needs 600 replay hours of history to warm up. RUL is an ONNX
estimate. Red means under 24 h, amber means 24 to under 72 h and teal means
at least 72 h. Gray means no estimate. These bands do not establish physical
health or an exact failure time. Compare timestamps since telemetry and
predictions arrive independently.

## Assistant and security

Only an explicit submission calls `POST /api/llm/generate`. The browser sends
JSON with `prompt`, optional `machine_id` (1–100) and optional `max_tokens`
(1–128, default 128). The proxy accepts up to 8 KiB and 1–1200 nonblank prompt
characters. It fixes temperature at zero. Tokenized input plus the output budget
must fit the deployed 1024-token context. Shorten questions on context errors.

For a machine question the server snapshots the ID, available telemetry,
RUL estimate and at most the latest error ID in `recent_errors`. It omits
missing fields and preserves zero. General questions omit context. Switching
machines during generation affects only the next question. Chat history is
visual and lives only in the tab. Treat responses as explanations to verify.

The server adds bearer authentication to the gateway's `/generate` request.
The browser receives SSE metadata, generated text and terminal metrics.
Expand **Performance** to compare gateway TTFT and total backend latency
with browser time from submission through the metrics event. Runtime prefill
and decode speeds and resource readings appear only when supplied. No polling
or automatic generation runs.

- **The dashboard has no user authentication.** Anyone with network access
  can read machine data and consume the gateway slot. Restrict port 8085 to
  authorized clients or a private authenticated TLS ingress before enabling
  inference. Block direct bypass, rate-limit requests and allow WebSocket
  upgrades and unbuffered SSE. Preserve the same origin and allow idle reads
  long enough for inference. Browser fetch-site checks are only defense in depth.
- Keep one worker and one dashboard replica. A second active request gets
  HTTP 429 immediately. Stop aborts the fetch and closes the upstream stream.
  Limits are 5 seconds to connect, 90 seconds of read inactivity and 185
  seconds overall. A timeout may appear as HTTP 504 or a failed SSE result.
- The service URL supplied for this deployment uses plain HTTP. Use only
  on the approved private path. Confirm transport protection for the bearer
  key and telemetry before rollout. Never log authorization headers, secret
  values, request bodies or full environment dumps.
- Missing configuration disables the assistant with HTTP 503. Other gateway
  errors are sanitized. The dashboard can run without either LLM variable.
  A missing **referenced** controller secret can prevent container startup,
  so provision it first or omit both LLM entries for monitoring only.

## Operator-only deployment

This changes only the existing dashboard. Review the installed platform
version, namespace, access controls and the current dashboard image for
rollback. The instructions use the public Datasance v3.9
[workload syntax](https://docs.datasance.com/learn/workloads/) and
[controller secret syntax](https://docs.datasance.com/learn/config/secrets/).
Confirm that your version supports `valueFromSecret`. Use a new unused image
tag for any future release. The submitted deployment already uses 1.1.0.

### Build and publish

Use an authorized Docker Hub session. The Dockerfile-specific ignore file
limits the build context to the Python dashboard, static files and requirements.

```sh
export IMAGE="docker.io/accalik/industrial-dashboard:${NEW_TAG:?choose an unused release tag}"
docker buildx build --platform linux/amd64 --load -f docker/dashboard.Dockerfile -t "$IMAGE" .
docker run --rm --network none "$IMAGE" python -c 'from dashboard.app import app, BASE; assert (BASE / "static/factory.js").is_file()'
docker push "$IMAGE"
```

### Configure the dashboard secret

Set `ECN` to the **existing** namespace using the already authorized operator
session. Confirm that `inference/industrial-dashboard` exists on `edge-4`. If absent,
stop and check the namespace. The dashboard manifest sets `LLM_GATEWAY_URL`
to `http://172.18.0.1:10029` and resolves `LLM_API_KEY` from
`rul-dashboard-llm/api-key`. Keep automatic NATS provisioning unchanged.

```sh
export ECN='REPLACE_WITH_EXISTING_NAMESPACE'
potctl get microservices -n "$ECN"
```

Reuse the approved secret. For a new environment follow the
[private provisioning steps](../rul-deployment/README.md#secret-provisioning).
Never dump the secret or the full container environment.

### Redeploy and verify

Review [the single dashboard manifest](../rul-deployment/industrial-dashboard.yaml).
Do not deploy the directory. Verify in the controller that the effective
command uses the image default Uvicorn command with one worker. An old
`container.commands` override can survive a PATCH. If present, correct only
the dashboard override through the approved controller procedure.

```sh
potctl deploy -f rul-deployment/industrial-dashboard.yaml -n "$ECN"
potctl get microservices -n "$ECN"
potctl logs microservice inference/industrial-dashboard -n "$ECN"
```

From an authorized client set the private origin to the existing dashboard
route (direct mapping is port 8085 to 8080). Use your normal ingress
authentication if required. No gateway key belongs in these requests.

```sh
export DASHBOARD_ORIGIN='https://REPLACE_WITH_PRIVATE_DASHBOARD_HOST'
curl -fsS "$DASHBOARD_ORIGIN/health"
curl -fsS "$DASHBOARD_ORIGIN/api/state" | python3 -c 'import json,sys; s=json.load(sys.stdin); assert len(s["machines"])==100; print(s["messages"])'
curl -fsSN -H 'Content-Type: application/json' \
  -d '{"prompt":"Explain this RUL estimate.","machine_id":21,"max_tokens":64}' \
  "$DASHBOARD_ORIGIN/api/llm/generate"
```

1. Check the image tag, NATS subscription log and live counters. Check zone 03
   shows 021–030 and the inspector matches the snapshot.
2. Verify a general question and a machine question. Change selection midstream,
   expand metrics, cancel a new request and confirm telemetry continues.
3. Confirm only dashboard requests appear in browser traffic. Check that
   unauthorized clients cannot reach the dashboard or its proxy.
4. For a rollback, redeploy the saved previous **dashboard-only** manifest
   with its verified image tag. Verify effective environment and command
   overrides after the update. Leave the Service, agents, gateway, llama.cpp
   and predictive pipeline unchanged.
