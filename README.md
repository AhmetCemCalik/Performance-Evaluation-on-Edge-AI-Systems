# Random-Forest-Regression-for-Predictive-Maintenance
### Predicting the Remaining Useful Life using Random Forest Regression

This project was developed as part of the course **'Projektstudium'** at **OTH Regensburg**.

It's goal is to use **Random Forest Regression** to predict the **Remaining Useful Life (RUL)** of machines based on historical sensor data as well as malfunction logs.

---

### Overview

The project includes:
- Data loading and pre-processing
- Exploratory data analysis (EDA)
- RUL calculation
- Model development using a Random Forest Regressor
- Evaluation of model performance
- Discussion of results and practical implications

---

### Standalone LLM evaluation

The optional CPU llama.cpp server and streaming FastAPI gateway run independently of
the predictive-maintenance pipeline. Start with [local setup and model selection](docs/llm-setup.md),
then see the [0.5B and 3B CPU comparison](docs/llm-benchmarking.md) and the
[draft deployment guide](docs/llm-deployment.md). Review each draft individually before use.

### Dataset

The producer reads `PdM_telemetry.csv`, `PdM_machines.csv` and `PdM_errors.csv` from
the repository root. Git tracks the two small tables and the notebook's
`PdM_failures.csv`. Keep the full telemetry file locally for the 100-machine replay.

Before building the producer in a fresh checkout, extract `PdM_telemetry.csv` from
the [Microsoft Azure Predictive Maintenance dataset on Kaggle](https://www.kaggle.com/datasets/arnabbiswas1/microsoft-azure-predictive-maintenance)
into the repository root. Alternatively, in a clone with the project's full
history, restore the exact baseline file from the repository root with

```sh
test -e PdM_telemetry.csv || git restore --source=8c3db4e653b44520aaa2f930b2a59fe94b72dd51 --worktree -- PdM_telemetry.csv
shasum -a 256 PdM_telemetry.csv
```

The baseline has 876,100 data rows and SHA-256
`d957f3c45bb83416b716600da8cffd72f4b6961db89867d9696ad19f7cb1bd4e`.
Use the local repository root (`.`) as the Docker build context for all three images.

### Model artifacts

Datasance uses the remote model `accalik/rul-predictor` at revision `1.0.0`
specified in `rul-deployment/model.yaml`. The processor image copies
`rul_features.json` and calls the inference engine. None of the three Dockerfiles
copies model weights.

For local model packaging, place a trusted copy of the matching ONNX export at
`rul-deployment/models/rul-predictor/1/model.onnx`. The baseline `rul_model.onnx`
and this file share SHA-256
`7173d84aadf10bbae740a9fd92b991fd33805374d14db98c56f7e41104f8614d`.
Keep the original exports in artifact storage if exact reproduction is needed.
The training notebook can generate new `rul_model.joblib` and `rul_model.onnx`
files. Retraining can produce different weights.

---

### Technologies Used
- Python
- Jupyter Notebook
- pandas
- numPy
- matplotlib
- scikit-learn

---

### Project Steps

**1. Data Loading, Pre-processing & EDA**
- Importing and merging datasets
- Handling missing values
- Exploratory analysis to understand the data

**2. Calculating the Remaining Useful Life (RUL)**
Since the RUL is not provided as part of the dataset, it is computed as follows:

RUL = time of the next malfunction - current time

![RUL for machineID 1](Pictures/RUL_for_machineID_1.png)


**3. Random Forest Regression**
- Feature selection and engineering
- Splitting the dataset into a test- and train-set
- Model training using `RandomForestRegressor`
- Model evaluation using the metrics R² (R-squared) and MAE (Mean average error)

---

### Results and practical implications

**Results:**

High R²-score: the model reliably predicts the trends in the data.

Low MAE: the average prediction error is relatively small (considering the RUL goes up to almost 2.000 hours).

**Practical implications:**

With an MAE of roughly +/- 11 hours, maintenance activities can be scheduled in advance with an accuracy of roughly half a day.
The implemented model could be used to support maintenance planning. If malfunctions are critical, maintenance activities should be scheduled at least 11 hours before the predicted malfunction in order to account for the MAE.
For example: If the predicted RUL is 100 hours, the actual RUL will be between 89 and 111 hours on average. Therefore, it makes sense to perform maintenance within the next 89 hours.
Depending of the criticality and risk of potential malfunctions, additional measures - such as manual monitoring - should be employed together with such a prediction model.
Comparison to other maintenance strategies:

Reactive maintenance: Unlike reactive maintenance, the implemented random forest model allows the anticipation of malfunctions, before they happen. Therefore unplanned downtimes can be avoided by taking maintenance actions in advance.

Preventive maintenance: Unlike fixed-interval schedules (preventive maintenance), the implemented random forest model aligns maintenance activities with the actual machine-conditions. Therefore unnecessary maintenance activities can be reduced.

**Limitations:**

The MAE of 11 hours could be critical in production systems with high risk and is potentially not sufficient.

![Actual vs Predicted RUL](Pictures/Actual_vs_Predicted_RUL.png)
