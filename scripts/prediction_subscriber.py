import asyncio
import json
import os

import nats
from pathlib import Path


async def main():
    options = {
        "servers": [os.environ["NATS_SERVER_URL"]],
        "name": "rul-prediction-test",
    }

    creds = os.getenv("NATS_CREDS_PATH")
    if creds:
        options["user_credentials"] = creds

    nc = await nats.connect(**options)

    async def handle_prediction(msg):
        data = json.loads(msg.data)

        print(
            f"\nPredictions at {data['datetime']}",
            flush=True
        )

        for prediction in data["predictions"]:
            print(
                f"Machine {prediction['machineID']}: "
                f"RUL = {prediction['rul_hours']:.2f} hours",
                flush=True
            )

    await nc.subscribe(
        "industrial.predictions",
        cb=handle_prediction
    )

    await nc.flush()
    print("Listening for RUL predictions...", flush=True)

    try:
        await asyncio.Event().wait()
    finally:
        await nc.drain()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nSubscriber stopped.")
