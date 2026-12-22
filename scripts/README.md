# Industrial monitoring scripts

| Script | Purpose |
|---|---|
| `producer.py` | **Microservice A:** selects all 100 machines by default and replays their telemetry, metadata, and errors to NATS. |
| `processor.py` | **Microservice B:** subscribes to NATS, accumulates 600 observations per machine and builds ten 10 × 42 batches per complete step, requests RUL inference, and publishes predictions. |
| `feature_engineering.py` | Computes the 42 features required by the RUL model using per-machine history. Used by B. |
| `inference_client.py` | Sends authenticated REST requests to the Datasance ONNX engine and reads RUL results. Used by B. |
| `subscriber.py` | Local test subscriber for incoming machine data; not deployed. |
| `prediction_subscriber.py` | Local test subscriber for predicted RUL messages; not deployed. |

**Flow:** A → NATS → B → ONNX engine → B → NATS → [dashboard](../docs/dashboard.md).

The diagnostic subscribers and helper modules under `nats/` remain available for development. The production images copy only the entry points and required modules. Run the entry points from the repository root as `python scripts/producer.py` and `python scripts/processor.py` with an authorized broker and inference environment.
