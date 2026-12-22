"""Offline publication assets. The public rendering path needs no raw archive."""
import csv
import json
from pathlib import Path

ROOT = Path("docs/evaluation/publication")
DATA = ROOT / "data"
STAGES = {"datasance-v2":"controlled", "datasance-industrial-v2":"original",
          "datasance-industrial-relaxed":"relaxed", "datasance-industrial-grounded":"industrial"}
ORDER = ("original05", "original3b", "relaxed3b", "industrial3b", "relaxed7b", "industrial7b")


def write(name, rows, folder=DATA):
    with (folder / (name+".csv")).open("w", newline="") as f:
        writer = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read(name):
    def value(v):
        try:
            return json.loads(v)
        except ValueError:
            return v
    with (DATA / (name+".csv")).open() as f:
        return [{k:value(v) for k,v in r.items()} for r in csv.DictReader(f)]
