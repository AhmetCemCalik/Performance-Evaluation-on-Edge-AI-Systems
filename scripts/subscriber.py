import asyncio
import json
import os
import nats


SUBJECT = "industrial.telemetry"


async def main():
    options = {
        "servers": [os.environ["NATS_SERVER_URL"]],
        "name": "industrial-monitoring-subscriber",
        "connect_timeout": 10
    }

    creds = os.getenv("NATS_CREDS_PATH")
    if creds:
        options["user_credentials"] = creds

    nc = await nats.connect(**options)

    count = 0
    machine_ids = set()

    async def handle_message(msg):
        nonlocal count

        data = json.loads(msg.data)
        machine_id = data["machineID"]

        count += 1
        machine_ids.add(machine_id)

        if count <= 10 or count % 100 == 0:
            print(
                f"Received #{count}: "
                f"Machine {machine_id}, "
                f"Time {data['datetime']}, "
                f"Vibration {data['vibration']:.2f}",
                flush=True
            )

        if count % 100 == 0:
            print("Machines received:", sorted(machine_ids))

    async def handle_machine(msg):
        data = json.loads(msg.data)
        print(
            f"MACHINE: {data['machineID']}, "
            f"model={data['model']}, "
            f"age={data['age']}"
        )


    async def handle_error(msg):
        data = json.loads(msg.data)
        print(
            f"ERROR: Machine {data['machineID']}, "
            f"type={data['errorID']}, "
            f"time={data['datetime']}"
        )


    await nc.subscribe(
        "industrial.machines",
        cb=handle_machine
    )

    await nc.subscribe(
        "industrial.errors",
        cb=handle_error
    )

    await nc.subscribe(
        "industrial.telemetry",
        cb=handle_message
    )

    
    await nc.flush()

    print(f"Subscribed to {SUBJECT}")
    print("Listening for telemetry...")

    try:
        await asyncio.Event().wait()
    finally:
        await nc.drain()


if __name__ == "__main__":
    asyncio.run(main())
