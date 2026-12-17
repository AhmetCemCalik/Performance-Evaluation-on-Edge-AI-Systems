import argparse
import asyncio
import csv
import json
import os
import uuid
from collections import defaultdict
from pathlib import Path

import nats

TELEMETRY_SUBJECT = "industrial.telemetry"
MACHINES_SUBJECT = "industrial.machines"
ERRORS_SUBJECT = "industrial.errors"
METADATA_GET_SUBJECT = "industrial.metadata.get"
REPLAY_STARTED_SUBJECT = "industrial.replay.started"


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def load_data(data_dir, group=None):
    # With no --group, load all 100 machines (Option A).
    selected = set(range(1, 101)) if group is None else set(range((group - 1) * 10 + 1, group * 10 + 1))
    machines = [
        {"machineID": int(r["machineID"]), "model": r["model"], "age": int(r["age"])}
        for r in read_csv(data_dir / "PdM_machines.csv")
        if int(r["machineID"]) in selected
    ]
    telemetry = [
        {"machineID": int(r["machineID"]), "datetime": r["datetime"],
         "volt": float(r["volt"]), "rotate": float(r["rotate"]),
         "pressure": float(r["pressure"]), "vibration": float(r["vibration"])}
        for r in read_csv(data_dir / "PdM_telemetry.csv")
        if int(r["machineID"]) in selected
    ]
    errors = [
        {"machineID": int(r["machineID"]), "datetime": r["datetime"], "errorID": r["errorID"]}
        for r in read_csv(data_dir / "PdM_errors.csv")
        if int(r["machineID"]) in selected
    ]
    machines.sort(key=lambda r: r["machineID"])
    telemetry.sort(key=lambda r: (r["datetime"], r["machineID"]))
    errors.sort(key=lambda r: (r["datetime"], r["machineID"]))
    if {m["machineID"] for m in machines} != selected:
        raise ValueError("Machine metadata is missing IDs from the selected group(s)")
    return machines, telemetry, errors


async def publish(nc, subject, data):
    await nc.publish(subject, json.dumps(data).encode("utf-8"))


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", type=int, choices=range(1, 11), default=None,
                        help="Optional: restrict to one group for baseline testing; default is all 100 machines")
    parser.add_argument("--data-dir", type=Path, default=Path("."))
    parser.add_argument("--interval", type=float, default=0.5)
    parser.add_argument("--max-hours", type=int, default=None)
    args = parser.parse_args()
    if args.interval < 0:
        parser.error("--interval must be nonnegative")
    if args.max_hours is not None and args.max_hours < 1:
        parser.error("--max-hours must be positive")

    machines, telemetry, errors = load_data(args.data_dir, args.group)
    replay_id = str(uuid.uuid4())
    machine_ids = {m["machineID"] for m in machines}
    print(f"Selected: {'all 100 machines' if args.group is None else f'group {args.group}'}", flush=True)
    print(f"Loaded: {len(machines)} machines, {len(telemetry)} telemetry rows, {len(errors)} errors", flush=True)
    print(f"Replay ID: {replay_id}", flush=True)

    options = {
        "servers": [os.environ["NATS_SERVER_URL"]],
        "name": "industrial-monitoring-producer",
        "connect_timeout": 5,
        "max_reconnect_attempts": 0,
    }
    if os.getenv("NATS_CREDS_PATH"):
        options["user_credentials"] = os.environ["NATS_CREDS_PATH"]

    nc = await nats.connect(**options)

    async def handle_metadata_request(msg):
        if not msg.reply:
            return
        try:
            request = json.loads(msg.data) if msg.data else {}
            requested_group = request.get("group_id")
            if requested_group is not None:
                group_id = int(requested_group)
                if not 1 <= group_id <= 10:
                    return
                selected_machines = [m for m in machines if (m["machineID"] - 1) // 10 + 1 == group_id]
            else:
                selected_machines = machines
            await publish(nc, msg.reply, {
                "replay_id": replay_id,
                "group_id": requested_group,
                "machines": selected_machines,
            })
        except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            print(f"Invalid metadata request: {exc}", flush=True)

    try:
        await nc.subscribe(METADATA_GET_SUBJECT, cb=handle_metadata_request)
        await nc.flush()

        await publish(nc, REPLAY_STARTED_SUBJECT, {
            "replay_id": replay_id,
            "group_id": args.group,
            "machine_count": len(machines),
        })
        for machine in machines:
            await publish(nc, MACHINES_SUBJECT, {**machine, "replay_id": replay_id})
        await nc.flush()
        print("Replay start and machine metadata published.", flush=True)

        hours = defaultdict(list)
        for row in telemetry:
            hours[row["datetime"]].append(row)
        error_index = 0
        published = 0
        published_errors = 0
        for hour_number, timestamp in enumerate(sorted(hours), start=1):
            if args.max_hours is not None and hour_number > args.max_hours:
                break
            while error_index < len(errors) and errors[error_index]["datetime"] <= timestamp:
                await publish(nc, ERRORS_SUBJECT, {**errors[error_index], "replay_id": replay_id})
                error_index += 1
                published_errors += 1
            for row in hours[timestamp]:
                if row["machineID"] in machine_ids:
                    await publish(nc, TELEMETRY_SUBJECT, {**row, "replay_id": replay_id})
                    published += 1
            await nc.flush()
            if hour_number % 100 == 0:
                print(f"Processed {hour_number} hours, {published} telemetry messages, "
                      f"{published_errors} errors", flush=True)
            await asyncio.sleep(args.interval)
        print(f"Replay completed: {published} telemetry messages, {published_errors} errors", flush=True)
    finally:
        await nc.drain()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Producer stopped.", flush=True)
