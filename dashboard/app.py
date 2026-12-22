"""Live dashboard for all 100 machines, with client-side group filtering.

Consumes Core NATS messages from the all-groups producer and processor.
State is in memory; Core NATS has no historical replay.
"""
import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import nats
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import assistant

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("industrial.dashboard")
BASE = Path(__file__).resolve().parent
MACHINE_IDS = set(range(1, 101))
DEFAULT_GROUP_ID = int(os.getenv("GROUP_ID", "3"))
if not 1 <= DEFAULT_GROUP_ID <= 10:
    raise ValueError("GROUP_ID must be between 1 and 10")


def empty_machine(mid):
    return {
        "machineID": mid,
        "telemetry": None,
        "rul_hours": None,
        "last_error": None,
        "telemetry_at": None,
        "prediction_at": None,
    }


machines = {str(mid): empty_machine(mid) for mid in range(1, 101)}
state = {
    "group_id": DEFAULT_GROUP_ID,  # Initial UI selection only, not a processing filter.
    "machine_count": 100,
    "machines": machines,
    "connected": False,
    "replay_id": None,
    "messages": {"telemetry": 0, "errors": 0, "predictions": 0},
}
retired_replays = set()
watchers: set[asyncio.Queue] = set()
change_event = None


def snapshot():
    return json.loads(json.dumps(state))


def notify():
    data = snapshot()
    for queue in tuple(watchers):
        if queue.full():
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        queue.put_nowait(data)


def mark_changed():
    # Coalesce many NATS events into at most two WebSocket pushes per second.
    if change_event is not None:
        change_event.set()


async def broadcast_updates():
    while True:
        await change_event.wait()
        await asyncio.sleep(0.5)
        change_event.clear()
        notify()


def parse(msg):
    return json.loads(msg.data)


def start_replay(replay_id):
    if not replay_id or replay_id in retired_replays:
        return False
    if replay_id == state["replay_id"]:
        return True
    previous = state["replay_id"]
    if previous is not None:
        retired_replays.add(previous)
    state["replay_id"] = replay_id
    state["messages"] = {"telemetry": 0, "errors": 0, "predictions": 0}
    for mid in MACHINE_IDS:
        machines[str(mid)] = empty_machine(mid)
    log.info("New active replay %s; cleared dashboard state", replay_id)
    mark_changed()
    return True


def accepts(payload):
    replay_id = payload.get("replay_id")
    if not isinstance(replay_id, str) or not replay_id:
        return False
    if state["replay_id"] is None:
        # Dashboard started after the producer's replay-start announcement.
        return start_replay(replay_id)
    return replay_id == state["replay_id"]


async def on_replay_started(msg):
    try:
        event = parse(msg)
        start_replay(event["replay_id"])
    except (ValueError, KeyError, TypeError) as exc:
        log.warning("Bad replay-start message: %s", exc)


async def on_telemetry(msg):
    try:
        item = parse(msg)
        mid = int(item["machineID"])
        if mid not in MACHINE_IDS or not accepts(item):
            return
        machine = machines[str(mid)]
        machine["telemetry"] = {k: item.get(k) for k in ("volt", "rotate", "pressure", "vibration")}
        machine["telemetry_at"] = item.get("datetime")
        state["messages"]["telemetry"] += 1
        mark_changed()
    except (ValueError, KeyError, TypeError) as exc:
        log.warning("Bad telemetry message: %s", exc)


async def on_errors(msg):
    try:
        item = parse(msg)
        mid = int(item["machineID"])
        if mid not in MACHINE_IDS or not accepts(item):
            return
        machines[str(mid)]["last_error"] = {
            "errorID": item.get("errorID"),
            "datetime": item.get("datetime"),
        }
        state["messages"]["errors"] += 1
        mark_changed()
    except (ValueError, KeyError, TypeError) as exc:
        log.warning("Bad error message: %s", exc)


async def on_predictions(msg):
    try:
        item = parse(msg)
        if not accepts(item):
            return
        group_id = int(item["group_id"])
        if not 1 <= group_id <= 10:
            return
        when = item.get("datetime")
        for prediction in item["predictions"]:
            mid = int(prediction["machineID"])
            if mid not in MACHINE_IDS or (mid - 1) // 10 + 1 != group_id:
                continue
            machine = machines[str(mid)]
            machine["rul_hours"] = float(prediction["rul_hours"])
            machine["prediction_at"] = when
        state["messages"]["predictions"] += 1
        mark_changed()
        if state["messages"]["predictions"] <= 10 or state["messages"]["predictions"] % 100 == 0:
            log.info("Prediction batch #%d, group=%d, time=%s", state["messages"]["predictions"], group_id, when)
    except (ValueError, KeyError, TypeError) as exc:
        log.warning("Bad prediction message: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global change_event
    # Bind to Uvicorn's running loop, including on Python 3.9.
    change_event = asyncio.Event()
    opts = {
        "servers": [os.environ["NATS_SERVER_URL"]],
        "name": "industrial-dashboard-all-groups",
        "connect_timeout": 5,
        "max_reconnect_attempts": -1,
    }
    creds = os.getenv("NATS_CREDS_PATH")
    if creds:
        opts["user_credentials"] = creds
    nc = await nats.connect(**opts)
    task = asyncio.create_task(broadcast_updates())
    try:
        await nc.subscribe("industrial.replay.started", cb=on_replay_started)
        await nc.subscribe("industrial.telemetry", cb=on_telemetry)
        await nc.subscribe("industrial.errors", cb=on_errors)
        await nc.subscribe("industrial.predictions", cb=on_predictions)
        await nc.flush()
        state["connected"] = True
        mark_changed()
        log.info("Subscribed to all groups: replay.started, telemetry, errors, predictions")
        yield
    finally:
        state["connected"] = False
        mark_changed()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        await nc.drain()


app = FastAPI(title="Industrial RUL Dashboard", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.post("/api/llm/generate")
async def generate(request: Request):
    return await assistant.generate(request, machines)


@app.get("/")
async def home():
    return FileResponse(BASE / "static" / "index.html")


@app.get("/api/state")
async def get_state():
    return snapshot()


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "nats_connected": state["connected"],
        "machine_count": 100,
        "replay_id": state["replay_id"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.websocket("/ws")
async def ws_data(socket: WebSocket):
    await socket.accept()
    queue: asyncio.Queue = asyncio.Queue(maxsize=2)
    watchers.add(queue)
    queue.put_nowait(snapshot())
    try:
        while True:
            await socket.send_json(await queue.get())
    except (WebSocketDisconnect, RuntimeError, OSError):
        pass
    finally:
        watchers.discard(queue)
