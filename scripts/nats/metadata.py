import asyncio
import json
import os

from connection import connect
from nats.errors import NoRespondersError, TimeoutError

async def main():
    model = os.getenv("MODEL_NAME", "rul-predictor")

    subjects = ["inference.v2.server.metadata", "inference.v2.models", 
                f"inference.v2.models.{model}.metadata", f"inference.v2.models.{model}.ready"]

    nc = await connect()

    try:
        for subject in subjects:
            print(f"\nRequesting: {subject}", flush=True)

            try:
                response = await nc.request(
                    subject,
                    b"",
                    timeout=10
                )

                print("Headers:", response.headers)

                if response.data:
                    try:
                        data = json.loads(response.data)
                        print(json.dumps(data, indent=2))
                    except (ValueError, UnicodeDecodeError):
                        print(response.data.decode(errors="replace"))

            except NoRespondersError:
                print("ERROR: No NATS subscribers available for this subject")

            except TimeoutError:
                print("ERROR: Request timed out")

    finally:
        await nc.close()


if __name__ == "__main__":
    asyncio.run(main())