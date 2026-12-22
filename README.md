# Performance Evaluation on Edge AI Systems

**Boğaziçi University · Department of Computer Engineering**<br>
Senior Project · 2026 · In collaboration with **Datasance**<br>
**Author** Ahmet Cem Çalık · **Advisor** Bahri Atay Özgövde

**[Final report (PDF)](docs/submission/final-report.pdf)** · **[Final poster (PDF)](docs/submission/final-poster.pdf)** · **[Final Presentation Video](https://www.youtube.com/watch?v=KEWd6v0izuU)**

[Experimental results](docs/evaluation/final-validation/) · [Figures and tables](docs/evaluation/publication/README.md) · [Architecture diagrams](docs/diagrams/) · [Deployment guide](rul-deployment/README.md)

How do model size, CPU allocation and prompt design affect inference on resource-constrained, distributed edge systems? This project measures response latency, token throughput, CPU time and memory use alongside answer quality across a three-agent Datasance deployment.

Predictive maintenance provides the practical workload. The system replays historical observations from 100 machines, estimates remaining useful life (RUL) with an ONNX Random Forest and lets users ask a CPU-only language model about the selected machine.

![Factory dashboard showing all ten production zones, machine 021’s telemetry and RUL estimate, and the AI assistant](Pictures/dashboard.png)

## System architecture

![Sequence diagram showing the NATS and ONNX prediction pipeline and the separate question and streaming response path through the dashboard](docs/diagrams/sequence_poster.svg)

| Datasance agent | Responsibility |
|---|---|
| `lab-raspi` | The producer replays machine metadata, telemetry and errors through Core NATS. The processor builds features, calls the ONNX engine over HTTP and publishes RUL estimates to NATS. |
| `edge-4` | The FastAPI dashboard isolates replay sessions and streams snapshots over WebSockets. Selecting a factory zone filters only the display. All 100 machines continue processing. |
| `lab-test` | An authenticated gateway receives user questions and optional machine snapshots through a private Datasance Service. It streams llama.cpp output back over HTTP/SSE. Prediction and replay continue independently of the assistant. |

**How batching works.** After 600 observations per machine, the [processor](scripts/processor.py) collects 42 features per machine for each replay timestamp. As soon as all ten machines in a group are ready, it sends one `[10, 42]` batch in machine ID order. A complete timestamp across 100 machines produces ten separate inference requests. The processor discards incomplete groups when the timestamp advances.

The Random Forest produces the numerical estimate. The assistant explains supplied context and can make factual errors. These are historical dataset observations replayed at the edge. RUL is an uncertain estimate and cannot establish a failure date or safe maintenance interval.

## Results

### What the comparisons showed

- **CPU and model size.** [Local decoding throughput](docs/evaluation/publication/data/local.csv) increased from one to eight threads for both 0.5B and 3B. On the [single-thread edge workload](docs/evaluation/publication/data/fixed.csv) with 128 input and 32 output tokens, median decode throughput was **18.74 tokens/s for 0.5B** and **5.61 tokens/s for 3B** through the dashboard route.
- **Runtime configuration.** Across the same 24 industrial questions, [median 3B response time](docs/evaluation/publication/data/windows.csv) fell from **18.25 s to 10.89 s** when the configuration moved from one to two threads, doubled context capacity and relaxed output limits. Strict extraction stayed at 12/15.
- **Prompt design.** With relaxed limits and generic instructions, 7B matched **15/15** strict targets but passed only **2/9** semantic cases. [Domain-specific instructions](docs/evaluation/publication/data/quality.csv) raised 7B semantic passes to 4/9 and left 3B at 4/9. Strict hits fell for both models, from 15 to 10 for 7B and from 12 to 7 for 3B.

### Final 3B deployment

The [final validation](benchmarks/results/llm/datasance-industrial-final/report.md) used **Qwen2.5-3B-Instruct Q4_K_M**, llama.cpp b11429, two CPU threads, 2048 context tokens, one slot, generic instructions and prefix caching. One warm-up and 24 sequential questions completed. The dashboard-container benchmark client called the gateway directly. Browser rendering is outside the timing boundary.

<p align="center">
  <img src="docs/evaluation/final-validation/figures/poster/conclusion-compact.png" width="520" alt="Median 3B client response time across configurations, from 18.25 seconds originally to 10.89 seconds with relaxed settings and 8.40 seconds in the final cached deployment">
</p>

| Measured outcome | Result |
|---|---|
| Median client response time | **8.40 s**, 54.0% lower than the original 3B configuration |
| Input tokens reused | **26.5%** (1,003 of 3,780) |
| Process CPU time per request | **20.74 CPU-s**, 18.9% lower than relaxed 3B |
| Strict extraction and format | **12/15 (80%)** |
| Semantic rubric, AI-assisted | **3 Pass, 1 Review, 5 Fail** |

[Final measurements](docs/evaluation/final-validation/data/summary.json) · [Comparison windows](docs/evaluation/publication/data/windows.csv) · [Conclusion figure (PDF)](docs/evaluation/final-validation/figures/poster/conclusion-compact.pdf)

These are observed configuration differences. Threads, context capacity and generation limits varied across stages. The final run did not isolate a causal caching effect. Each industrial case was measured once per configuration. Domain instructions were developed on this same workload. Semantic judgments are provisional and require human review. The system is a research demonstration unsuitable for autonomous diagnosis.

### Predictive model and ONNX export

The [training notebook](rul_prediction_random_forest.ipynb) reports **10.96 h MAE** and **0.983 R²** on a random 70/30 row split. The maximum absolute difference between the Random Forest and its ONNX export was under 0.00015 h on the first 10,000 comparison rows. [Saved metrics](docs/evaluation/publication/data/predictor.json) establish export agreement on that sample. A time-based or held-out-machine evaluation is needed to assess generalization.

## Repository map

| Path | Contents |
|---|---|
| [scripts/](scripts/README.md) | Replay, feature engineering, inference client and diagnostic subscribers |
| [dashboard/](docs/dashboard.md) · [llm/](docs/llm-setup.md) | Browser interface, backend proxy, model profiles, runtime launcher and gateway |
| [docker/](docker/) · [rul-deployment/](rul-deployment/README.md) | Image definitions, final manifests, secret example and archived experimental profiles |
| [benchmarks/llm/](benchmarks/llm/) · [results/](benchmarks/results/llm/) | Workloads, clients, sampler, analysis, frozen records and grades |
| [docs/evaluation/](docs/evaluation/) · [tests/](tests/) | Research log, figures, tables, checksums and offline tests |
| Repository root · [Pictures/](Pictures/) | Original notebook, small input tables, [feature order](rul_features.json) and upstream plots. Paths are shared with the notebook and container builds. |

## Local development

Use Python 3.11, a virtual environment and a POSIX shell. From the repository root, run the tests and optional loopback preview with test fixtures. Neither requires a broker, weights, credentials or Datasance access.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r benchmarks/llm/requirements.txt numpy aiohttp
python -m unittest discover -s tests -t . -v
python -m tests.dashboard.preview
```

Open [localhost:18731](http://127.0.0.1:18731). For separate CPU inference follow [local setup](docs/llm-setup.md). Select `LLM_PROFILE=3b` explicitly for the final model. [Model pins](llm/profiles.tsv) record upstream revisions, filenames and SHA-256 digests. Weights remain local.

### Data and model provenance

The baseline adapts [Raphael Gebel’s Random Forest Regression for Predictive Maintenance](https://github.com/raphaelgebel/Random-Forest-Regression-for-Predictive-Maintenance), developed for Projektstudium at OTH Regensburg. See [earlier training variants](docs/training-history.md). Obtain the [Microsoft Azure Predictive Maintenance dataset](https://www.kaggle.com/datasets/arnabbiswas1/microsoft-azure-predictive-maintenance) and place `PdM_telemetry.csv` alongside the three included tables before building the producer. The full file contains 876,100 data rows. Keep `PdM_maint.csv` local if using the complete dataset.

```sh
echo 'd957f3c45bb83416b716600da8cffd72f4b6961db89867d9696ad19f7cb1bd4e  PdM_telemetry.csv' | shasum -a 256 -c -
```

The processor uses the feature order and the managed `accalik/rul-predictor` revision `1.0.0`. For local packaging the reference `rul_model.onnx` and `rul-deployment/models/rul-predictor/1/model.onnx` have SHA-256 `7173d84aadf10bbae740a9fd92b991fd33805374d14db98c56f7e41104f8614d`. Retraining can change weights. Work on a separate copy when executing notebook cells that write artifacts.

### Images and deployment

With Docker Buildx and target-platform support, build local review tags from the root. These commands do not publish images. The producer requires the full CSV. Model weights are supplied separately.

```sh
for service in producer processor; do
  docker buildx build --platform linux/arm64 --load -f "docker/$service.Dockerfile" -t "industrial-$service:review" .
done
for service in dashboard llama llm-gateway; do
  docker buildx build --platform linux/amd64 --load -f "docker/$service.Dockerfile" -t "industrial-$service:review" .
done
```

Only an authorized operator should apply the [final manifests in order](rul-deployment/README.md). Verify model registrations and engine availability, then runtime, gateway, Service routing, processor, dashboard and producer. Both gateway and dashboard use `valueFromSecret: rul-dashboard-llm/api-key`. Fill only an ignored private copy of the [placeholder template](rul-deployment/examples/rul-dashboard-secret.example.yaml) if initial provisioning is required. Never commit live secrets, exports or credential mounts.

**Public access.** The proxy limits requests to one active stream per worker, 8 KiB bodies, 1,200 prompt characters and 128 output tokens. It has timeouts and cancellation, but lacks per-user authentication and rate limits. Protect access at ingress, limit requests per user and keep internal HTTP routes private. Shared prefix state can expose timing information across users. Avoid sensitive prompts and isolate trust domains. The gateway key authenticates a service, not individual visitors.

## Reproducing the evaluation

1. Verify the published evidence from the root with `shasum -a 256 -c docs/evaluation/SHA256SUMS`. The inventory covers the archived study inputs and outputs. Local terminal captures remain private. Analysis checks captures when present and otherwise requires the exact archived path and digest.
2. Read the [benchmark protocol](docs/llm-benchmarking.md) and [experiment log](docs/evaluation/experiment-log.md). Historical preparation notes predate the completed [final block](benchmarks/results/llm/datasance-industrial-final/) and manifest reorganization. The original, relaxed, grounded and final cohorts retain their individual settings and rubrics.
3. For offline regeneration only, run the following in a **separate research checkout**. These commands write reports and figures. The final command sequence uses the study’s recorded clock-alignment assumption.

```sh
python -m benchmarks.llm.publication --audit
python -m benchmarks.llm.publication.final publish --same-clock
python -m benchmarks.llm.publication.compact
```

For a new run, keep the archived output paths untouched. Use the matching [historical manifests](rul-deployment/experiments/) in an authorized isolated environment. The final frozen workload used a three-second delay, temperature 0, top-p 1, seed 42 and output limits of 64 strict and 256 semantic tokens. Keep resource coverage checks enabled. RSS and cgroup memory have different accounting scopes.

## Acknowledgements and licensing

This project builds upon the original [Random Forest Regression for Predictive Maintenance](https://github.com/raphaelgebel/Random-Forest-Regression-for-Predictive-Maintenance) project by Raphael Gebel and the Microsoft Azure Predictive Maintenance dataset.

Acknowledgements are extended to Datasance for its infrastructure and technical support, and to the contributors of Qwen, llama.cpp, ONNX Runtime and NATS.

The Qwen2.5-3B model is subject to the Qwen Research License, while the Qwen2.5-0.5B and Qwen2.5-7B models are distributed under Apache 2.0.

Third-party code, datasets and model artifacts remain subject to their respective licensing terms. No explicit license was identified in the original upstream project.
