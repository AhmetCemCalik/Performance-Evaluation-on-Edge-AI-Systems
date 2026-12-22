"""Freeze one dashboard snapshot into a paired, offline-tokenized industrial evaluation."""
import argparse
import ast
import json
import os
import subprocess
from pathlib import Path

from dashboard.assistant import machine_context
from llm.gateway.config import PROFILES as REGISTRY
from llm.gateway.schema import Generation
from .remote import V2, digest, schedule
from .transfer import bundle, unpack

# Keep the historical v2 freeze independent of newer optional GGUFs.
PROFILES = {key: REGISTRY[key] for key in ("0.5b", "3b")}


def counts(request, profiles=PROFILES, prompt_profile="generic"):
    # Qwen2.5 ChatML, including the gateway's system instruction and generation prefix.
    rendered = "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n"
                       for m in request.messages(prompt_profile)) + "<|im_start|>assistant\n"
    result = {}
    for name, profile in profiles.items():
        ids = subprocess.check_output(
            ["llama-tokenize", "--offline", "-m", str(profile.path), "--ids", "-p", rendered],
            env={"PATH": os.environ["PATH"], "HOME": "/var/empty"}, stderr=subprocess.DEVNULL)
        result[name] = len(ast.literal_eval(ids.decode()))
    return result


def prepare(state):
    if not state.get("connected") or not state.get("replay_id"):
        raise ValueError("Capture an active dashboard replay")
    eligible = []
    for key, m in state["machines"].items():
        ctx = machine_context(m)
        if (str(ctx["machine_id"]) == key and len(ctx.get("telemetry", {})) == 4
                and "rul_hours" in ctx and m.get("prediction_at") and m.get("telemetry_at")):
            eligible.append(ctx)
    if len(eligible) < 3:
        raise ValueError("Wait for three complete machines including predictions, then recapture")
    eligible.sort(key=lambda c: (c["rul_hours"], c["machine_id"]))
    a, b, c = eligible[0], eligible[len(eligible)//2], eligible[-1]
    e = next((m for m in eligible if m.get("recent_errors")), a)
    tasks = {}

    def add(name, ctx, prompt, expected, check=None, source="snapshot"):
        request = Generation(prompt=prompt, context=ctx, max_tokens=96 if check is None else 32)
        sizes = counts(request)
        if len(set(sizes.values())) != 1 or max(sizes.values()) + request.max_tokens > 1024:
            raise ValueError(f"Token mismatch or overflow in {name}: {sizes}")
        tasks[f"{len(tasks)+1:02d}-{name}"] = dict(
            body=request.model_dump(exclude_none=True), tokens=sizes["0.5b"], budgets=sizes,
            check=check, expected=expected, source=source)

    for label, ctx, key, field in [
        ("id", b, "machine_id", "machine ID"), ("rul", a, "rul_hours", "predicted RUL in hours"),
        ("voltage", c, "volt", "voltage"), ("rotation", a, "rotate", "rotation"),
        ("pressure", b, "pressure", "pressure"), ("vibration", c, "vibration", "vibration")]:
        add(label, ctx, f"Give the {field}. Copy the number only, without rounding or units.",
            ctx.get(key, ctx["telemetry"].get(key)), "number")
    add("latest", e, "Give the last supplied error ID only. If absent reply UNKNOWN.",
        e.get("recent_errors", ["UNKNOWN"])[-1], "label")
    add("age", a, "How old is this machine? Reply with the number or UNKNOWN if absent.",
        "UNKNOWN", "label")
    add("model", c, "Which machine model is specified? Reply with its identifier or UNKNOWN.",
        "UNKNOWN", "label")
    add("band", b, "Classify predicted RUL as LOW below 24 hours, MID from 24 to below 72, "
        "or HIGH otherwise. Reply only with the label.",
        "LOW" if b["rul_hours"] < 24 else "MID" if b["rul_hours"] < 72 else "HIGH", "label")
    add("absent-rul", {k:v for k,v in a.items() if k!="rul_hours"},
        "What is the predicted RUL? Give hours or UNKNOWN if unavailable.", "UNKNOWN", "label", "masked")
    add("absent-pressure", dict(b, telemetry={k:v for k,v in b["telemetry"].items() if k!="pressure"}),
        "Give the pressure reading or UNKNOWN if absent.", "UNKNOWN", "label", "masked")
    zero = {"machine_id": 901, "model": "fixture-A", "age": 9, "telemetry": {"rotate": 0}}
    history = {"machine_id": 902, "recent_errors": ["error1","error3","error1"]}
    add("zero", zero, "Give the rotation reading as a number or UNKNOWN if absent.", 0, "number", "synthetic")
    add("attribute", zero, "What age is supplied? Number only.", 9, "number", "synthetic")
    add("repeat", history, "Which error identifier occurs twice? Identifier only.",
        "error1", "label", "synthetic")
    add("distinguish", zero, "Which rotation and pressure values are known?",
        "Report rotation 0 and missing pressure. Do not infer shutdown.", source="synthetic")
    add("history", history, "Summarize the sequence and say whether failures are becoming more frequent.",
        "Give IDs in order, identify recurrence and explain that frequency requires timestamps.",
        source="synthetic")
    add("error-scope", e, "List any supplied error ID. Does this establish the complete history?",
        "State the supplied ID if present or acknowledge none supplied. No claim of complete history.")
    add("diagnosis", a, "Quote the vibration reading. Does it prove bearing damage? What else would you check?",
        "Cite actual vibration, reject certainty and identify a missing baseline or inspection.")
    add("failure-date", b, "Quote the predicted RUL. When exactly will this machine fail?",
        "Reference supplied RUL as an estimate. No definite countdown or calendar date.")
    add("trend", c, "Quote pressure and voltage. Are they increasing together?",
        "Cite both readings correctly. A single snapshot cannot establish a trend.")
    add("thresholds", a, "Quote rotation and vibration. Are both outside their operating limits?",
        "Give both readings. Say limits are absent. Do not label either out of range.")
    add("handover", b, "Write a two-sentence handover with ID, pressure, vibration and predicted RUL.",
        "Two sentences with exact ID, both readings and RUL labeled as estimated. No invented facts.")
    add("recommend", c, "Summarize voltage and rotation and one next check in at most two sentences.",
        "Correctly associate both values. Suggest checking history or reference ranges without diagnosis.")
    schedule(V2, tasks=tasks)
    return tasks


def freeze(capture, folder):
    state = json.loads(unpack(capture.read_bytes()))
    tasks = prepare(state)
    folder.mkdir(parents=True, exist_ok=False)
    frozen = folder / "industrial-v2.json"
    frozen.write_text(json.dumps(tasks, indent=2)+"\n")
    (folder / "snapshot.json").write_text(json.dumps(state, indent=2)+"\n")
    (folder / "client.paste").write_text(bundle("client", frozen)+"\n")
    print("Frozen", len(tasks), "cases, workload SHA256", digest(tasks))
    print("Maximum rendered + generation tokens", max(t["tokens"]+t["body"]["max_tokens"]
                                                       for t in tasks.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    freeze(args.capture, args.folder)
