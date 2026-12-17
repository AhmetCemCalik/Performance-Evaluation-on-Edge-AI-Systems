import argparse
import asyncio
import json
import os
from datetime import datetime
from pathlib import Path

import aiohttp
import nats
import numpy as np

from feature_engineering import FeatureEngineer
from inference_client import InferenceClient

SUBJECT_PREDICTIONS = "industrial.predictions"
SUBJECT_MACHINES = "industrial.machines"
SUBJECT_TELEMETRY = "industrial.telemetry"
SUBJECT_ERRORS = "industrial.errors"
SUBJECT_METADATA_GET = "industrial.metadata.get"
SUBJECT_REPLAY_STARTED = "industrial.replay.started"
PROJECT_ROOT = Path(__file__).resolve().parent.parent


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", type=int, choices=range(1, 11), default=None,
                        help="Optional baseline: process one group; default processes all ten groups")
    args = parser.parse_args()
    selected_ids = (set(range(1, 101)) if args.group is None
                    else set(range((args.group - 1) * 10 + 1, args.group * 10 + 1)))
    selected_groups = sorted({(mid - 1) // 10 + 1 for mid in selected_ids})

    with open(PROJECT_ROOT / "rul_features.json") as f:
        feature_names = json.load(f)
    if len(feature_names) != 42:
        raise ValueError(f"Expected 42 features, found {len(feature_names)}")

    engineer = FeatureEngineer()
    machine_metadata = {}
    active_replay_id = None
    retired_replays = set()
    current_timestamp = None
    skipped_timestamp = None
    pending_features = {g: {} for g in selected_groups}
    telemetry_count = 0
    error_count = 0
    batch_count = 0

    def register_machine(machine):
        mid = int(machine["machineID"])
        if mid not in selected_ids or mid in machine_metadata:
            return
        clean = {"machineID": mid, "model": machine["model"], "age": int(machine["age"])}
        machine_metadata[mid] = clean
        engineer.add_machine(clean)
        print(f"Registered machine {mid}: model={clean['model']}, age={clean['age']}", flush=True)

    def switch_replay(new_id):
        nonlocal engineer, active_replay_id, current_timestamp, skipped_timestamp
        nonlocal pending_features, telemetry_count, error_count, batch_count
        if not new_id or new_id == active_replay_id or new_id in retired_replays:
            return
        if active_replay_id is not None:
            retired_replays.add(active_replay_id)
        print(f"Active replay: {new_id}; clearing feature histories", flush=True)
        active_replay_id = new_id
        engineer = FeatureEngineer()
        for machine in machine_metadata.values():
            engineer.add_machine(machine)
        current_timestamp = None
        skipped_timestamp = None
        pending_features = {g: {} for g in selected_groups}
        telemetry_count = 0
        error_count = 0
        batch_count = 0

    def accept_replay(payload):
        replay_id = payload.get("replay_id")
        if not replay_id:
            # New processor requires replay-tagged producer messages.
            return False
        if replay_id in retired_replays:
            return False
        if replay_id != active_replay_id:
            switch_replay(replay_id)
        return replay_id == active_replay_id

    async def handle_replay_started(msg):
        event = json.loads(msg.data)
        accept_replay(event)

    async def handle_machine(msg):
        machine = json.loads(msg.data)
        if accept_replay(machine):
            register_machine(machine)

    async def recover_metadata():
        while True:
            if len(machine_metadata) == len(selected_ids):
                await asyncio.sleep(5)
                continue
            try:
                request = {} if args.group is None else {"group_id": args.group}
                response = await nc.request(
                    SUBJECT_METADATA_GET,
                    json.dumps(request).encode("utf-8"),
                    timeout=3,
                )
                data = json.loads(response.data)
                # Metadata can also establish the active replay if B starts after A.
                if accept_replay(data):
                    for machine in data["machines"]:
                        register_machine(machine)
                print(f"Metadata ready: {len(machine_metadata)}/{len(selected_ids)}", flush=True)
            except (nats.errors.TimeoutError, ValueError, KeyError, OSError) as exc:
                print(f"Metadata recovery pending: {exc}", flush=True)
            if len(machine_metadata) < len(selected_ids):
                await asyncio.sleep(5)

    async def handle_error(msg):
        nonlocal error_count
        error = json.loads(msg.data)
        mid = int(error["machineID"])
        if mid not in selected_ids or not accept_replay(error):
            return
        error_count += 1
        if error_count <= 3 or error_count % 100 == 0:
            print(f"ERROR: machine {mid}, {error['errorID']}, {error['datetime']}", flush=True)

    async def handle_telemetry(msg):
        nonlocal engineer, telemetry_count, error_count, current_timestamp
        nonlocal skipped_timestamp, pending_features, batch_count
        observation = json.loads(msg.data)
        mid = int(observation["machineID"])
        if mid not in selected_ids or not accept_replay(observation):
            return
        timestamp = observation["datetime"]

        if len(machine_metadata) < len(selected_ids):
            skipped_timestamp = timestamp
            return
        if skipped_timestamp is not None:
            if timestamp == skipped_timestamp:
                return
            skipped_timestamp = None

        # Ignore out-of-order older hours within the same replay.
        if current_timestamp is not None and datetime.fromisoformat(timestamp) < datetime.fromisoformat(current_timestamp):
            print(f"Ignoring stale telemetry at {timestamp}", flush=True)
            return

        if timestamp != current_timestamp:
            if current_timestamp is not None:
                for group, vectors in pending_features.items():
                    if vectors:
                        print(f"Incomplete group {group} batch at {current_timestamp}; discarded", flush=True)
            current_timestamp = timestamp
            pending_features = {g: {} for g in selected_groups}

        try:
            features = engineer.add_telemetry(observation)
        except ValueError as exc:
            print(f"Feature error for machine {mid}: {exc}", flush=True)
            return
        telemetry_count += 1
        if features is None:
            if telemetry_count % 10000 == 0:
                print(f"Buffered {telemetry_count} telemetry observations; waiting for 600 per machine", flush=True)
            return

        group = (mid - 1) // 10 + 1
        vectors = pending_features[group]
        vectors[mid] = [features[name] for name in feature_names]
        if len(vectors) != 10:
            return

        machine_order = sorted(vectors)
        X = np.asarray([vectors[machine_id] for machine_id in machine_order], dtype=np.float32)
        pending_features[group] = {}
        if X.shape != (10, 42) or not np.isfinite(X).all():
            print(f"Invalid input for group {group} at {timestamp}", flush=True)
            return

        batch_count += 1
        try:
            predictions = await client.predict(X)
            if len(predictions) != len(machine_order):
                raise ValueError(f"Expected {len(machine_order)} predictions; got {len(predictions)}")
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, OSError) as exc:
            print(f"Inference failed for group {group}: {exc}", flush=True)
            return

        # A replay can change while an HTTP request is in flight.
        if observation["replay_id"] != active_replay_id:
            return
        results = [
            {"machineID": machine_id, "rul_hours": float(rul)}
            for machine_id, rul in zip(machine_order, predictions)
        ]
        message = {
            "group_id": group,
            "replay_id": active_replay_id,
            "datetime": timestamp,
            "predictions": results,
        }
        await nc.publish(SUBJECT_PREDICTIONS, json.dumps(message).encode("utf-8"))
        if batch_count <= 10 or batch_count % 100 == 0:
            print(f"Prediction batch #{batch_count}: group {group}, time={timestamp}, shape={X.shape}", flush=True)

    options = {
        "servers": [os.environ["NATS_SERVER_URL"]],
        "name": "industrial-rul-processor",
        "connect_timeout": 5,
        "max_reconnect_attempts": 0,
    }
    if os.getenv("NATS_CREDS_PATH"):
        options["user_credentials"] = os.environ["NATS_CREDS_PATH"]

    async with InferenceClient(os.environ["INFERENCE_URL"]) as client:
        nc = await nats.connect(**options)
        metadata_task = None
        try:
            await nc.subscribe(SUBJECT_REPLAY_STARTED, cb=handle_replay_started)
            await nc.subscribe(SUBJECT_MACHINES, cb=handle_machine)
            await nc.subscribe(SUBJECT_ERRORS, cb=handle_error)
            await nc.subscribe(SUBJECT_TELEMETRY, cb=handle_telemetry)
            await nc.flush()
            metadata_task = asyncio.create_task(recover_metadata())
            print(f"Monitoring {len(selected_ids)} machines across groups {selected_groups}", flush=True)
            await asyncio.Event().wait()
        finally:
            if metadata_task is not None:
                metadata_task.cancel()
                try:
                    await metadata_task
                except asyncio.CancelledError:
                    pass
            await nc.drain()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Processor stopped.", flush=True)
