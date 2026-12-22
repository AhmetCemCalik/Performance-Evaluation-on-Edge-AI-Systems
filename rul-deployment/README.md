# Final Datasance deployment

The eight YAML files directly in this directory describe the submitted configuration in namespace `pot-demo`, application `inference`. Apply individual files only. An authorized operator should compare each manifest with the installed controller and current resources before making any changes. The working installation needs no redeployment for repository cleanup.

| Order | Manifest | Placement and dependency |
|---|---|---|
| 1 | [model.yaml](model.yaml) | Remote `accalik/rul-predictor` revision `1.0.0`. The existing ONNX engine on `lab-raspi` must serve it at `http://inference.engine:8000`. Engine provisioning is external. |
| 2 | [qwen25-3b-q4km.yaml](qwen25-3b-q4km.yaml) | Registry 3, pinned Qwen GGUF. Check the [digest](../llm/profiles.tsv) and read-only mount under `/models`. |
| 3 | [llama-3b-final.yaml](llama-3b-final.yaml) | `industrial-llama` on `lab-test`, image `b11429-3`, private port 18081. |
| 4 | [llm-gateway-3b-final.yaml](llm-gateway-3b-final.yaml) | `industrial-llm-gateway` on `lab-test`, image `0.4.0`, port 18080. Wait for runtime health. |
| 5 | [llm-service.yaml](llm-service.yaml) | `industrial-llm-service` targets the installed gateway UUID. Verify the existing `industrial-llm` tag on `edge-4` and assigned bridge port 10029. |
| 6 | [industrial-processor.yaml](industrial-processor.yaml) | `industrial-processor` on `lab-raspi`, ARM64 `1.0.5`. Verify its existing UUID and engine authorization. |
| 7 | [industrial-dashboard.yaml](industrial-dashboard.yaml) | `industrial-dashboard` on `edge-4`, AMD64 `1.1.0`. Port 8085 maps to 8080. |
| 8 | [industrial-producer.yaml](industrial-producer.yaml) | `industrial-producer` on `lab-raspi`, ARM64 `1.0.5`. Start replay after subscribers are ready. |

## Secret provisioning

The dashboard and gateway use `valueFromSecret: rul-dashboard-llm/api-key`. Reuse the approved controller secret when present. In a new environment, create a private copy of the [example](examples/rul-dashboard-secret.example.yaml) only if needed.

```sh
umask 077
mkdir -p secrets
test -e secrets/rul-dashboard-secret.yaml || cp rul-deployment/examples/rul-dashboard-secret.example.yaml secrets/rul-dashboard-secret.yaml
chmod 600 secrets/rul-dashboard-secret.yaml
git check-ignore secrets/rul-dashboard-secret.yaml
```

Fill the placeholder using a secure editor and the approved vault. Never apply the example, print the value or put it on a command line. Only for initial provisioning with an unused name, the operator can run `potctl deploy -n pot-demo -f secrets/rul-dashboard-secret.yaml`. Restrict read access and coordinate both consumers for rotation. The platform supplies service-account tokens and NATS credentials separately. Preserve `inference-user`, credential mount paths and subject permissions.

## Operator procedure

Verify the cluster context, namespace, application, image registries, available CPU and memory, model access, existing service targets and agent tags. IDs, route and registry numbers are installation-specific. Check the effective container entrypoints after updates because a previous command override may survive a PATCH. Skip each unchanged resource. Run only one approved step at a time from the repository root.

```sh
potctl deploy -n pot-demo -f rul-deployment/model.yaml
potctl deploy -n pot-demo -f rul-deployment/qwen25-3b-q4km.yaml
potctl deploy -n pot-demo -f rul-deployment/llama-3b-final.yaml
potctl deploy -n pot-demo -f rul-deployment/llm-gateway-3b-final.yaml
potctl deploy -n pot-demo -f rul-deployment/llm-service.yaml
potctl deploy -n pot-demo -f rul-deployment/industrial-processor.yaml
potctl deploy -n pot-demo -f rul-deployment/industrial-dashboard.yaml
potctl deploy -n pot-demo -f rul-deployment/industrial-producer.yaml
```

Verify `/health` on the runtime and gateway privately. From inside the dashboard the existing gateway health URL is `http://172.18.0.1:10029/health`. Verify [dashboard health, state and WebSocket updates](../docs/dashboard.md), 100 machines and predictions after warm-up. The runtime uses two CPU threads, 2048 tokens and one slot. The gateway selects generic instructions and explicitly requests prefix reuse on each completion, overriding the server default. Confirm reuse using reported cached tokens.

## Archived configurations

- [experiments/](experiments/) contains initial drafts, 0.5B and 3B baselines, relaxed and grounded variants and the private validation dashboard. The 3B model registration is shared. Grounded gateways use the corresponding relaxed runtime. These configurations reuse live identities and can replace the final services.
- [prerequisites/](prerequisites/) preserves the historical agent configuration for reference only. Do not apply it over shared settings.
- [models/](models/) holds the ONNX serving configuration. Keep local weights outside Git.
- Paths in the [historical research log](../docs/evaluation/experiment-log.md) use the earlier flat layout. Resolve archived filenames under `rul-deployment/experiments/`. See the [historical deployment notes](../docs/llm-deployment.md) for the earlier profiles.
