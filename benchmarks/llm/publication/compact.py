"""Render just the narrow 3B poster conclusion from the verified public extracts."""
import json
from collections import Counter

from . import ROOT, read
from .style import BLUE, GRID, INK, LIGHT, MODELS, MUTED, WHITE, Page

OUT = ROOT.with_name("final-validation")


def compact():
    runs = {r["block"]: r for r in read("windows")}
    original, relaxed = runs["original3b"], runs["relaxed3b"]
    final = json.loads((OUT / "data/summary.json").read_text())
    n = final["measured"]
    if (n != 24 or final["failed"] or final["cached_tokens"] + final["prefill_tokens"] != final["input_tokens"]
            or final["successful"] != n + 1):
        raise ValueError("Expected a complete final validation with reconciled input counts")

    quality = read("quality")
    for run in (original, relaxed):
        outcomes = Counter(r["outcome"] for r in quality if r["block"] == run["block"])
        strict = outcomes["Hit"] + outcomes["Miss"]
        if (run["coverage"] != "complete" or run["n"] != n or strict != 15
                or outcomes["Hit"] != final["strict_hits"]):
            raise ValueError("Check resource coverage, cohort size and unchanged strict accuracy")

    times = (original["client_ms"], relaxed["client_ms"], final["client_total_ms"])
    reduction = 1 - times[-1] / times[0]
    reuse = final["cached_tokens"] / final["input_tokens"]
    cpu = 1 - final["cpu_s"] / relaxed["cpu_s"]
    accuracy = final["strict_hits"] / strict
    if min(reduction, cpu) <= 0:
        raise ValueError("Reduction labels no longer apply")

    p = Page("conclusion-compact", "Qwen2.5-3B response time",
             f"Median client latency   •   {n} industrial cases per configuration",
             4.85, 3.98, poster=True, root=OUT)
    blue = MODELS["3B"]
    for i, (name, ms, fill) in enumerate(zip(("Original", "Relaxed", "Final (cached)"),
                                             times, ("#D7E5F6", blue, BLUE))):
        y = .90 + i * .47
        width = 3.15 * ms / max(times)
        p.text(.16, y, name, 12, BLUE if i == 2 else INK, True)
        p.box(1.54, y - .18, width, .36, fill)
        p.text(1.54 + width - .10, y, f"{ms/1000:.2f} s", 13, WHITE if i else INK, True, "right")

    p.box(.16, 2.18, 4.53, .63, LIGHT)
    p.text(.29, 2.49, f"{reduction:.1%}", 25, BLUE, True)
    p.text(1.72, 2.37, "Lower median latency", 12.5, BLUE, True)
    p.text(1.72, 2.61, "Final versus original", 10.6, MUTED)

    for x in (1.65, 3.20):
        p.box(x, 2.98, .012, .67, GRID)
    for x, value, label in (
        (.85, f"{reuse:.1%}", "Input tokens\nreused in final"),
        (2.42, f"−{cpu:.1%}", "CPU time per case\nvs. relaxed"),
        (4.00, f"{accuracy:.0%}", f"Strict extraction\n{final['strict_hits']}/{strict} in all runs"),
    ):
        p.text(x, 3.09, value, 17, blue, True, "center")
        p.text(x, 3.47, label, 10.3, INK, align="center")
    p.text(p.w/2, 3.84, "Settings varied across runs. The cache effect was not isolated.",
           9.1, MUTED, align="center")
    p.save()


if __name__ == "__main__":
    compact()
