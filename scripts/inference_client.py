
"""KServe V2 REST inference client for Datasance RUL predictions."""

import os
from pathlib import Path

import aiohttp
import numpy as np


class InferenceClient:
    def __init__(
        self,
        base_url,
        model_name="rul-predictor",
        serviceaccount_path=None,
    ):
        self.url = (
            f"{base_url.rstrip('/')}/v2/models/"
            f"{model_name}/infer"
        )

        # Use the path configured in the Datasance YAML.
        account_dir = (
            serviceaccount_path
            or os.environ["SERVICEACCOUNT_PATH"]
        )

        self.token_path = Path(account_dir) / "token"
        self.session = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30)
        )
        return self

    async def __aexit__(self, exc_type, exc, tb):
        if self.session is not None:
            await self.session.close()
            self.session = None

    async def predict(self, X):
        if self.session is None:
            raise RuntimeError(
                "Use InferenceClient inside 'async with'"
            )

        X = np.asarray(X, dtype=np.float32)

        if X.ndim != 2 or X.shape[1] != 42:
            raise ValueError(
                f"Expected [batch, 42], got {X.shape}"
            )

        if not np.isfinite(X).all():
            raise ValueError("Input contains NaN or infinity")

        # Read the service-account token.
        if not self.token_path.is_file():
            raise FileNotFoundError(
                f"Service-account token not found: "
                f"{self.token_path}"
            )

        token = self.token_path.read_text(
            encoding="utf-8"
        ).strip()

        if not token:
            raise ValueError("Service-account token is empty")

        request = {
            "inputs": [{
                "name": "X",
                "shape": list(X.shape),
                "datatype": "FP32",
                "data": X.ravel().tolist(),
            }],
            "outputs": [{
                "name": "variable"
            }],
        }

        headers = {
            "Authorization": f"Bearer {token}"
        }

        async with self.session.post(
            self.url,
            json=request,
            headers=headers,
        ) as response:
            response.raise_for_status()
            result = await response.json()

        outputs = {
            item["name"]: item
            for item in result["outputs"]
        }

        output = outputs["variable"]

        predictions = np.asarray(
            output["data"],
            dtype=np.float32
        ).reshape(output["shape"])

        if predictions.shape != (X.shape[0], 1):
            raise ValueError(
                f"Unexpected output shape: "
                f"{predictions.shape}"
            )

        if not np.isfinite(predictions).all():
            raise ValueError("Invalid prediction values")

        return predictions[:, 0]
