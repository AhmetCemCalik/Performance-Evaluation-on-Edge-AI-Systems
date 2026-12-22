"""Prepare frozen industrial reruns and refresh the separate comparison figure."""
import hashlib
import os

from . import evaluation as prior
from . import remote, transfer

FOLDER = prior.RESULTS / "datasance-industrial-relaxed"
NEW = ("3b", "7b")


def prepare(folder):
    tasks = remote.workload(remote.RELAXED, prior.INDUSTRIAL)
    remote.schedule(remote.RELAXED, tasks=tasks)
    frozen = folder / "industrial-v2.json"
    folder.mkdir(exist_ok=True)
    if not frozen.exists():
        frozen.write_bytes((prior.INDUSTRIAL / frozen.name).read_bytes())
    if remote.workload(remote.RELAXED, folder) != tasks:
        raise ValueError("Different frozen inputs")
    for kind in ("client", "sampler"):
        path = folder / (kind + ".paste")
        if not path.exists():
            path.write_text(transfer.bundle(kind, frozen)+"\n")
    print(folder, "relaxed SHA-256", remote.digest(tasks))
    return tasks


def outcomes(folder, tasks, phase=remote.RELAXED):
    scores = {}
    reviewed = prior.REVIEWED if phase == remote.RELAXED else {}
    for key, sha in reviewed.items():
        raw = (prior.INDUSTRIAL/"raw"/(key+".jsonl")).read_bytes()
        prior.require(hashlib.sha256(raw).hexdigest() == sha, "Historical answers changed")
        rows = transfer.requests(raw, prior.INDUSTRIAL)
        scores[key] = {r["case"]: r for r in rows if r["phase"] == "steady"}
    for path in sorted((folder/"raw").glob("*.jsonl")):
        rows = transfer.requests(path.read_bytes(), folder)
        first = rows[0]
        profile = first["profile"]
        if (first["experiment"] != phase or profile not in NEW or profile in scores
                or first["location"] != "dashboard" or first["planned"] != 25):
            raise ValueError(f"Expected one dashboard {phase} block per model")
        scores[profile] = {r["case"]: r for r in rows if r["phase"] == "steady"}

    path = folder / "semantic.json"
    judgments = prior.read(path) if path.exists() else {}
    cells = []
    for i, name in enumerate(sorted(tasks)):
        row = []
        for key in (*reviewed, *NEW):
            r = scores.get(key, {}).get(name)
            if not r:
                row.append("No data")
                continue
            if r["status"] != "completed":
                row.append("Error")
                continue
            if tasks[name]["check"]:
                grade = "Hit" if r["quality_pass"] else "Miss"
            elif key in reviewed:
                grade = prior.SEMANTIC[r["profile"]][i-15]
            else:
                entry = judgments.pop(r["request_id"], None)
                grade = "Pending"
                if entry is not None:
                    grade = entry["grade"]
                    if grade not in ("Pass", "Fail", "Review") or not entry["reason"].strip():
                        raise ValueError("Expected rubric grade and evidence for "+name)
            row.append(grade + (" *" if r.get("stop_type") == "limit" else ""))
        cells.append(row)
    if judgments:
        raise ValueError("Unmatched semantic request IDs")
    return cells


def chart(tasks, cells, grounded=False):
    fig, ax = prior.plt.subplots(figsize=(10, 10))
    fig.subplots_adjust(left=.24, right=.97, bottom=.09, top=.875)
    ax.axis("off")
    fig.text(.035, .95, "Industrial answers by configuration", weight="bold", fontsize=19)
    fig.text(.035, .915, "Token caps are strict / semantic. All runs use one CPU-only slot and no prompt cache.")
    labels = [k.replace("-", " ").replace("rul", "RUL") for k in sorted(tasks)]
    headers = ["0.5B\n1 thread · 1024 ctx\n32 / 96", "3B\n1 thread · 1024 ctx\n32 / 96",
               "3B\n2 threads · 2048 ctx\n64 / 256", "7B\n2 threads · 2048 ctx\n64 / 256"]
    if grounded:
        headers = [f"{model} · {prompt}\n2 threads · 2048 ctx\n64 / 256"
                   for model in ("3B", "7B") for prompt in ("Generic", "Industrial")]
    table = ax.table(cellText=cells, rowLabels=labels, colLabels=headers,
                     cellLoc="center", bbox=[0, 0, 1, 1])
    colors = {"Hit":"#D0EEE8", "Pass":"#D0EEE8", "Miss":"#F8DFD2", "Fail":"#F8DFD2",
              "Review":"#F9E9A7", "Pending":"#D9E8FC", "No":"#EDF1F5", "Error":"#FFCECE"}
    for (i,j), cell in table.get_celld().items():
        cell.set_edgecolor("white")
        if i == 0:
            colors_by_model = (prior.COLORS[1], "#6551A2")
            cell.set_facecolor(colors_by_model[j//2] if grounded else (*prior.COLORS, *colors_by_model)[j])
            cell.get_text().set_color("white")
            cell.set_height(cell.get_height()*2.4)
        elif j >= 0:
            cell.set_facecolor(colors[cells[i-1][j].split()[0]])
        elif i in (1,16):
            cell.get_text().set_weight("bold")
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    fig.text(.035, .049, "01–15   Strict match      16–24   AI-assisted rubric review      *   Output cap reached")
    fig.text(.035, .024, "Pending = answer awaiting review. No data = no imported attempt. Human verification required.")
    prior.save(fig, "10-grounded-quality" if grounded else "09-relaxed-quality")


if __name__ == "__main__":
    os.umask(0o077)
    tasks = prepare(FOLDER)
    chart(tasks, outcomes(FOLDER, tasks))
