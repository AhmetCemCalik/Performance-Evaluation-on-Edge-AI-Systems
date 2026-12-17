# Industrial RUL Dashboard — Microservice C

A lightweight live dashboard for the existing Datasance `inference` application. No changes to producer, processor, or ONNX engine required.

## Subscribed Core NATS subjects
- `industrial.telemetry`: `machineID`, `datetime`, `volt`, `rotate`, `pressure`, `vibration`
- `industrial.errors`: `machineID`, `datetime`, `errorID`
- `industrial.predictions`: `group_id`, `datetime`, `predictions: [{machineID, rul_hours}, ...]`

Works with group 3 (machines 21–30) by default. Set `GROUP_ID=1` through `10` to select another group.

## Local development

Local testing requires NATS credentials that can subscribe to the *Datasance application's account*. The existing `bou-test.creds` is in a different account and cannot see app messages by default.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export NATS_SERVER_URL=nats://YOUR_AUTHORIZED_NATS_HOST:4222
export NATS_CREDS_PATH=/path/to/authorized-dashboard.creds
export GROUP_ID=3
uvicorn dashboard.app:app --host 127.0.0.1 --port 8080
```
Open http://127.0.0.1:8080

## Docker image
```bash
docker buildx build --platform linux/arm64 -f docker/dashboard.Dockerfile -t YOUR_REGISTRY/industrial-dashboard:0.1.0 --push .
```

## Datasance deployment

Create a **new** microservice named `dashboard` under application `inference` on `lab-raspi` and set:

- image: your ARM64 dashboard image
- `natsConfig.natsAccess: true`
- `NATS_SERVER_URL: nats://nats.default.svc.bridge.local:4222`
- `NATS_CREDS_PATH`: path issued by Datasance for **dashboard** credentials (see other services' credential mount patterns; do not reuse the processor's private credentials)
- `GROUP_ID: 3`
- dashboard HTTP port: container `8080`, exposed via an authorized Datasance ingress/routing rule (platform-specific)

**Do not copy another microservice's NATS credentials.** The dashboard user must have subscribe access to the three `industrial.*` subjects in the same account as A/B. If a separate application account is assigned, a cross-account export/import is required.

The web UI is provided at `/`; JSON snapshot at `/api/state`, WebSocket at `/ws`, and health at `/health`.

## Limitations

- Core NATS is live only: if dashboard starts after publisher stops, it shows empty values until new messages arrive.
- State is kept in memory and resets upon dashboard restart.
- Keep one Uvicorn worker: each worker would otherwise maintain a separate NATS subscription and state.
- No login/access control is implemented; expose the dashboard only behind an authenticated platform gateway or private network.
- RUL color categories (<24 h and <72 h) are illustrative UI thresholds, not validated maintenance policy.
