# Industrial monitoring scripts

| Script | Purpose |
|---|---|
| `producer.py` | **Microservice A:** selects ten machines and replays their telemetry, metadata, and errors to NATS. |
| `processor.py` | **Microservice B:** subscribes to NATS, builds feature batches, requests RUL inference, and publishes predictions. |
| `feature_engineering.py` | Computes the 42 features required by the RUL model using per-machine history. Used by B. |
| `inference_client.py` | Sends authenticated REST requests to the Datasance ONNX engine and reads RUL results. Used by B. |
| `subscriber.py` | Local test subscriber for incoming machine data; not deployed. |
| `prediction_subscriber.py` | Local test subscriber for predicted RUL messages; not deployed. |

**Flow:** A → NATS → B → ONNX engine → B → NATS → dashboard (planned).
