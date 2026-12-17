import os
import nats

async def connect():
    url = os.getenv("NATS_SERVER_URL", "nats://localhost:4222")
    creds = os.getenv("NATS_CREDS_PATH")

    options = {
        "servers": [url],
        "name": "rul-predictor-nats-client",
        "connect_timeout": 10
    }

    if creds:
        options["user_credentials"] = creds

    return await nats.connect(**options)